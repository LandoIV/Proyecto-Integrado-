"""Entidades organizacionales del SGR: delegaciones, territorios, cargos, usuarios y auditoría."""
from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models

from .validadores import normalizar_rut, validar_rut, validar_telefono


class Delegacion(models.Model):
    nombre = models.CharField(max_length=80, unique=True)
    direccion = models.CharField("dirección", max_length=150, blank=True)
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "delegación"
        verbose_name_plural = "delegaciones"

    def __str__(self):
        return self.nombre


class Territorio(models.Model):
    delegacion = models.ForeignKey(Delegacion, on_delete=models.PROTECT, related_name="territorios", verbose_name="delegación")
    nombre = models.CharField(max_length=80)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["delegacion__nombre", "nombre"]
        constraints = [models.UniqueConstraint(fields=["delegacion", "nombre"], name="territorio_unico_por_delegacion")]

    def __str__(self):
        return f"{self.nombre} ({self.delegacion})"


class Cargo(models.Model):
    nombre = models.CharField(max_length=80, unique=True)
    descripcion = models.TextField("descripción", blank=True)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Organizacion(models.Model):
    """Organizaciones comunitarias territoriales y funcionales (Ley 19.418)."""

    class Tipo(models.TextChoices):
        JJVV = "JJVV", "Junta de vecinos"
        FUNCIONAL = "FUNCIONAL", "Organización funcional"
        ADULTO_MAYOR = "ADULTO_MAYOR", "Club de adulto mayor"
        DEPORTIVA = "DEPORTIVA", "Organización deportiva"
        CULTURAL = "CULTURAL", "Centro de madres / cultural / juvenil"
        COMITE = "COMITE", "Comité de vecinos o seguridad"

    nombre = models.CharField(max_length=150)
    tipo = models.CharField(max_length=20, choices=Tipo.choices)
    territorio = models.ForeignKey(Territorio, on_delete=models.PROTECT, related_name="organizaciones")
    socios_activos = models.PositiveIntegerField(default=0)
    fecha_constitucion = models.DateField("fecha de constitución", null=True, blank=True)
    numero_registro = models.CharField("N° registro personalidad jurídica", max_length=20, blank=True)
    verificada = models.BooleanField(default=False)

    class Meta:
        ordering = ["nombre"]
        verbose_name_plural = "organizaciones"
        constraints = [models.UniqueConstraint(fields=["nombre", "territorio"], name="organizacion_unica_por_territorio")]

    def __str__(self):
        return self.nombre


class UsuarioManager(UserManager):
    def get_by_natural_key(self, username):
        return self.get(**{self.model.USERNAME_FIELD: normalizar_rut(username)})


class Usuario(AbstractUser):
    """Funcionario municipal. Inicia sesión con su RUT."""

    class Rol(models.TextChoices):
        ADMINISTRADOR = "ADMINISTRADOR", "Administrador"
        COORDINADOR = "COORDINADOR", "Coordinador"
        DELEGADO = "DELEGADO", "Delegado"
        FUNCIONARIO = "FUNCIONARIO", "Funcionario"

    username = models.CharField("RUT", max_length=12, unique=True, validators=[validar_rut])
    rol = models.CharField(max_length=15, choices=Rol.choices, default=Rol.FUNCIONARIO)
    delegacion = models.ForeignKey(Delegacion, on_delete=models.PROTECT, null=True, blank=True, related_name="funcionarios",
                                   verbose_name="delegación")
    cargo = models.ForeignKey(Cargo, on_delete=models.PROTECT, null=True, blank=True, related_name="funcionarios")
    telefono = models.CharField("teléfono", max_length=20, blank=True, validators=[validar_telefono])
    debe_cambiar_password = models.BooleanField(default=True)

    objects = UsuarioManager()
    REQUIRED_FIELDS = ["email", "first_name", "last_name"]

    class Meta:
        ordering = ["first_name", "last_name"]
        indexes = [models.Index(fields=["delegacion", "rol"])]

    def save(self, *args, **kwargs):
        self.username = normalizar_rut(self.username)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.get_full_name() or self.username

    # Atajos de rol usados por permisos y plantillas
    @property
    def es_admin(self):
        return self.rol == self.Rol.ADMINISTRADOR or self.is_superuser

    @property
    def es_coordinador(self):
        return self.rol == self.Rol.COORDINADOR

    @property
    def es_delegado(self):
        return self.rol == self.Rol.DELEGADO

    @property
    def es_funcionario(self):
        return self.rol == self.Rol.FUNCIONARIO

    @property
    def ve_todas_las_delegaciones(self):
        return self.es_admin or self.es_coordinador

    @property
    def puede_validar(self):
        return self.es_delegado or self.es_coordinador or self.es_admin


class RegistroAuditoria(models.Model):
    """Bitácora inmutable de operaciones críticas (RF-036, RNF-008)."""

    fecha = models.DateTimeField(auto_now_add=True, db_index=True)
    usuario = models.ForeignKey(Usuario, on_delete=models.SET_NULL, null=True, related_name="+")
    accion = models.CharField(max_length=40, db_index=True)
    entidad = models.CharField(max_length=40)
    entidad_id = models.CharField(max_length=40, blank=True)
    detalle = models.JSONField(default=dict, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-fecha"]
        verbose_name = "registro de auditoría"
        verbose_name_plural = "registros de auditoría"

    def save(self, *args, **kwargs):
        if self.pk:
            raise PermissionError("Los registros de auditoría no se pueden modificar.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("Los registros de auditoría no se pueden eliminar.")

    def __str__(self):
        return f"{self.fecha:%d-%m-%Y %H:%M} {self.usuario} {self.accion} {self.entidad} {self.entidad_id}"
