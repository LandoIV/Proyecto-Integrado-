"""Reglas del cliente al registrar actividades: fecha futura, cierre semanal, período cerrado y máximo diario."""
from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from core.tests.fabrica import EscenarioMixin
from gestion import reglas
from gestion.models import Actividad


class CierreSemanalTest(TestCase):
    def test_fecha_limite_es_el_lunes_siguiente(self):
        self.assertEqual(reglas.fecha_limite_ingreso(date(2026, 11, 25)), date(2026, 11, 30))  # miércoles → lunes
        self.assertEqual(reglas.fecha_limite_ingreso(date(2026, 11, 29)), date(2026, 11, 30))  # domingo → lunes
        self.assertEqual(reglas.fecha_limite_ingreso(date(2026, 11, 30)), date(2026, 12, 7))   # lunes → lunes siguiente

    def test_semana_abierta_hasta_el_lunes_y_cerrada_el_martes(self):
        reglas.validar_fecha_actividad(date(2026, 11, 25), hoy=date(2026, 11, 30))  # no lanza
        with self.assertRaises(ValidationError):
            reglas.validar_fecha_actividad(date(2026, 11, 25), hoy=date(2026, 12, 1))

    def test_no_se_aceptan_fechas_futuras(self):
        with self.assertRaises(ValidationError):
            reglas.validar_fecha_actividad(date(2026, 12, 5), hoy=date(2026, 12, 4))


class LimitesTest(EscenarioMixin, TestCase):
    def datos(self, **extra):
        d = {"fecha": self.hoy.isoformat(), "item": self.i1.pk, "descripcion": "Visita a vecina",
             "accion": "Visita realizada", "naturaleza": "EJECUCION", "contacto_nombre": "Vecina",
             "contacto_telefono": "+56912345678"}
        d.update(extra)
        return d

    def test_maximo_siete_actividades_por_dia(self):
        self.client.force_login(self.f1)
        for _ in range(7):
            self.assertEqual(self.client.post(reverse("gestion:actividad_nueva"), self.datos()).status_code, 302)
        r = self.client.post(reverse("gestion:actividad_nueva"), self.datos())
        self.assertContains(r, "máximo diario es de 7")
        self.assertEqual(Actividad.objects.filter(funcionario=self.f1, fecha=self.hoy).count(), 7)

    def test_periodo_cerrado_bloquea_registros(self):
        self.periodo.cerrado = True
        self.periodo.save()
        with self.assertRaises(ValidationError):
            reglas.validar_fecha_actividad(self.hoy, self.hoy)

    def test_semana_cerrada_rechazada_en_el_formulario(self):
        self.client.force_login(self.f1)
        r = self.client.post(reverse("gestion:actividad_nueva"), self.datos(fecha=(self.hoy - timedelta(days=14)).isoformat()))
        self.assertContains(r, "está cerrada")
        self.assertFalse(Actividad.objects.exists())

    def test_fecha_compromiso_obligatoria_al_ingresar_al_tubo(self):
        self.client.force_login(self.f1)
        r = self.client.post(reverse("gestion:actividad_nueva"), self.datos(ingresa_tubo="on"))
        self.assertContains(r, "Indique la fecha comprometida")
