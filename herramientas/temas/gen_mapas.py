#!/usr/bin/env python3
"""Mapas que siguen la posición (`mapa` y `mapa3d`) para los temas, a partir de un estilo por tema.

    gen_mapas.py <carpeta-de-temas> [id …]      # sin ids: todos los de ESTILOS

Escribe `widgets/mapa.svg` y `widgets/mapa3d.svg` en cada tema y agrega a su `tema.json` la etiqueta y una posición
inicial que no se encima con los demás widgets (solo para la vista previa: cada mapa es su propia pista).

Las ideas visuales vienen de las vitrinas de mapas de OVRLEY (ruta hecha y por hacer en dos colores, flecha de
rumbo, cámara que sigue o inclinada, marcos redondo, cuadrado y con borde); el código y el dibujo son propios.
Si se vuelve a correr el generador de un tema (gen_cumbre.py…), hay que volver a correr este después.
"""
from __future__ import annotations

import json
import os
import re
import sys

# --- estilos ---------------------------------------------------------------------------------------------------------
# forma: circulo | redondo (esquinas r) | cuadro (con borde). Colores: fondo (relleno del mapa), rejilla, pendiente
# (ruta por hacer), hecha (ruta hecha), casco (contorno oscuro de la ruta), marcador (flecha), borde (aro), texto.
BASE = dict(forma="redondo", esquina=40, fondo="#0b1118", fondo_op=0.62, rejilla="#ffffff", rejilla_op=0.11,
            pendiente="#ffffff", pendiente_op=0.92, hecha="#ff5a2c", casco="#04070b", casco_op=0.55,
            marcador="#ff5a2c", marcador_borde="#ffffff", halo="#ff5a2c", borde="#ffffff", borde_op=0.9, borde_w=4,
            sombra="#04070b", texto="#ffffff", fuente="Ubuntu Sans", peso="700", brillo=None, sombra_dura=False,
            etiqueta=("MAPA", "MAPA 3D"))

ESTILOS = {
    "cumbre": dict(forma="circulo", hecha="#ff5a2c", pendiente="#ffffff", marcador="#ff5a2c", halo="#ff5a2c"),
    "lavanda": dict(forma="redondo", esquina=56, fondo="#1a1033", fondo_op=0.66, rejilla="#c9b8ff", rejilla_op=0.13,
                    pendiente="#c9b8ff", pendiente_op=0.9, hecha="#ffffff", casco="#120a24", marcador="#ffffff",
                    marcador_borde="#8f73ff", halo="#c9b8ff", borde="#c9b8ff", borde_op=0.75, borde_w=3,
                    sombra="#120a24", texto="#e2d8ff", fuente="Montserrat", peso="600"),
    "glaciar": dict(forma="circulo", fondo="#021018", fondo_op=0.58, rejilla="#7fe7ff", rejilla_op=0.12,
                    pendiente="#eefbff", pendiente_op=0.7, hecha="#7fe7ff", casco="#021018", marcador="#eefbff",
                    marcador_borde="#3fd2ff", halo="#3fd2ff", borde="#7fe7ff", borde_op=0.85, borde_w=3,
                    sombra="#021018", texto="#eefbff", brillo="#3fd2ff"),
    "lima": dict(forma="cuadro", esquina=0, fondo="#0a0d04", fondo_op=0.7, rejilla="#d4ff3a", rejilla_op=0.10,
                 pendiente="#c9cec2", pendiente_op=0.85, hecha="#d4ff3a", casco="#0a0d04", marcador="#d4ff3a",
                 marcador_borde="#0a0d04", halo="#d4ff3a", borde="#d4ff3a", borde_op=1.0, borde_w=4,
                 sombra="#0a0d04", texto="#d4ff3a", fuente="Ubuntu Sans Mono", sombra_dura=True),
    "taller": dict(forma="redondo", esquina=28, fondo="#03111a", fondo_op=0.7, rejilla="#c8f1f0", rejilla_op=0.10,
                   pendiente="#c8f1f0", pendiente_op=0.8, hecha="#e0652c", casco="#03111a", marcador="#e0652c",
                   marcador_borde="#ffffff", halo="#e0652c", borde="#c8f1f0", borde_op=0.55, borde_w=3,
                   sombra="#03111a", texto="#c8f1f0"),
}

ACTIVO = "estado:activo,sindatos,fin"
PAUSA = "estado:pausa"
FLECHA = "M0,-24 L17,17 L0,8 L-17,17 Z"


def estilo(tid: str, extra: dict | None = None) -> dict:
    e = dict(BASE)
    e.update(ESTILOS.get(tid, {}))
    e.update(extra or {})
    return e


def _forma(e, x, y, w, h, attrs):
    if e["forma"] == "circulo":
        return f'<circle cx="{x + w / 2:g}" cy="{y + h / 2:g}" r="{min(w, h) / 2:g}" {attrs}/>'
    r = 0 if e["forma"] == "cuadro" else e["esquina"]
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{r:g}" {attrs}/>'


def _marcador(e, plano=False):
    """Flecha de rumbo (apunta hacia arriba = hacia donde se va) y, en pausa, un círculo con dos barras."""
    esc = ' transform="scale(1.35 0.62)"' if plano else ""
    halo = (f'<ellipse cx="0" cy="0" rx="46" ry="21" fill="{e["halo"]}" fill-opacity="0.28"/>' if plano else
            f'<circle cx="0" cy="0" r="34" fill="{e["halo"]}" fill-opacity="0.24"/>')
    sombra = (f'<path d="{FLECHA}" transform="translate(0 {4 if not plano else 3})" fill="{e["sombra"]}" '
              f'fill-opacity="0.6"/>')
    return (f'{halo}<g data-tm="{ACTIVO}"><g{esc}>{sombra}<path d="{FLECHA}" fill="{e["marcador"]}" '
            f'stroke="{e["marcador_borde"]}" stroke-width="4.5" stroke-linejoin="round"/></g></g>'
            f'<g data-tm="{PAUSA}"><circle cx="0" cy="0" r="20" fill="{e["sombra"]}" fill-opacity="0.7" '
            f'stroke="{e["marcador_borde"] if e["marcador_borde"] != e["sombra"] else e["marcador"]}" stroke-width="4"/>'
            f'<path d="M-6,-9 V9 M6,-9 V9" stroke="{e["texto"]}" stroke-width="5" stroke-linecap="round"/></g>')


def _meta(e):
    return (f'<g data-tm="mapa:meta"><circle cx="0" cy="0" r="11" fill="{e["sombra"]}" fill-opacity="0.75" '
            f'stroke="{e["pendiente"]}" stroke-width="3.5"/><circle cx="0" cy="0" r="4" fill="{e["pendiente"]}"/></g>')


def _filtro_brillo(e, ident, x, y, w, h, sigma=6):
    if not e.get("brillo"):
        return ""
    return (f'<filter id="{ident}" filterUnits="userSpaceOnUse" x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" '
            f'color-interpolation-filters="sRGB"><feGaussianBlur in="SourceGraphic" stdDeviation="{sigma}" result="g"/>'
            f'<feComponentTransfer in="g" result="h"><feFuncA type="linear" slope="0.7"/></feComponentTransfer>'
            f'<feMerge><feMergeNode in="h"/><feMergeNode in="SourceGraphic"/></feMerge></filter>')


def mapa2d(e, S=600, pad=26, metros=280):
    """Mapa cenital que sigue: la flecha queda al centro y el mapa gira para que el rumbo vaya hacia arriba."""
    x = y = pad
    w = h = S - 2 * pad
    cx = cy = S / 2
    caja = f"{x:g} {y:g} {w:g} {h:g}"
    sh = (f'<g transform="translate({5 if e["sombra_dura"] else 0} {6 if e["sombra_dura"] else 4})">'
          + _forma(e, x, y, w, h, f'fill="{e["sombra"]}" fill-opacity="{0.85 if e["sombra_dura"] else 0.55}"') + "</g>")
    clip = _forma(e, x, y, w, h, "")
    brillo = _filtro_brillo(e, "brillo", 0, 0, S, S)
    filt = ' filter="url(#brillo)"' if brillo else ""
    # la «N» va en el aro (círculo) o adentro, arriba (cuadro); orbita alrededor del centro hacia el norte y se lee
    # siempre derecha
    nr = (w / 2) if e["forma"] == "circulo" else (w / 2 - 34)
    norte = (f'<g data-tm="mapa:norte" data-cx="{cx:g}" data-cy="{cy:g}" data-r="{nr:g}">'
             f'<circle cx="0" cy="0" r="21" fill="{e["sombra"]}" fill-opacity="0.85" stroke="{e["borde"]}" '
             f'stroke-opacity="{max(0.5, e["borde_op"])}" stroke-width="2.5"/>'
             f'<text x="0" y="8.5" font-family="{e["fuente"]}" font-weight="{e["peso"]}" font-size="24" '
             f'text-anchor="middle" fill="{e["texto"]}">N</text></g>')
    body = [
        sh,
        _forma(e, x, y, w, h, f'fill="{e["fondo"]}" fill-opacity="{e["fondo_op"]}"'),
        f'<g clip-path="url(#marco)" fill="none" stroke-linecap="round" stroke-linejoin="round">',
        f'<path d="" data-tm="mapa:rejilla" stroke="{e["rejilla"]}" stroke-opacity="{e["rejilla_op"]}" stroke-width="2"/>',
        f'<path d="" data-tm="mapa:completa" stroke="{e["casco"]}" stroke-opacity="{e["casco_op"]}" stroke-width="15"/>',
        f'<path d="" data-tm="mapa:pendiente" stroke="{e["pendiente"]}" stroke-opacity="{e["pendiente_op"]}" stroke-width="7"/>',
        f'<path d="" data-tm="mapa:hecha" stroke="{e["hecha"]}" stroke-width="9"{filt}/>',
        _meta(e),
        "</g>",
        _forma(e, x, y, w, h, f'fill="none" stroke="{e["borde"]}" stroke-opacity="{e["borde_op"]}" '
                              f'stroke-width="{e["borde_w"]}"'),
        f'<g data-tm="mapa:punto">{_marcador(e)}</g>',
        norte,
    ]
    defs = f'<clipPath id="marco">{clip}</clipPath>{brillo}'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{S}" height="{S}" viewBox="0 0 {S} {S}" '
            f'data-mapa="vista:sigue; metros:{metros}; caja:{caja}; giro:1.2">\n<defs>{defs}</defs>\n'
            + "\n".join(body) + "\n</svg>\n")


def mapa3d(e, W=1000, H=600, metros=110):
    """Mapa inclinado: la cámara va detrás y arriba del punto; la ruta es una cinta con ancho real en metros (se
    angosta a lo lejos) y el fondo se desvanece hacia el horizonte."""
    r = 0 if e["forma"] == "cuadro" else min(e["esquina"], 44)
    pad = 10
    x, y, w, h = pad, pad, W - 2 * pad, H - 2 * pad
    caja = f"{x:g} {y:g} {w:g} {h:g}"
    brillo = _filtro_brillo(e, "brillo3d", 0, 0, W, H, sigma=5)
    filt = ' filter="url(#brillo3d)"' if brillo else ""
    defs = (f'<linearGradient id="niebla" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0" stop-color="#000"/><stop offset="0.12" stop-color="#000"/>'
            f'<stop offset="0.5" stop-color="#fff"/><stop offset="1" stop-color="#fff"/></linearGradient>'
            f'<mask id="lejos" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}">'
            f'<rect x="0" y="0" width="{W}" height="{H}" fill="url(#niebla)"/></mask>'
            f'<linearGradient id="suelo" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0" stop-color="{e["fondo"]}" stop-opacity="0"/>'
            f'<stop offset="0.55" stop-color="{e["fondo"]}" stop-opacity="{e["fondo_op"] * 0.8:.2f}"/>'
            f'<stop offset="1" stop-color="{e["fondo"]}" stop-opacity="{min(0.85, e["fondo_op"] + 0.1):.2f}"/>'
            f'</linearGradient>'
            f'<clipPath id="marco3d"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}"/></clipPath>{brillo}')
    borde = (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="none" stroke="{e["borde"]}" '
             f'stroke-opacity="{e["borde_op"] * 0.8:.2f}" stroke-width="{max(2, e["borde_w"] - 1)}"/>')
    body = [
        f'<g mask="url(#lejos)">',
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="url(#suelo)"/>',
        f'<g clip-path="url(#marco3d)" stroke-linecap="round" stroke-linejoin="round">',
        f'<path d="" data-tm="mapa:rejilla" fill="none" stroke="{e["rejilla"]}" stroke-opacity="{e["rejilla_op"] * 1.3:.2f}" '
        f'stroke-width="2"/>',
        # lo que falta, solo los siguientes 1.2 km (en una ida y vuelta o en vueltas, las pasadas futuras por la misma
        # calle se enciman); lo hecho, los últimos 400 m (lo demás queda detrás de la cámara)
        f'<path d="" data-tm="mapa:pendiente" data-largo="1200" data-ancho="7" fill="{e["casco"]}" '
        f'fill-opacity="{e["casco_op"]}"/>',
        f'<path d="" data-tm="mapa:pendiente" data-largo="1200" data-ancho="3.6" fill="{e["pendiente"]}" '
        f'fill-opacity="{e["pendiente_op"]}"/>',
        f'<path d="" data-tm="mapa:hecha" data-largo="400" data-ancho="7.5" fill="{e["casco"]}" '
        f'fill-opacity="{e["casco_op"]}"/>',
        f'<path d="" data-tm="mapa:hecha" data-largo="400" data-ancho="4.2" fill="{e["hecha"]}"{filt}/>',
        "</g>",
        borde,
        "</g>",
        f'<g data-tm="mapa:punto">{_marcador(e, plano=True)}</g>',
    ]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
            f'data-mapa="vista:3d; metros:{metros}; campo:70; inclinacion:30; ancla:0.74; lejos:1600; relieve:2; '
            f'paso:50; caja:{caja}; giro:1.4">\n<defs>{defs}</defs>\n' + "\n".join(body) + "\n</svg>\n")


# --- tema.json: etiqueta y una posición que no se encime ---------------------------------------------------------------

def _tam(path):
    with open(path) as f:
        head = f.read(4000)
    m = re.search(r'<svg[^>]*?width="([\d.]+)"[^>]*?height="([\d.]+)"', head, re.S)
    return (float(m.group(1)), float(m.group(2))) if m else (600.0, 600.0)


def _libre(cfg, widgets_dir, size, evita=()):
    W, H = cfg.get("lienzo", {}).get("ancho", 3840), cfg.get("lienzo", {}).get("alto", 2160)
    cajas = []
    for iid, p in (cfg.get("disposicion") or {}).items():
        if iid in evita:
            continue
        f = os.path.join(widgets_dir, iid + ".svg")
        if os.path.exists(f):
            w, h = _tam(f)
            cajas.append((p["x"] * W, p["y"] * H, w, h))
    w, h = size
    m = 96
    # primero los bordes izquierdo y derecho, luego arriba y abajo; el centro del cuadro nunca
    pos = [(fx, fy) for fx in (0.0, 1.0) for fy in (0.5, 0.35, 0.65, 0.2, 0.8, 0.0, 1.0)]
    pos += [(fx, fy) for fy in (0.0, 1.0, 0.85, 0.15) for fx in (0.25, 0.75, 0.5)]
    candidatos = [(m + fx * (W - 2 * m - w), m + fy * (H - 2 * m - h)) for fx, fy in pos]
    for X, Y in candidatos:
        if all(X + w + 24 <= a or a + c + 24 <= X or Y + h + 24 <= b or b + d + 24 <= Y for a, b, c, d in cajas):
            return {"x": round(X / W, 4), "y": round(Y / H, 4)}
    X, Y = candidatos[0]
    return {"x": round(X / W, 4), "y": round(Y / H, 4)}


def escribir(carpeta_tema: str, e: dict):
    wd = os.path.join(carpeta_tema, "widgets")
    os.makedirs(wd, exist_ok=True)
    with open(os.path.join(wd, "mapa.svg"), "w") as f:
        f.write(mapa2d(e))
    with open(os.path.join(wd, "mapa3d.svg"), "w") as f:
        f.write(mapa3d(e))
    p = os.path.join(carpeta_tema, "tema.json")
    with open(p) as f:
        cfg = json.load(f)
    cfg.setdefault("etiquetas", {})
    cfg["etiquetas"]["mapa"], cfg["etiquetas"]["mapa3d"] = e["etiqueta"]
    disp = cfg.setdefault("disposicion", {})
    disp.pop("mapa", None)
    disp.pop("mapa3d", None)
    # el mapa no evita la ruta: son alternativas (se elige uno u otro para el mismo rincón)
    disp["mapa"] = _libre(cfg, wd, _tam(os.path.join(wd, "mapa.svg")))
    disp["mapa3d"] = _libre(cfg, wd, _tam(os.path.join(wd, "mapa3d.svg")))
    with open(p, "w") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return disp["mapa"], disp["mapa3d"]


def main(argv):
    if not argv:
        sys.exit(__doc__)
    root, ids = argv[0], argv[1:] or list(ESTILOS)
    for tid in ids:
        a, b = escribir(os.path.join(root, tid), estilo(tid))
        print(f"{tid}: mapa en {a}, mapa3d en {b}")


if __name__ == "__main__":
    main(sys.argv[1:])
