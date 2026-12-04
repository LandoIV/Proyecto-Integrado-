"""Pruebas de autenticación, control de acceso y controles OWASP Top 10 (A01, A02, A05, A07, A09)."""
from django.core import mail
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from django.urls import reverse

from core.forms import UsuarioForm
from core.models import RegistroAuditoria, Usuario
from core.validadores import ComplejidadPasswordValidator, normalizar_rut, rut_valido

from .fabrica import CLAVE, EscenarioMixin


class ValidadoresTest(TestCase):
    def test_rut_valido_e_invalido(self):
        self.assertTrue(rut_valido("12.345.678-5"))
        self.assertTrue(rut_valido("12345678-5"))
        self.assertFalse(rut_valido("12.345.678-9"))
        self.assertFalse(rut_valido("abc"))

    def test_rut_se_normaliza(self):
        self.assertEqual(normalizar_rut("12.345.678-k"), "12345678-K")

    def test_password_debil_rechazada(self):
        with self.assertRaises(ValidationError):
            ComplejidadPasswordValidator().validate("solominusculas123")
        ComplejidadPasswordValidator().validate("Valida-2026x")  # no lanza


class AutenticacionTest(EscenarioMixin, TestCase):
    def setUp(self):
        cache.clear()

    def test_ingreso_con_rut_con_puntos(self):
        r = self.client.post(reverse("core:login"), {"username": "15.000.001-" + self.f1.username[-1], "password": CLAVE})
        self.assertRedirects(r, reverse("panel:inicio"), fetch_redirect_response=False)
        self.assertTrue(RegistroAuditoria.objects.filter(accion="LOGIN", usuario=self.f1).exists())

    def test_bloqueo_tras_cinco_intentos_fallidos(self):
        for _ in range(5):
            self.client.post(reverse("core:login"), {"username": self.f1.username, "password": "incorrecta"})
        r = self.client.post(reverse("core:login"), {"username": self.f1.username, "password": CLAVE})
        self.assertEqual(r.status_code, 200)  # sigue en el formulario aunque la clave sea correcta
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertTrue(RegistroAuditoria.objects.filter(accion="LOGIN_BLOQUEADO").exists())
        self.assertEqual(RegistroAuditoria.objects.filter(accion="LOGIN_FALLIDO").count(), 5)

    def test_cambio_de_password_obligatorio_en_primer_ingreso(self):
        self.f2.debe_cambiar_password = True
        self.f2.save()
        self.client.force_login(self.f2)
        r = self.client.get(reverse("gestion:tubo"))
        self.assertRedirects(r, reverse("core:cambiar_password"), fetch_redirect_response=False)
        nueva = "Nueva-Clave.2026"
        self.client.post(reverse("core:cambiar_password"),
                         {"old_password": CLAVE, "new_password1": nueva, "new_password2": nueva})
        self.f2.refresh_from_db()
        self.assertFalse(self.f2.debe_cambiar_password)
        self.assertEqual(self.client.get(reverse("gestion:tubo")).status_code, 200)

    def test_recuperacion_envia_enlace_sin_revelar_si_existe(self):
        r1 = self.client.post(reverse("core:recuperar"), {"email": self.f1.email})
        r2 = self.client.post(reverse("core:recuperar"), {"email": "noexiste@prueba.cl"})
        self.assertEqual(r1.status_code, 302)
        self.assertEqual(r1["Location"], r2["Location"])  # misma respuesta: no permite enumerar usuarios
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/recuperar/", mail.outbox[0].body)

    def test_anonimo_es_redirigido_al_ingreso(self):
        for url in (reverse("gestion:tubo"), reverse("panel:inicio"), reverse("movil:inicio"), reverse("core:usuarios")):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 302, url)
            self.assertIn(reverse("core:login"), r["Location"])

    def test_csrf_obligatorio_en_formularios(self):
        c = Client(enforce_csrf_checks=True)
        r = c.post(reverse("core:login"), {"username": self.f1.username, "password": CLAVE})
        self.assertEqual(r.status_code, 403)

    def test_cabeceras_de_seguridad(self):
        r = self.client.get(reverse("core:login"))
        self.assertEqual(r["X-Frame-Options"], "DENY")
        self.assertEqual(r["X-Content-Type-Options"], "nosniff")
        self.assertIn("same-origin", r["Referrer-Policy"])
        self.assertIn("frame-ancestors 'none'", r["Content-Security-Policy"])
        self.assertNotIn("unsafe-inline", r["Content-Security-Policy"].split("script-src")[1].split(";")[0])


class ControlDeAccesoTest(EscenarioMixin, TestCase):
    def test_funcionario_no_accede_a_administracion(self):
        self.client.force_login(self.f1)
        for url in (reverse("core:usuarios"), reverse("core:auditoria"), reverse("metas:configurar"),
                    reverse("core:mantenedor", args=["delegaciones"]), reverse("gestion:validaciones")):
            self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_coordinador_no_puede_asignar_rol_administrador(self):
        form = UsuarioForm(data={"username": "16000001-" + "0", "first_name": "X", "last_name": "Y", "email": "x@y.cl",
                                 "rol": Usuario.Rol.ADMINISTRADOR, "is_active": True}, usuario_actual=self.coord)
        self.assertFalse(form.is_valid())
        self.assertIn("rol", form.errors)

    def test_crear_usuario_genera_password_temporal_y_obliga_cambio(self):
        from core.tests.fabrica import rut

        self.client.force_login(self.coord)
        r = self.client.post(reverse("core:usuario_nuevo"), {
            "username": rut(16000002), "first_name": "Nueva", "last_name": "Funcionaria", "email": "nueva@prueba.cl",
            "telefono": "+56911112222", "rol": Usuario.Rol.FUNCIONARIO, "delegacion": self.d1.pk, "cargo": self.cargo.pk,
            "is_active": "on"})
        self.assertContains(r, "Contraseña temporal")
        nuevo = Usuario.objects.get(username=rut(16000002))
        self.assertTrue(nuevo.debe_cambiar_password)
        self.assertTrue(nuevo.password.startswith(("md5$", "pbkdf2")))  # nunca en texto plano

    def test_funcionario_requiere_delegacion_y_cargo(self):
        form = UsuarioForm(data={"username": "16000003-" + "0", "first_name": "X", "last_name": "Y", "email": "z@y.cl",
                                 "rol": Usuario.Rol.FUNCIONARIO, "is_active": True}, usuario_actual=self.coord)
        self.assertFalse(form.is_valid())


class AuditoriaTest(EscenarioMixin, TestCase):
    def test_registro_de_auditoria_es_inmutable(self):
        r = RegistroAuditoria.objects.create(usuario=self.coord, accion="PRUEBA", entidad="Test")
        r.accion = "MODIFICADO"
        with self.assertRaises(Exception):
            r.save()
        with self.assertRaises(Exception):
            r.delete()
        self.assertEqual(RegistroAuditoria.objects.get(pk=r.pk).accion, "PRUEBA")
