"""
Reglas de negocio del cliente (requerimientos de octubre 2026) aplicadas al registrar actividades.

- Máximo 7 actividades por funcionario y día.
- Cierre semanal: las gestiones de una semana (lunes a domingo) se pueden ingresar hasta el
  lunes siguiente; desde el martes la semana queda cerrada.
- No se registran actividades en fechas futuras ni en períodos cerrados.
"""
from datetime import timedelta

from django.core.exceptions import ValidationError

LIMITE_DIARIO = 7


def fecha_limite_ingreso(fecha):
    """Último día en que se puede ingresar una gestión realizada en `fecha` (el lunes siguiente)."""
    lunes = fecha - timedelta(days=fecha.weekday())
    return lunes + timedelta(days=7)


def validar_fecha_actividad(fecha, hoy):
    from metas.models import Periodo

    if fecha > hoy:
        raise ValidationError({"fecha": "No se pueden registrar actividades con fecha futura."})
    if hoy > fecha_limite_ingreso(fecha):
        raise ValidationError({"fecha": f"La semana del {fecha - timedelta(days=fecha.weekday()):%d-%m-%Y} está cerrada: "
                                        "se podía ingresar hasta el lunes siguiente."})
    periodo = Periodo.vigente(fecha)
    if periodo and periodo.cerrado:
        raise ValidationError({"fecha": f"El período «{periodo}» está cerrado."})


def validar_limite_diario(funcionario, fecha, excluir_pk=None):
    from .models import Actividad

    qs = Actividad.objects.filter(funcionario=funcionario, fecha=fecha)
    if excluir_pk:
        qs = qs.exclude(pk=excluir_pk)
    if qs.count() >= LIMITE_DIARIO:
        raise ValidationError({"fecha": f"Ya registró {LIMITE_DIARIO} actividades el {fecha:%d-%m-%Y}. "
                                        "El máximo diario es de 7: registre a diario y no acumule."})
