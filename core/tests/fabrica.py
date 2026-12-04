"""Escenario mínimo y reutilizable para las pruebas automatizadas (datos ficticios)."""
import io
from datetime import timedelta
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from core.models import Cargo, Delegacion, Territorio, Usuario
from core.validadores import calcular_dv
from metas.models import AsignacionMeta, ItemMeta, Periodo

CLAVE = "Prueba-Segura.2026"


def rut(cuerpo: int) -> str:
    return f"{cuerpo}-{calcular_dv(str(cuerpo))}"


def crear_usuario(cuerpo, rol, delegacion=None, cargo=None, nombre="Persona", **extra):
    u = Usuario(username=rut(cuerpo), first_name=nombre, last_name="Prueba", rol=rol, delegacion=delegacion, cargo=cargo,
                email=f"u{cuerpo}@prueba.cl", debe_cambiar_password=False, **extra)
    u.set_password(CLAVE)
    u.save()
    return u


def imagen_png(nombre="foto.png", ancho=40, alto=30) -> SimpleUploadedFile:
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (ancho, alto), "#3d6b8c").save(buf, "PNG")
    return SimpleUploadedFile(nombre, buf.getvalue(), content_type="image/png")


class EscenarioMixin:
    """Dos delegaciones, un coordinador, un delegado por delegación y tres funcionarios con metas."""

    @classmethod
    def setUpTestData(cls):
        cls.hoy = timezone.localdate()
        cls.d1 = Delegacion.objects.create(nombre="Delegación Norte")
        cls.d2 = Delegacion.objects.create(nombre="Delegación Sur")
        cls.t1 = Territorio.objects.create(delegacion=cls.d1, nombre="Sector Uno")
        cls.cargo = Cargo.objects.create(nombre="Gestor territorial")
        cls.i1 = ItemMeta.objects.create(nombre="Visitas a terreno")
        cls.i2 = ItemMeta.objects.create(nombre="Reuniones con organizaciones")
        for i in (cls.i1, cls.i2):
            i.cargos.add(cls.cargo)
        cls.periodo = Periodo.objects.create(nombre="Período de prueba", fecha_inicio=cls.hoy - timedelta(days=40),
                                             fecha_fin=cls.hoy + timedelta(days=40))
        cls.admin = crear_usuario(11111111, Usuario.Rol.ADMINISTRADOR, nombre="Admin", is_superuser=True, is_staff=True)
        cls.coord = crear_usuario(12345678, Usuario.Rol.COORDINADOR, nombre="Coordinadora")
        cls.deleg1 = crear_usuario(13000000, Usuario.Rol.DELEGADO, cls.d1, nombre="Delegado Norte")
        cls.deleg2 = crear_usuario(13111111, Usuario.Rol.DELEGADO, cls.d2, nombre="Delegada Sur")
        cls.f1 = crear_usuario(15000001, Usuario.Rol.FUNCIONARIO, cls.d1, cls.cargo, nombre="Ana")
        cls.f2 = crear_usuario(15000002, Usuario.Rol.FUNCIONARIO, cls.d1, cls.cargo, nombre="Beto")
        cls.f3 = crear_usuario(15000003, Usuario.Rol.FUNCIONARIO, cls.d2, cls.cargo, nombre="Carla")
        AsignacionMeta.objects.create(periodo=cls.periodo, funcionario=cls.f1, item=cls.i1, cantidad=10,
                                      ponderacion=Decimal("0.6"), asignada_por=cls.coord)
        AsignacionMeta.objects.create(periodo=cls.periodo, funcionario=cls.f1, item=cls.i2, cantidad=5,
                                      ponderacion=Decimal("0.4"), asignada_por=cls.coord)

    def actividad(self, funcionario=None, fecha=None, item=None, **campos):
        from gestion.models import Actividad

        datos = {"funcionario": funcionario or self.f1, "fecha": fecha or self.hoy, "item": item or self.i1,
                 "descripcion": "Visita de prueba", "accion": "Visita realizada", "contacto_nombre": "Vecina Prueba",
                 "contacto_telefono": "+56912345678"}
        datos.update(campos)
        return Actividad.objects.create(**datos)

    def compromiso(self, responsable=None, **campos):
        from gestion.models import Compromiso

        r = responsable or self.f1
        datos = {"delegacion": r.delegacion, "descripcion": "Revisar luminaria", "solicitante_nombre": "Vecino Prueba",
                 "solicitante_rut": rut(9876543), "responsable": r, "fecha_compromiso": self.hoy + timedelta(days=5),
                 "creado_por": r}
        datos.update(campos)
        return Compromiso.objects.create(**datos)
