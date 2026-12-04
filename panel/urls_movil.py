from django.urls import path

from . import movil

app_name = "movil"

urlpatterns = [
    path("", movil.inicio, name="inicio"),
    path("tubo/", movil.tubo, name="tubo"),
    path("tubo/nuevo/", movil.compromiso_nuevo, name="compromiso_nuevo"),
    path("tubo/<int:pk>/", movil.compromiso, name="compromiso"),
    path("actividad/nueva/", movil.actividad_nueva, name="actividad_nueva"),
    path("offline/", movil.offline, name="offline"),
]
