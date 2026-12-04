"""Validadores reutilizables: RUT chileno, teléfono y complejidad de contraseña."""
import re

from django.core.exceptions import ValidationError


def normalizar_rut(valor: str) -> str:
    """Devuelve el RUT en formato 12345678-9 (sin puntos, DV en mayúscula)."""
    limpio = re.sub(r"[^0-9kK]", "", valor or "").upper()
    if len(limpio) < 2:
        return limpio
    return f"{limpio[:-1]}-{limpio[-1]}"


def calcular_dv(cuerpo: str) -> str:
    suma, factor = 0, 2
    for digito in reversed(cuerpo):
        suma += int(digito) * factor
        factor = 2 if factor == 7 else factor + 1
    resto = 11 - (suma % 11)
    return {11: "0", 10: "K"}.get(resto, str(resto))


def rut_valido(valor: str) -> bool:
    rut = normalizar_rut(valor)
    if not re.fullmatch(r"\d{7,8}-[0-9K]", rut):
        return False
    cuerpo, dv = rut.split("-")
    return calcular_dv(cuerpo) == dv


def validar_rut(valor: str) -> None:
    if not rut_valido(valor):
        raise ValidationError("El RUT ingresado no es válido (verifique el dígito verificador).")


def validar_telefono(valor: str) -> None:
    if valor and not re.fullmatch(r"\+?56?\s?9?\s?\d{8}|\d{9}", re.sub(r"[\s-]", "", valor)):
        raise ValidationError("Ingrese un teléfono chileno válido, por ejemplo +56 9 1234 5678.")


class ComplejidadPasswordValidator:
    """Exige al menos una mayúscula, una minúscula, un número y un símbolo."""

    def validate(self, password, user=None):
        reglas = [r"[A-Z]", r"[a-z]", r"\d", r"[^A-Za-z0-9]"]
        if not all(re.search(r, password) for r in reglas):
            raise ValidationError(self.get_help_text(), code="password_complejidad")

    def get_help_text(self):
        return "La contraseña debe incluir mayúsculas, minúsculas, números y al menos un símbolo."
