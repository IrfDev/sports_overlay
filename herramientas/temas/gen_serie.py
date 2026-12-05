#!/usr/bin/env python3
"""Cinco temas completos de una misma familia de diseño (2026-12-04): **Pista**, **Aurora**, **Papel**,
**Transmisión** e **Hilo**. Comparten la estructura de cada instrumento (rótulo arriba, cifra alineada a la derecha
con la unidad junto, barra o medidor abajo) y cambian piel, tipografía y color.

    gen_serie.py <carpeta-de-temas> [id …]       # sin ids: los cinco

Escribe `tema.json` y `widgets/*.svg` en `<carpeta>/<id>` (también los mapas, con gen_mapas.py) y avisa si dos
widgets de la disposición se enciman o salen del cuadro. Los anchos salen de medir el texto con la fuente real
(Pillow + fontconfig), así que una cifra larga («18:88:88», «1888 W») cabe sin adivinar.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import dataclass, field

from PIL import ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_mapas  # noqa: E402

ACTIVO = "estado:activo,sindatos,fin"
PAUSA = "estado:pausa"
LIENZO = (3840, 2160)
MARGEN = 96

# --- fuentes: archivo real para medir ------------------------------------------------------------------------------
_PESOS = {200: "ExtraLight", 300: "Light", 400: "Regular", 500: "Medium", 600: "SemiBold", 700: "Bold", 800: "ExtraBold"}
_cache: dict = {}


def fuente(fam: str, peso: int, size: float, italica=False, condensada=False):
    key = (fam, peso, round(size, 1), italica, condensada)
    if key in _cache:
        return _cache[key]
    if fam == "Ubuntu Sans":
        path = "/usr/share/fonts/truetype/ubuntu/UbuntuSans" + ("-Italic" if italica else "") + "[wdth,wght].ttf"
        f = ImageFont.truetype(path, int(round(size)))
        axes = []
        for ax in f.get_variation_axes():
            name = ax.get("name", b"")
            name = name.decode() if isinstance(name, bytes) else str(name)
            axes.append(75 if "idth" in name and condensada else (100 if "idth" in name else peso))
        f.set_variation_by_axes(axes)
    else:
        st = _PESOS.get(peso, "Regular")
        if italica:
            st = "Italic" if st == "Regular" else st + " Italic"
        path = subprocess.run(["fc-match", "-f", "%{file}", f"{fam}:style={st}"], capture_output=True,
                              text=True).stdout.strip()
        f = ImageFont.truetype(path, int(round(size)))
    _cache[key] = f
    return f


@dataclass
class Tipo:
    fam: str
    peso: int
    size: float
    color: str
    ls: float = 0.0
    italica: bool = False
    condensada: bool = False
    versalitas: bool = False     # small-caps (el texto se escribe en minúsculas y el motor pone el de tema.json)

    def ancho(self, s: str) -> float:
        if self.versalitas:
            f = fuente(self.fam, self.peso, self.size * 0.78, self.italica, self.condensada)
            return f.getlength(s.upper()) + self.ls * max(0, len(s) - 1)
        f = fuente(self.fam, self.peso, self.size, self.italica, self.condensada)
        return f.getlength(s) + self.ls * max(0, len(s) - 1)

    def alto(self, s: str = "0") -> float:
        """Alto sobre la línea base (de las cifras o de las mayúsculas)."""
        f = fuente(self.fam, self.peso, self.size, self.italica, self.condensada)
        b = f.getbbox(s, anchor="ls")
        return -b[1]

    def attrs(self, anchor="start", extra="") -> str:
        a = [f'font-family="{self.fam}"', f'font-weight="{self.peso}"', f'font-size="{self.size:g}"',
             f'fill="{self.color}"', f'text-anchor="{anchor}"']
        if self.ls:
            a.append(f'letter-spacing="{self.ls:g}"')
        if self.italica:
            a.append('font-style="italic"')
        if self.condensada:
            a.append('font-stretch="condensed"')
        if self.versalitas:
            a.append('font-variant="small-caps"')
        return " ".join(a) + (" " + extra if extra else "")


@dataclass
class Estilo:
    id: str
    nombre: str
    descripcion: str
    piel: str                    # pista | vidrio | papel | tv | hilo
    rotulo: Tipo
    cifra: Tipo
    unidad: Tipo
    chico: Tipo                  # totales, máximos, «PAUSA»
    acento: str
    fondo: str = "#0d1117"
    fondo_op: float = 0.74
    borde: str | None = None
    borde_op: float = 1.0
    borde_w: float = 0.0
    radio: float = 28
    grad: tuple | None = None    # degradado de borde y barras (dos colores)
    pista_barra: str = "#ffffff"
    pista_op: float = 0.18
    sombra: str = "#000000"
    sombra_op: float = 0.4
    zonas: list = field(default_factory=list)
    etiquetas: dict = field(default_factory=dict)
    unidades: dict = field(default_factory=dict)
    texto_chip: str = "#05080a"
    pad: float = 34
    mapa: dict = field(default_factory=dict)


ETIQ = {"velocidad": "VELOCIDAD", "ritmo": "RITMO", "fc": "PULSO", "cadencia": "CADENCIA", "potencia": "POTENCIA",
        "pendiente": "PENDIENTE", "altitud": "ALTITUD", "distancia": "DISTANCIA", "ruta": "RUTA", "tiempo": "TIEMPO",
        "hora": "HORA", "temperatura": "TEMP"}
UNID = {"velocidad": "KM/H", "ritmo": "/KM", "fc": "LPM", "cadencia": "RPM", "potencia": "W", "pendiente": "%",
        "altitud": "M", "distancia": "KM", "temperatura": "°C"}


def _minus(d):
    return {k: v.capitalize() if k != "fc" else "Pulso" for k, v in d.items()}


# --- los cinco ----------------------------------------------------------------------------------------------------------

ZONAS_FRIAS = ["#b9c4d0", "#5ec8ff", "#3ee0a1", "#ffd84d", "#ff9b3d", "#ff4d6d"]

ESTILOS = {
    "pista": Estilo(
        "pista", "Pista",
        "Tarjetas pizarra con esquinas suaves y una franja azul eléctrico a la izquierda; rótulos Montserrat "
        "espaciados, cifras Montserrat Bold a la derecha con la unidad junto y barras finas redondeadas. Mapas en "
        "tarjeta oscura: lo hecho en azul, lo que falta en blanco.",
        "pista",
        rotulo=Tipo("Montserrat", 600, 30, "#9fb3c8", ls=4),
        cifra=Tipo("Montserrat", 700, 128, "#ffffff"),
        unidad=Tipo("Montserrat", 600, 36, "#9fb3c8", ls=2),
        chico=Tipo("Montserrat", 600, 26, "#9fb3c8", ls=2),
        acento="#3d8bff", fondo="#0d1117", fondo_op=0.76, radio=36,
        zonas=ZONAS_FRIAS,
        mapa=dict(forma="redondo", esquina=36, fondo="#0d1117", fondo_op=0.76, rejilla="#9fb3c8", rejilla_op=0.12,
                  pendiente="#ffffff", pendiente_op=0.9, hecha="#3d8bff", casco="#05080c", marcador="#3d8bff",
                  marcador_borde="#ffffff", halo="#3d8bff", borde="#ffffff", borde_op=0.18, borde_w=2,
                  sombra="#05080c", texto="#ffffff", fuente="Montserrat", peso="700")),
    "aurora": Estilo(
        "aurora", "Aurora",
        "Vidrio oscuro con un filo en degradado turquesa → violeta; cifras Montserrat Light grandes en blanco, "
        "rótulos turquesa espaciados y barras en el mismo degradado. Mapa redondo: lo hecho turquesa, lo que falta "
        "violeta.",
        "vidrio",
        rotulo=Tipo("Montserrat", 600, 28, "#8ff3e3", ls=6),
        cifra=Tipo("Montserrat", 300, 136, "#ffffff"),
        unidad=Tipo("Montserrat", 500, 34, "#c4b5fd", ls=3),
        chico=Tipo("Montserrat", 500, 25, "#c4b5fd", ls=3),
        acento="#36e2c4", fondo="#0a0f1f", fondo_op=0.62, radio=40, grad=("#36e2c4", "#a78bfa"), borde_w=3,
        zonas=["#c7d2fe", "#7dd3fc", "#36e2c4", "#fde68a", "#f9a8d4", "#f472b6"],
        mapa=dict(forma="circulo", fondo="#0a0f1f", fondo_op=0.62, rejilla="#8ff3e3", rejilla_op=0.12,
                  pendiente="#a78bfa", pendiente_op=0.95, hecha="#36e2c4", casco="#05070f", marcador="#ffffff",
                  marcador_borde="#36e2c4", halo="#36e2c4", borde="#a78bfa", borde_op=0.9, borde_w=3,
                  sombra="#05070f", texto="#ffffff", fuente="Montserrat", peso="600", brillo="#36e2c4")),
    "papel": Estilo(
        "papel", "Papel",
        "Fichas color papel con filete fino, como una guía de campo: rótulos en versalitas cursivas, cifras Noto "
        "Serif Display en tinta verde oscuro y acento óxido. El mapa es claro, de papel: lo hecho en óxido, lo que "
        "falta en verde bosque.",
        "papel",
        rotulo=Tipo("Noto Serif Display", 400, 34, "#b4432c", ls=2, italica=True, versalitas=True),
        cifra=Tipo("Noto Serif Display", 700, 124, "#1d2a24"),
        unidad=Tipo("Noto Serif Display", 400, 38, "#4b5a52", italica=True),
        chico=Tipo("Noto Serif Display", 400, 28, "#4b5a52", italica=True),
        acento="#b4432c", fondo="#f4ecdc", fondo_op=0.94, radio=10, borde="#1d2a24", borde_op=0.28, borde_w=2,
        pista_barra="#1d2a24", pista_op=0.14, sombra="#1d2a24", sombra_op=0.32, texto_chip="#fdf8ee",
        zonas=["#8b968f", "#4f86a8", "#2e6b4f", "#c9a227", "#d0742c", "#b4432c"],
        etiquetas=_minus(ETIQ), unidades={"velocidad": "km/h", "ritmo": "/km", "fc": "lpm", "cadencia": "rpm",
                                          "potencia": "W", "pendiente": "%", "altitud": "m", "distancia": "km",
                                          "temperatura": "°C"},
        mapa=dict(forma="redondo", esquina=10, fondo="#f4ecdc", fondo_op=0.94, rejilla="#8a7a5a", rejilla_op=0.22,
                  pendiente="#2e6b4f", pendiente_op=0.95, hecha="#b4432c", casco="#fdf8ee", casco_op=0.95,
                  marcador="#b4432c", marcador_borde="#fdf8ee", halo="#b4432c", borde="#1d2a24", borde_op=0.45,
                  borde_w=2, sombra="#1d2a24", texto="#fdf8ee", fuente="Noto Serif Display", peso="700")),
    "transmision": Estilo(
        "transmision", "Transmisión",
        "Gráficos de transmisión deportiva: cajas negras inclinadas con una pestaña roja de rótulo, cifras Ubuntu "
        "Sans condensada cursiva 800 en blanco y unidades en rojo. Mapa cuadrado con borde rojo: lo hecho en rojo, "
        "lo que falta en blanco.",
        "tv",
        rotulo=Tipo("Ubuntu Sans", 800, 30, "#ffffff", ls=3, italica=True, condensada=True),
        cifra=Tipo("Ubuntu Sans", 800, 138, "#ffffff", italica=True, condensada=True),
        unidad=Tipo("Ubuntu Sans", 800, 40, "#ff2a1f", ls=1, italica=True, condensada=True),
        chico=Tipo("Ubuntu Sans", 700, 28, "#d7d9de", ls=2, italica=True, condensada=True),
        acento="#e10600", fondo="#0b0b0d", fondo_op=0.88, radio=0, pista_op=0.2, sombra_op=0.5,
        zonas=["#c8ccd2", "#4fb3ff", "#38d98a", "#ffd23f", "#ff8a1f", "#ff2a1f"], texto_chip="#0b0b0d",
        # el mapa va opaco: 86 % de negro sobre la sombra dura daba ~98 % y FilmCraft, que mezcla en luz lineal,
        # dejaba ver el video a través (medido 2026-12-04 con verificar_temas_filmcraft.py)
        mapa=dict(forma="cuadro", esquina=0, fondo="#0b0b0d", fondo_op=1.0, rejilla="#ffffff", rejilla_op=0.10,
                  pendiente="#ffffff", pendiente_op=0.9, hecha="#e10600", casco="#000000", marcador="#e10600",
                  marcador_borde="#ffffff", halo="#e10600", borde="#e10600", borde_op=1.0, borde_w=5,
                  sombra="#000000", texto="#ffffff", fuente="Ubuntu Sans", peso="800", sombra_dura=True)),
    "hilo": Estilo(
        "hilo", "Hilo",
        "Mínimo, sin paneles: un rótulo menta muy espaciado sobre un filete de un hilo, cifras Montserrat "
        "ExtraLight grandes en blanco con sombra corta y marcada, y medidores de un hilo. Mapa redondo de aro fino.",
        "hilo",
        rotulo=Tipo("Montserrat", 600, 26, "#7ef5d0", ls=8),
        cifra=Tipo("Montserrat", 300, 150, "#ffffff"),
        unidad=Tipo("Montserrat", 500, 32, "#ffffff", ls=4),
        chico=Tipo("Montserrat", 500, 24, "#d5fff2", ls=4),
        acento="#7ef5d0", fondo="#000000", fondo_op=0.0, radio=0, pista_barra="#ffffff", pista_op=0.35,
        sombra="#020405", sombra_op=0.8, zonas=["#dfe6ea", "#8fd8ff", "#7ef5d0", "#ffe27a", "#ffae6b", "#ff6b8b"],
        mapa=dict(forma="circulo", fondo="#05080a", fondo_op=0.5, rejilla="#ffffff", rejilla_op=0.10,
                  pendiente="#ffffff", pendiente_op=0.8, hecha="#7ef5d0", casco="#020405", casco_op=0.6,
                  marcador="#7ef5d0", marcador_borde="#020405", halo="#7ef5d0", borde="#ffffff", borde_op=0.75,
                  borde_w=2, sombra="#020405", texto="#ffffff", fuente="Montserrat", peso="500")),
}


# --- piezas ---------------------------------------------------------------------------------------------------------

def _defs(e: Estilo, W, H):
    d = []
    if e.grad:
        d.append(f'<linearGradient id="filo" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{e.grad[0]}"/>'
                 f'<stop offset="1" stop-color="{e.grad[1]}"/></linearGradient>'
                 f'<linearGradient id="barra" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{e.grad[0]}"/>'
                 f'<stop offset="1" stop-color="{e.grad[1]}"/></linearGradient>')
    if e.piel == "hilo":
        # sombra corta y marcada (FilmCraft mezcla en luz lineal: un desenfoque amplio y tenue casi no se ve)
        d.append(f'<filter id="sombra" filterUnits="userSpaceOnUse" x="0" y="0" width="{W:g}" height="{H:g}" '
                 f'color-interpolation-filters="sRGB"><feGaussianBlur in="SourceAlpha" stdDeviation="2" result="b"/>'
                 f'<feComponentTransfer in="b" result="a"><feFuncA type="linear" slope="2.4"/></feComponentTransfer>'
                 f'<feOffset in="a" dy="3" result="o"/><feFlood flood-color="{e.sombra}" flood-opacity="{e.sombra_op}"/>'
                 f'<feComposite in2="o" operator="in" result="s"/><feMerge><feMergeNode in="s"/>'
                 f'<feMergeNode in="SourceGraphic"/></feMerge></filter>')
    return "".join(d)


def _paralelo(x, y, w, h, sesgo):
    """Paralelogramo inclinado a la derecha (la base corrida a la izquierda)."""
    return f'M{x + sesgo:g},{y:g} H{x + w:g} L{x + w - sesgo:g},{y + h:g} H{x:g} Z'


def tarjeta(e: Estilo, x, y, w, h, tab=None):
    """Fondo de un widget según la piel. `tab` = (ancho, alto) de la pestaña de rótulo (solo tv)."""
    out = []
    if e.piel == "hilo":
        return ""
    if e.piel == "tv":
        s = 0.18 * h if h < 400 else 40
        out.append(f'<path d="{_paralelo(x + 6, y + 6, w, h, s)}" fill="{e.sombra}" fill-opacity="{e.sombra_op}"/>')
        out.append(f'<path d="{_paralelo(x, y, w, h, s)}" fill="{e.fondo}" fill-opacity="{e.fondo_op}"/>')
        out.append(f'<path d="{_paralelo(x, y + h - 6, w - s * 0.97, 6, s * 0.03)}" fill="{e.acento}"/>')
        return "".join(out)
    r = e.radio
    out.append(f'<rect x="{x:g}" y="{y + 5:g}" width="{w:g}" height="{h:g}" rx="{r:g}" fill="{e.sombra}" '
               f'fill-opacity="{e.sombra_op}"/>')
    out.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{r:g}" fill="{e.fondo}" '
               f'fill-opacity="{e.fondo_op}"/>')
    if e.piel == "vidrio":
        out.append(f'<rect x="{x + 1.5:g}" y="{y + 1.5:g}" width="{w - 3:g}" height="{h - 3:g}" rx="{r - 1.5:g}" '
                   f'fill="none" stroke="url(#filo)" stroke-width="{e.borde_w:g}"/>')
    elif e.piel == "papel":
        out.append(f'<rect x="{x + 9:g}" y="{y + 9:g}" width="{w - 18:g}" height="{h - 18:g}" rx="{max(0, r - 6):g}" '
                   f'fill="none" stroke="{e.borde}" stroke-opacity="{e.borde_op}" stroke-width="{e.borde_w:g}"/>')
    elif e.piel == "pista":
        out.append(f'<rect x="{x + 16:g}" y="{y + 26:g}" width="7" height="{h - 52:g}" rx="3.5" fill="{e.acento}"/>')
    return "".join(out)


def _rotulo_x(e: Estilo, x):
    return x + e.pad + (14 if e.piel == "pista" else 0) + (10 if e.piel == "tv" else 0)


def barra(e: Estilo, x, y, w, attrs="", h=10, zona=False):
    """Barra de medidor: pista tenue + relleno que crece con el valor."""
    r = h / 2 if e.piel not in ("tv",) else 0
    if e.piel == "hilo":
        h, r = 4, 2
    fill = "url(#barra)" if e.grad else e.acento
    tm = "barra:valor" + ("; zona:fill" if zona else "")
    return (f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{r:g}" fill="{e.pista_barra}" '
            f'fill-opacity="{e.pista_op}"/>'
            f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{r:g}" fill="{fill}" data-tm="{tm}" {attrs}/>')


def svg(W, H, defs, body, e: Estilo):
    g0, g1 = ('<g filter="url(#sombra)">', "</g>") if e.piel == "hilo" else ("", "")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:g}" height="{H:g}" viewBox="0 0 {W:g} {H:g}">\n'
            f'<defs>{defs}</defs>\n{g0}{body}{g1}\n</svg>\n')


# --- instrumentos de cifra -------------------------------------------------------------------------------------------
# muestra (la cifra más ancha posible), medidor, extras
CIFRAS = {
    "velocidad": dict(maxs="188", medidor="barra", extra="max"),
    "ritmo": dict(maxs="18:88", medidor="barra", attrs='data-min="480" data-max="180"'),
    "fc": dict(maxs="188", medidor="barra", zona=True),
    "cadencia": dict(maxs="188", medidor="barra", attrs='data-min="0" data-max="auto"'),
    "potencia": dict(maxs="1888", medidor="barra"),
    "pendiente": dict(maxs="+18", medidor="nivel"),
    "distancia": dict(maxs="188.88", medidor="barra", extra="total"),
    "tiempo": dict(maxs="18:88:88", medidor=None, extra="total", pausa=True),
    "hora": dict(maxs="88:88", medidor=None),
    "temperatura": dict(maxs="-18", medidor=None),
}


def cifra_widget(e: Estilo, iid: str, ancho_min: float = 0):
    spec = CIFRAS[iid]
    etiq = (e.etiquetas or ETIQ).get(iid, ETIQ.get(iid, iid.upper()))
    unid = (e.unidades or UNID).get(iid, UNID.get(iid, ""))
    if iid == "cadencia":
        unid_w = max(e.unidad.ancho(unid), e.unidad.ancho(unid.replace("R", "P").replace("r", "p")))
    else:
        unid_w = e.unidad.ancho(unid) if unid else 0
    M = 10                          # margen del SVG (sombras)
    tv = e.piel == "tv"
    tab_h = e.rotulo.size + 24 if tv else 0
    cap_r = e.rotulo.alto("H")
    cap_c = e.cifra.alto("0")
    gap_u = 0.10 * e.cifra.size if unid else 0
    val_w = e.cifra.ancho(spec["maxs"])
    extra_w = 0
    if spec.get("extra") == "max":
        extra_w = e.chico.ancho("MÁX 188") + 30
    elif spec.get("extra") == "total":
        extra_w = e.chico.ancho("TOTAL " + ("18:88:88" if iid == "tiempo" else "188.88")) + 30
    nivel_w = 190 if spec.get("medidor") == "nivel" else 0
    rot_w = e.rotulo.ancho(etiq) + (e.chico.ancho(" PAUSA ") + 50 if spec.get("pausa") else 0)
    inner = max(rot_w + extra_w, val_w + gap_u + unid_w + nivel_w)
    x0 = M
    xi = _rotulo_x(e, x0)
    w = max(ancho_min, (xi - x0) + inner + e.pad + (0.18 * 260 if tv else 0))
    # alturas
    y_top = M + tab_h
    y_rot = y_top + e.pad * 0.85 + cap_r if not tv else M + 12 + cap_r
    y_val = (y_rot + 0.30 * e.cifra.size + cap_c) if not tv else (y_top + e.pad * 0.7 + cap_c)
    med = spec.get("medidor")
    y_bar = y_val + 0.2 * e.cifra.size
    h_bar = 10
    bottom = (y_bar + h_bar + e.pad * 0.8) if med == "barra" else (y_val + e.pad * 0.95)
    h = bottom - y_top
    W, H = w + 2 * M, bottom + M
    body = [tarjeta(e, x0, y_top, w, h)]
    if tv:
        # pestaña roja con el rótulo, encima de la caja
        tw = e.rotulo.ancho(etiq) + 2 * 22 + 0.18 * tab_h
        body.append(f'<path d="{_paralelo(x0 + 0.18 * h - 0.18 * tab_h * 0.5, M, tw, tab_h, 0.18 * tab_h)}" '
                    f'fill="{e.acento}"/>')
        xi = x0 + 0.18 * h + 18
        body.append(f'<text x="{xi:g}" y="{y_rot:g}" {e.rotulo.attrs()} data-tm="texto:etiqueta">{etiq}</text>')
    else:
        body.append(f'<text x="{xi:g}" y="{y_rot:g}" {e.rotulo.attrs()} data-tm="texto:etiqueta">'
                    f'{etiq.lower() if e.rotulo.versalitas else etiq}</text>')
        if e.piel == "hilo":
            body.append(f'<rect x="{xi:g}" y="{y_rot + 14:g}" width="{w - (xi - x0) - e.pad:g}" height="2" '
                        f'fill="#ffffff" fill-opacity="0.55"/>')
    xv = x0 + w - e.pad - unid_w - gap_u - nivel_w - (0.18 * h if tv else 0)
    if tv:
        xv = max(xv, xi + val_w)
    body.append(f'<text x="{xv:g}" y="{y_val:g}" {e.cifra.attrs("end")} data-tm="texto:valor">{spec["maxs"]}</text>')
    if unid:
        body.append(f'<text x="{xv + gap_u:g}" y="{y_val:g}" {e.unidad.attrs()} data-tm="texto:unidad">{unid}</text>')
    x_der = x0 + w - e.pad - (0.18 * h * 0.35 if tv else 0)
    y_chico = (y_rot if not tv else y_rot)
    if spec.get("extra") and tv:
        # en la fila de la pestaña el texto queda sobre el video: va sobre su propia caja oscura
        txt = "MÁX 188" if spec["extra"] == "max" else "TOTAL " + ("18:88:88" if iid == "tiempo" else "188.88")
        cw, ch = e.chico.ancho(txt) + 40, tab_h * 0.8
        body.append(f'<path d="{_paralelo(x_der - cw + 14, M + tab_h * 0.1, cw, ch, 0.18 * ch)}" fill="{e.fondo}" '
                    f'fill-opacity="{e.fondo_op}"/>')
        x_der -= 6
    if spec.get("extra") == "max":
        body.append(f'<text x="{x_der:g}" y="{y_chico:g}" {e.chico.attrs("end")}>'
                    f'<tspan>MÁX</tspan><tspan dx="10" data-tm="texto:max">88</tspan></text>')
    elif spec.get("extra") == "total":
        body.append(f'<text x="{x_der:g}" y="{y_chico:g}" {e.chico.attrs("end")}>'
                    f'<tspan>TOTAL</tspan><tspan dx="10" data-tm="texto:total">88</tspan></text>')
    if iid == "fc":
        # chip de zona, junto al rótulo
        cw, ch = e.chico.ancho("Z5") + 26, e.chico.size + 14
        cx = xi + e.rotulo.ancho(etiq) + 22
        cy = y_rot - cap_r - (ch - cap_r) / 2
        body.append(f'<rect x="{cx:g}" y="{cy:g}" width="{cw:g}" height="{ch:g}" rx="{0 if tv else ch / 2:g}" '
                    f'fill="{e.acento}" data-tm="zona:fill"/>'
                    f'<text x="{cx + cw / 2:g}" y="{cy + ch / 2 + e.chico.alto("Z") / 2:g}" '
                    f'{e.chico.attrs("middle").replace(e.chico.color, e.texto_chip)} data-tm="texto:zona">Z2</text>')
    if spec.get("pausa"):
        cw, ch = e.chico.ancho("PAUSA") + 30, e.chico.size + 14
        cx = xi + e.rotulo.ancho(etiq) + 22
        cy = y_rot - cap_r - (ch - cap_r) / 2
        body.append(f'<g data-tm="{PAUSA}"><rect x="{cx:g}" y="{cy:g}" width="{cw:g}" height="{ch:g}" '
                    f'rx="{0 if tv else ch / 2:g}" fill="{e.acento}"/><text x="{cx + cw / 2:g}" '
                    f'y="{cy + ch / 2 + e.chico.alto("P") / 2:g}" '
                    f'{e.chico.attrs("middle").replace(e.chico.color, e.texto_chip)}>PAUSA</text></g>')
    if med == "barra":
        bx = xi
        bw = x0 + w - e.pad - bx - (0.18 * h if tv else 0)
        body.append(barra(e, bx, y_bar, bw, spec.get("attrs", ""), h_bar, zona=spec.get("zona", False)))
    elif med == "nivel":
        # inclinómetro: una línea que se inclina con la pendiente sobre una referencia horizontal
        ncx, ncy = x0 + w - e.pad - 76 - (0.18 * h if tv else 0), y_val - cap_c / 2
        body.append(f'<path d="M{ncx - 66:g},{ncy:g} H{ncx + 66:g}" stroke="{e.pista_barra}" '
                    f'stroke-opacity="{max(0.3, e.pista_op)}" stroke-width="3" stroke-dasharray="6 8"/>')
        body.append(f'<path d="M{ncx:g},{ncy + 64:g} V{ncy - 64:g}" stroke="{e.acento if not e.grad else e.grad[0]}" '
                    f'stroke-width="{6 if e.piel != "hilo" else 3}" stroke-linecap="round" data-tm="girar:valor" '
                    f'data-cx="{ncx:g}" data-cy="{ncy:g}" data-min="-15" data-max="15" data-a0="120" data-a1="60"/>')
        body.append(f'<circle cx="{ncx:g}" cy="{ncy:g}" r="8" fill="{e.cifra.color}"/>')
    return svg(W, H, _defs(e, W, H), "".join(body), e), (W, H)


# --- altitud y ruta ---------------------------------------------------------------------------------------------------

def altitud(e: Estilo, w=1500, h=330):
    M = 10
    tv = e.piel == "tv"
    tab_h = e.rotulo.size + 24 if tv else 0
    x0, y_top = M, M + tab_h
    etiq = (e.etiquetas or ETIQ).get("altitud", "ALTITUD")
    unid = (e.unidades or UNID).get("altitud", "M")
    cap_r = e.rotulo.alto("H")
    small = Tipo(e.cifra.fam, e.cifra.peso, 64, e.cifra.color, italica=e.cifra.italica, condensada=e.cifra.condensada)
    y_rot = (y_top + e.pad * 0.85 + cap_r) if not tv else M + 12 + cap_r
    xi = _rotulo_x(e, x0)
    body = [tarjeta(e, x0, y_top, w, h)]
    if tv:
        tw = e.rotulo.ancho(etiq) + 44 + 0.18 * tab_h
        body.append(f'<path d="{_paralelo(x0 + 30, M, tw, tab_h, 0.18 * tab_h)}" fill="{e.acento}"/>')
        xi = x0 + 48
    body.append(f'<text x="{xi:g}" y="{y_rot:g}" {e.rotulo.attrs()} data-tm="texto:etiqueta">'
                f'{etiq.lower() if e.rotulo.versalitas else etiq}</text>')
    uw = e.unidad.ancho(unid)
    xr = x0 + w - e.pad - (40 if tv else 0)
    y_v = (y_top + e.pad * 0.7 + small.alto("0")) if not tv else (y_top + 18 + small.alto("0"))
    body.append(f'<text x="{xr - uw - 10:g}" y="{y_v:g}" {small.attrs("end")} data-tm="texto:valor">2,383</text>'
                f'<text x="{xr - uw:g}" y="{y_v:g}" {e.unidad.attrs()} data-tm="texto:unidad">{unid}</text>')
    if e.piel == "hilo":
        body.append(f'<rect x="{xi:g}" y="{y_rot + 14:g}" width="{e.rotulo.ancho(etiq):g}" height="2" fill="#ffffff" '
                    f'fill-opacity="0.55"/>')
    px, py = xi, y_v + 26
    pw, ph = x0 + w - e.pad - px - (40 if tv else 0), y_top + h - e.pad * 0.8 - py
    box = f'data-x="{px:g}" data-y="{py:g}" data-w="{pw:g}" data-h="{ph:g}"'
    relleno = "url(#barra)" if e.grad else e.acento
    body.append(f'<path d="" fill="{e.pista_barra}" fill-opacity="{e.pista_op}" data-tm="perfil:completo" '
                f'data-relleno="1" {box}/>')
    body.append(f'<path d="" fill="{relleno}" fill-opacity="0.55" data-tm="perfil:hecho" data-relleno="1" {box}/>')
    body.append(f'<path d="" fill="none" stroke="{relleno}" stroke-width="4" stroke-linejoin="round" '
                f'data-tm="perfil:hecho" {box}/>')
    body.append(f'<g data-tm="perfil:punto" {box}><circle cx="0" cy="0" r="11" fill="{e.acento}" '
                f'stroke="{e.cifra.color if e.piel != "papel" else "#fdf8ee"}" stroke-width="4"/></g>')
    W, H = w + 2 * M, y_top + h + M
    return svg(W, H, _defs(e, W, H), "".join(body), e), (W, H)


def ruta(e: Estilo, s=560):
    M = 10
    tv = e.piel == "tv"
    tab_h = e.rotulo.size + 24 if tv else 0
    x0, y_top = M, M + tab_h
    etiq = (e.etiquetas or ETIQ).get("ruta", "RUTA")
    cap_r = e.rotulo.alto("H")
    y_rot = (y_top + e.pad * 0.85 + cap_r) if not tv else M + 12 + cap_r
    xi = _rotulo_x(e, x0)
    body = [tarjeta(e, x0, y_top, s, s)]
    if tv:
        tw = e.rotulo.ancho(etiq) + 44 + 0.18 * tab_h
        body.append(f'<path d="{_paralelo(x0 + 60, M, tw, tab_h, 0.18 * tab_h)}" fill="{e.acento}"/>')
        xi = x0 + 78
    body.append(f'<text x="{xi:g}" y="{y_rot:g}" {e.rotulo.attrs()} data-tm="texto:etiqueta">'
                f'{etiq.lower() if e.rotulo.versalitas else etiq}</text>')
    # el porcentaje va dentro de la caja (en tv la fila del rótulo queda sobre el video)
    y_pct = (y_top + 22 + e.chico.alto("0")) if tv else y_rot
    body.append(f'<text x="{x0 + s - e.pad - (60 if tv else 0):g}" y="{y_pct:g}" {e.chico.attrs("end")} '
                f'data-tm="texto:valor">47%</text>')
    inset = 60 if tv else 0
    bx, by = x0 + e.pad + 10 + inset * 0.5, max(y_rot, y_pct) + 40
    bw, bh = s - 2 * e.pad - 20 - inset, y_top + s - e.pad - 10 - by
    box = f'data-x="{bx:g}" data-y="{by:g}" data-w="{bw:g}" data-h="{bh:g}"'
    linea = "url(#barra)" if e.grad else e.acento
    pend = e.mapa.get("pendiente", "#ffffff")
    body.append(f'<g fill="none" stroke-linejoin="round" stroke-linecap="round">'
                f'<path d="" stroke="{pend}" stroke-opacity="0.55" stroke-width="5" data-tm="ruta:completa" {box}/>'
                f'<path d="" stroke="{linea}" stroke-width="8" data-tm="ruta:hecha" {box}/></g>')
    body.append(f'<g data-tm="ruta:punto" {box}><circle cx="0" cy="0" r="22" fill="{e.acento}" fill-opacity="0.25"/>'
                f'<circle cx="0" cy="0" r="11" fill="{e.acento}" stroke="{e.mapa.get("marcador_borde", "#ffffff")}" '
                f'stroke-width="4"/></g>')
    W, H = s + 2 * M, y_top + s + M
    return svg(W, H, _defs(e, W, H), "".join(body), e), (W, H)


# --- tema completo ----------------------------------------------------------------------------------------------------

def generar(e: Estilo, carpeta: str):
    wd = os.path.join(carpeta, "widgets")
    os.makedirs(wd, exist_ok=True)
    for f in os.listdir(wd):
        if f.endswith(".svg"):
            os.remove(os.path.join(wd, f))
    sizes = {}

    def put(iid, res):
        text, size = res
        with open(os.path.join(wd, iid + ".svg"), "w") as f:
            f.write(text)
        sizes[iid] = size

    # columna derecha con un solo ancho, para que el borde quede parejo
    der = ["tiempo", "distancia", "fc", "velocidad", "cadencia", "potencia"]
    ancho = max(cifra_widget(e, i)[1][0] for i in der + ["ritmo"]) - 20
    for i in der + ["ritmo"]:
        put(i, cifra_widget(e, i, ancho))
    for i in ("hora", "temperatura", "pendiente"):
        put(i, cifra_widget(e, i))
    put("altitud", altitud(e))
    put("ruta", ruta(e))
    W, H = LIENZO
    pos = {}
    y = MARGEN
    for i in der:
        pos[i] = (W - MARGEN - sizes[i][0], y)
        if i == "velocidad":
            pos["ritmo"] = (W - MARGEN - sizes["ritmo"][0], y)
            y += max(sizes["velocidad"][1], sizes["ritmo"][1]) + 20
        else:
            y += sizes[i][1] + 20
    pos["hora"] = (MARGEN, MARGEN)
    pos["temperatura"] = (MARGEN + sizes["hora"][0] + 20, MARGEN)
    pos["ruta"] = (MARGEN, MARGEN + max(sizes["hora"][1], sizes["temperatura"][1]) + 28)
    pos["altitud"] = (MARGEN, H - MARGEN - sizes["altitud"][1])
    pos["pendiente"] = (MARGEN, pos["altitud"][1] - 20 - sizes["pendiente"][1])
    # avisos: encimados o fuera del cuadro (ritmo y velocidad comparten lugar: son alternativas)
    cajas = {i: (x, y, *sizes[i]) for i, (x, y) in pos.items()}
    for i, (x, y, w, h) in cajas.items():
        if x < 0 or y < 0 or x + w > W or y + h > H:
            print(f"  AVISO {e.id}: {i} sale del cuadro")
        for j, (a, b, c, d) in cajas.items():
            if j <= i or {i, j} == {"ritmo", "velocidad"}:
                continue
            if x < a + c and a < x + w and y < b + d and b < y + h:
                print(f"  AVISO {e.id}: {i} y {j} se enciman")
    cfg = {
        "nombre": e.nombre, "descripcion": e.descripcion, "autor": "frai", "version": 1,
        "lienzo": {"ancho": W, "alto": H}, "escala": 1.0, "colores_zonas": e.zonas,
        "etiquetas": dict(e.etiquetas or ETIQ), "unidades": dict(e.unidades or UNID),
        "disposicion": {i: {"x": round(x / W, 4), "y": round(y / H, 4)} for i, (x, y) in pos.items()},
        "en_pausa": "ocultar",
    }
    with open(os.path.join(carpeta, "tema.json"), "w") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
        f.write("\n")
    gen_mapas.ESTILOS[e.id] = e.mapa
    etiq_m = ("mapa", "mapa 3d") if e.rotulo.versalitas else ("MAPA", "MAPA 3D")
    gen_mapas.escribir(carpeta, gen_mapas.estilo(e.id, {"etiqueta": tuple(x.capitalize() if e.etiquetas else x
                                                                           for x in etiq_m)}))
    return sizes


def main(argv):
    if not argv:
        sys.exit(__doc__)
    root, ids = argv[0], argv[1:] or list(ESTILOS)
    for tid in ids:
        sizes = generar(ESTILOS[tid], os.path.join(root, tid))
        print(f"{tid}: {len(sizes) + 2} widgets")


if __name__ == "__main__":
    main(sys.argv[1:])
