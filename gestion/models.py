"""Registro de actividades, evidencias, validación y Tubo de compromisos."""
from django.conf import settings
from django.db import models, transaction
from django.utils import timezone

from core.validadores import validar_telefono

from .validadores import ruta_evidencia, validar_archivo_evidencia


class EstadoValidacion(models.TextChoices):
    PENDIENTE = "PENDIENTE", "Pendiente"
    APROBADA = "APROBADA", "Aprobada"
    RECHAZADA = "RECHAZADA", "Rechazada"
    ANTECEDENTES = "ANTECEDENTES", "Solicita más antecedentes"


class TipoAtencion(models.Model):
    nombre = models.CharField(max_length=80, unique=True)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "tipo de atención"
        verbose_name_plural = "tipos de atención"

    def __str__(self):
        return self.nombre


class SubtipoAtencion(models.Model):
    tipo = models.ForeignKey(TipoAtencion, on_delete=models.PROTECT, related_name="subtipos")
    nombre = models.CharField(max_length=80)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["tipo__nombre", "nombre"]
        verbose_name = "subtipo de atención"
        verbose_name_plural = "subtipos de atención"
        constraints = [models.UniqueConstraint(fields=["tipo", "nombre"], name="subtipo_unico")]

    def __str__(self):
        return f"{self.tipo} › {self.nombre}"


class CodigoAutomaticoMixin(models.Model):
    """Genera un código único e inmutable PREFIJO-AAAA-NNNNNN al crear el registro (RF-011)."""

    PREFIJO = "REG"
    codigo = models.CharField(max_length=20, unique=True, editable=False, null=True)

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        nuevo = self.pk is None
        with transaction.atomic():
            super().save(*args, **kwargs)
            if nuevo and not self.codigo:
                self.codigo = f"{self.PREFIJO}-{timezone.localdate():%Y}-{self.pk:06d}"
                type(self).objects.filter(pk=self.pk).update(codigo=self.codigo)


class Actividad(CodigoAutomaticoMixin):
    """Actividad, solicitud o gestión registrada por un funcionario (pestaña personal de la matriz)."""

    PREFIJO = "ACT"

    class Naturaleza(models.TextChoices):
        EJECUCION = "EJECUCION", "Acción realizada (pondera)"
        COORDINACION = "COORDINACION", "Coordinación preparatoria (no pondera)"

    funcionario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="actividades")
    fecha = models.DateField("fecha de la actividad", db_index=True)
    item = models.ForeignKey("metas.ItemMeta", on_delete=models.PROTECT, related_name="actividades", verbose_name="ítem de meta")
    descripcion = models.CharField("actividad / solicitud / problema", max_length=250)
    accion = models.CharField("acción realizada", max_length=250)
    naturaleza = models.CharField(max_length=15, choices=Naturaleza.choices, default=Naturaleza.EJECUCION)
    usuario_es_delegado = models.BooleanField("el usuario atendido es el delegado", default=False,
                                              help_text="Las gestiones donde el usuario es el delegado no se contabilizan.")
    contacto_nombre = models.CharField("nombre del usuario atendido", max_length=120, blank=True)
    contacto_telefono = models.CharField("teléfono del usuario", max_length=20, blank=True, validators=[validar_telefono])
    subtipo = models.ForeignKey(SubtipoAtencion, on_delete=models.PROTECT, null=True, blank=True, related_name="actividades")
    organizacion = models.ForeignKey("core.Organizacion", on_delete=models.SET_NULL, null=True, blank=True, related_name="actividades")
    estado = models.CharField(max_length=15, choices=EstadoValidacion.choices, default=EstadoValidacion.PENDIENTE, db_index=True)
    observacion_validacion = models.CharField(max_length=250, blank=True)
    validado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    validado_en = models.DateTimeField(null=True, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha", "-id"]
        verbose_name_plural = "actividades"
        indexes = [models.Index(fields=["funcionario", "fecha"]), models.Index(fields=["estado", "fecha"])]

    def __str__(self):
        return f"{self.codigo} · {self.descripcion[:40]}"

    @property
    def editable(self):
        return self.estado != EstadoValidacion.APROBADA

    @property
    def motivo_sin_puntaje(self):
        """Explica por qué una actividad no suma, según las reglas del cliente (octubre 2026)."""
        if self.naturaleza == self.Naturaleza.COORDINACION:
            return "Coordinación preparatoria: el punto se obtiene al realizar la acción."
        if self.usuario_es_delegado:
            return "El usuario atendido es el delegado: se registra como otra gestión."
        if not (self.contacto_nombre.strip() and self.contacto_telefono.strip()):
            return "Falta nombre o teléfono del usuario atendido."
        return ""

    @property
    def pondera(self):
        return self.estado == EstadoValidacion.APROBADA and not self.motivo_sin_puntaje


class Compromiso(CodigoAutomaticoMixin):
    """Compromiso futuro con un vecino u organización: el «Tubo» o agenda colectiva de la delegación."""

    PREFIJO = "TUB"

    class Estado(models.TextChoices):
        INGRESADO = "INGRESADO", "Ingresado"
        PENDIENTE = "PENDIENTE", "Pendiente"
        EN_PROCESO = "EN_PROCESO", "En proceso"
        REALIZADO = "REALIZADO", "Realizado"

    class Origen(models.TextChoices):
        INTERNO = "INT", "Interno"
        EXTERNO = "EXT", "Externo"

    delegacion = models.ForeignKey("core.Delegacion", on_delete=models.PROTECT, related_name="compromisos")
    fecha_solicitud = models.DateField(default=timezone.localdate)
    descripcion = models.CharField("actividad / solicitud / problema", max_length=250)
    origen = models.CharField(max_length=3, choices=Origen.choices, default=Origen.EXTERNO)
    solicitante_nombre = models.CharField("nombre del solicitante", max_length=120)
    solicitante_rut = models.CharField("RUT del solicitante", max_length=12, blank=True, db_index=True)
    solicitante_telefono = models.CharField("teléfono del solicitante", max_length=20, blank=True, validators=[validar_telefono])
    territorio = models.ForeignKey("core.Territorio", on_delete=models.PROTECT, null=True, blank=True, related_name="compromisos")
    responsable = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="compromisos")
    fecha_compromiso = models.DateField("fecha comprometida")
    area_apoyo = models.CharField("área o persona de apoyo", max_length=120, blank=True)
    item = models.ForeignKey("metas.ItemMeta", on_delete=models.PROTECT, null=True, blank=True, related_name="compromisos",
                             help_text="Si se indica, el compromiso realizado y validado suma a esta meta.")
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.INGRESADO, db_index=True)
    observaciones = models.TextField("avance y observaciones", blank=True)
    fecha_realizado = models.DateField(null=True, blank=True)
    estado_validacion = models.CharField(max_length=15, choices=EstadoValidacion.choices, default=EstadoValidacion.PENDIENTE)
    observacion_validacion = models.CharField(max_length=250, blank=True)
    validado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    validado_en = models.DateTimeField(null=True, blank=True)
    actividad_origen = models.OneToOneField(Actividad, on_delete=models.SET_NULL, null=True, blank=True, related_name="compromiso")
    creado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    creado_en = models.DateTimeField(auto_now_add=True)
    version = models.PositiveIntegerField(default=1, editable=False)  # control de concurrencia optimista

    class Meta:
        ordering = ["fecha_compromiso", "-id"]
        indexes = [models.Index(fields=["delegacion", "estado"]), models.Index(fields=["responsable", "estado"])]

    def __str__(self):
        return f"{self.codigo} · {self.descripcion[:40]}"

    @property
    def vencido(self):
        return self.estado != self.Estado.REALIZADO and self.fecha_compromiso < timezone.localdate()

    @property
    def por_vencer(self):
        dias = (self.fecha_compromiso - timezone.localdate()).days
        return self.estado != self.Estado.REALIZADO and 0 <= dias <= 3

    @property
    def editable(self):
        return self.estado_validacion != EstadoValidacion.APROBADA

    def puede_modificar(self, usuario):
        """Todos ven el Tubo de su delegación; solo el responsable o quien lo creó lo modifica, si no está aprobado."""
        return self.editable and (usuario.pk in (self.responsable_id, self.creado_por_id) or usuario.es_admin)


class HistorialCompromiso(models.Model):
    compromiso = models.ForeignKey(Compromiso, on_delete=models.CASCADE, related_name="historial")
    fecha = models.DateTimeField(auto_now_add=True)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    estado_anterior = models.CharField(max_length=12, blank=True)
    estado_nuevo = models.CharField(max_length=12)
    observacion = models.CharField("observación", max_length=250, blank=True)

    class Meta:
        ordering = ["-fecha"]


class Evidencia(models.Model):
    """Fotografía o documento que respalda una actividad o un compromiso."""

    actividad = models.ForeignKey(Actividad, on_delete=models.CASCADE, null=True, blank=True, related_name="evidencias")
    compromiso = models.ForeignKey(Compromiso, on_delete=models.CASCADE, null=True, blank=True, related_name="evidencias")
    archivo = models.FileField(upload_to=ruta_evidencia, validators=[validar_archivo_evidencia])
    nombre_original = models.CharField(max_length=150)
    descripcion = models.CharField("descripción", max_length=150, blank=True)
    subida_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    subida_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-subida_en"]
        constraints = [
            models.CheckConstraint(
                condition=(models.Q(actividad__isnull=False, compromiso__isnull=True)
                           | models.Q(actividad__isnull=True, compromiso__isnull=False)),
                name="evidencia_de_actividad_o_compromiso"),
        ]

    def __str__(self):
        return self.nombre_original

    @property
    def es_imagen(self):
        return self.archivo.name.lower().rsplit(".", 1)[-1] in {"jpg", "jpeg", "png"}

    @property
    def delegacion_id(self):
        if self.actividad_id:
            return self.actividad.funcionario.delegacion_id
        return self.compromiso.delegacion_id
