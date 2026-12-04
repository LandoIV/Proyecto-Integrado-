"""Períodos de medición, catálogo de ítems, asignación de metas, ausencias y ajustes."""
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from gestion.validadores import ruta_evidencia, validar_archivo_evidencia


def dias_habiles(desde, hasta) -> int:
    """Cantidad de días lunes a viernes entre dos fechas, ambas incluidas."""
    if hasta < desde:
        return 0
    total, dia = 0, desde
    while dia <= hasta:
        if dia.weekday() < 5:
            total += 1
        dia += timedelta(days=1)
    return total


class Periodo(models.Model):
    """Período de medición (normalmente un trimestre). Sus parámetros son configurables (RN-005 a RN-008)."""

    nombre = models.CharField(max_length=60, unique=True)
    fecha_inicio = models.DateField("fecha de inicio")
    fecha_fin = models.DateField("fecha de término")
    tope_cumplimiento = models.DecimalField(
        "tope de cumplimiento por ítem", max_digits=4, decimal_places=2, default=Decimal("1.20"),
        validators=[MinValueValidator(Decimal("1.00")), MaxValueValidator(Decimal("2.00"))],
        help_text="1,20 = 120 %. Sobre este valor el ítem deja de sumar.")
    umbral_ambar = models.DecimalField(
        "umbral del semáforo ámbar", max_digits=3, decimal_places=2, default=Decimal("0.60"),
        validators=[MinValueValidator(Decimal("0.10")), MaxValueValidator(Decimal("0.99"))],
        help_text="Proporción del avance esperado bajo la cual el semáforo pasa a rojo.")
    cumplimiento_minimo = models.DecimalField(
        "cumplimiento mínimo exigido", max_digits=3, decimal_places=2, default=Decimal("0.80"),
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("1"))])
    valor_felicitacion = models.DecimalField("valor de una felicitación", max_digits=3, decimal_places=2, default=Decimal("0.10"))
    valor_reclamo = models.DecimalField("valor de un reclamo", max_digits=3, decimal_places=2, default=Decimal("-0.20"))
    cerrado = models.BooleanField(default=False, help_text="Un período cerrado no admite registros ni cambios de metas.")

    class Meta:
        ordering = ["-fecha_inicio"]
        verbose_name = "período"

    def __str__(self):
        return self.nombre

    def clean(self):
        if self.fecha_inicio and self.fecha_fin and self.fecha_fin < self.fecha_inicio:
            raise ValidationError({"fecha_fin": "La fecha de término no puede ser anterior a la fecha de inicio."})
        if self.valor_reclamo is not None and self.valor_reclamo > 0:
            raise ValidationError({"valor_reclamo": "El valor de un reclamo debe ser negativo o cero."})
        if self.fecha_inicio and self.fecha_fin:
            traslape = Periodo.objects.filter(fecha_inicio__lte=self.fecha_fin, fecha_fin__gte=self.fecha_inicio).exclude(pk=self.pk)
            if traslape.exists():
                raise ValidationError(f"El período se superpone con «{traslape.first()}».")

    @property
    def dias_totales(self):
        return dias_habiles(self.fecha_inicio, self.fecha_fin)

    @classmethod
    def vigente(cls, fecha):
        return cls.objects.filter(fecha_inicio__lte=fecha, fecha_fin__gte=fecha).first()


class ItemMeta(models.Model):
    """Catálogo de actividades medibles (ítems), asociadas a los cargos que pueden recibirlas."""

    nombre = models.CharField(max_length=120, unique=True)
    descripcion = models.TextField("descripción", blank=True)
    cargos = models.ManyToManyField("core.Cargo", related_name="items", blank=True)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "ítem de meta"
        verbose_name_plural = "ítems de meta"

    def __str__(self):
        return self.nombre


class AsignacionMeta(models.Model):
    """Meta de un ítem para un funcionario en un período, con su cantidad exigida y ponderación."""

    periodo = models.ForeignKey(Periodo, on_delete=models.PROTECT, related_name="asignaciones", verbose_name="período")
    funcionario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="asignaciones")
    item = models.ForeignKey(ItemMeta, on_delete=models.PROTECT, related_name="asignaciones", verbose_name="ítem")
    cantidad = models.PositiveIntegerField("meta (cantidad)", validators=[MinValueValidator(1)])
    ponderacion = models.DecimalField("ponderación", max_digits=5, decimal_places=4,
                                      validators=[MinValueValidator(Decimal("0.0001")), MaxValueValidator(Decimal("1"))],
                                      help_text="0,25 = 25 % del resultado del funcionario.")
    asignada_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    actualizada = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["funcionario__first_name", "item__nombre"]
        verbose_name = "asignación de meta"
        verbose_name_plural = "asignaciones de meta"
        constraints = [models.UniqueConstraint(fields=["periodo", "funcionario", "item"], name="meta_unica_por_item")]
        indexes = [models.Index(fields=["periodo", "funcionario"])]

    def __str__(self):
        return f"{self.funcionario} · {self.item} · {self.cantidad}"


class Ausencia(models.Model):
    """Días no computables informados por el delegado; ajustan la meta esperada del semáforo."""

    class Tipo(models.TextChoices):
        LICENCIA = "LICENCIA", "Licencia médica"
        VACACIONES = "VACACIONES", "Vacaciones"
        ADMINISTRATIVO = "ADMINISTRATIVO", "Día administrativo"
        COMPENSATORIO = "COMPENSATORIO", "Compensatorio"
        EMERGENCIA = "EMERGENCIA", "Emergencia"

    funcionario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="ausencias")
    tipo = models.CharField(max_length=15, choices=Tipo.choices)
    desde = models.DateField()
    hasta = models.DateField()
    observacion = models.CharField("observación", max_length=200, blank=True)
    registrada_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    registrada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-desde"]

    def clean(self):
        if self.desde and self.hasta and self.hasta < self.desde:
            raise ValidationError({"hasta": "La fecha final no puede ser anterior a la inicial."})

    def __str__(self):
        return f"{self.funcionario} · {self.get_tipo_display()} {self.desde:%d-%m} a {self.hasta:%d-%m}"


class Ajuste(models.Model):
    """Felicitación (+) o reclamo (−) con respaldo formal, registrado solo por el delegado."""

    class Tipo(models.TextChoices):
        FELICITACION = "FELICITACION", "Felicitación"
        RECLAMO = "RECLAMO", "Reclamo"

    funcionario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="ajustes")
    periodo = models.ForeignKey(Periodo, on_delete=models.PROTECT, related_name="ajustes", verbose_name="período")
    tipo = models.CharField(max_length=15, choices=Tipo.choices)
    fecha = models.DateField()
    descripcion = models.CharField("descripción", max_length=250)
    medio = models.CharField("medio formal", max_length=60, help_text="Correo al delegado, libro de observaciones, carta…")
    respaldo = models.FileField(upload_to=ruta_evidencia, validators=[validar_archivo_evidencia])
    registrado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    registrado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha"]

    @property
    def valor(self):
        return self.periodo.valor_felicitacion if self.tipo == self.Tipo.FELICITACION else self.periodo.valor_reclamo

    def __str__(self):
        return f"{self.get_tipo_display()} · {self.funcionario} · {self.fecha:%d-%m-%Y}"
