from django.urls import path

from . import views

app_name = "panel"

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("panel/delegacion/", views.panel_delegacion, name="delegacion"),
    path("panel/funcionario/<int:pk>/", views.panel_funcionario, name="funcionario"),
]
