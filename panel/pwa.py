"""Manifiesto y service worker de la aplicación móvil instalable (PWA)."""
import json

from django.conf import settings
from django.http import HttpResponse
from django.templatetags.static import static
from django.views.decorators.cache import cache_control


@cache_control(max_age=3600)
def manifest(request):
    datos = {
        "name": "SGR · Delegaciones Municipales",
        "short_name": "SGR",
        "description": "Registro y seguimiento de compromisos y evidencias en terreno.",
        "start_url": "/m/",
        "scope": "/",
        "display": "standalone",
        "orientation": "portrait",
        "background_color": "#ffffff",
        "theme_color": "#b3121b",
        "lang": "es-CL",
        "icons": [
            {"src": static("img/icono-192.png"), "sizes": "192x192", "type": "image/png"},
            {"src": static("img/icono-512.png"), "sizes": "512x512", "type": "image/png"},
            {"src": static("img/icono-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
    }
    return HttpResponse(json.dumps(datos, ensure_ascii=False), content_type="application/manifest+json")


SERVICE_WORKER = """
const CACHE = 'sgr-v%(version)s';
const BASE = ['/m/offline/', '%(css)s', '%(js)s', '%(icono)s'];
self.addEventListener('install', e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(BASE))); self.skipWaiting(); });
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))));
  self.clients.claim();
});
self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;  // los envíos de formularios siempre van a la red
  const url = new URL(req.url);
  if (req.mode === 'navigate') {
    e.respondWith(fetch(req).catch(() => caches.match('/m/offline/')));
  } else if (url.pathname.startsWith('/static/')) {
    e.respondWith(caches.match(req).then(r => r || fetch(req).then(resp => {
      const copia = resp.clone(); caches.open(CACHE).then(c => c.put(req, copia)); return resp;
    })));
  }
});
"""


def service_worker(request):
    js = SERVICE_WORKER % {"version": settings.SGR_VERSION, "css": static("css/sgr.css"), "js": static("js/sgr.js"),
                           "icono": static("img/icono-192.png")}
    respuesta = HttpResponse(js, content_type="application/javascript")
    respuesta["Service-Worker-Allowed"] = "/"
    respuesta["Cache-Control"] = "no-cache"
    return respuesta
