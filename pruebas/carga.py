"""
Prueba de carga y estrés del SGR (sin dependencias externas).

Cada usuario virtual inicia sesión con un funcionario o delegado de la demostración y recorre las pantallas
más usadas: dashboard, Tubo, búsqueda dinámica, actividades y app móvil. Se mide latencia (p50, p95, máx.),
rendimiento (solicitudes por segundo) y errores.

    python pruebas/carga.py --url http://127.0.0.1:8001 --usuarios 10 20 50 --rondas 5

Requiere la base con datos de demostración (manage.py cargar_demo) y DEMO_PASSWORD en el entorno o en .env.
"""
import argparse
import http.cookiejar
import json
import os
import re
import statistics
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

RECORRIDO = [
    ("Dashboard", "/"),
    ("Tubo", "/gestion/tubo/"),
    ("Búsqueda dinámica", "/gestion/tubo/?q=luminaria"),
    ("Actividades", "/gestion/actividades/"),
    ("App móvil", "/m/"),
    ("Tubo móvil", "/m/tubo/"),
]


def usuarios_demo():
    import django

    django.setup()
    from core.models import Usuario

    return list(Usuario.objects.filter(rol__in=["FUNCIONARIO", "DELEGADO"], is_active=True).values_list("username", flat=True))


class UsuarioVirtual:
    def __init__(self, base, rut, clave):
        self.base, self.rut, self.clave = base, rut, clave
        self.cookies = http.cookiejar.CookieJar()
        self.http = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cookies))

    def pedir(self, ruta, datos=None, cabeceras=None):
        req = urllib.request.Request(self.base + ruta, data=datos, headers=cabeceras or {})
        inicio = time.perf_counter()
        try:
            with self.http.open(req, timeout=60) as r:
                cuerpo = r.read()
                return r.status, time.perf_counter() - inicio, cuerpo
        except urllib.error.HTTPError as e:
            return e.code, time.perf_counter() - inicio, b""
        except Exception:  # noqa: BLE001 - un timeout o conexión rechazada cuenta como error
            return 0, time.perf_counter() - inicio, b""

    def ingresar(self):
        _, _, html = self.pedir("/ingresar/")
        token = re.search(rb'name="csrfmiddlewaretoken" value="([^"]+)"', html)
        if not token:
            return False
        datos = urllib.parse.urlencode({"csrfmiddlewaretoken": token.group(1).decode(), "username": self.rut,
                                        "password": self.clave}).encode()
        estado, _, cuerpo = self.pedir("/ingresar/", datos, {"Referer": self.base + "/ingresar/"})
        return estado == 200 and b"Cerrar sesi" in cuerpo


def ejecutar_escenario(base, ruts, clave, n_usuarios, rondas):
    vus = [UsuarioVirtual(base, ruts[i % len(ruts)], clave) for i in range(n_usuarios)]
    with ThreadPoolExecutor(max_workers=n_usuarios) as ex:
        ingresos = list(ex.map(lambda v: v.ingresar(), vus))
    medidas = []

    def recorrer(v):
        filas = []
        for _ in range(rondas):
            for nombre, ruta in RECORRIDO:
                cab = {"X-Requested-With": "fetch"} if "q=" in ruta else {}
                estado, seg, _ = v.pedir(ruta, cabeceras=cab)
                filas.append((nombre, estado, seg))
        return filas

    inicio = time.perf_counter()
    with ThreadPoolExecutor(max_workers=n_usuarios) as ex:
        for filas in ex.map(recorrer, vus):
            medidas.extend(filas)
    duracion = time.perf_counter() - inicio

    tiempos = sorted(m[2] for m in medidas)
    errores = sum(1 for m in medidas if m[1] != 200)
    por_pantalla = {}
    for nombre, _, seg in medidas:
        por_pantalla.setdefault(nombre, []).append(seg)
    p = lambda lista, q: lista[min(len(lista) - 1, int(len(lista) * q))]  # noqa: E731
    return {
        "usuarios": n_usuarios, "ingresos_ok": sum(ingresos), "solicitudes": len(medidas), "errores": errores,
        "duracion_s": round(duracion, 2), "rps": round(len(medidas) / duracion, 1),
        "p50_ms": round(statistics.median(tiempos) * 1000), "p95_ms": round(p(tiempos, 0.95) * 1000),
        "max_ms": round(tiempos[-1] * 1000),
        "pantallas": {k: {"p50_ms": round(statistics.median(sorted(v)) * 1000), "p95_ms": round(p(sorted(v), 0.95) * 1000)}
                      for k, v in por_pantalla.items()},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8001")
    ap.add_argument("--usuarios", type=int, nargs="+", default=[10, 25, 50])
    ap.add_argument("--rondas", type=int, default=5)
    ap.add_argument("--salida", default=str(RAIZ / "pruebas" / "resultados_carga.json"))
    args = ap.parse_args()

    ruts = usuarios_demo()
    clave = os.environ["DEMO_PASSWORD"]  # cargado desde .env por config.settings
    resultados = []
    for n in args.usuarios:
        r = ejecutar_escenario(args.url.rstrip("/"), ruts, clave, n, args.rondas)
        resultados.append(r)
        print(f"{n:>3} usuarios | {r['solicitudes']:>5} solicitudes | {r['rps']:>6} req/s | p50 {r['p50_ms']:>5} ms | "
              f"p95 {r['p95_ms']:>5} ms | máx {r['max_ms']:>5} ms | errores {r['errores']} | ingresos {r['ingresos_ok']}/{n}")
    Path(args.salida).write_text(json.dumps(resultados, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Resultados guardados en {args.salida}")


if __name__ == "__main__":
    main()
