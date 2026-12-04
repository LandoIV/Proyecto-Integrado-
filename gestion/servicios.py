"""Operaciones de negocio compartidas por la web y la app móvil."""
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from core.auditoria import auditar
from core.permisos import puede_validar_en

from .models import Actividad, Compromiso, EstadoValidacion, Evidencia, HistorialCompromiso


def guardar_evidencia(request, archivo, *, actividad=None, compromiso=None, descripcion=""):
    ev = Evidencia(actividad=actividad, compromiso=compromiso, archivo=archivo, nombre_original=archivo.name[:150],
                   descripcion=descripcion, subida_por=request.user)
    ev.full_clean()
    ev.save()
    auditar(request, "SUBIR_EVIDENCIA", actividad or compromiso, archivo=ev.nombre_original)
    return ev


@transaction.atomic
def crear_actividad(request, form):
    actividad = form.save(commit=False)
    actividad.funcionario = request.user
    actividad.save()
    if form.cleaned_data.get("evidencia"):
        guardar_evidencia(request, form.cleaned_data["evidencia"], actividad=actividad)
    if form.cleaned_data.get("ingresa_tubo"):
        comp = Compromiso.objects.create(
            delegacion_id=request.user.delegacion_id, descripcion=actividad.descripcion, origen=Compromiso.Origen.EXTERNO,
            solicitante_nombre=actividad.contacto_nombre, solicitante_telefono=actividad.contacto_telefono,
            responsable=request.user, fecha_compromiso=form.cleaned_data["fecha_compromiso"], item=actividad.item,
            actividad_origen=actividad, creado_por=request.user)
        HistorialCompromiso.objects.create(compromiso=comp, usuario=request.user, estado_nuevo=comp.estado,
                                           observacion=f"Creado desde la actividad {actividad.codigo}")
    auditar(request, "CREAR", actividad, entidad="Actividad", item=actividad.item)
    return actividad


@transaction.atomic
def editar_actividad(request, form):
    actividad = form.save(commit=False)
    if actividad.estado in (EstadoValidacion.RECHAZADA, EstadoValidacion.ANTECEDENTES):
        actividad.estado = EstadoValidacion.PENDIENTE  # vuelve a revisión tras la corrección
    actividad.save()
    auditar(request, "EDITAR", actividad, entidad="Actividad")
    return actividad


@transaction.atomic
def validar_actividad(request, actividad, estado, observacion):
    if not puede_validar_en(request.user, actividad.funcionario.delegacion_id):
        raise PermissionDenied("No puede validar registros de otra delegación.")
    if actividad.funcionario_id == request.user.pk:
        raise PermissionDenied("Nadie puede validar sus propios registros.")
    if actividad.estado == EstadoValidacion.APROBADA:
        raise PermissionDenied("Un registro aprobado no se puede modificar.")
    anterior = actividad.estado
    actividad.estado, actividad.observacion_validacion = estado, observacion
    actividad.validado_por, actividad.validado_en = request.user, timezone.now()
    actividad.save()
    auditar(request, "VALIDAR", actividad, entidad="Actividad", anterior=anterior, nuevo=estado, observacion=observacion)


@transaction.atomic
def cambiar_estado_compromiso(request, compromiso, estado, observacion, version):
    if not compromiso.puede_modificar(request.user):
        raise PermissionDenied("Solo el responsable puede actualizar este compromiso mientras no esté aprobado.")
    # Actualización condicionada a la versión: evita sobrescribir cambios concurrentes (RF-034).
    filas = Compromiso.objects.filter(pk=compromiso.pk, version=version).update(version=F("version") + 1)
    if filas == 0:
        return False
    anterior = compromiso.estado
    compromiso.refresh_from_db()
    compromiso.estado = estado
    if observacion:
        marca = timezone.localtime().strftime("%d-%m-%Y %H:%M")
        compromiso.observaciones = f"[{marca}] {observacion}\n{compromiso.observaciones}".strip()
    compromiso.fecha_realizado = timezone.localdate() if estado == Compromiso.Estado.REALIZADO else None
    if estado != Compromiso.Estado.REALIZADO:
        compromiso.estado_validacion = EstadoValidacion.PENDIENTE
    compromiso.save()
    HistorialCompromiso.objects.create(compromiso=compromiso, usuario=request.user, estado_anterior=anterior,
                                       estado_nuevo=estado, observacion=observacion)
    auditar(request, "CAMBIAR_ESTADO", compromiso, entidad="Compromiso", anterior=anterior, nuevo=estado)
    return True


@transaction.atomic
def validar_compromiso(request, compromiso, estado, observacion):
    if not puede_validar_en(request.user, compromiso.delegacion_id):
        raise PermissionDenied("No puede validar compromisos de otra delegación.")
    if compromiso.responsable_id == request.user.pk:
        raise PermissionDenied("Nadie puede validar sus propios compromisos.")
    if compromiso.estado != Compromiso.Estado.REALIZADO:
        raise PermissionDenied("Solo se validan compromisos marcados como realizados.")
    if compromiso.estado_validacion == EstadoValidacion.APROBADA:
        raise PermissionDenied("Un compromiso aprobado no se puede modificar.")
    compromiso.estado_validacion, compromiso.observacion_validacion = estado, observacion
    compromiso.validado_por, compromiso.validado_en = request.user, timezone.now()
    compromiso.version = F("version") + 1
    compromiso.save()
    compromiso.refresh_from_db()
    auditar(request, "VALIDAR", compromiso, entidad="Compromiso", nuevo=estado, observacion=observacion)
