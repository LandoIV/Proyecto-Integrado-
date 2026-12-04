"""Pruebas funcionales de configuración y asignación de metas, ausencias y ajustes."""
import tempfile

from django.test import TestCase, override_settings
from django.urls import reverse

from core.tests.fabrica import EscenarioMixin, imagen_png
from metas.models import Ajuste, AsignacionMeta, Ausencia


class AsignacionMetasTest(EscenarioMixin, TestCase):
    def url(self, funcionario):
        return reverse("metas:asignar", args=[self.periodo.pk, funcionario.pk])

    def datos(self, p1, p2, **extra):
        d = {f"incluir_{self.i1.pk}": "on", f"cantidad_{self.i1.pk}": "20", f"pond_{self.i1.pk}": p1,
             f"incluir_{self.i2.pk}": "on", f"cantidad_{self.i2.pk}": "8", f"pond_{self.i2.pk}": p2}
        d.update(extra)
        return d

    def test_configuracion_lista_funcionarios_con_estado_de_metas(self):
        self.client.force_login(self.coord)
        r = self.client.get(reverse("metas:configurar"))
        self.assertContains(r, "Configuración de metas por período")
        self.assertContains(r, self.f1.get_full_name())

    def test_ponderaciones_deben_sumar_100(self):
        self.client.force_login(self.coord)
        r = self.client.post(self.url(self.f2), self.datos("50", "40"), follow=True)
        self.assertContains(r, "debe ser exactamente 100")
        self.assertFalse(AsignacionMeta.objects.filter(funcionario=self.f2).exists())

    def test_asignacion_valida_y_aplicar_a_pares(self):
        self.client.force_login(self.coord)
        r = self.client.post(self.url(self.f1), self.datos("70", "30", aplicar_pares="on"))
        self.assertEqual(r.status_code, 302)
        for f in (self.f1, self.f2):  # f2 tiene el mismo cargo en la misma delegación
            a = AsignacionMeta.objects.get(periodo=self.periodo, funcionario=f, item=self.i1)
            self.assertEqual((a.cantidad, str(a.ponderacion)), (20, "0.7000"))
        self.assertFalse(AsignacionMeta.objects.filter(funcionario=self.f3).exists())  # otra delegación

    def test_periodo_cerrado_no_admite_cambios(self):
        self.periodo.cerrado = True
        self.periodo.save()
        self.client.force_login(self.coord)
        self.assertEqual(self.client.post(self.url(self.f1), self.datos("70", "30")).status_code, 403)

    def test_delegado_y_funcionario_no_asignan_metas(self):
        for u in (self.deleg1, self.f1):
            self.client.force_login(u)
            self.assertEqual(self.client.post(self.url(self.f2), self.datos("70", "30")).status_code, 403)


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class AjustesYAusenciasTest(EscenarioMixin, TestCase):
    def datos_ajuste(self):
        return {"funcionario": self.f1.pk, "periodo": self.periodo.pk, "tipo": "FELICITACION", "fecha": self.hoy.isoformat(),
                "descripcion": "Felicitación de la junta de vecinos", "medio": "Correo al delegado",
                "respaldo": imagen_png("respaldo.png")}

    def test_solo_el_delegado_registra_felicitaciones(self):
        self.client.force_login(self.coord)
        self.client.post(reverse("metas:ajustes"), self.datos_ajuste())
        self.assertFalse(Ajuste.objects.exists())
        self.client.force_login(self.deleg1)
        r = self.client.post(reverse("metas:ajustes"), self.datos_ajuste())
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Ajuste.objects.get().registrado_por, self.deleg1)

    def test_felicitacion_exige_respaldo(self):
        self.client.force_login(self.deleg1)
        datos = self.datos_ajuste()
        datos.pop("respaldo")
        self.client.post(reverse("metas:ajustes"), datos)
        self.assertFalse(Ajuste.objects.exists())

    def test_delegado_no_registra_ajustes_de_otra_delegacion(self):
        self.client.force_login(self.deleg1)
        datos = self.datos_ajuste()
        datos["funcionario"] = self.f3.pk
        self.client.post(reverse("metas:ajustes"), datos)
        self.assertFalse(Ajuste.objects.exists())

    def test_delegado_registra_ausencia(self):
        self.client.force_login(self.deleg1)
        r = self.client.post(reverse("metas:ausencias"), {"funcionario": self.f1.pk, "tipo": "VACACIONES",
                                                          "desde": self.hoy.isoformat(), "hasta": self.hoy.isoformat()})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Ausencia.objects.get().registrada_por, self.deleg1)
