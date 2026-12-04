from django.shortcuts import redirect
from django.urls import reverse


class CambioPasswordObligatorioMiddleware:
    """Obliga a cambiar la contraseña temporal en el primer ingreso."""

    RUTAS_LIBRES = ("/cambiar-password/", "/salir/", "/static/", "/sw.js", "/manifest.webmanifest")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        u = getattr(request, "user", None)
        if u and u.is_authenticated and u.debe_cambiar_password and not request.path.startswith(self.RUTAS_LIBRES):
            return redirect(reverse("core:cambiar_password"))
        return self.get_response(request)


class CabecerasSeguridadMiddleware:
    """Política de seguridad de contenido (CSP) y de permisos del navegador (OWASP A05)."""

    CDN = "https://cdn.jsdelivr.net"
    CSP = "; ".join([
        "default-src 'self'",
        f"script-src 'self' {CDN}",
        f"style-src 'self' 'unsafe-inline' {CDN}",
        f"font-src 'self' {CDN}",
        "img-src 'self' data: blob:",
        "connect-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ])

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        respuesta = self.get_response(request)
        respuesta.setdefault("Content-Security-Policy", self.CSP)
        respuesta.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=(self)")
        respuesta.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        return respuesta
