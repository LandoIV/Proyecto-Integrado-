"""Validación y nombres seguros para archivos de evidencia (RNF-017)."""
import uuid
from datetime import date

from django.conf import settings
from django.core.exceptions import ValidationError


def ruta_evidencia(instancia, nombre_original):
    """Nombre aleatorio: el archivo nunca conserva el nombre ni la ruta que envía el usuario."""
    extension = nombre_original.rsplit(".", 1)[-1].lower() if "." in nombre_original else "bin"
    hoy = date.today()
    return f"{hoy:%Y/%m}/{uuid.uuid4().hex}.{extension}"


def validar_archivo_evidencia(archivo):
    extension = archivo.name.rsplit(".", 1)[-1].lower() if "." in archivo.name else ""
    if extension not in settings.EVIDENCIA_EXTENSIONES:
        raise ValidationError(f"Formato no permitido. Use: {', '.join(settings.EVIDENCIA_EXTENSIONES)}.")
    if archivo.size > settings.EVIDENCIA_MAX_MB * 1024 * 1024:
        raise ValidationError(f"El archivo supera el máximo de {settings.EVIDENCIA_MAX_MB} MB.")
    archivo.seek(0)
    try:
        if extension == "pdf":
            if not archivo.read(5).startswith(b"%PDF"):
                raise ValidationError("El archivo no es un PDF válido.")
        else:
            from PIL import Image

            try:
                Image.open(archivo).verify()
            except Exception as exc:  # noqa: BLE001 - cualquier error de lectura invalida la imagen
                raise ValidationError("El archivo no es una imagen válida.") from exc
    finally:
        archivo.seek(0)
