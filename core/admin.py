from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Cargo, Delegacion, Organizacion, RegistroAuditoria, Territorio, Usuario


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    list_display = ("username", "first_name", "last_name", "rol", "delegacion", "cargo", "is_active")
    list_filter = ("rol", "delegacion", "is_active")
    fieldsets = UserAdmin.fieldsets + (("SGR", {"fields": ("rol", "delegacion", "cargo", "telefono", "debe_cambiar_password")}),)


@admin.register(RegistroAuditoria)
class AuditoriaAdmin(admin.ModelAdmin):
    list_display = ("fecha", "usuario", "accion", "entidad", "entidad_id", "ip")
    list_filter = ("accion",)

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_add_permission(self, request):
        return False


admin.site.register([Delegacion, Territorio, Cargo, Organizacion])
