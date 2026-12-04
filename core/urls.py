from django.contrib.auth import views as auth_views
from django.contrib.auth.forms import PasswordResetForm, SetPasswordForm
from django.urls import path, reverse_lazy

from . import views
from .forms import FormularioBootstrapMixin

app_name = "core"


class _ResetForm(FormularioBootstrapMixin, PasswordResetForm):
    pass


class _SetForm(FormularioBootstrapMixin, SetPasswordForm):
    pass


urlpatterns = [
    path("ingresar/", views.IngresoView.as_view(), name="login"),
    path("salir/", views.SalidaView.as_view(), name="logout"),
    path("cambiar-password/", views.cambiar_password, name="cambiar_password"),
    path("recuperar/", auth_views.PasswordResetView.as_view(
        template_name="core/recuperar.html", form_class=_ResetForm,
        email_template_name="core/correo_recuperar.txt", subject_template_name="core/correo_recuperar_asunto.txt",
        success_url=reverse_lazy("core:recuperar_enviado")), name="recuperar"),
    path("recuperar/enviado/", auth_views.PasswordResetDoneView.as_view(template_name="core/recuperar_enviado.html"),
         name="recuperar_enviado"),
    path("recuperar/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(
        template_name="core/recuperar_confirmar.html", form_class=_SetForm,
        success_url=reverse_lazy("core:recuperar_listo")), name="recuperar_confirmar"),
    path("recuperar/listo/", auth_views.PasswordResetCompleteView.as_view(template_name="core/recuperar_listo.html"),
         name="recuperar_listo"),
    path("usuarios/", views.usuarios_lista, name="usuarios"),
    path("usuarios/nuevo/", views.usuario_form, name="usuario_nuevo"),
    path("usuarios/<int:pk>/", views.usuario_form, name="usuario_editar"),
    path("usuarios/<int:pk>/restablecer/", views.usuario_restablecer, name="usuario_restablecer"),
    path("mantenedores/<slug:slug>/", views.mantenedor_lista, name="mantenedor"),
    path("mantenedores/<slug:slug>/nuevo/", views.mantenedor_form, name="mantenedor_nuevo"),
    path("mantenedores/<slug:slug>/<int:pk>/", views.mantenedor_form, name="mantenedor_editar"),
    path("mantenedores/<slug:slug>/<int:pk>/eliminar/", views.mantenedor_eliminar, name="mantenedor_eliminar"),
    path("auditoria/", views.auditoria, name="auditoria"),
]
