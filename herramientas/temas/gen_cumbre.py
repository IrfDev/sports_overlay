"""Genera el tema «cumbre» (Cumbre): widgets SVG + tema.json.
Uso: python3 gen_cumbre.py <carpeta_salida>

Overlays sin paneles, en blanco puro sobre el video: iconos de línea delgada junto a cifras grandes en Ubuntu Sans
Condensed ExtraBold, unidades chicas en mayúscula sobre la línea base, la ruta como una línea blanca fina con un
brillo suave, una franja de perfil de altitud a todo lo ancho del pie del cuadro y la pendiente como un porcentaje
grande sobre una cuña que se inclina. Un solo acento cálido (naranja rojizo) marca la posición actual.

Legibilidad sin cajas: cada trazo blanco lleva una sombra oscura ceñida (desenfoque de 2 px con el alfa ×2.6, que
engorda el contorno unos 3 px; opacidad 0.66) y otra ancha y suave (desenfoque 18 px, 0.30). FilmCraft mezcla en luz
lineal y ahí la sombra suave se ve más clara que en la vista previa de ffmpeg; la ceñida es la que sostiene el
contraste sobre cielo. El halo no usa feMorphology: en librsvg cuesta O(r²) por píxel y triplicaba el tiempo de
cada cuadro de la franja de 3840 px.

Notas de librsvg que este script respeta (docs/TEMAS.md):
- Ubuntu Sans es variable: `font-stretch="condensed"` (palabra clave) elige la instancia Condensed; un porcentaje
  (`font-stretch:75%`) se ignora. Sus cifras son tabulares en todos los pesos y anchos, así que las cifras van
  alineadas a la izquierda, junto al icono, como en las referencias, y no bailan;
- los espacios entre un texto y un <tspan> se hacen con dx;
- dominant-baseline no existe: todo se coloca por la línea base (cifras de 0.707 em con el rebase).
"""
import json
import math
import os
import sys

OUT = sys.argv[1]
os.makedirs(os.path.join(OUT, "widgets"), exist_ok=True)

BLANCO = "#ffffff"
ACENTO = "#ff5a2c"     # naranja rojizo: solo el punto de posición (ruta y perfil)
SOMBRA = "#04070b"
FN = "Ubuntu Sans"
NUM = f'font-family="{FN}" font-stretch="condensed" font-weight="800"'
UNI = f'font-family="{FN}" font-stretch="normal" font-weight="600"'
FIG = 0.707            # alto de las cifras en em (con el rebase del 0)
ACTIVO = "estado:activo,sindatos,fin"
PAUSA = "estado:pausa"

# anchos de avance medidos en fry con PIL (milésimas de em): Ubuntu Sans Condensed ExtraBold y SemiBold
_NUM = {**{d: 420 for d in "0123456789"}, ":": 254, ".": 254, ",": 254, "+": 420, "-": 273, "%": 692, "°": 307,
        "/": 326, " ": 154}
_UNI = {**{d: 564 for d in "0123456789"}, ":": 246, ".": 246, ",": 246, "+": 564, "-": 316, "%": 882, "°": 344,
        "/": 405, " ": 235, "A": 688, "C": 632, "D": 723, "E": 585, "H": 717, "K": 649, "L": 538, "M": 884,
        "N": 737, "P": 623, "R": 647, "S": 555, "U": 696, "W": 937}


def ancho(s, size, tab, ls=0.0):
    return sum(tab.get(c, 650) for c in s) * size / 1000 + ls * len(s)


WARN = []
W_ = {}
SIZE = {}


# --- piezas -------------------------------------------------------------------------------------------------------
def filtros(W, H, movil=(-100, -100, 200, 200), halo=None):
    """`sombra`: halo oscuro ceñido + sombra ancha suave (textos e iconos). `brillo`: halo ceñido + resplandor
    blanco (la ruta). `halo`: solo el halo ceñido (líneas del perfil y de la cuña; el resplandor de 7 px sobre una
    franja de 3840 px costaba ~80 ms por cuadro). La región es el widget entero, en px, salvo `halo` si se da."""
    reg = f'filterUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}" color-interpolation-filters="sRGB"'
    hx, hy, hw, hh = halo or (0, 0, W, H)
    return (f'<filter id="sombra" {reg}>'
            f'<feGaussianBlur in="SourceAlpha" stdDeviation="2.2" result="b1"/>'
            f'<feComponentTransfer in="b1" result="db"><feFuncA type="linear" slope="2.6"/></feComponentTransfer><feOffset in="db" dy="3" result="do"/>'
            f'<feFlood flood-color="{SOMBRA}" flood-opacity="0.66"/><feComposite in2="do" operator="in" result="dura"/>'
            f'<feGaussianBlur in="SourceAlpha" stdDeviation="18" result="b"/>'
            f'<feFlood flood-color="{SOMBRA}" flood-opacity="0.30"/><feComposite in2="b" operator="in" result="suave"/>'
            f'<feMerge><feMergeNode in="suave"/><feMergeNode in="dura"/><feMergeNode in="SourceGraphic"/></feMerge>'
            f'</filter>'
            f'<filter id="brillo" {reg}>'
            f'<feGaussianBlur in="SourceAlpha" stdDeviation="2" result="b1"/>'
            f'<feComponentTransfer in="b1" result="db"><feFuncA type="linear" slope="2.6"/></feComponentTransfer><feOffset in="db" dy="2" result="do"/>'
            f'<feFlood flood-color="{SOMBRA}" flood-opacity="0.55"/><feComposite in2="do" operator="in" result="dura"/>'
            f'<feGaussianBlur in="SourceGraphic" stdDeviation="7" result="g"/>'
            f'<feComponentTransfer in="g" result="halo"><feFuncA type="linear" slope="0.55"/></feComponentTransfer>'
            f'<feMerge><feMergeNode in="dura"/><feMergeNode in="halo"/><feMergeNode in="SourceGraphic"/></feMerge>'
            f'</filter>'
            f'<filter id="halo" filterUnits="userSpaceOnUse" x="{hx}" y="{hy}" width="{hw}" height="{hh}" '
            f'color-interpolation-filters="sRGB">'
            f'<feGaussianBlur in="SourceAlpha" stdDeviation="2" result="b1"/>'
            f'<feComponentTransfer in="b1" result="db"><feFuncA type="linear" slope="2.6"/></feComponentTransfer>'
            f'<feOffset in="db" dy="2" result="do"/>'
            f'<feFlood flood-color="{SOMBRA}" flood-opacity="0.6"/><feComposite in2="do" operator="in" result="dura"/>'
            f'<feMerge><feMergeNode in="dura"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
            # lo que va dentro de un grupo que se traslada (ruta:punto, perfil:punto) necesita una región en sus
            # propias coordenadas (la de arriba queda fija en (0,0) del grupo y recorta lo que está en y < 0);
            # se ajusta a lo que dibuja el grupo porque una región grande cuesta mucho en cada cuadro
            f'<filter id="sombra-movil" filterUnits="userSpaceOnUse" x="{movil[0]}" y="{movil[1]}" '
            f'width="{movil[2]}" height="{movil[3]}" color-interpolation-filters="sRGB">'
            f'<feGaussianBlur in="SourceAlpha" stdDeviation="2.2" result="b1"/>'
            f'<feComponentTransfer in="b1" result="db"><feFuncA type="linear" slope="2.6"/></feComponentTransfer><feOffset in="db" dy="3" result="do"/>'
            f'<feFlood flood-color="{SOMBRA}" flood-opacity="0.66"/><feComposite in2="do" operator="in" result="dura"/>'
            f'<feGaussianBlur in="SourceAlpha" stdDeviation="12" result="b"/>'
            f'<feFlood flood-color="{SOMBRA}" flood-opacity="0.30"/><feComposite in2="b" operator="in" result="suave"/>'
            f'<feMerge><feMergeNode in="suave"/><feMergeNode in="dura"/><feMergeNode in="SourceGraphic"/></feMerge>'
            f'</filter>')


def svg(W, H, body, defs="", movil=(-100, -100, 200, 200), halo=None):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">\n'
            f'<defs>{filtros(W, H, movil, halo)}{defs}</defs>\n{body}\n</svg>\n')


# iconos de línea en una retícula de 24; trazo redondo, sin relleno
ICONOS = {
    "rayo": '<path d="M13.4 2.2 L4.8 13.4 H11.6 L10.6 21.8 L19.2 10.4 H12.4 Z"/>',
    "corazon": '<path d="M12 20.2 C6.3 16.3 2.7 13 2.7 8.9 C2.7 6 4.9 3.9 7.5 3.9 C9.4 3.9 11 5 12 6.7 '
               'C13 5 14.6 3.9 16.5 3.9 C19.1 3.9 21.3 6 21.3 8.9 C21.3 13 17.7 16.3 12 20.2 Z"/>',
    "velocimetro": '<path d="M5.1 18.8 A9 9 0 1 1 18.9 18.8"/><path d="M12 13 L16.3 8.7"/>'
                   '<circle cx="12" cy="13" r="1.4" fill="#fff" stroke="none"/>',
    "zapatilla": '<path d="M2.6 17.6 L3.2 9.4 C4.6 10.6 6.6 10.8 8.2 9.8 L9.6 7.2 C10.4 9.2 12 11 14.6 12 '
                 'L19.2 13.2 C20.8 13.6 21.6 14.8 21.5 16.2 L21.4 17.6 Z"/><path d="M2.6 20.4 H21.4"/>'
                 '<path d="M10.6 10.4 L12.2 9.2 M12.6 11.9 L14.1 10.6"/>',
    "cadencia": '<path d="M19.7 13.2 A7.8 7.8 0 1 1 17.6 6.6"/><path d="M13.6 6.2 L17.6 6.6 L17.3 2.6"/>'
                '<circle cx="12" cy="12" r="1.6" fill="#fff" stroke="none"/>',
    "montana": '<path d="M2 20 L9 7.5 L13.6 15.2 L16.2 11.6 L22 20 Z"/>',
    "termometro": '<path d="M9.6 14.2 V5.2 A2.4 2.4 0 0 1 14.4 5.2 V14.2 A4.3 4.3 0 1 1 9.6 14.2 Z"/>'
                  '<path d="M12 17.6 V9.4"/>',
    "reloj": '<circle cx="12" cy="12" r="9.2"/><path d="M12 6.8 V12 L15.6 14.2"/>',
    "cronometro": '<circle cx="12" cy="13.6" r="8"/><path d="M12 13.6 V9.4"/><path d="M9.6 2.6 H14.4 M12 2.6 V5.6"/>'
                  '<path d="M18.3 6.4 L19.9 4.8"/>',
    "distancia": '<circle cx="5.8" cy="18.4" r="2.4"/><circle cx="18.2" cy="5.6" r="2.4"/>'
                 '<path d="M8.2 18.4 H15.4 A3.4 3.4 0 0 0 15.4 11.6 H8.6 A3.4 3.4 0 0 1 8.6 4.8 H15.8"/>',
    "pausa": '<circle cx="12" cy="12" r="9.2"/><path d="M9.7 8.4 V15.6 M14.3 8.4 V15.6"/>',
}


def icono(nombre, x, y, size, extra="", sw=1.55):
    s = size / 24
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.4f})" fill="none" stroke="{BLANCO}" '
            f'stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"{extra}>{ICONOS[nombre]}</g>')


def corazon(x, y, size):
    """El corazón de la FC: contorno y relleno tenue con el color de la zona."""
    s = size / 24
    d = ICONOS["corazon"].split('d="')[1].split('"')[0]
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.4f})">'
            f'<path d="{d}" fill="{BLANCO}" fill-opacity="0.5" stroke="none" data-tm="zona:fill"/>'
            f'<path d="{d}" fill="none" stroke="{BLANCO}" stroke-width="1.55" stroke-linejoin="round" '
            f'data-tm="zona:stroke"/></g>')


def cifra(x, y, size, sample, unit=None, us=None, ls=0, dx=None, extra="", tm="texto:valor", op=None):
    """Cifra alineada a la izquierda (tabular) y la unidad chica sobre la misma línea base."""
    o = f' fill-opacity="{op}"' if op else ""
    t = f'<tspan data-tm="{tm}">{sample}</tspan>'
    if unit is not None:
        t += (f'<tspan dx="{dx}" {UNI} font-size="{us}" letter-spacing="{ls}" data-tm="texto:unidad">{unit}</tspan>')
    return f'<text x="{x}" y="{y}" {NUM} font-size="{size}" fill="{BLANCO}"{o}{extra}>{t}</text>'


# --- filas: icono + cifra + unidad ---------------------------------------------------------------------------------
def fila(iid, icon, sample, maxs, unit, unit_max, size, ic, pad, *, acumulado=False, us_k=0.28):
    gap = round(size * 0.16)
    yb = pad + round(FIG * size)
    H = yb + pad + round(0.06 * size)
    xn = pad + ic + gap
    us = round(size * us_k)
    ls = round(us * 0.06, 1)
    dx = round(size * 0.07)
    W = math.ceil(xn + ancho(maxs, size, _NUM) + (dx + ancho(unit_max, us, _UNI, ls) if unit is not None else 0) + pad)
    iy = yb - FIG * size / 2 - ic / 2
    b = ['<g filter="url(#sombra)">']
    if iid == "fc":
        b.append(corazon(pad, iy, ic))
    elif acumulado:
        b.append(icono(icon, pad, iy, ic, f' data-tm="{ACTIVO}"'))
        b.append(icono("pausa", pad, iy, ic, f' data-tm="{PAUSA}"'))
    else:
        b.append(icono(icon, pad, iy, ic))
    if acumulado:
        b.append(cifra(xn, yb, size, sample, unit, us, ls, dx, extra=f' data-tm="{ACTIVO}"'))
        b.append(cifra(xn, yb, size, sample, unit, us, ls, dx, extra=f' data-tm="{PAUSA}"', op="0.6"))
    else:
        b.append(cifra(xn, yb, size, sample, unit, us, ls, dx))
    b.append("</g>")
    SIZE[iid] = (W, H)
    return svg(W, H, "\n".join(b))


# columna derecha: cifras grandes
BIG, BIC, BPAD = 200, 104, 44
W_["potencia"] = fila("potencia", "rayo", "245", "1888", "W", "W", BIG, BIC, BPAD)
W_["fc"] = fila("fc", "corazon", "148", "188", "LPM", "LPM", BIG, BIC, BPAD)
W_["velocidad"] = fila("velocidad", "velocimetro", "28", "188", "KM/H", "KM/H", BIG, BIC, BPAD)
W_["ritmo"] = fila("ritmo", "zapatilla", "5:12", "18:88", "/KM", "/KM", BIG, BIC, BPAD)
W_["cadencia"] = fila("cadencia", "cadencia", "88", "188", "RPM", "PPM", BIG, BIC, BPAD)
# arriba a la derecha: cronómetro y distancia, medianos
MED, MIC, MPAD = 128, 74, 40
W_["tiempo"] = fila("tiempo", "cronometro", "1:23:45", "18:88:88", None, None, MED, MIC, MPAD, acumulado=True)
W_["distancia"] = fila("distancia", "distancia", "12.34", "188.88", "KM", "KM", MED, MIC, MPAD, acumulado=True)
# arriba a la izquierda: hora y temperatura, chicas
SML, SIC, SPAD = 84, 58, 36
W_["hora"] = fila("hora", "reloj", "07:21", "88:88", None, None, SML, SIC, SPAD, acumulado=True)
W_["temperatura"] = fila("temperatura", "termometro", "22", "-18", "°C", "°C", SML, SIC, SPAD, us_k=0.5)


# --- ruta: línea blanca fina con brillo; el punto en el acento ------------------------------------------------------
def marcador(r=12, pausa=True):
    """Punto de posición: acento con aro blanco; en pausa (solo en los acumulados), un aro con dos barras."""
    punto = (f'<circle cx="0" cy="0" r="{r * 2.1:.0f}" fill="{ACENTO}" fill-opacity="0.28"/>'
             f'<circle cx="0" cy="0" r="{r}" fill="{ACENTO}" stroke="{BLANCO}" stroke-width="4"/>')
    if not pausa:
        return f'<g filter="url(#sombra-movil)">{punto}</g>'
    return (f'<g filter="url(#sombra-movil)"><g data-tm="{ACTIVO}">{punto}</g>'
            f'<g data-tm="{PAUSA}"><circle cx="0" cy="0" r="{r * 1.9:.0f}" fill="{SOMBRA}" fill-opacity="0.35" '
            f'stroke="{BLANCO}" stroke-width="4"/>'
            f'<path d="M-6,-9 V9 M6,-9 V9" stroke="{BLANCO}" stroke-width="5" stroke-linecap="round"/></g></g>')


def ruta():
    W = H = 600
    p = 44
    box = f'data-x="{p}" data-y="{p}" data-w="{W - 2 * p}" data-h="{H - 2 * p}"'
    b = [f'<g filter="url(#brillo)" fill="none" stroke-linejoin="round" stroke-linecap="round">',
         f'<path d="" stroke="{BLANCO}" stroke-opacity="0.5" stroke-width="4" data-tm="ruta:completa" {box}/>',
         f'<path d="" stroke="{BLANCO}" stroke-width="6" data-tm="ruta:hecha" {box}/></g>',
         f'<g data-tm="ruta:punto" {box}>{marcador()}</g>']
    SIZE["ruta"] = (W, H)
    return svg(W, H, "\n".join(b))


W_["ruta"] = ruta()


# --- pendiente: porcentaje grande sobre una cuña que se inclina ----------------------------------------------------
def pendiente():
    """Una cuña de terreno cuyo canto gira sobre su punto medio (el punto naranja: aquí vas) y, encima, el porcentaje
    grande. Plano es una franja; en subida el canto sube hacia la derecha y en bajada hacia la izquierda. A ±12 % o
    más llega a su tope (14°). Lo recorrido (a la izquierda del punto) va más claro, como en el perfil."""
    W, H = 900, 380
    p = 40
    size = 190
    xl, xr, yb = p, W - p, H - 30
    cx = (xl + xr) / 2
    h0 = 112                                   # grueso de la cuña en el punto medio
    cy = yb - h0
    base = cy - 48                             # línea base de la cifra, siempre por encima del canto
    amax = 14
    L = xr - xl
    defs = (f'<clipPath id="cuna"><rect x="{xl}" y="0" width="{L}" height="{yb - xl + p}"/></clipPath>'
            f'<linearGradient id="velo" gradientUnits="userSpaceOnUse" x1="0" y1="{cy - 40}" x2="0" y2="{yb}">'
            f'<stop offset="0" stop-color="{BLANCO}" stop-opacity="0.40"/>'
            f'<stop offset="1" stop-color="{BLANCO}" stop-opacity="0.07"/></linearGradient>'
            f'<linearGradient id="velo2" gradientUnits="userSpaceOnUse" x1="0" y1="{cy - 40}" x2="0" y2="{yb}">'
            f'<stop offset="0" stop-color="{BLANCO}" stop-opacity="0.20"/>'
            f'<stop offset="1" stop-color="{BLANCO}" stop-opacity="0.04"/></linearGradient>'
            # los extremos de la cuña se desvanecen: sin esquinas de caja
            f'<linearGradient id="lados" gradientUnits="userSpaceOnUse" x1="{xl}" y1="0" x2="{xr}" y2="0">'
            f'<stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset="0.22" stop-color="#fff"/>'
            f'<stop offset="0.78" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/>'
            f'</linearGradient><mask id="extremos" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}">'
            f'<rect x="0" y="0" width="{W}" height="{H}" fill="url(#lados)"/></mask>')
    giro = (f'data-tm="girar:valor" data-cx="{cx}" data-cy="{cy}" data-min="-12" data-max="12" '
            f'data-a0="{amax}" data-a1="-{amax}"')
    b = [f'<g mask="url(#extremos)"><g clip-path="url(#cuna)">',
         f'<g {giro}><rect x="{cx - 2 * L}" y="{cy}" width="{2 * L}" height="{L}" fill="url(#velo)"/>'
         f'<rect x="{cx}" y="{cy}" width="{2 * L}" height="{L}" fill="url(#velo2)"/></g>',
         f'<g filter="url(#halo)" stroke="{BLANCO}" stroke-linecap="round"><g {giro}>'
         f'<path d="M{cx - 2 * L},{cy} H{cx}" stroke-width="5"/>'
         f'<path d="M{cx},{cy} H{cx + 2 * L}" stroke-width="3" stroke-opacity="0.6"/></g></g></g></g>',
         f'<g transform="translate({cx} {cy})">{marcador(10, pausa=False)}</g>']
    xt = cx + 170                              # el «%» acaba aquí; la cifra crece a la izquierda
    b.append(f'<g filter="url(#sombra)"><text x="{xt}" y="{base}" {NUM} font-size="{size}" fill="{BLANCO}" '
             f'text-anchor="end"><tspan data-tm="texto:valor">+7</tspan>'
             f'<tspan dx="6" font-size="{round(size * 0.58)}" data-tm="texto:unidad">%</tspan></text></g>')
    # el canto, en su tope, no debe tocar la cifra
    if cy - (xt - cx) * math.tan(math.radians(amax)) < base + 4:
        WARN.append("pendiente: el canto a 14° toca la cifra")
    left = xt - ancho("%", round(size * 0.58), _NUM) - 6 - ancho("-18", size, _NUM)
    if left < p:
        WARN.append(f"pendiente: «-18%» empieza en x={left:.0f}")
    SIZE["pendiente"] = (W, H)
    return svg(W, H, "\n".join(b), defs)


W_["pendiente"] = pendiente()


# --- altitud: franja del perfil a todo lo ancho del pie del cuadro -------------------------------------------------
def altitud():
    W, H = 3840, 340
    x0, x1 = 150, 3690           # el perfil entra 150 px para que la cota del punto no se corte en los extremos
    py, ph = 128, H - 128
    box = f'data-x="{x0}" data-y="{py}" data-w="{x1 - x0}" data-h="{ph}"'
    defs = (f'<linearGradient id="vel" gradientUnits="userSpaceOnUse" x1="0" y1="{py}" x2="0" y2="{H}">'
            f'<stop offset="0" stop-color="{BLANCO}" stop-opacity="0.26"/>'
            f'<stop offset="1" stop-color="{BLANCO}" stop-opacity="0.07"/></linearGradient>'
            f'<linearGradient id="hecho" gradientUnits="userSpaceOnUse" x1="0" y1="{py}" x2="0" y2="{H}">'
            f'<stop offset="0" stop-color="{BLANCO}" stop-opacity="0.50"/>'
            f'<stop offset="1" stop-color="{BLANCO}" stop-opacity="0.16"/></linearGradient>'
            f'<linearGradient id="borde" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{W}" y2="0">'
            f'<stop offset="{x0 / W:.4f}" stop-color="#fff" stop-opacity="0"/>'
            f'<stop offset="{(x0 + 320) / W:.4f}" stop-color="#fff"/><stop offset="{(x1 - 320) / W:.4f}" stop-color="#fff"/>'
            f'<stop offset="{x1 / W:.4f}" stop-color="#fff" stop-opacity="0"/>'
            f'</linearGradient>'
            f'<mask id="desvanece" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}">'
            f'<rect x="0" y="0" width="{W}" height="{H}" fill="url(#borde)"/></mask>')
    b = [f'<g mask="url(#desvanece)">',
         f'<path d="" fill="url(#vel)" data-tm="perfil:completo" data-relleno="1" {box}/>',
         f'<path d="" fill="url(#hecho)" data-tm="perfil:hecho" data-relleno="1" {box}/>',
         f'<g filter="url(#halo)" fill="none" stroke-linejoin="round" stroke-linecap="round">',
         f'<path d="" stroke="{BLANCO}" stroke-opacity="0.6" stroke-width="3" data-tm="perfil:completo" {box}/>',
         f'<path d="" stroke="{BLANCO}" stroke-width="5" data-tm="perfil:hecho" {box}/></g></g>']
    size, us = 64, 30
    b.append(f'<g data-tm="perfil:punto" {box}>'
             f'<path d="M0,0 V{H}" stroke="{BLANCO}" stroke-opacity="0.7" stroke-width="2"/>'
             f'{marcador(11)}'
             f'<g filter="url(#sombra-movil)"><text x="0" y="-40" {NUM} font-size="{size}" fill="{BLANCO}" '
             f'text-anchor="middle"><tspan data-tm="texto:valor">2,295</tspan>'
             f'<tspan dx="5" {UNI} font-size="{us}" letter-spacing="2" data-tm="texto:unidad">M</tspan></text></g></g>')
    SIZE["altitud"] = (W, H)
    return svg(W, H, "\n".join(b), defs, movil=(-220, -170, 440, 230), halo=(x0 - 20, py - 24, x1 - x0 + 40, H - py + 24))


W_["altitud"] = altitud()


for iid, body in W_.items():
    with open(os.path.join(OUT, "widgets", f"{iid}.svg"), "w") as f:
        f.write(body)

# --- disposición: esquina superior izquierda en px de 3840×2160 ----------------------------------------------------
# el contenido visible queda a 120 px de los lados y a 96 de arriba (cada widget trae su margen para la sombra)
MX, MY = 120, 96
px = {}
px["hora"] = (MX - SPAD, MY - SPAD)
px["temperatura"] = (px["hora"][0] + SIZE["hora"][0] + 8, MY - SPAD)
px["ruta"] = (MX - 44, px["hora"][1] + SIZE["hora"][1] + 24)
# columna derecha: cronómetro y distancia (medianos) arriba, la pila grande en medio; iconos en una misma columna
pila = ["potencia", "fc", "velocidad", "cadencia"]
xs = 3840 - (MX - BPAD) - max(SIZE[k][0] for k in pila + ["ritmo"])
xm = xs + BPAD + (BIC - MIC) // 2 - MPAD                # centra los iconos medianos sobre los grandes
px["tiempo"] = (xm, MY - MPAD)
px["distancia"] = (xm, px["tiempo"][1] + SIZE["tiempo"][1] + 4)
px["altitud"] = (0, 2160 - SIZE["altitud"][1])
px["pendiente"] = (MX - 40, px["altitud"][1] - 8 - SIZE["pendiente"][1])
paso = SIZE["fc"][1] + 8
top = px["distancia"][1] + SIZE["distancia"][1]
y0 = round((top + px["altitud"][1]) / 2 - (paso * 4 - 8) / 2)
for n, k in enumerate(pila):
    px[k] = (xs, y0 + n * paso)
px["ritmo"] = px["velocidad"]

boxes = {k: (x, y, x + SIZE[k][0], y + SIZE[k][1]) for k, (x, y) in px.items()}
for a in boxes:
    ax0, ay0, ax1, ay1 = boxes[a]
    if ax0 < 0 or ay0 < 0 or ax1 > 3840 or ay1 > 2160:
        WARN.append(f"disposición: {a} se sale del lienzo {boxes[a]}")
    for c in boxes:
        if a < c and {a, c} != {"velocidad", "ritmo"}:
            bx0, by0, bx1, by1 = boxes[c]
            if ax0 < bx1 and bx0 < ax1 and ay0 < by1 and by0 < ay1:
                WARN.append(f"disposición: {a} y {c} se enciman")

tema = {
    "nombre": "Cumbre",
    "descripcion": ("Overlays modernos sin paneles, en blanco puro sobre el video: iconos de línea, cifras grandes "
                    "condensadas con la unidad chica, ruta con brillo suave, perfil de altitud a todo lo ancho del "
                    "pie y la pendiente sobre una cuña. Un acento naranja marca la posición."),
    "autor": "frai",
    "version": 1,
    "lienzo": {"ancho": 3840, "alto": 2160},
    "colores_zonas": ["#dfe3e8", "#8fd0ff", "#6fe0a0", "#ffe066", "#ffa64d", "#ff5a2c"],
    "etiquetas": {"velocidad": "VELOCIDAD", "ritmo": "RITMO", "fc": "PULSO", "cadencia": "CADENCIA",
                  "potencia": "POTENCIA", "pendiente": "PENDIENTE", "altitud": "ALTITUD", "distancia": "DISTANCIA",
                  "ruta": "RUTA", "tiempo": "TIEMPO", "hora": "HORA", "temperatura": "TEMPERATURA"},
    "unidades": {"velocidad": "KM/H", "ritmo": "/KM", "fc": "LPM", "cadencia": "RPM", "potencia": "W",
                 "pendiente": "%", "altitud": "M", "distancia": "KM", "temperatura": "°C"},
    "disposicion": {k: {"x": round(x / 3840, 4), "y": round(y / 2160, 4)} for k, (x, y) in px.items()},
    "en_pausa": "ocultar",
}
assert len(tema["descripcion"]) <= 280, len(tema["descripcion"])
with open(os.path.join(OUT, "tema.json"), "w") as f:
    json.dump(tema, f, ensure_ascii=False, indent=2)
    f.write("\n")
for w in WARN:
    print("aviso:", w)
print("ok", sorted(W_), {k: SIZE[k] for k in sorted(SIZE)})
