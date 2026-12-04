"""Genera los gráficos SVG de los informes a partir de los resultados reales de las pruebas.

    python docs/herramientas/graficos.py
"""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
SALIDA = RAIZ / "docs" / "graficos"
SALIDA.mkdir(exist_ok=True)

TEXTO, GRIS, REJILLA = "#1f2328", "#5c636a", "#e3e5e8"
ORDINAL = {10: "#84b9f3", 25: "#338ced", 50: "#0e3d7e"}  # rampa ordinal: más carga, más oscuro
SERIE = "#257de0"
FUENTE = 'font-family="Segoe UI, Arial, sans-serif"'


def miles(n):
    return f"{n:,}".replace(",", ".")


def barra(x, y, ancho, alto, color):
    """Barra horizontal anclada a la izquierda con el extremo de datos redondeado."""
    r = min(3, alto / 2, ancho)
    if ancho <= 0:
        return ""
    return (f'<path d="M{x},{y} H{x + ancho - r} Q{x + ancho},{y} {x + ancho},{y + r} '
            f'V{y + alto - r} Q{x + ancho},{y + alto} {x + ancho - r},{y + alto} H{x} Z" fill="{color}"/>')


def grafico_carga():
    datos = json.loads((RAIZ / "pruebas" / "resultados_carga.json").read_text(encoding="utf-8"))
    pantallas = list(datos[0]["pantallas"].keys())
    W, izq, der, arriba = 640, 130, 60, 46
    alto_barra, sep, grupo_sep = 9, 2, 14
    alto_grupo = len(datos) * alto_barra + (len(datos) - 1) * sep
    H = arriba + len(pantallas) * (alto_grupo + grupo_sep) + 26
    maximo = 2000
    esc = (W - izq - der) / maximo
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" {FUENTE}>']
    # leyenda
    lx = izq
    p.append(f'<text x="0" y="14" font-size="11" fill="{TEXTO}" font-weight="600">Tiempo de respuesta p95 por pantalla (ms)</text>')
    for d in datos:
        u = d["usuarios"]
        p.append(f'<rect x="{lx}" y="24" width="10" height="10" rx="2" fill="{ORDINAL[u]}"/>')
        p.append(f'<text x="{lx + 14}" y="33" font-size="10" fill="{TEXTO}">{u} usuarios</text>')
        lx += 86
    # rejilla
    for v in range(0, maximo + 1, 500):
        x = izq + v * esc
        p.append(f'<line x1="{x:.1f}" y1="{arriba - 4}" x2="{x:.1f}" y2="{H - 22}" stroke="{REJILLA}" stroke-width="1"/>')
        p.append(f'<text x="{x:.1f}" y="{H - 8}" font-size="9" fill="{GRIS}" text-anchor="middle">{miles(v)}</text>')
    y = arriba
    for nombre in pantallas:
        p.append(f'<text x="{izq - 8}" y="{y + alto_grupo / 2 + 4:.1f}" font-size="10" fill="{TEXTO}" text-anchor="end">{nombre}</text>')
        for d in datos:
            v = d["pantallas"][nombre]["p95_ms"]
            p.append(barra(izq, y, v * esc, alto_barra, ORDINAL[d["usuarios"]]))
            if d["usuarios"] == 50:  # rótulo selectivo: solo la carga máxima
                p.append(f'<text x="{izq + v * esc + 4:.1f}" y="{y + alto_barra - 1}" font-size="9" fill="{TEXTO}">{miles(v)}</text>')
            y += alto_barra + sep
        y += grupo_sep - sep
    p.append("</svg>")
    (SALIDA / "carga_p95_pantallas.svg").write_text("\n".join(p), encoding="utf-8")


def grafico_pruebas():
    suites = [("Seguridad y acceso (core)", 15), ("Cálculo del semáforo (metas)", 11), ("Metas y ajustes (metas)", 9),
              ("Reglas del cliente (gestión)", 7), ("Flujos y Tubo (gestión)", 27), ("Dashboards y app móvil (panel)", 7)]
    W, izq, der, arriba, alto_barra, sep = 640, 190, 40, 26, 14, 8
    H = arriba + len(suites) * (alto_barra + sep) + 20
    esc = (W - izq - der) / 30
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" {FUENTE}>',
         f'<text x="0" y="14" font-size="11" fill="{TEXTO}" font-weight="600">Pruebas automatizadas aprobadas por área (76 de 76)</text>']
    for v in range(0, 31, 10):
        x = izq + v * esc
        p.append(f'<line x1="{x:.1f}" y1="{arriba - 4}" x2="{x:.1f}" y2="{H - 18}" stroke="{REJILLA}"/>')
        p.append(f'<text x="{x:.1f}" y="{H - 5}" font-size="9" fill="{GRIS}" text-anchor="middle">{v}</text>')
    y = arriba
    for nombre, n in suites:
        p.append(f'<text x="{izq - 8}" y="{y + alto_barra - 3}" font-size="10" fill="{TEXTO}" text-anchor="end">{nombre}</text>')
        p.append(barra(izq, y, n * esc, alto_barra, SERIE))
        p.append(f'<text x="{izq + n * esc + 4:.1f}" y="{y + alto_barra - 3}" font-size="10" fill="{TEXTO}">{n}</text>')
        y += alto_barra + sep
    p.append("</svg>")
    (SALIDA / "pruebas_por_area.svg").write_text("\n".join(p), encoding="utf-8")


if __name__ == "__main__":
    grafico_carga()
    grafico_pruebas()
    print("Gráficos generados en", SALIDA)
