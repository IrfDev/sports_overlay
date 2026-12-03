"""Genera el tema «glaciar» (Glaciar): widgets SVG + tema.json.
Uso: python3 gen_glaciar.py <carpeta_salida>

Hielo luminoso que flota sobre el video, sin paneles: cifras cian (#7fe7ff) con un halo contenido y una sombra
fina y oscura pegada a la letra; rótulos chicos en mayúscula ENCIMA de cada cifra, con íconos de línea; un bloque
2×2 abajo a la izquierda (pulso, velocidad o ritmo, cadencia, potencia); una línea de altitud que corre a todo lo
ancho del borde inferior, con lo hecho en cian sobre un velo claro y un punto con su etiqueta de dos renglones; la
ruta como línea cian brillante a la derecha; hora, temperatura y cronómetro chiquitos bajo el bloque, y abajo a la
derecha una etiqueta «KM 12.34 / 37.13» al estilo de «DÍA 1 / 5».

Notas (docs/TEMAS.md y pruebas en fry, 2026-12-03):
- Ubuntu Sans trae cifras tabulares (las diez miden lo mismo): las cifras van alineadas a la izquierda, como en el
  diseño de referencia, y no bailan; lo que cambia de ancho solo crece hacia la derecha.
- FilmCraft mezcla en luz lineal: un halo semitransparente se ve más fuerte y ancho que en la vista previa de
  ffmpeg. Por eso el halo es corto (desviación 4–6 px) y de opacidad moderada (0.4–0.5 en cifras), y la
  legibilidad sobre cielo la da un filete oscuro apretado (la letra engordada 1.8 px), no el brillo.
- El velo bajo lo hecho va a 0.12: en luz lineal (FilmCraft) se ve como ~0.3 en la vista previa sRGB.
- Los filtros usan filterUnits="userSpaceOnUse" con una región explícita: con la caja del objeto, una línea casi
  plana tiene altura ~0 y su halo se recorta. Las líneas largas (perfil y ruta) no usan filtro: su halo y su filete
  son trazos superpuestos, mucho más baratos por cuadro.
- La etiqueta del perfil se desliza con el avance usando `perfil:punto` con data-h="0" (solo se mueve en x):
  queda a la derecha del punto al empezar, centrada a la mitad y a la izquierda al final; nunca se sale del cuadro.
- Los espacios entre <tspan> se hacen con dx (librsvg pierde el espacio final).
"""
import json
import math
import os
import sys

OUT = sys.argv[1]
os.makedirs(os.path.join(OUT, "widgets"), exist_ok=True)

CIAN = "#7fe7ff"       # cifras, lo hecho
HALO = "#3fd2ff"       # color del halo (un poco más saturado que la cifra)
HIELO = "#eefbff"      # rótulos, punto
SOMBRA = "#021018"     # sombra apretada
F = "Ubuntu Sans"      # variable: wght y wdth; librsvg respeta font-weight y font-stretch
P = 28                 # margen interno de cada widget (cabe el halo sin recortarse)
FRAME_W, FRAME_H = 3840, 2160
MARGEN = 96            # margen del cuadro hasta lo visible

# anchos aproximados de Ubuntu Sans Bold, en em (medidos con librsvg en fry); solo para avisos y cajas
_W = {**{d: 0.55 for d in "0123456789"}, ":": 0.26, ".": 0.25, ",": 0.25, " ": 0.24, "+": 0.55, "-": 0.34,
      "%": 0.85, "°": 0.42, "/": 0.42, "A": 0.66, "Á": 0.66, "C": 0.64, "D": 0.72, "E": 0.58, "I": 0.30, "Í": 0.30,
      "K": 0.64, "L": 0.53, "M": 0.82, "N": 0.73, "P": 0.63, "R": 0.65, "S": 0.58, "T": 0.58, "U": 0.70, "W": 0.92,
      "X": 0.64, "Z": 0.6, "H": 0.72, "O": 0.76}
WARN = []


def width(s, size, ls=0.0):
    return sum(_W.get(c, 0.62) for c in s) * size + ls * max(0, len(s) - 1)


def fits(iid, s, size, x0, x1, ls=0.0):
    if x0 + width(s, size, ls) > x1:
        WARN.append(f"{iid}: «{s}» a {size}px llega a x={x0 + width(s, size, ls):.0f} (> {x1})")


# --- piezas ---------------------------------------------------------------------------------------------------------
def svg(W, H, body, defs=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">\n'
            f'<defs>{defs}</defs>\n{body}\n</svg>\n')


def brillo(fid, x, y, w, h, sd=6, a=0.5, sombra=0.7, borde=1.8):
    """Halo cian corto + un filete oscuro apretado (la letra engordada 1.8 px, apenas difuminada) debajo de la letra.
    El filete es lo que deja leer el cian sobre cielo claro; en luz lineal una sombra difusa se aclararía.
    Región explícita en el espacio del usuario."""
    return (f'<filter id="{fid}" filterUnits="userSpaceOnUse" x="{x}" y="{y}" width="{w}" height="{h}" '
            f'color-interpolation-filters="sRGB">'
            f'<feGaussianBlur in="SourceAlpha" stdDeviation="{sd}" result="b"/>'
            f'<feFlood flood-color="{HALO}" flood-opacity="{a}"/>'
            f'<feComposite in2="b" operator="in" result="halo"/>'
            f'<feMorphology in="SourceAlpha" operator="dilate" radius="{borde}" result="d0"/>'
            f'<feGaussianBlur in="d0" stdDeviation="1.2" result="s0"/>'
            f'<feOffset in="s0" dx="0" dy="1.5" result="s1"/>'
            f'<feFlood flood-color="{SOMBRA}" flood-opacity="{sombra}"/>'
            f'<feComposite in2="s1" operator="in" result="sombra"/>'
            f'<feMerge><feMergeNode in="halo"/><feMergeNode in="sombra"/><feMergeNode in="SourceGraphic"/></feMerge>'
            f'</filter>')


def text(x, y, s, size, *, fill=CIAN, weight=700, anchor="start", ls=None, tm=None, extra=""):
    a = [f'x="{x}" y="{y}"', f'font-family="{F}"', f'font-size="{size}"', f'font-weight="{weight}"', f'fill="{fill}"']
    if ls:
        a.append(f'letter-spacing="{ls}"')
    if anchor != "start":
        a.append(f'text-anchor="{anchor}"')
    if tm:
        a.append(f'data-tm="{tm}"')
    return f'<text {" ".join(a)}{extra}>{s}</text>'


def rotulo(x, y, s, tm="texto:unidad", fill=HIELO, size=40, anchor="start", extra=""):
    """Rótulo chico en mayúscula, con interletra: va encima de la cifra."""
    return text(x, y, s, size, fill=fill, ls=round(size * 0.1), tm=tm, anchor=anchor, extra=extra)


def barras_pausa(x, y, h, fill=CIAN):
    """Dos barras de pausa dibujadas (no dependen de un glifo)."""
    w = max(4, round(h * 0.28))
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="1.5" fill="{fill}"/>'
            f'<rect x="{x + round(w * 2.1)}" y="{y}" width="{w}" height="{h}" rx="1.5" fill="{fill}"/>')


def _arc(cx, cy, r, a0, a1):
    def pt(a):
        t = math.radians(a)
        return cx + r * math.sin(t), cy - r * math.cos(t)
    x0, y0 = pt(a0)
    x1, y1 = pt(a1)
    large = 1 if abs(a1 - a0) > 180 else 0
    return f"M{x0:.1f},{y0:.1f} A{r},{r} 0 {large} 1 {x1:.1f},{y1:.1f}"


def _flecha(cx, cy, r, a):
    """Punta de flecha al final de un arco que gira en sentido horario, en el ángulo a."""
    t = math.radians(a)
    ex, ey = cx + r * math.sin(t), cy - r * math.cos(t)
    tx, ty = math.cos(t), math.sin(t)        # tangente (sentido horario)
    out = []
    for s in (+1, -1):
        rot = math.radians(150 * s)
        dx = tx * math.cos(rot) - ty * math.sin(rot)
        dy = tx * math.sin(rot) + ty * math.cos(rot)
        out.append(f"M{ex:.1f},{ey:.1f} L{ex + 9 * dx:.1f},{ey + 9 * dy:.1f}")
    return " ".join(out)


# íconos de línea en una caja de 48×48
ICONOS = {
    "velocimetro": f'<path d="{_arc(24, 28, 19, -125, 125)}"/><path d="M24,28 L34,18"/>'
                   f'<circle cx="24" cy="28" r="3" fill="currentColor"/>',
    "ritmo": '<path d="M9,11 L22,24 L9,37 M25,11 L38,24 L25,37"/>',
    "corazon": '<path d="M24,41 C10,31 4,23 4,16 C4,9 9,5 14.5,5 C19,5 22,8 24,11 C26,8 29,5 33.5,5 '
               'C39,5 44,9 44,16 C44,23 38,31 24,41 Z"/>',
    "cadencia": f'<path d="{_arc(24, 24, 17, 25, 155)} {_flecha(24, 24, 17, 155)}"/>'
                f'<path d="{_arc(24, 24, 17, 205, 335)} {_flecha(24, 24, 17, 335)}"/>',
    "rayo": '<path d="M27,3 L11,27 H23 L20,45 L37,20 H25 Z"/>',
    "cronometro": '<circle cx="24" cy="28" r="16"/><path d="M24,7 V12 M18,5 H30 M24,28 V19 M36,15 L39,12"/>',
    "pendiente": '<path d="M5,40 H43 V13 Z"/>',
    "montana": '<path d="M3,40 L17,15 L25,27 L31,19 L45,40 Z"/>',
}


def linea_brillo(tm, box, core):
    """Línea cian con halo y filete hechos con trazos (sin filtro): un filtro sobre una caja de 3840 px costaba
    ~200 ms por cuadro en librsvg; los trazos superpuestos, unos pocos ms. El halo son dos trazos anchos y tenues."""
    attrs = f'fill="none" stroke-linejoin="round" stroke-linecap="round" data-tm="{tm}" {box}'
    return (f'<path d="" stroke="{HALO}" stroke-opacity="0.11" stroke-width="{core + 18}" {attrs}/>'
            f'<path d="" stroke="{HALO}" stroke-opacity="0.2" stroke-width="{core + 8}" {attrs}/>'
            f'<path d="" stroke="{SOMBRA}" stroke-opacity="0.55" stroke-width="{core + 3.6}" {attrs}/>'
            f'<path d="" stroke="{CIAN}" stroke-width="{core}" {attrs}/>')


def icono(nombre, x, y, s=48, color=HIELO, sw=4, extra=""):
    k = s / 48
    return (f'<g transform="translate({x} {y}) scale({k:.3f})" fill="none" stroke="{color}" color="{color}" '
            f'stroke-width="{sw / k:.2f}" stroke-linecap="round" stroke-linejoin="round"{extra}>{ICONOS[nombre]}</g>')


ACTIVO = "estado:activo,sindatos,fin"
PALIDO = ' fill-opacity="0.6"'   # en pausa los acumulados se ven en blanco tenue
W_ = {}
SIZE = {}

# --- bloque 2×2: rótulo arriba, cifra cian grande, ícono a la izquierda -------------------------------------------
NUM = 150          # tamaño de la cifra
LAB = 40           # tamaño del rótulo
DIG = round(NUM * 0.71)   # alto de las cifras
X_TXT = P + 76     # donde empiezan rótulo y cifra
Y_LAB = P + 29     # línea base del rótulo
Y_NUM = Y_LAB + 26 + DIG  # línea base de la cifra
H_CELDA = Y_NUM + 6 + P


def celda(iid, icon, sample, longest, unit, extra_lab="", extra_icon=""):
    W = X_TXT + round(width(longest, NUM)) + P + 6
    H = H_CELDA
    b = [f'<g filter="url(#brillo)">']
    iy = Y_NUM - DIG // 2 - 26
    b.append(icono(icon, P, iy, 52, extra=extra_icon))
    b.append(rotulo(X_TXT, Y_LAB, unit))
    b.append(extra_lab)
    b.append(text(X_TXT, Y_NUM, sample, NUM, tm="texto:valor"))
    b.append("</g>")
    fits(iid, longest, NUM, X_TXT, W - P)
    SIZE[iid] = (W, H)
    return svg(W, H, "\n".join(b), brillo("brillo", 0, 0, W, H))


W_["velocidad"] = celda("velocidad", "velocimetro", "28", "188", "KM/H")
W_["ritmo"] = celda("ritmo", "ritmo", "5:12", "12:34", "MIN/KM")
# fc: el corazón y la «Z3» junto al rótulo toman el color de la zona
_zx = X_TXT + round(width("LPM", LAB, 4)) + 22
W_["fc"] = celda("fc", "corazon", "148", "188", "LPM",
                 extra_lab=text(_zx, Y_LAB, "Z3", LAB, fill=CIAN, tm="texto:zona; zona:fill"),
                 extra_icon=' data-tm="zona:stroke"')
W_["cadencia"] = celda("cadencia", "cadencia", "88", "188", "RPM")
W_["potencia"] = celda("potencia", "rayo", "245", "1288", "W")


# --- perfil de altitud: línea a todo lo ancho del borde inferior ---------------------------------------------------
ALT_H = 240
BAND_Y, BAND_H = 112, 46          # caja del perfil dentro del widget
LBL_W = 180                       # ancho de la etiqueta más larga («8,888 M» / «MÁX 8,888»)


def altitud():
    W, H = FRAME_W, ALT_H
    box = f'data-x="0" data-y="{BAND_Y}" data-w="{W}" data-h="{BAND_H}"'
    bottom = BAND_Y + BAND_H
    defs = (f'<clipPath id="tira"><rect x="0" y="0" width="{W}" height="{H}"/></clipPath>'
            + f'<radialGradient id="aura"><stop offset="0" stop-color="{HALO}" stop-opacity="0.55"/>'
              f'<stop offset="1" stop-color="{HALO}" stop-opacity="0"/></radialGradient>'
            + brillo("brillo-e", -40, 0, LBL_W + 80, 130, sd=4, a=0.4))
    b = []
    # velo claro bajo lo hecho, hasta el borde del cuadro: el relleno del perfil cierra en la base de la caja y una
    # «cortina» (rect que sigue al punto en x) sigue hasta abajo; el grupo con opacidad los compone de una vez
    b.append(f'<g opacity="0.12" fill="{HIELO}">'
             f'<path d="" data-tm="perfil:hecho" data-relleno="1" {box}/>'
             f'<g clip-path="url(#tira)"><g data-tm="perfil:punto" data-x="0" data-y="{bottom}" data-w="{W}" data-h="0">'
             f'<rect x="-{W}" y="0" width="{W}" height="{H - bottom}"/></g></g></g>')
    # lo que falta: línea blanca tenue sobre un filete oscuro (se lee sobre cielo y sobre sombra)
    b.append(f'<path d="" fill="none" stroke="{SOMBRA}" stroke-opacity="0.3" stroke-width="8" '
             f'stroke-linejoin="round" data-tm="perfil:completo" {box}/>')
    b.append(f'<path d="" fill="none" stroke="{HIELO}" stroke-opacity="0.6" stroke-width="3.5" '
             f'stroke-linejoin="round" data-tm="perfil:completo" {box}/>')
    b.append(linea_brillo("perfil:hecho", box, 5))
    b.append(f'<g data-tm="perfil:punto" {box}><circle cx="0" cy="0" r="26" fill="url(#aura)"/>'
             f'<circle cx="0" cy="0" r="9.5" fill="{HIELO}" stroke="{SOMBRA}" stroke-opacity="0.5" stroke-width="2"/></g>')
    # etiqueta de dos renglones; se desliza: a la derecha del punto al empezar, a la izquierda al terminar
    b.append(f'<g data-tm="perfil:punto" data-x="26" data-y="0" data-w="{W - LBL_W - 52}" data-h="0">'
             f'<g filter="url(#brillo-e)">'
             f'<text x="0" y="62" font-family="{F}" font-size="38" font-weight="700" fill="{CIAN}">'
             f'<tspan data-tm="texto:valor">2,295</tspan>'
             f'<tspan dx="10" font-size="26" fill="{HIELO}" data-tm="texto:unidad">M</tspan></text>'
             f'<g data-tm="{ACTIVO}">{rotulo(0, 96, "MÁX", tm=None, size=24, fill=HIELO)}'
             f'{text(round(width("MÁX", 24, 2)) + 12, 96, "2,402", 24, fill=HIELO, tm="texto:max")}</g>'
             f'<g data-tm="estado:pausa">{barras_pausa(0, 77, 19)}{rotulo(22, 96, "PAUSA", tm=None, size=24, fill=CIAN)}</g>'
             f'</g></g>')
    SIZE["altitud"] = (W, H)
    return svg(W, H, "\n".join(b), defs)


W_["altitud"] = altitud()


# --- ruta: línea cian brillante a la derecha ----------------------------------------------------------------------
def ruta():
    W, H = 520, 780
    pad = 40
    bx, by, bw, bh = pad, pad, W - 2 * pad, H - 2 * pad - 40
    box = f'data-x="{bx}" data-y="{by}" data-w="{bw}" data-h="{bh}"'
    defs = (f'<radialGradient id="aura"><stop offset="0" stop-color="{HALO}" stop-opacity="0.6"/>'
              f'<stop offset="1" stop-color="{HALO}" stop-opacity="0"/></radialGradient>'
            )
    b = [f'<path d="" fill="none" stroke="{SOMBRA}" stroke-opacity="0.3" stroke-width="9" stroke-linejoin="round" '
         f'stroke-linecap="round" data-tm="ruta:completa" {box}/>',
         f'<path d="" fill="none" stroke="{HIELO}" stroke-opacity="0.55" stroke-width="4" stroke-linejoin="round" '
         f'stroke-linecap="round" data-tm="ruta:completa" {box}/>',
         linea_brillo("ruta:hecha", box, 6.5),
         f'<g data-tm="ruta:punto" {box}><circle cx="0" cy="0" r="28" fill="url(#aura)"/>'
         f'<g data-tm="{ACTIVO}"><circle cx="0" cy="0" r="11" fill="{HIELO}" stroke="{SOMBRA}" stroke-opacity="0.5" '
         f'stroke-width="2"/></g>'
         # en pausa el punto se vuelve un anillo con las dos barras de pausa
         f'<g data-tm="estado:pausa"><circle cx="0" cy="0" r="19" fill="{SOMBRA}" fill-opacity="0.55" stroke="{HIELO}" '
         f'stroke-width="3.5"/>{barras_pausa(-7, -8, 16, fill=HIELO)}</g></g>']
    SIZE["ruta"] = (W, H)
    return svg(W, H, "\n".join(b), defs)


W_["ruta"] = ruta()

# --- fila chica bajo el bloque: hora, temperatura, cronómetro ----------------------------------------------------
CH = 58                     # tamaño de las cifras chicas
FILA_H = P + 44 + P         # alto de la fila
Y_FILA = P + 44             # línea base


def hora():
    W = P + round(width("88:88", CH)) + 12 + P
    H = FILA_H
    b = [f'<g filter="url(#brillo)">',
         text(P, Y_FILA, "09:46", CH, tm=f"texto:valor; {ACTIVO}"),
         text(P, Y_FILA, "09:46", CH, fill=HIELO, tm="texto:valor; estado:pausa", extra=PALIDO),
         "</g>"]
    SIZE["hora"] = (W, H)
    return svg(W, H, "\n".join(b), brillo("brillo", 0, 0, W, H, a=0.4))


def temperatura():
    xr = P + round(width("-18", CH))
    W = xr + 70 + P
    H = FILA_H
    b = [f'<g filter="url(#brillo)">',
         text(xr, Y_FILA, "22", CH, anchor="end", tm="texto:valor"),
         text(xr + 8, Y_FILA, "°C", 30, fill=HIELO, tm="texto:unidad"),
         "</g>"]
    SIZE["temperatura"] = (W, H)
    return svg(W, H, "\n".join(b), brillo("brillo", 0, 0, W, H, a=0.4))


def tiempo():
    x = P + 52
    W = x + round(width("18:88:88", CH)) + 12 + P
    H = FILA_H
    b = [f'<g filter="url(#brillo)">',
         icono("cronometro", P, Y_FILA - 40, 40, extra=f' data-tm="{ACTIVO}"'),
         f'<g data-tm="estado:pausa">{barras_pausa(P + 6, Y_FILA - 40, 40, fill=CIAN)}</g>',
         text(x, Y_FILA, "1:23:45", CH, tm=f"texto:valor; {ACTIVO}"),
         text(x, Y_FILA, "1:23:45", CH, fill=HIELO, tm="texto:valor; estado:pausa", extra=PALIDO),
         "</g>"]
    SIZE["tiempo"] = (W, H)
    return svg(W, H, "\n".join(b), brillo("brillo", 0, 0, W, H, a=0.4))


W_["hora"] = hora()
W_["temperatura"] = temperatura()
W_["tiempo"] = tiempo()

# --- etiquetas abajo a la derecha: pendiente y distancia («KM 12.34 / 37.13», como «DÍA 1 / 5») -------------------
TAG = 58


def distancia():
    W = 640
    H = FILA_H + 40
    xr = W - P
    y = H - P

    # todo cian y del mismo cuerpo, como «DÍA 1 / 5»; alineado a la derecha (el total no cambia en la actividad)
    def tag(fill, estado, extra=""):
        return (f'<text x="{xr}" y="{y}" font-family="{F}" font-weight="700" text-anchor="end" fill="{fill}" '
                f'font-size="{TAG}" data-tm="{estado}"{extra}><tspan letter-spacing="5" data-tm="texto:unidad">KM</tspan>'
                f'<tspan dx="18" data-tm="texto:valor">12.34</tspan>'
                f'<tspan dx="14" fill-opacity="0.7">/</tspan>'
                f'<tspan dx="12" fill-opacity="0.7" data-tm="texto:total">37.13</tspan></text>')
    b = [f'<g filter="url(#brillo)">', tag(CIAN, ACTIVO), tag(HIELO, "estado:pausa", PALIDO), "</g>"]
    fits("distancia", "KM 188.88 / 188.88", TAG, P, W - P, 4)
    SIZE["distancia"] = (W, H)
    return svg(W, H, "\n".join(b), brillo("brillo", 0, 0, W, H, a=0.45))


def pendiente():
    # cifra alineada a la derecha (el signo cambia de ancho), «%» y el ícono después
    xr = P + round(width("+18", TAG))
    W = xr + 8 + 36 + 16 + 46 + P
    H = FILA_H + 40
    y = H - P
    b = [f'<g filter="url(#brillo)">',
         text(xr, y, "+6", TAG, anchor="end", tm="texto:valor"),
         text(xr + 8, y, "%", 40, fill=HIELO, tm="texto:unidad"),
         icono("pendiente", xr + 8 + 36 + 16, y - 44, 44),
         "</g>"]
    SIZE["pendiente"] = (W, H)
    return svg(W, H, "\n".join(b), brillo("brillo", 0, 0, W, H, a=0.45))


W_["distancia"] = distancia()
W_["pendiente"] = pendiente()

for iid, body in W_.items():
    with open(os.path.join(OUT, "widgets", f"{iid}.svg"), "w") as f:
        f.write(body)

# --- disposición (px de 3840×2160; esquina superior izquierda de cada widget, con su margen P) ------------------
G = 8
px = {}
px["altitud"] = (0, FRAME_H - ALT_H)
fila_y = FRAME_H - ALT_H - G - FILA_H                    # fila chica, justo encima de la línea
px["hora"] = (MARGEN - P, fila_y)
px["temperatura"] = (px["hora"][0] + SIZE["hora"][0] + G, fila_y)
px["tiempo"] = (px["temperatura"][0] + SIZE["temperatura"][0] + 40, fila_y)
r2 = fila_y - G - H_CELDA
r1 = r2 - 10 - H_CELDA
c1 = MARGEN - P
c2 = c1 + max(SIZE["fc"][0], SIZE["cadencia"][0]) + 60
px["fc"] = (c1, r1)
px["velocidad"] = (c2, r1)
px["ritmo"] = (c2, r1)
px["cadencia"] = (c1, r2)
px["potencia"] = (c2, r2)
tag_y = FRAME_H - ALT_H - G - SIZE["distancia"][1]
px["distancia"] = (FRAME_W - MARGEN + P - SIZE["distancia"][0], tag_y)
px["pendiente"] = (px["distancia"][0] - G - SIZE["pendiente"][0], tag_y)
px["ruta"] = (FRAME_W - MARGEN + 40 - SIZE["ruta"][0], tag_y - G - SIZE["ruta"][1])

boxes = {k: (x, y, x + SIZE[k][0], y + SIZE[k][1]) for k, (x, y) in px.items()}
for a in boxes:
    ax0, ay0, ax1, ay1 = boxes[a]
    if ax0 < 0 or ay0 < 0 or ax1 > FRAME_W or ay1 > FRAME_H:
        WARN.append(f"disposición: {a} se sale del lienzo {boxes[a]}")
    for c in boxes:
        if a < c and {a, c} != {"velocidad", "ritmo"}:
            bx0, by0, bx1, by1 = boxes[c]
            if ax0 < bx1 and bx0 < ax1 and ay0 < by1 and by0 < ay1:
                WARN.append(f"disposición: {a} y {c} se enciman")

tema = {
    "nombre": "Glaciar",
    "descripcion": ("Hielo luminoso que flota sobre el video, sin paneles: cifras cian con halo corto y filete oscuro, "
                    "rótulos chicos con íconos de línea en un bloque 2×2 abajo a la izquierda, perfil de altitud a "
                    "todo lo ancho del borde inferior y la ruta como línea cian brillante."),
    "autor": "frai",
    "version": 1,
    "lienzo": {"ancho": FRAME_W, "alto": FRAME_H},
    "colores_zonas": ["#a9c3cc", "#7fe7ff", "#7dffc4", "#fff07a", "#ffb36b", "#ff6f91"],
    "etiquetas": {"velocidad": "VELOCIDAD", "ritmo": "RITMO", "fc": "PULSO", "cadencia": "CADENCIA",
                  "potencia": "POTENCIA", "pendiente": "PENDIENTE", "altitud": "ALTITUD", "distancia": "DISTANCIA",
                  "ruta": "RUTA", "tiempo": "TIEMPO", "hora": "HORA", "temperatura": "TEMPERATURA"},
    "unidades": {"velocidad": "KM/H", "ritmo": "MIN/KM", "fc": "LPM", "cadencia": "RPM", "potencia": "W",
                 "pendiente": "%", "altitud": "M", "distancia": "KM", "temperatura": "°C"},
    "disposicion": {k: {"x": round(x / FRAME_W, 4), "y": round(y / FRAME_H, 4)} for k, (x, y) in px.items()},
    "en_pausa": "ocultar",
}
assert len(tema["descripcion"]) <= 280, len(tema["descripcion"])
with open(os.path.join(OUT, "tema.json"), "w") as f:
    json.dump(tema, f, ensure_ascii=False, indent=2)
    f.write("\n")
for w in WARN:
    print("aviso:", w)
print("ok", sorted(W_), {k: SIZE[k] for k in sorted(SIZE)})
