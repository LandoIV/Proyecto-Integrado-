"""Dashboards por perfil, app móvil (PWA) y manifiesto instalable."""
import json
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse

from core.tests.fabrica import EscenarioMixin
from gestion.models import Compromiso, EstadoValidacion


class DashboardTest(EscenarioMixin, TestCase):
    def test_funcionario_ve_su_panel(self):
        for _ in range(3):
            self.actividad(estado=EstadoValidacion.APROBADA)
        self.client.force_login(self.f1)
        r = self.client.get(reverse("panel:inicio"))
        self.assertContains(r, "Mi panel de resultados")
        self.assertContains(r, "Cumplimiento por ítem")
        self.assertEqual(next(i.avance for i in r.context["r"].items if i.item == self.i1), 3)

    def test_funcionario_no_ve_panel_ajeno(self):
        self.client.force_login(self.f2)
        self.assertEqual(self.client.get(reverse("panel:funcionario", args=[self.f1.pk])).status_code, 403)

    def test_delegado_ve_su_delegacion_y_no_otra(self):
        self.client.force_login(self.deleg1)
        self.assertEqual(self.client.get(reverse("panel:funcionario", args=[self.f1.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("panel:funcionario", args=[self.f3.pk])).status_code, 403)
        r = self.client.get(reverse("panel:inicio"))
        nombres = [x.funcionario for x in r.context["datos"]["resumenes"]]
        self.assertIn(self.f1, nombres)
        self.assertNotIn(self.f3, nombres)

    def test_coordinador_ve_todas_y_filtra_por_delegacion(self):
        self.client.force_login(self.coord)
        r = self.client.get(reverse("panel:inicio"))
        self.assertContains(r, "Dashboard de resultados")
        self.assertEqual(len(r.context["datos"]["resumenes"]), 3)
        r = self.client.get(reverse("panel:inicio"), {"delegacion": self.d2.pk})
        self.assertEqual([x.funcionario for x in r.context["datos"]["resumenes"]], [self.f3])
        self.assertIn("datos-grafico", r.content.decode())


class AppMovilTest(EscenarioMixin, TestCase):
    def test_inicio_movil_y_tubo_propio(self):
        c = self.compromiso(fecha_compromiso=self.hoy - timedelta(days=1))
        self.client.force_login(self.f1)
        r = self.client.get(reverse("movil:inicio"))
        self.assertContains(r, c.codigo)
        self.assertEqual(r.context["vencidos"], 1)
        self.assertContains(self.client.get(reverse("movil:tubo")), c.codigo)

    def test_registrar_compromiso_desde_movil(self):
        self.client.force_login(self.f1)
        r = self.client.post(reverse("movil:compromiso_nuevo"), {
            "descripcion": "Poda de árbol en pasaje", "origen": "EXT", "solicitante_nombre": "Vecino Móvil",
            "responsable": self.f1.pk, "fecha_compromiso": (self.hoy + timedelta(days=3)).isoformat()})
        c = Compromiso.objects.get()
        self.assertRedirects(r, reverse("movil:compromiso", args=[c.pk]))
        self.assertEqual((c.delegacion, c.creado_por), (self.d1, self.f1))

    def test_manifiesto_y_service_worker(self):
        m = self.client.get("/manifest.webmanifest")
        datos = json.loads(m.content)
        self.assertEqual((datos["start_url"], datos["display"]), ("/m/", "standalone"))
        sw = self.client.get("/sw.js")
        self.assertEqual(sw["Content-Type"], "application/javascript")
        self.assertIn("/m/offline/", sw.content.decode())
        self.assertEqual(self.client.get(reverse("movil:offline")).status_code, 200)
