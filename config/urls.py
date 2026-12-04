from django.contrib import admin
from django.urls import include, path

from panel import pwa

admin.site.site_header = "SGR · Administración técnica"
admin.site.site_title = "SGR"

urlpatterns = [
    path("admin-tecnico/", admin.site.urls),
    path("manifest.webmanifest", pwa.manifest, name="manifest"),
    path("sw.js", pwa.service_worker, name="service_worker"),
    path("", include("core.urls")),
    path("metas/", include("metas.urls")),
    path("gestion/", include("gestion.urls")),
    path("m/", include("panel.urls_movil")),
    path("", include("panel.urls")),
]

handler403 = "core.views.error_403"
handler404 = "core.views.error_404"
