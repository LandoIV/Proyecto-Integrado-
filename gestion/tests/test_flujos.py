"""Flujos de actividades, validación, Tubo de compromisos y evidencias, con sus controles de acceso."""
import tempfile
from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from core.tests.fabrica import EscenarioMixin, imagen_png
from gestion.models import Actividad, Compromiso, EstadoValidacion, Evidencia

APROBADA = EstadoValidacion.APROBADA


class ActividadesTest(EscenarioMixin, TestCase):
    def test_registro_genera_codigo_y_queda_pendiente(self):
        self.client.force_login(self.f1)
        r = self.client.post(reverse("gestion:actividad_nueva"), {
            "fecha": self.hoy.isoformat(), "item": self.i1.pk, "descripcion": "Visita", "accion": "Realizada",
            "naturaleza": "EJECUCION", "contacto_nombre": "Vecina", "contacto_telefono": "+56912345678",
            "ingresa_tubo": "on", "fecha_compromiso": (self.hoy + timedelta(days=7)).isoformat()})
        a = Actividad.objects.get()
        self.assertRedirects(r, reverse("gestion:actividad", args=[a.pk]))
        self.assertRegex(a.codigo, r"^ACT-\d{4}-\d{6}$")
        self.assertEqual(a.estado, EstadoValidacion.PENDIENTE)
        self.assertRegex(a.compromiso.codigo, r"^TUB-\d{4}-\d{6}$")  # también ingresó al Tubo
        self.assertEqual(a.compromiso.responsable, self.f1)

    def test_aprobada_no_se_puede_editar(self):
        a = self.actividad(estado=APROBADA)
        self.client.force_login(self.f1)
        self.assertEqual(self.client.get(reverse("gestion:actividad_editar", args=[a.pk])).status_code, 403)

    def test_otro_funcionario_no_edita_ni_ve_actividades_ajenas(self):
        a = self.actividad()
        self.client.force_login(self.f2)
        self.assertEqual(self.client.get(reverse("gestion:actividad_editar", args=[a.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("gestion:actividad", args=[a.pk])).status_code, 404)

    def test_correccion_de_rechazada_vuelve_a_revision(self):
        a = self.actividad(estado=EstadoValidacion.RECHAZADA, observacion_validacion="Falta foto")
        self.client.force_login(self.f1)
        self.client.post(reverse("gestion:actividad_editar", args=[a.pk]), {
            "fecha": a.fecha.isoformat(), "item": self.i1.pk, "descripcion": "Visita corregida", "accion": "Realizada",
            "naturaleza": "EJECUCION", "contacto_nombre": "Vecina", "contacto_telefono": "+56912345678"})
        a.refresh_from_db()
        self.assertEqual((a.estado, a.descripcion), (EstadoValidacion.PENDIENTE, "Visita corregida"))

    def test_exportar_csv(self):
        self.actividad()
        self.client.force_login(self.deleg1)
        r = self.client.get(reverse("gestion:actividades") + "?exportar=csv")
        self.assertEqual(r["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("Código", r.content.decode("utf-8"))


class ValidacionTest(EscenarioMixin, TestCase):
    def validar(self, usuario, actividad, estado="APROBADA", observacion=""):
        self.client.force_login(usuario)
        return self.client.post(reverse("gestion:actividad_validar", args=[actividad.pk]),
                                {"estado": estado, "observacion": observacion})

    def test_delegado_aprueba_en_su_delegacion(self):
        a = self.actividad()
        self.validar(self.deleg1, a)
        a.refresh_from_db()
        self.assertEqual((a.estado, a.validado_por), (APROBADA, self.deleg1))

    def test_delegado_de_otra_delegacion_no_valida(self):
        a = self.actividad()
        self.assertEqual(self.validar(self.deleg2, a).status_code, 403)
        a.refresh_from_db()
        self.assertEqual(a.estado, EstadoValidacion.PENDIENTE)

    def test_nadie_valida_sus_propios_registros(self):
        a = self.actividad(funcionario=self.deleg1)
        self.assertEqual(self.validar(self.deleg1, a).status_code, 403)

    def test_registro_aprobado_es_inmutable(self):
        a = self.actividad()
        self.validar(self.deleg1, a)
        self.assertEqual(self.validar(self.coord, a, "RECHAZADA", "cambio").status_code, 403)
        a.refresh_from_db()
        self.assertEqual(a.estado, APROBADA)

    def test_rechazo_exige_observacion(self):
        a = self.actividad()
        self.validar(self.deleg1, a, "RECHAZADA", "")
        a.refresh_from_db()
        self.assertEqual(a.estado, EstadoValidacion.PENDIENTE)

    def test_funcionario_no_valida(self):
        a = self.actividad(funcionario=self.f2)
        self.assertEqual(self.validar(self.f1, a).status_code, 403)


class TuboTest(EscenarioMixin, TestCase):
    def cambiar_estado(self, usuario, c, estado, version=None, volver=None):
        self.client.force_login(usuario)
        datos = {"estado": estado, "observacion": "avance", "version": c.version if version is None else version}
        if volver:
            datos["volver"] = volver
        return self.client.post(reverse("gestion:compromiso_estado", args=[c.pk]), datos)

    def test_toda_la_delegacion_ve_el_tubo_pero_otra_delegacion_no(self):
        c = self.compromiso()
        self.client.force_login(self.f2)
        self.assertContains(self.client.get(reverse("gestion:tubo")), c.codigo)
        self.assertEqual(self.client.get(reverse("gestion:compromiso", args=[c.pk])).status_code, 200)
        self.client.force_login(self.f3)
        self.assertNotContains(self.client.get(reverse("gestion:tubo")), c.codigo)
        self.assertEqual(self.client.get(reverse("gestion:compromiso", args=[c.pk])).status_code, 403)

    def test_solo_el_responsable_modifica(self):
        c = self.compromiso()
        self.assertEqual(self.cambiar_estado(self.f2, c, "EN_PROCESO").status_code, 403)
        self.assertEqual(self.cambiar_estado(self.f1, c, "EN_PROCESO").status_code, 302)
        c.refresh_from_db()
        self.assertEqual((c.estado, c.version), ("EN_PROCESO", 2))
        self.assertEqual(c.historial.count(), 1)

    def test_control_de_concurrencia_por_version(self):
        c = self.compromiso()
        self.cambiar_estado(self.f1, c, "EN_PROCESO")  # versión pasa a 2
        r = self.cambiar_estado(self.f1, c, "REALIZADO", version=1)  # formulario desactualizado
        c.refresh_from_db()
        self.assertEqual(c.estado, "EN_PROCESO")
        self.assertEqual(r.status_code, 302)

    def test_compromiso_aprobado_es_inmutable(self):
        c = self.compromiso(estado="REALIZADO", fecha_realizado=self.hoy, estado_validacion=APROBADA)
        self.assertEqual(self.cambiar_estado(self.f1, c, "PENDIENTE").status_code, 403)

    def test_validacion_de_compromiso_realizado(self):
        c = self.compromiso()
        self.cambiar_estado(self.f1, c, "REALIZADO")
        self.client.force_login(self.deleg1)
        self.client.post(reverse("gestion:compromiso_validar", args=[c.pk]), {"estado": "APROBADA"})
        c.refresh_from_db()
        self.assertEqual((c.estado_validacion, c.validado_por), (APROBADA, self.deleg1))

    def test_busqueda_dinamica_por_codigo_rut_y_nombre(self):
        c = self.compromiso(solicitante_nombre="Rosa Aguilera")
        otro = self.compromiso(solicitante_nombre="Juan Pérez", solicitante_rut="")
        self.client.force_login(self.f1)
        rut_con_puntos = "9.876.543-" + c.solicitante_rut[-1]
        for q in (c.codigo, rut_con_puntos, "aguilera"):
            r = self.client.get(reverse("gestion:tubo"), {"q": q}, headers={"x-requested-with": "fetch"})
            self.assertContains(r, c.codigo)
            self.assertNotContains(r, otro.codigo)
            self.assertNotContains(r, "<nav class=\"navbar")  # respuesta parcial para la búsqueda en vivo

    def test_filtro_vencidos(self):
        vencido = self.compromiso(fecha_compromiso=self.hoy - timedelta(days=2))
        vigente = self.compromiso()
        self.client.force_login(self.f1)
        r = self.client.get(reverse("gestion:tubo"), {"estado": "VENCIDO"})
        self.assertContains(r, vencido.codigo)
        self.assertNotContains(r, vigente.codigo)

    def test_redireccion_abierta_bloqueada(self):
        c = self.compromiso()
        r = self.cambiar_estado(self.f1, c, "EN_PROCESO", volver="https://sitio-malicioso.example/robo")
        self.assertEqual(r["Location"], reverse("gestion:compromiso", args=[c.pk]))


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class EvidenciasTest(EscenarioMixin, TestCase):
    def subir(self, usuario, archivo, tipo="compromiso", obj=None):
        obj = obj or self.c
        self.client.force_login(usuario)
        return self.client.post(reverse("gestion:evidencia_subir", args=[tipo, obj.pk]),
                                {"archivo": archivo, "descripcion": "prueba"}, follow=True)

    def setUp(self):
        self.c = self.compromiso()

    def test_imagen_valida_se_guarda_con_nombre_aleatorio(self):
        self.subir(self.f1, imagen_png("mi foto.png"))
        ev = Evidencia.objects.get()
        self.assertEqual(ev.nombre_original, "mi foto.png")
        self.assertNotIn("mi foto", ev.archivo.name)
        self.assertRegex(ev.archivo.name, r"\d{4}/\d{2}/[0-9a-f]{32}\.png$")

    def test_extension_no_permitida(self):
        r = self.subir(self.f1, SimpleUploadedFile("virus.exe", b"MZ\x90\x00", content_type="application/octet-stream"))
        self.assertContains(r, "Formato no permitido")
        self.assertFalse(Evidencia.objects.exists())

    def test_archivo_disfrazado_de_imagen(self):
        r = self.subir(self.f1, SimpleUploadedFile("foto.png", b"<?php system($_GET['c']); ?>", content_type="image/png"))
        self.assertContains(r, "no es una imagen válida")
        self.assertFalse(Evidencia.objects.exists())

    def test_pdf_falso_rechazado(self):
        r = self.subir(self.f1, SimpleUploadedFile("doc.pdf", b"no soy un pdf", content_type="application/pdf"))
        self.assertContains(r, "no es un PDF válido")

    @override_settings(EVIDENCIA_MAX_MB=0)
    def test_tamano_maximo(self):
        r = self.subir(self.f1, imagen_png())
        self.assertContains(r, "supera el máximo")

    def test_solo_el_responsable_adjunta(self):
        self.assertEqual(self.subir(self.f2, imagen_png()).status_code, 403)

    def test_evidencia_solo_visible_para_su_ambito(self):
        self.subir(self.f1, imagen_png())
        ev = Evidencia.objects.get()
        url = reverse("gestion:evidencia_ver", args=[ev.pk])
        self.client.force_login(self.f2)  # misma delegación: ve el Tubo y sus evidencias
        r = self.client.get(url)
        self.assertEqual((r.status_code, r["Content-Type"]), (200, "image/png"))
        self.client.force_login(self.f3)  # otra delegación
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 302)

    def test_evidencia_de_actividad_privada_entre_funcionarios(self):
        a = self.actividad()
        self.subir(self.f1, imagen_png(), tipo="actividad", obj=a)
        ev = Evidencia.objects.get()
        self.client.force_login(self.f2)
        self.assertEqual(self.client.get(reverse("gestion:evidencia_ver", args=[ev.pk])).status_code, 403)
        self.client.force_login(self.deleg1)
        self.assertEqual(self.client.get(reverse("gestion:evidencia_ver", args=[ev.pk])).status_code, 200)
