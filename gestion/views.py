import csv
from datetime import datetime

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import F, Q
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.auditoria import auditar
from core.models import Usuario
from core.permisos import exigir_delegacion, puede_validar_en

from . import servicios
from .forms import ActividadForm, CambioEstadoForm, CompromisoForm, EvidenciaForm, ValidacionForm
from .models import Actividad, Compromiso, EstadoValidacion, Evidencia, HistorialCompromiso


def _volver(request, destino, **kwargs):
    """Redirige a 'volver'/'siguiente' solo si es una ruta interna (evita redirecciones abiertas)."""
    from django.utils.http import url_has_allowed_host_and_scheme

    for clave in ("volver", "siguiente"):
        url = request.POST.get(clave, "")
        if url and url_has_allowed_host_and_scheme(url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
            return redirect(url)
    return redirect(destino, **kwargs)


def _fecha(valor):
    try:
        return datetime.strptime(valor, "%Y-%m-%d").date() if valor else None
    except ValueError:
        return None


# ================================================================ Actividades
def _actividades_visibles(usuario):
    qs = Actividad.objects.select_related("funcionario", "item", "funcionario__delegacion")
    if usuario.ve_todas_las_delegaciones:
        return qs
    if usuario.es_delegado:
        return qs.filter(funcionario__delegacion=usuario.delegacion_id)
    return qs.filter(funcionario=usuario)


def _filtrar_actividades(request, qs):
    g = request.GET
    if g.get("estado"):
        qs = qs.filter(estado=g["estado"])
    if g.get("funcionario"):
        qs = qs.filter(funcionario_id=g["funcionario"])
    if g.get("delegacion"):
        qs = qs.filter(funcionario__delegacion_id=g["delegacion"])
    if _fecha(g.get("desde")):
        qs = qs.filter(fecha__gte=_fecha(g["desde"]))
    if _fecha(g.get("hasta")):
        qs = qs.filter(fecha__lte=_fecha(g["hasta"]))
    if g.get("q"):
        qs = qs.filter(Q(codigo__icontains=g["q"]) | Q(descripcion__icontains=g["q"]) | Q(contacto_nombre__icontains=g["q"]))
    return qs


@login_required
def actividades_lista(request):
    qs = _filtrar_actividades(request, _actividades_visibles(request.user))
    if request.GET.get("exportar") == "csv":
        return _exportar_actividades(request, qs)
    funcionarios = Usuario.objects.filter(pk__in=_actividades_visibles(request.user).values("funcionario")).distinct()
    return render(request, "gestion/actividades_lista.html", {
        "pagina": Paginator(qs, 25).get_page(request.GET.get("page")),
        "estados": EstadoValidacion.choices, "funcionarios": funcionarios,
        "hoy": timezone.localdate(), "puede_registrar": request.user.delegacion_id is not None,
    })


def _exportar_actividades(request, qs):
    respuesta = HttpResponse(content_type="text/csv; charset=utf-8")
    respuesta["Content-Disposition"] = f'attachment; filename="actividades_{timezone.localdate():%Y%m%d}.csv"'
    respuesta.write("﻿")
    w = csv.writer(respuesta, delimiter=";")
    w.writerow([f"Generado el {timezone.localtime():%d-%m-%Y %H:%M} por {request.user}"])
    w.writerow(["Código", "Fecha", "Funcionario", "Delegación", "Ítem", "Actividad", "Acción", "Naturaleza", "Estado", "Pondera"])
    for a in qs[:5000]:
        w.writerow([a.codigo, a.fecha.strftime("%d-%m-%Y"), a.funcionario, a.funcionario.delegacion, a.item, a.descripcion,
                    a.accion, a.get_naturaleza_display(), a.get_estado_display(), "Sí" if a.pondera else "No"])
    auditar(request, "EXPORTAR", entidad="Actividades", registros=qs.count())
    return respuesta


@login_required
def actividad_nueva(request):
    if request.user.delegacion_id is None:
        raise PermissionDenied("Solo los funcionarios de una delegación registran actividades.")
    form = ActividadForm(request.POST or None, request.FILES or None, funcionario=request.user)
    if request.method == "POST" and form.is_valid():
        actividad = servicios.crear_actividad(request, form)
        messages.success(request, f"Actividad registrada con el código {actividad.codigo}.")
        if actividad.motivo_sin_puntaje:
            messages.warning(request, f"Atención: esta actividad no sumará puntaje. {actividad.motivo_sin_puntaje}")
        return redirect("gestion:actividad", pk=actividad.pk)
    return render(request, "gestion/actividad_form.html", {"form": form})


@login_required
def actividad_editar(request, pk):
    actividad = get_object_or_404(Actividad, pk=pk)
    if actividad.funcionario_id != request.user.pk or not actividad.editable:
        raise PermissionDenied("Solo el autor puede editar la actividad y únicamente mientras no esté aprobada.")
    form = ActividadForm(request.POST or None, request.FILES or None, instance=actividad, funcionario=request.user)
    if request.method == "POST" and form.is_valid():
        servicios.editar_actividad(request, form)
        if form.cleaned_data.get("evidencia"):
            servicios.guardar_evidencia(request, form.cleaned_data["evidencia"], actividad=actividad)
        messages.success(request, "Actividad actualizada y enviada nuevamente a revisión.")
        return redirect("gestion:actividad", pk=actividad.pk)
    return render(request, "gestion/actividad_form.html", {"form": form, "actividad": actividad})


@login_required
def actividad_detalle(request, pk):
    actividad = get_object_or_404(_actividades_visibles(request.user), pk=pk)
    puede_validar = (puede_validar_en(request.user, actividad.funcionario.delegacion_id)
                     and actividad.funcionario_id != request.user.pk and actividad.editable)
    return render(request, "gestion/actividad_detalle.html", {
        "a": actividad, "evidencia_form": EvidenciaForm(), "validacion_form": ValidacionForm() if puede_validar else None,
        "puede_editar": actividad.funcionario_id == request.user.pk and actividad.editable,
    })


@login_required
@require_POST
def actividad_validar(request, pk):
    actividad = get_object_or_404(Actividad, pk=pk)
    form = ValidacionForm(request.POST)
    if form.is_valid():
        servicios.validar_actividad(request, actividad, form.cleaned_data["estado"], form.cleaned_data["observacion"])
        messages.success(request, f"Actividad {actividad.codigo}: {actividad.get_estado_display().lower()}.")
    else:
        messages.error(request, " ".join(e for errs in form.errors.values() for e in errs))
    return _volver(request, "gestion:actividad", pk=pk)


# ================================================================ Bandeja de validación
@login_required
def validaciones(request):
    u = request.user
    if not u.puede_validar:
        raise PermissionDenied
    act = Actividad.objects.filter(estado=EstadoValidacion.PENDIENTE).exclude(funcionario=u).select_related("funcionario", "item")
    comp = (Compromiso.objects.filter(estado=Compromiso.Estado.REALIZADO, estado_validacion=EstadoValidacion.PENDIENTE)
            .exclude(responsable=u).select_related("responsable"))
    if not u.ve_todas_las_delegaciones:
        act = act.filter(funcionario__delegacion=u.delegacion_id)
        comp = comp.filter(delegacion=u.delegacion_id)
    elif request.GET.get("delegacion"):
        act = act.filter(funcionario__delegacion=request.GET["delegacion"])
        comp = comp.filter(delegacion=request.GET["delegacion"])
    return render(request, "gestion/validaciones.html", {
        "actividades": act.prefetch_related("evidencias")[:100], "compromisos": comp.prefetch_related("evidencias")[:100],
        "form": ValidacionForm(),
    })


# ================================================================ Tubo de compromisos
def _tubo_visible(usuario, delegacion_id=None):
    qs = Compromiso.objects.select_related("responsable", "territorio", "delegacion")
    if usuario.ve_todas_las_delegaciones:
        return qs.filter(delegacion_id=delegacion_id) if delegacion_id else qs
    return qs.filter(delegacion_id=usuario.delegacion_id)


def filtrar_tubo(request, qs):
    g = request.GET
    q = g.get("q", "").strip()
    if q:
        # Búsqueda dinámica por código, RUT o nombre del solicitante
        rut = q.replace(".", "").upper()
        qs = qs.filter(Q(codigo__icontains=q) | Q(solicitante_rut__icontains=rut) | Q(solicitante_nombre__icontains=q)
                       | Q(descripcion__icontains=q))
    if g.get("estado") == "VENCIDO":
        qs = qs.exclude(estado=Compromiso.Estado.REALIZADO).filter(fecha_compromiso__lt=timezone.localdate())
    elif g.get("estado"):
        qs = qs.filter(estado=g["estado"])
    if g.get("responsable"):
        qs = qs.filter(responsable_id=g["responsable"])
    if _fecha(g.get("desde")):
        qs = qs.filter(fecha_compromiso__gte=_fecha(g["desde"]))
    if _fecha(g.get("hasta")):
        qs = qs.filter(fecha_compromiso__lte=_fecha(g["hasta"]))
    return qs


@login_required
def tubo(request):
    delegacion_id = request.GET.get("delegacion") or None
    base = _tubo_visible(request.user, delegacion_id)
    qs = filtrar_tubo(request, base)
    if request.GET.get("exportar") == "csv":
        return _exportar_tubo(request, qs)
    resumen = {e.label: base.filter(estado=e.value).count() for e in Compromiso.Estado}
    contexto = {
        "pagina": Paginator(qs, 30).get_page(request.GET.get("page")), "estados": Compromiso.Estado.choices,
        "responsables": Usuario.objects.filter(pk__in=base.values("responsable")).distinct(),
        "resumen": resumen, "vencidos": base.exclude(estado="REALIZADO").filter(fecha_compromiso__lt=timezone.localdate()).count(),
        "puede_crear": request.user.delegacion_id is not None,
    }
    if request.headers.get("x-requested-with") == "fetch":
        return render(request, "gestion/_tubo_filas.html", contexto)
    from core.permisos import delegaciones_visibles

    contexto["delegaciones"] = delegaciones_visibles(request.user)
    return render(request, "gestion/tubo.html", contexto)


def _exportar_tubo(request, qs):
    respuesta = HttpResponse(content_type="text/csv; charset=utf-8")
    respuesta["Content-Disposition"] = f'attachment; filename="tubo_{timezone.localdate():%Y%m%d}.csv"'
    respuesta.write("﻿")
    w = csv.writer(respuesta, delimiter=";")
    w.writerow([f"Generado el {timezone.localtime():%d-%m-%Y %H:%M} por {request.user}"])
    w.writerow(["Código", "Fecha solicitud", "Solicitud", "Int/Ext", "Solicitante", "Territorio", "Responsable",
                "Fecha compromiso", "Área de apoyo", "Estado", "Vencido", "Validación"])
    for c in qs[:5000]:
        w.writerow([c.codigo, c.fecha_solicitud.strftime("%d-%m-%Y"), c.descripcion, c.get_origen_display(), c.solicitante_nombre,
                    c.territorio or "", c.responsable, c.fecha_compromiso.strftime("%d-%m-%Y"), c.area_apoyo,
                    c.get_estado_display(), "Sí" if c.vencido else "No", c.get_estado_validacion_display()])
    auditar(request, "EXPORTAR", entidad="Tubo", registros=qs.count())
    return respuesta


@login_required
def compromiso_nuevo(request):
    if request.user.delegacion_id is None:
        raise PermissionDenied("Solo los usuarios de una delegación registran compromisos.")
    form = CompromisoForm(request.POST or None, delegacion=request.user.delegacion_id,
                          initial={"responsable": request.user.pk})
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            c = form.save(commit=False)
            c.delegacion_id, c.creado_por = request.user.delegacion_id, request.user
            c.save()
            HistorialCompromiso.objects.create(compromiso=c, usuario=request.user, estado_nuevo=c.estado, observacion="Ingreso al Tubo")
            auditar(request, "CREAR", c, entidad="Compromiso")
        messages.success(request, f"Compromiso {c.codigo} ingresado al Tubo.")
        return redirect("gestion:compromiso", pk=c.pk)
    return render(request, "gestion/compromiso_form.html", {"form": form})


@login_required
def compromiso_editar(request, pk):
    c = get_object_or_404(Compromiso, pk=pk)
    exigir_delegacion(request.user, c.delegacion_id)
    if not c.puede_modificar(request.user):
        raise PermissionDenied("Solo el responsable puede modificar el compromiso mientras no esté aprobado.")
    form = CompromisoForm(request.POST or None, instance=c, delegacion=c.delegacion_id)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            actualizado = Compromiso.objects.filter(pk=c.pk, version=form.cleaned_data["version"]).update(version=F("version") + 1)
            if not actualizado:
                form.add_error(None, "Otro usuario modificó este compromiso. Recargue la página.")
                return render(request, "gestion/compromiso_form.html", {"form": form, "c": c})
            obj = form.save(commit=False)
            obj.version = c.version + 1
            obj.save()
            auditar(request, "EDITAR", obj, entidad="Compromiso")
        messages.success(request, "Compromiso actualizado.")
        return redirect("gestion:compromiso", pk=c.pk)
    return render(request, "gestion/compromiso_form.html", {"form": form, "c": c})


@login_required
def compromiso_detalle(request, pk):
    c = get_object_or_404(Compromiso.objects.select_related("responsable", "territorio", "delegacion", "item"), pk=pk)
    exigir_delegacion(request.user, c.delegacion_id)
    puede_validar = (c.estado == Compromiso.Estado.REALIZADO and c.editable and c.responsable_id != request.user.pk
                     and puede_validar_en(request.user, c.delegacion_id))
    return render(request, "gestion/compromiso_detalle.html", {
        "c": c, "puede_modificar": c.puede_modificar(request.user),
        "estado_form": CambioEstadoForm(initial={"estado": c.estado, "version": c.version}),
        "evidencia_form": EvidenciaForm(), "validacion_form": ValidacionForm() if puede_validar else None,
    })


@login_required
@require_POST
def compromiso_estado(request, pk):
    c = get_object_or_404(Compromiso, pk=pk)
    exigir_delegacion(request.user, c.delegacion_id)
    form = CambioEstadoForm(request.POST)
    if form.is_valid():
        ok = servicios.cambiar_estado_compromiso(request, c, form.cleaned_data["estado"], form.cleaned_data["observacion"],
                                                 form.cleaned_data["version"])
        if ok:
            messages.success(request, f"Estado actualizado a «{c.get_estado_display()}».")
        else:
            messages.error(request, "Otro usuario actualizó el compromiso antes que usted. Revise la versión actual.")
    return _volver(request, "gestion:compromiso", pk=pk)


@login_required
@require_POST
def compromiso_validar(request, pk):
    c = get_object_or_404(Compromiso, pk=pk)
    form = ValidacionForm(request.POST)
    if form.is_valid():
        servicios.validar_compromiso(request, c, form.cleaned_data["estado"], form.cleaned_data["observacion"])
        messages.success(request, f"Compromiso {c.codigo}: {c.get_estado_validacion_display().lower()}.")
    else:
        messages.error(request, " ".join(e for errs in form.errors.values() for e in errs))
    return _volver(request, "gestion:compromiso", pk=pk)


# ================================================================ Evidencias
@login_required
@require_POST
def evidencia_subir(request, tipo, pk):
    if tipo == "actividad":
        obj = get_object_or_404(Actividad, pk=pk)
        permitido = obj.funcionario_id == request.user.pk and obj.editable
        kwargs = {"actividad": obj}
    else:
        obj = get_object_or_404(Compromiso, pk=pk)
        exigir_delegacion(request.user, obj.delegacion_id)
        permitido = obj.puede_modificar(request.user)
        kwargs = {"compromiso": obj}
    if not permitido:
        raise PermissionDenied("Solo el responsable puede adjuntar evidencias a un registro no aprobado.")
    form = EvidenciaForm(request.POST, request.FILES)
    if form.is_valid():
        try:
            servicios.guardar_evidencia(request, form.cleaned_data["archivo"], descripcion=form.cleaned_data["descripcion"], **kwargs)
            messages.success(request, "Evidencia adjuntada.")
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
    else:
        messages.error(request, " ".join(e for errs in form.errors.values() for e in errs))
    return _volver(request, "gestion:actividad" if tipo == "actividad" else "gestion:compromiso", pk=pk)


@login_required
def evidencia_ver(request, pk):
    """Entrega el archivo solo a usuarios con acceso al registro (no hay URL pública de evidencias)."""
    ev = get_object_or_404(Evidencia.objects.select_related("actividad__funcionario", "compromiso"), pk=pk)
    if ev.actividad_id and request.user.es_funcionario and ev.actividad.funcionario_id != request.user.pk:
        raise PermissionDenied
    exigir_delegacion(request.user, ev.delegacion_id)
    tipo = "application/pdf" if ev.archivo.name.lower().endswith(".pdf") else "image/png" if ev.archivo.name.lower().endswith(".png") else "image/jpeg"
    respuesta = FileResponse(ev.archivo.open("rb"), content_type=tipo)
    respuesta["Content-Disposition"] = f'inline; filename="evidencia-{ev.pk}.{ev.archivo.name.rsplit(".", 1)[-1]}"'
    respuesta["Cache-Control"] = "private, max-age=300"
    return respuesta
