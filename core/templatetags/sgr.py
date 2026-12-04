from decimal import Decimal

from django import template

register = template.Library()

_ESTADOS = {
    "PENDIENTE": "warning", "APROBADA": "success", "RECHAZADA": "danger", "ANTECEDENTES": "dark",
    "INGRESADO": "secondary", "EN_PROCESO": "info", "REALIZADO": "success",
}
_SEMAFORO = {"verde": ("success", "En meta"), "ambar": ("warning", "En riesgo"), "rojo": ("danger", "Bajo lo esperado")}


@register.filter
def clase_estado(valor):
    return _ESTADOS.get(valor, "secondary")


@register.filter
def clase_semaforo(valor):
    return _SEMAFORO.get(valor, ("secondary", ""))[0]


@register.filter
def texto_semaforo(valor):
    return _SEMAFORO.get(valor, ("", "—"))[1]


@register.filter
def pct(valor, decimales=1):
    if valor in (None, ""):
        return "—"
    return f"{Decimal(valor) * 100:.{int(decimales)}f} %".replace(".", ",")


@register.filter
def get(diccionario, clave):
    return diccionario.get(clave) if hasattr(diccionario, "get") else None


@register.filter
def ancho(valor, maximo):
    """Ancho CSS (0-100, con punto decimal) de una barra: valor relativo a 'maximo'. No se localiza."""
    try:
        v, m = Decimal(str(valor or 0)), Decimal(str(maximo or 0))
    except Exception:
        return "0"
    if m <= 0:
        return "0"
    return f"{max(Decimal('0'), min(Decimal('100'), v / m * 100)):.1f}"


@register.filter
def icono_semaforo(valor):
    return {"verde": "bi-check-circle-fill", "ambar": "bi-exclamation-triangle-fill", "rojo": "bi-x-octagon-fill"}.get(valor, "bi-circle")


@register.filter
def etiqueta_estado(valor):
    from gestion.models import Compromiso

    return dict(Compromiso.Estado.choices).get(valor, valor)
