from django.contrib import admin

from .models import Actividad, Compromiso, Evidencia, HistorialCompromiso, SubtipoAtencion, TipoAtencion


@admin.register(Actividad)
class ActividadAdmin(admin.ModelAdmin):
    list_display = ("codigo", "fecha", "funcionario", "item", "estado")
    list_filter = ("estado", "naturaleza")
    search_fields = ("codigo", "descripcion")


@admin.register(Compromiso)
class CompromisoAdmin(admin.ModelAdmin):
    list_display = ("codigo", "fecha_compromiso", "responsable", "estado", "estado_validacion")
    list_filter = ("estado", "delegacion")
    search_fields = ("codigo", "solicitante_nombre", "solicitante_rut")


admin.site.register([TipoAtencion, SubtipoAtencion, Evidencia, HistorialCompromiso])
