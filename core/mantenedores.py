"""
Mantenedores (CRUD) genéricos de las tablas maestras.

Cada mantenedor declara su modelo, campos, columnas y roles autorizados; las vistas
genéricas aplican validaciones del ModelForm, auditoría y control de eliminación.
"""
from dataclasses import dataclass, field

from django.apps import apps


@dataclass
class Mantenedor:
    slug: str
    modelo: str  # "app.Modelo"
    titulo: str
    campos: list
    columnas: list
    busqueda: list = field(default_factory=list)
    roles: tuple = ("COORDINADOR",)
    widgets: dict = field(default_factory=dict)

    @property
    def model(self):
        return apps.get_model(self.modelo)


_FECHA = {"type": "date"}

MANTENEDORES = {
    m.slug: m
    for m in [
        Mantenedor("delegaciones", "core.Delegacion", "Delegaciones", ["nombre", "direccion", "activa"],
                   ["nombre", "direccion", "activa"], ["nombre"]),
        Mantenedor("territorios", "core.Territorio", "Territorios", ["delegacion", "nombre", "activo"],
                   ["nombre", "delegacion", "activo"], ["nombre", "delegacion__nombre"]),
        Mantenedor("cargos", "core.Cargo", "Cargos", ["nombre", "descripcion", "activo"],
                   ["nombre", "activo"], ["nombre"]),
        Mantenedor("organizaciones", "core.Organizacion", "Organizaciones comunitarias",
                   ["nombre", "tipo", "territorio", "socios_activos", "fecha_constitucion", "numero_registro", "verificada"],
                   ["nombre", "tipo", "territorio", "socios_activos", "verificada"], ["nombre", "territorio__nombre"],
                   roles=("COORDINADOR", "DELEGADO"), widgets={"fecha_constitucion": _FECHA}),
        Mantenedor("periodos", "metas.Periodo", "Períodos de medición",
                   ["nombre", "fecha_inicio", "fecha_fin", "tope_cumplimiento", "umbral_ambar", "cumplimiento_minimo",
                    "valor_felicitacion", "valor_reclamo", "cerrado"],
                   ["nombre", "fecha_inicio", "fecha_fin", "tope_cumplimiento", "cerrado"], ["nombre"],
                   widgets={"fecha_inicio": _FECHA, "fecha_fin": _FECHA}),
        Mantenedor("items-meta", "metas.ItemMeta", "Catálogo de ítems de meta", ["nombre", "descripcion", "cargos", "activo"],
                   ["nombre", "activo"], ["nombre"]),
        Mantenedor("tipos-atencion", "gestion.TipoAtencion", "Tipos de atención", ["nombre", "activo"],
                   ["nombre", "activo"], ["nombre"]),
        Mantenedor("subtipos-atencion", "gestion.SubtipoAtencion", "Subtipos de atención", ["tipo", "nombre", "activo"],
                   ["nombre", "tipo", "activo"], ["nombre", "tipo__nombre"]),
    ]
}
