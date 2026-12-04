"""
Aplicación móvil (PWA instalable): registro y seguimiento de compromisos, adjuntar evidencias con la cámara
y registro rápido de actividades. Reutiliza los mismos formularios, reglas y permisos de la web.
"""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from core.auditoria import auditar
from core.permisos import exigir_delegacion
from gestion import servicios
from gestion.forms import ActividadForm, CambioEstadoForm, CompromisoForm, EvidenciaForm
from gestion.models import Compromiso, HistorialCompromiso
from gestion.views import filtrar_tubo
from metas import calculos
from metas.models import Periodo


@login_required
def inicio(request):
    u = request.user
    hoy = timezone.localdate()
    periodo = Periodo.vigente(hoy)
    resumen = calculos.resumen_funcionario(u, periodo, hoy) if periodo and u.es_funcionario else None
    mios = Compromiso.objects.filter(responsable=u).exclude(estado=Compromiso.Estado.REALIZADO).order_by("fecha_compromiso")
    return render(request, "movil/inicio.html", {"r": resumen, "periodo": periodo, "compromisos": mios[:10],
                                                 "vencidos": mios.filter(fecha_compromiso__lt=hoy).count(), "hoy": hoy})


@login_required
def tubo(request):
    u = request.user
    qs = Compromiso.objects.select_related("responsable")
    qs = qs.filter(delegacion_id=u.delegacion_id) if u.delegacion_id else qs
    if request.GET.get("mios", "1") == "1":
        qs = qs.filter(responsable=u)
    qs = filtrar_tubo(request, qs).order_by("estado", "fecha_compromiso")
    plantilla = "movil/_tubo_lista.html" if request.headers.get("x-requested-with") == "fetch" else "movil/tubo.html"
    return render(request, plantilla, {"compromisos": qs[:60], "estados": Compromiso.Estado.choices, "hoy": timezone.localdate()})


@login_required
def compromiso_nuevo(request):
    u = request.user
    if not u.delegacion_id:
        raise PermissionDenied
    form = CompromisoForm(request.POST or None, delegacion=u.delegacion_id, initial={"responsable": u.pk})
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            c = form.save(commit=False)
            c.delegacion_id, c.creado_por = u.delegacion_id, u
            c.save()
            HistorialCompromiso.objects.create(compromiso=c, usuario=u, estado_nuevo=c.estado, observacion="Ingreso desde la app móvil")
            auditar(request, "CREAR", c, entidad="Compromiso", canal="movil")
        messages.success(request, f"Compromiso {c.codigo} ingresado.")
        return redirect("movil:compromiso", pk=c.pk)
    return render(request, "movil/compromiso_form.html", {"form": form})


@login_required
def compromiso(request, pk):
    c = get_object_or_404(Compromiso.objects.select_related("responsable", "territorio"), pk=pk)
    exigir_delegacion(request.user, c.delegacion_id)
    return render(request, "movil/compromiso.html", {
        "c": c, "puede_modificar": c.puede_modificar(request.user),
        "estado_form": CambioEstadoForm(initial={"estado": c.estado, "version": c.version}),
        "evidencia_form": EvidenciaForm(), "hoy": timezone.localdate(),
    })


@login_required
def actividad_nueva(request):
    if not request.user.delegacion_id:
        raise PermissionDenied
    form = ActividadForm(request.POST or None, request.FILES or None, funcionario=request.user)
    if request.method == "POST" and form.is_valid():
        a = servicios.crear_actividad(request, form)
        messages.success(request, f"Actividad {a.codigo} registrada.")
        if a.motivo_sin_puntaje:
            messages.warning(request, a.motivo_sin_puntaje)
        return redirect("movil:inicio")
    return render(request, "movil/actividad_form.html", {"form": form})


def offline(request):
    return render(request, "movil/offline.html")
