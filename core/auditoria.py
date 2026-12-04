"""Registro de operaciones críticas en la bitácora de auditoría."""
from .models import RegistroAuditoria


def _ip(request):
    if request is None:
        return None
    reenviada = request.META.get("HTTP_X_FORWARDED_FOR", "")
    return (reenviada.split(",")[0].strip() if reenviada else request.META.get("REMOTE_ADDR")) or None


def auditar(request, accion: str, objeto=None, entidad: str = "", **detalle):
    usuario = getattr(request, "user", None)
    RegistroAuditoria.objects.create(
        usuario=usuario if usuario and usuario.is_authenticated else None,
        accion=accion,
        entidad=entidad or (objeto._meta.verbose_name.title() if objeto is not None else ""),
        entidad_id=str(getattr(objeto, "codigo", None) or getattr(objeto, "pk", "") or ""),
        detalle={k: str(v) for k, v in detalle.items()},
        ip=_ip(request),
    )
