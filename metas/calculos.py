"""
Cálculo de avance, cumplimiento ponderado y semáforo (RF-022 a RF-030, RN-003 a RN-008).

  avance            = registros aprobados que ponderan para el ítem en el período
  cumplimiento      = min(avance / meta, tope)               (tope por defecto 120 %)
  resultado ítem    = cumplimiento × ponderación
  total             = Σ resultado ítem + Σ ajustes           (acotado entre 0 y el tope)
  esperado al día   = días hábiles transcurridos computables / días hábiles computables del período
  semáforo          = verde si total ≥ esperado; ámbar si total ≥ umbral × esperado; rojo en otro caso
"""
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from django.db.models import Count, Max, Q

from .models import Ajuste, AsignacionMeta, Ausencia, Periodo, dias_habiles

VERDE, AMBAR, ROJO = "verde", "ambar", "rojo"
CERO = Decimal("0")


def _r(valor: Decimal, lugares="0.0001") -> Decimal:
    return valor.quantize(Decimal(lugares), rounding=ROUND_HALF_UP)


@dataclass
class ResultadoItem:
    item: object
    meta: int
    ponderacion: Decimal
    avance: int
    cumplimiento: Decimal
    resultado: Decimal
    en_tope: bool


@dataclass
class ResumenFuncionario:
    funcionario: object
    periodo: Periodo
    items: list = field(default_factory=list)
    suma_ponderaciones: Decimal = CERO
    ajustes: Decimal = CERO
    total: Decimal = CERO
    esperado: Decimal = CERO
    semaforo: str = VERDE
    dias_ausencia: int = 0
    compromisos: dict = field(default_factory=dict)
    ultimo_ingreso: date | None = None
    dias_sin_ingreso: int | None = None
    n_ingresos: int = 0
    promedio_diario: Decimal = CERO

    @property
    def total_pct(self):
        return _r(self.total * 100, "0.1")

    @property
    def esperado_pct(self):
        return _r(self.esperado * 100, "0.1")

    @property
    def bajo_minimo(self):
        return self.total < self.periodo.cumplimiento_minimo


def _dias_ausencia(funcionario, desde, hasta) -> int:
    total = 0
    for a in Ausencia.objects.filter(funcionario=funcionario, desde__lte=hasta, hasta__gte=desde):
        total += dias_habiles(max(a.desde, desde), min(a.hasta, hasta))
    return total


def meta_esperada(funcionario, periodo: Periodo, hoy: date) -> tuple[Decimal, int]:
    """Proporción esperada al día, descontando ausencias del numerador y del denominador."""
    corte = min(hoy, periodo.fecha_fin)
    if corte < periodo.fecha_inicio:
        return CERO, 0
    ausentes_total = _dias_ausencia(funcionario, periodo.fecha_inicio, periodo.fecha_fin)
    ausentes_hasta_hoy = _dias_ausencia(funcionario, periodo.fecha_inicio, corte)
    computables = periodo.dias_totales - ausentes_total
    transcurridos = dias_habiles(periodo.fecha_inicio, corte) - ausentes_hasta_hoy
    if computables <= 0:
        return Decimal("1"), ausentes_total
    return min(Decimal("1"), _r(Decimal(transcurridos) / Decimal(computables))), ausentes_total


def esperado_general(periodo: Periodo, hoy: date) -> Decimal:
    """Proporción esperada al día sin ausencias: la referencia común de la delegación."""
    corte = min(hoy, periodo.fecha_fin)
    if corte < periodo.fecha_inicio or not periodo.dias_totales:
        return CERO
    return _r(Decimal(dias_habiles(periodo.fecha_inicio, corte)) / Decimal(periodo.dias_totales))


def clasificar_semaforo(total: Decimal, esperado: Decimal, umbral: Decimal) -> str:
    if esperado <= 0 or total >= esperado:
        return VERDE
    if total >= esperado * umbral:
        return AMBAR
    return ROJO


def avance_por_item(funcionario, periodo: Periodo) -> dict:
    """Cuenta solo registros aprobados que cumplen las reglas de puntuación del cliente."""
    from gestion.models import Actividad, Compromiso, EstadoValidacion

    actividades = (
        Actividad.objects.filter(
            funcionario=funcionario, fecha__range=(periodo.fecha_inicio, periodo.fecha_fin),
            estado=EstadoValidacion.APROBADA, naturaleza=Actividad.Naturaleza.EJECUCION, usuario_es_delegado=False)
        .exclude(contacto_nombre="").exclude(contacto_telefono="")
        .values("item_id").annotate(n=Count("id"))
    )
    conteo = {fila["item_id"]: fila["n"] for fila in actividades}
    compromisos = (
        Compromiso.objects.filter(
            responsable=funcionario, item__isnull=False, estado=Compromiso.Estado.REALIZADO,
            estado_validacion=EstadoValidacion.APROBADA,
            fecha_realizado__range=(periodo.fecha_inicio, periodo.fecha_fin))
        .values("item_id").annotate(n=Count("id"))
    )
    for fila in compromisos:
        conteo[fila["item_id"]] = conteo.get(fila["item_id"], 0) + fila["n"]
    return conteo


def resumen_funcionario(funcionario, periodo: Periodo, hoy: date | None = None) -> ResumenFuncionario:
    from gestion.models import Actividad, Compromiso

    hoy = hoy or date.today()
    r = ResumenFuncionario(funcionario=funcionario, periodo=periodo)
    conteo = avance_por_item(funcionario, periodo)
    tope = periodo.tope_cumplimiento

    for a in AsignacionMeta.objects.filter(periodo=periodo, funcionario=funcionario).select_related("item"):
        avance = conteo.get(a.item_id, 0)
        bruto = Decimal(avance) / Decimal(a.cantidad)
        cumplimiento = min(bruto, tope)
        r.items.append(ResultadoItem(a.item, a.cantidad, a.ponderacion, avance, _r(cumplimiento),
                                     _r(cumplimiento * a.ponderacion), bruto >= tope))
        r.suma_ponderaciones += a.ponderacion

    r.ajustes = sum((aj.valor for aj in Ajuste.objects.filter(funcionario=funcionario, periodo=periodo).select_related("periodo")), CERO)
    r.total = _r(max(CERO, min(tope, sum((i.resultado for i in r.items), CERO) + r.ajustes)))
    r.esperado, r.dias_ausencia = meta_esperada(funcionario, periodo, hoy)
    r.semaforo = clasificar_semaforo(r.total, r.esperado, periodo.umbral_ambar)

    # Tubo: estado de los compromisos del funcionario en el período
    comp = Compromiso.objects.filter(responsable=funcionario, fecha_solicitud__lte=periodo.fecha_fin,
                                     fecha_compromiso__gte=periodo.fecha_inicio)
    estados = dict(comp.values_list("estado").annotate(n=Count("id")))
    total_comp = sum(estados.values())
    realizados = estados.get(Compromiso.Estado.REALIZADO, 0)
    r.compromisos = {
        "total": total_comp,
        "por_estado": {e.label: estados.get(e.value, 0) for e in Compromiso.Estado},
        "realizados_pct": _r(Decimal(realizados * 100) / total_comp, "0.1") if total_comp else CERO,
        "vencidos": comp.exclude(estado=Compromiso.Estado.REALIZADO).filter(fecha_compromiso__lt=hoy).count(),
    }

    # Actividad reciente (RF-030)
    act = Actividad.objects.filter(funcionario=funcionario, fecha__range=(periodo.fecha_inicio, min(hoy, periodo.fecha_fin)))
    agregado = act.aggregate(ultimo=Max("fecha"), n=Count("id"))
    r.ultimo_ingreso, r.n_ingresos = agregado["ultimo"], agregado["n"]
    r.dias_sin_ingreso = (hoy - r.ultimo_ingreso).days if r.ultimo_ingreso else None
    habiles = dias_habiles(periodo.fecha_inicio, min(hoy, periodo.fecha_fin))
    r.promedio_diario = _r(Decimal(r.n_ingresos) / habiles, "0.01") if habiles else CERO
    return r


def resumen_delegacion(funcionarios, periodo: Periodo, hoy: date | None = None) -> dict:
    resumenes = [resumen_funcionario(f, periodo, hoy) for f in funcionarios]
    n = len(resumenes) or 1
    return {
        "resumenes": resumenes,
        "promedio_total": _r(sum((x.total for x in resumenes), CERO) / n),
        "esperado": esperado_general(periodo, hoy or date.today()),
        "semaforos": {c: sum(1 for x in resumenes if x.semaforo == c) for c in (VERDE, AMBAR, ROJO)},
        "compromisos_total": sum(x.compromisos["total"] for x in resumenes),
        "compromisos_vencidos": sum(x.compromisos["vencidos"] for x in resumenes),
    }


def actividades_aprobadas_por_semana(funcionarios, periodo: Periodo):
    """Tendencia: actividades aprobadas por semana del período (para el gráfico de línea)."""
    from django.db.models.functions import TruncWeek

    from gestion.models import Actividad, EstadoValidacion

    filas = (Actividad.objects.filter(funcionario__in=funcionarios, estado=EstadoValidacion.APROBADA,
                                      fecha__range=(periodo.fecha_inicio, periodo.fecha_fin))
             .annotate(semana=TruncWeek("fecha")).values("semana").annotate(n=Count("id")).order_by("semana"))
    return [(f["semana"], f["n"]) for f in filas]


def carga_por_estado(funcionarios, hoy):
    from gestion.models import Compromiso

    qs = Compromiso.objects.filter(responsable__in=funcionarios)
    datos = dict(qs.values_list("estado").annotate(n=Count("id")))
    vencidos = qs.filter(~Q(estado=Compromiso.Estado.REALIZADO), fecha_compromiso__lt=hoy).count()
    return {e.label: datos.get(e.value, 0) for e in Compromiso.Estado}, vencidos
