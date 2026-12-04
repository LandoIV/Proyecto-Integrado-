from django.urls import path

from . import views

app_name = "metas"

urlpatterns = [
    path("", views.configurar, name="configurar"),
    path("<int:periodo_pk>/asignar/<int:funcionario_pk>/", views.asignar, name="asignar"),
    path("ausencias/", views.ausencias, name="ausencias"),
    path("ajustes/", views.ajustes, name="ajustes"),
    path("ajustes/<int:pk>/respaldo/", views.ajuste_respaldo, name="ajuste_respaldo"),
]
