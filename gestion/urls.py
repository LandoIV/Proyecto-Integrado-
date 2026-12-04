from django.urls import path

from . import views

app_name = "gestion"

urlpatterns = [
    path("actividades/", views.actividades_lista, name="actividades"),
    path("actividades/nueva/", views.actividad_nueva, name="actividad_nueva"),
    path("actividades/<int:pk>/", views.actividad_detalle, name="actividad"),
    path("actividades/<int:pk>/editar/", views.actividad_editar, name="actividad_editar"),
    path("actividades/<int:pk>/validar/", views.actividad_validar, name="actividad_validar"),
    path("validaciones/", views.validaciones, name="validaciones"),
    path("tubo/", views.tubo, name="tubo"),
    path("tubo/nuevo/", views.compromiso_nuevo, name="compromiso_nuevo"),
    path("tubo/<int:pk>/", views.compromiso_detalle, name="compromiso"),
    path("tubo/<int:pk>/editar/", views.compromiso_editar, name="compromiso_editar"),
    path("tubo/<int:pk>/estado/", views.compromiso_estado, name="compromiso_estado"),
    path("tubo/<int:pk>/validar/", views.compromiso_validar, name="compromiso_validar"),
    path("evidencias/<str:tipo>/<int:pk>/subir/", views.evidencia_subir, name="evidencia_subir"),
    path("evidencias/<int:pk>/", views.evidencia_ver, name="evidencia_ver"),
]
