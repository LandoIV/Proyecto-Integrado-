from django.contrib import admin

from .models import Ajuste, AsignacionMeta, Ausencia, ItemMeta, Periodo


@admin.register(AsignacionMeta)
class AsignacionAdmin(admin.ModelAdmin):
    list_display = ("periodo", "funcionario", "item", "cantidad", "ponderacion")
    list_filter = ("periodo", "item")


admin.site.register([Periodo, ItemMeta, Ausencia, Ajuste])
