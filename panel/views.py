"""Dashboard y semáforo: vista personal del funcionario y vista consolidada de delegación."""
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from core.models import Delegacion, Usuario
from core.permisos import puede_ver_delegacion
from gestion.models import Actividad, Compromiso, EstadoValidacion
from metas import calculos
from metas.models import Periodo
from metas.views import funcionarios_del_ambito, periodo_desde_request


def _decimal(valor):
    return float(round(valor * 100, 1))


@login_required
def inicio(request):
    if request.user.es_funcionario:
        return panel_funcionario(request, request.user.pk)
    return panel_delegacion(request)


@login_required
def panel_funcionario(request, pk):
    funcionario = get_object_or_404(Usuario, pk=pk)
    u = request.user
    if u.pk != funcionario.pk and not (u.puede_validar and puede_ver_delegacion(u, funcionario.delegacion_id)):
        raise PermissionDenied
    periodo = periodo_desde_request(request)
    hoy = timezone.localdate()
    resumen = calculos.resumen_funcionario(funcionario, periodo, hoy) if periodo else None
    grafico = {}
    if resumen:
        grafico = {
            "items": [i.item.nombre for i in resumen.items],
            "cumplimiento": [_decimal(i.cumplimiento) for i in resumen.items],
            "tope": _decimal(periodo.tope_cumplimiento),
            "estados": list(resumen.compromisos["por_estado"].keys()),
            "estados_n": list(resumen.compromisos["por_estado"].values()),
        }
    recientes = Actividad.objects.filter(funcionario=funcionario).select_related("item")[:8]
    proximos = (Compromiso.objects.filter(responsable=funcionario).exclude(estado=Compromiso.Estado.REALIZADO)
                .order_by("fecha_compromiso")[:8])
    return render(request, "panel/funcionario.html", {
        "funcionario": funcionario, "periodo": periodo, "periodos": Periodo.objects.all(), "r": resumen,
        "grafico": grafico, "recientes": recientes, "proximos": proximos, "hoy": hoy,
        "pendientes": Actividad.objects.filter(funcionario=funcionario, estado__in=[EstadoValidacion.PENDIENTE, EstadoValidacion.ANTECEDENTES]).count(),
    })


@login_required
def panel_delegacion(request):
    u = request.user
    periodo = periodo_desde_request(request)
    hoy = timezone.localdate()
    delegacion_id = request.GET.get("delegacion") or (None if u.ve_todas_las_delegaciones else u.delegacion_id)
    funcionarios = funcionarios_del_ambito(u, delegacion_id)
    if request.GET.get("funcionario"):
        funcionarios = funcionarios.filter(pk=request.GET["funcionario"])
    datos = calculos.resumen_delegacion(list(funcionarios), periodo, hoy) if periodo else None
    grafico, tubo = {}, None
    if datos:
        orden = sorted(datos["resumenes"], key=lambda r: r.total, reverse=True)
        estados, vencidos = calculos.carga_por_estado(funcionarios, hoy)
        tendencia = calculos.actividades_aprobadas_por_semana(funcionarios, periodo)
        grafico = {
            "nombres": [r.funcionario.get_full_name() for r in orden],
            "totales": [_decimal(r.total) for r in orden],
            "colores": [r.semaforo for r in orden],
            "esperado": _decimal(datos["esperado"]),
            "minimo": _decimal(periodo.cumplimiento_minimo),
            "estados": list(estados.keys()), "estados_n": list(estados.values()), "vencidos": vencidos,
            "semanas": [s.strftime("%d-%m") for s, _ in tendencia], "semanas_n": [n for _, n in tendencia],
            "carga": [r.compromisos["total"] - r.compromisos["por_estado"].get("Realizado", 0) for r in orden],
        }
        datos["resumenes"] = orden
        tubo = {"estados": list(estados.items()), "total": sum(estados.values()), "vencidos": vencidos}
    return render(request, "panel/delegacion.html", {
        "periodo": periodo, "periodos": Periodo.objects.all(), "datos": datos, "grafico": grafico, "tubo": tubo, "hoy": hoy,
        "delegaciones": Delegacion.objects.filter(activa=True) if u.ve_todas_las_delegaciones else None,
        "delegacion_actual": Delegacion.objects.filter(pk=delegacion_id).first() if delegacion_id else None,
        "funcionarios": funcionarios_del_ambito(u, delegacion_id),
        "validaciones_pendientes": _pendientes_de_validar(u),
    })


def _pendientes_de_validar(u):
    if not u.puede_validar:
        return 0
    qs = Actividad.objects.filter(estado=EstadoValidacion.PENDIENTE).exclude(funcionario=u)
    if not u.ve_todas_las_delegaciones:
        qs = qs.filter(funcionario__delegacion=u.delegacion_id)
    return qs.count()
