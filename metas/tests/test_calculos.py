"""Pruebas del cálculo de cumplimiento, tope, ajustes, ausencias y semáforo."""
from datetime import date, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
import tempfile

from django.test import TestCase, override_settings

from core.tests.fabrica import EscenarioMixin
from gestion.models import Actividad, Compromiso, EstadoValidacion
from metas import calculos
from metas.models import Ajuste, Ausencia, Periodo, dias_habiles

APROBADA = EstadoValidacion.APROBADA


class DiasHabilesTest(TestCase):
    def test_cuenta_solo_lunes_a_viernes(self):
        self.assertEqual(dias_habiles(date(2026, 11, 30), date(2026, 12, 6)), 5)
        self.assertEqual(dias_habiles(date(2026, 10, 1), date(2026, 12, 31)), 66)
        self.assertEqual(dias_habiles(date(2026, 12, 6), date(2026, 12, 1)), 0)


class SemaforoTest(TestCase):
    def test_clasificacion(self):
        e, u = Decimal("0.50"), Decimal("0.60")
        self.assertEqual(calculos.clasificar_semaforo(Decimal("0.50"), e, u), calculos.VERDE)
        self.assertEqual(calculos.clasificar_semaforo(Decimal("0.35"), e, u), calculos.AMBAR)
        self.assertEqual(calculos.clasificar_semaforo(Decimal("0.29"), e, u), calculos.ROJO)


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class CumplimientoTest(EscenarioMixin, TestCase):
    def resumen(self):
        return calculos.resumen_funcionario(self.f1, self.periodo, self.hoy)

    def test_cumplimiento_ponderado(self):
        for _ in range(5):
            self.actividad(estado=APROBADA)                 # ítem 1: 5/10 = 50 % × 0,6 = 0,30
        for _ in range(5):
            self.actividad(item=self.i2, estado=APROBADA)   # ítem 2: 5/5 = 100 % × 0,4 = 0,40
        r = self.resumen()
        self.assertEqual(r.total, Decimal("0.7000"))
        self.assertEqual(r.suma_ponderaciones, Decimal("1"))

    def test_tope_de_120_por_ciento_por_item(self):
        for _ in range(15):
            self.actividad(estado=APROBADA)
        item = next(i for i in self.resumen().items if i.item == self.i1)
        self.assertEqual(item.avance, 15)
        self.assertEqual(item.cumplimiento, Decimal("1.2000"))
        self.assertTrue(item.en_tope)

    def test_actividades_que_no_suman(self):
        self.actividad()                                                              # pendiente de validación
        self.actividad(estado=EstadoValidacion.RECHAZADA)
        self.actividad(estado=APROBADA, naturaleza=Actividad.Naturaleza.COORDINACION)  # coordinación preparatoria
        self.actividad(estado=APROBADA, usuario_es_delegado=True)                     # el usuario es el delegado
        self.actividad(estado=APROBADA, contacto_telefono="")                         # sin teléfono
        self.actividad(estado=APROBADA, contacto_nombre="")                           # sin nombre
        self.assertEqual(self.resumen().total, Decimal("0"))
        self.assertTrue(all(i.avance == 0 for i in self.resumen().items))

    def test_compromiso_realizado_y_aprobado_suma_a_su_item(self):
        self.compromiso(item=self.i2, estado=Compromiso.Estado.REALIZADO, fecha_realizado=self.hoy,
                        estado_validacion=APROBADA)
        self.compromiso(item=self.i2, estado=Compromiso.Estado.REALIZADO, fecha_realizado=self.hoy)  # sin aprobar
        item = next(i for i in self.resumen().items if i.item == self.i2)
        self.assertEqual(item.avance, 1)

    def test_felicitacion_y_reclamo_ajustan_y_total_no_es_negativo(self):
        for _ in range(5):
            self.actividad(estado=APROBADA)   # 0,30
        aj = Ajuste(funcionario=self.f1, periodo=self.periodo, tipo=Ajuste.Tipo.FELICITACION, fecha=self.hoy,
                    descripcion="Felicitación", medio="Correo", registrado_por=self.deleg1)
        aj.respaldo.save("r.pdf", ContentFile(b"%PDF-1.4 prueba"), save=True)
        self.assertEqual(self.resumen().total, Decimal("0.4000"))
        for _ in range(3):
            rec = Ajuste(funcionario=self.f1, periodo=self.periodo, tipo=Ajuste.Tipo.RECLAMO, fecha=self.hoy,
                         descripcion="Reclamo", medio="Libro", registrado_por=self.deleg1)
            rec.respaldo.save("r.pdf", ContentFile(b"%PDF-1.4 prueba"), save=True)
        self.assertEqual(self.resumen().total, Decimal("0"))  # acotado en cero

    def test_ausencias_reducen_la_meta_esperada(self):
        sin = calculos.meta_esperada(self.f1, self.periodo, self.hoy)[0]
        Ausencia.objects.create(funcionario=self.f1, tipo=Ausencia.Tipo.LICENCIA, desde=self.periodo.fecha_inicio,
                                hasta=self.periodo.fecha_inicio + timedelta(days=13), registrada_por=self.deleg1)
        con, dias = calculos.meta_esperada(self.f1, self.periodo, self.hoy)
        self.assertGreater(dias, 0)
        self.assertLess(con, sin)

    def test_resumen_de_delegacion(self):
        for _ in range(10):
            self.actividad(estado=APROBADA)
        datos = calculos.resumen_delegacion([self.f1, self.f2], self.periodo, self.hoy)
        self.assertEqual(len(datos["resumenes"]), 2)
        self.assertEqual(datos["promedio_total"], Decimal("0.3000"))  # (0,60 + 0) / 2
        self.assertEqual(sum(datos["semaforos"].values()), 2)


class PeriodoTest(EscenarioMixin, TestCase):
    def test_periodos_no_se_superponen(self):
        p = Periodo(nombre="Otro", fecha_inicio=self.periodo.fecha_inicio + timedelta(days=5),
                    fecha_fin=self.periodo.fecha_fin + timedelta(days=60))
        with self.assertRaises(ValidationError):
            p.full_clean()

    def test_fin_anterior_al_inicio(self):
        p = Periodo(nombre="Malo", fecha_inicio=date(2030, 5, 1), fecha_fin=date(2030, 4, 1))
        with self.assertRaises(ValidationError):
            p.full_clean()
