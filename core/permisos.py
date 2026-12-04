"""Control de acceso por rol y por ámbito de delegación, aplicado siempre en el servidor."""
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def requiere_rol(*roles):
    """Permite el acceso solo a los roles indicados (el administrador siempre pasa)."""

    def decorador(vista):
        @login_required
        @wraps(vista)
        def envoltura(request, *args, **kwargs):
            u = request.user
            if u.es_admin or u.rol in roles:
                return vista(request, *args, **kwargs)
            raise PermissionDenied("Su perfil no tiene acceso a esta funcionalidad.")

        return envoltura

    return decorador


def delegaciones_visibles(usuario):
    from .models import Delegacion

    if usuario.ve_todas_las_delegaciones:
        return Delegacion.objects.filter(activa=True)
    return Delegacion.objects.filter(pk=usuario.delegacion_id)


def puede_ver_delegacion(usuario, delegacion_id) -> bool:
    return usuario.ve_todas_las_delegaciones or usuario.delegacion_id == delegacion_id


def exigir_delegacion(usuario, delegacion_id):
    if not puede_ver_delegacion(usuario, delegacion_id):
        raise PermissionDenied("El registro pertenece a otra delegación.")


def puede_validar_en(usuario, delegacion_id) -> bool:
    """Delegado valida en su delegación; coordinador y administrador en todas."""
    if usuario.es_admin or usuario.es_coordinador:
        return True
    return usuario.es_delegado and usuario.delegacion_id == delegacion_id
