"""Genera el tema «taller» (Taller): medidores flotantes, sin paneles, en azul noche, naranja quemado y menta.

Tipos de widget: numérico (ícono de línea naranja + cifra grande + unidad chica), anillo (velocidad y ritmo), barra
de segmentos (potencia), cuarto de arco en la esquina (cadencia), cuña (pendiente), perfil (altitud) y ruta. Nada va
sobre una placa: todo flota sobre el video y se lee por un contorno negro de ~3 px más una sombra corta hacia abajo
(FilmCraft mezcla en luz lineal, así que una sombra ancha y tenue se vería lavada: el contorno va al 0.92).

Cifras en Ubuntu Sans condensada, peso 800 (fuente variable: librsvg respeta `font-stretch="condensed"`). Las cifras
miden todas 0.42 em, así que una cifra alineada a la derecha o un cronómetro alineado a la izquierda no bailan.

Uso: python3 gen_taller.py <carpeta_salida>
"""
import json
import math
import os
import sys

OUT = sys.argv[1]
os.makedirs(os.path.join(OUT, "widgets"), exist_ok=True)

F = "Ubuntu Sans"
NAVY = "#03111a"         # tinta de las placas de zona y de pausa
TRACK, TRACK_OP = "#0d2633", 0.78   # canal de anillos y segmentos apagados
ORANGE = "#e0652c"       # naranja quemado
MINT = "#c8f1f0"         # menta hielo (rótulos y unidades)
WHITE = "#ffffff"
GREY = "#b6bdc1"         # perfil hecho
GREY_D = "#2a3942"       # perfil por hacer
ROUTE_D = "#8d9ca4"      # ruta por hacer
PAD = 20                 # del dibujo al borde del SVG (deja sitio al contorno y la sombra)

LABELS = {"velocidad": "VELOCIDAD", "ritmo": "RITMO", "fc": "PULSO", "cadencia": "CADENCIA", "potencia": "POTENCIA",
          "pendiente": "PENDIENTE", "altitud": "ALTITUD", "distancia": "DISTANCIA", "ruta": "RUTA",
          "tiempo": "TIEMPO", "hora": "HORA", "temperatura": "TEMPERATURA"}
UNITS = {"velocidad": "KM/H", "ritmo": "MIN/KM", "fc": "LPM", "cadencia": "RPM", "potencia": "W", "pendiente": "%",
         "altitud": "M", "distancia": "KM", "temperatura": "°C"}

# avance de cada carácter en em, medido con librsvg en fry (Ubuntu Sans, condensada) el 2026-12-03
ADV = {
    800: {"0": .42, ":": .254, ",": .254, ".": .254, "-": .273, "+": .42, "%": .692, "°": .307, "/": .326, " ": .154,
          "A": .541, "B": .544, "C": .469, "D": .592, "E": .491, "F": .451, "G": .555, "H": .598, "I": .298, "J": .407,
          "K": .545, "L": .455, "M": .739, "N": .607, "O": .618, "P": .519, "Q": .618, "R": .544, "S": .431, "T": .482,
          "U": .57, "V": .544, "W": .746, "X": .513, "Y": .525, "Z": .467, "Á": .541, "É": .491, "Í": .298, "Ó": .618,
          "Ú": .57, "Ñ": .607},
    700: {"0": .42, ":": .243, ",": .243, ".": .243, "-": .265, "+": .42, "%": .683, "°": .299, "/": .31, " ": .154,
          "A": .532, "B": .536, "C": .465, "D": .586, "E": .48, "F": .441, "G": .547, "H": .59, "I": .284, "J": .399,
          "K": .53, "L": .444, "M": .734, "N": .6, "O": .611, "P": .508, "Q": .611, "R": .533, "S": .421, "T": .471,
          "U": .562, "V": .533, "W": .744, "X": .498, "Y": .507, "Z": .456, "Á": .532, "É": .48, "Í": .284, "Ó": .611,
          "Ú": .562, "Ñ": .6},
}
DIGIT = 0.42     # avance de una cifra (todas iguales)
CAP = 0.71       # alto de cifras y mayúsculas sobre la línea base


def adv(s, size, w=800, ls=0):
    t = ADV[w]
    return sum(t.get("0" if c.isdigit() else c, 0.55) for c in s) * size + ls * max(len(s) - 1, 0)


def T(x, y, s, size, fill=WHITE, anchor="start", tm=None, w=800, ls=0, extra=""):
    a = f' text-anchor="{anchor}"' if anchor != "start" else ""
    sp = f' letter-spacing="{ls}"' if ls else ""
    t = f' data-tm="{tm}"' if tm else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{F}" font-size="{size}" font-weight="{w}" '
            f'font-stretch="condensed" fill="{fill}"{a}{sp}{t}{extra}>{s}</text>')


def pt(cx, cy, r, a):
    rad = math.radians(a)
    return cx + r * math.sin(rad), cy - r * math.cos(rad)


def arc(cx, cy, r, a0, a1):
    x0, y0 = pt(cx, cy, r, a0)
    x1, y1 = pt(cx, cy, r, a1)
    large = 1 if abs(a1 - a0) > 180 else 0
    sweep = 1 if a1 >= a0 else 0
    return f"M{x0:.1f},{y0:.1f} A{r:.1f},{r:.1f} 0 {large} {sweep} {x1:.1f},{y1:.1f}"


def ticks(cx, cy, a0, a1, n, r0, r1, every=None, only=None):
    d = []
    for k in range(n + 1):
        if every and k % every == 0 and only != "major":
            continue
        if only == "major" and k % every:
            continue
        a = a0 + (a1 - a0) * k / n
        x0, y0 = pt(cx, cy, r0, a)
        x1, y1 = pt(cx, cy, r1, a)
        d.append(f"M{x0:.1f},{y0:.1f} L{x1:.1f},{y1:.1f}")
    return " ".join(d)


# --- íconos de línea (caja de 100 × 100) ---------------------------------------------------------------------------
def _cadence_icon():
    c, r = 50, 33
    d = arc(c, c, r, 40, 320)
    ex, ey = pt(c, c, r, 320)
    tx, ty = math.cos(math.radians(320)), math.sin(math.radians(320))   # tangente en sentido horario
    head = []
    for s in (-1, 1):
        ang = math.atan2(-ty, -tx) + s * math.radians(38)
        head.append(f"M{ex:.1f},{ey:.1f} L{ex + 17 * math.cos(ang):.1f},{ey + 17 * math.sin(ang):.1f}")
    return f'<path d="{d} {" ".join(head)}"/><circle cx="50" cy="50" r="4"/>'


ICONS = {
    "fc": '<path d="M50,88 C30,74 6,56 6,34 C6,19 17,9 30,9 C39,9 46,14 50,22 C54,14 61,9 70,9 C83,9 94,19 94,34 '
          'C94,56 70,74 50,88 Z"/>',
    "potencia": '<path d="M57,5 L18,57 H47 L41,95 L82,41 H53 Z"/>',
    "velocidad": f'<path d="{arc(50, 58, 40, -125, 125)}"/><path d="M50,58 L71,37"/><circle cx="50" cy="58" r="4"/>',
    "tiempo": '<circle cx="50" cy="58" r="35"/><path d="M50,23 V11 M38,8 H62 M77,33 L84,26 M50,58 L50,37"/>'
              '<circle cx="50" cy="58" r="3"/>',
    "distancia": '<path d="M24,94 V7"/><path d="M24,10 H82 L70,29 L82,48 H24"/>',
    "altitud": '<path d="M4,88 L37,28 L54,58 L66,42 L96,88 Z"/><path d="M27,46 L34,53 L41,46"/>',
    "cadencia": _cadence_icon(),
    "pendiente": '<path d="M6,86 H94 V22 Z"/><path d="M30,86 A24,24 0 0 0 28,72"/>',
    "ruta": '<path d="M50,94 C36,76 18,58 18,38 A32,32 0 0 1 82,38 C82,58 64,76 50,94 Z"/><circle cx="50" cy="38" r="11"/>',
    "temperatura": '<path d="M40,62 V18 A10,10 0 0 1 60,18 V62 A20,20 0 1 1 40,62 Z"/>',
}


def icon(name, x, y, size, color=ORANGE, sw=8, attrs="", inner=""):
    k = size / 100
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({k:.4f})" fill="none" stroke="{color}" stroke-width="{sw}" '
            f'stroke-linecap="round" stroke-linejoin="round"{(" " + attrs) if attrs else ""}>{ICONS[name]}{inner}</g>')


def clock_icon(x, y, size):
    """Reloj de línea cuyas manecillas marcan la hora del cuadro (girar con la hora del día en segundos)."""
    k = size / 100
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({k:.4f})" fill="none" stroke="{ORANGE}" stroke-width="8" '
            f'stroke-linecap="round" stroke-linejoin="round">'
            f'<circle cx="50" cy="50" r="42"/>'
            f'<path d="M50,13 V19 M87,50 H81 M50,87 V81 M13,50 H19" stroke-width="6"/>'
            f'<path d="M50,50 V27" stroke-width="9" data-tm="girar:valor" data-cx="50" data-cy="50" '
            f'data-min="0" data-max="86400" data-a0="0" data-a1="720"/>'
            f'<path d="M50,50 V17" stroke-width="6" data-tm="girar:valor" data-cx="50" data-cy="50" '
            f'data-min="0" data-max="86400" data-a0="0" data-a1="8640"/>'
            f'<circle cx="50" cy="50" r="3"/></g>')


def thermo_icon(x, y, size):
    """Termómetro de línea; la columna sube con la temperatura (−5 a 40 °C)."""
    k = size / 100
    mercury = (f'<rect x="46" y="20" width="8" height="54" rx="4" fill="{MINT}" stroke="none" data-tm="barra:valor" '
               f'data-eje="y" data-largo="54" data-min="-5" data-max="40"/>'
               f'<circle cx="50" cy="78" r="11" fill="{MINT}" stroke="none"/>')
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({k:.4f})">{mercury}'
            f'<g fill="none" stroke="{ORANGE}" stroke-width="8" stroke-linecap="round" stroke-linejoin="round">'
            f'{ICONS["temperatura"]}</g></g>')


# --- piezas comunes ----------------------------------------------------------------------------------------------------
LBL = 34          # rótulos
LBL_LS = 4
HEAD_Y = 56       # línea base de la fila de rótulos


def label(x, y, text="", tm="texto:etiqueta", icon_name=None, estado=None, size=LBL):
    o = []
    tx = x
    if icon_name:
        isz = size * 1.25
        o.append(icon(icon_name, x, y - CAP * size / 2 - isz / 2, isz, sw=9))
        tx = x + isz + 10
    o.append(T(tx, y, text, size, fill=MINT, tm=tm, w=700, ls=LBL_LS))
    g = "".join(o)
    return f'<g data-tm="estado:{estado}">{g}</g>' if estado else g


def pill(x, y, text, fill, estado, size=30, pause_icon=False):
    """Placa redonda centrada en la altura de las mayúsculas de un rótulo con línea base y."""
    h = 48
    top = y - CAP * LBL / 2 - h / 2
    iw = 22 if pause_icon else 0
    w = 18 + iw + (10 if pause_icon else 0) + adv(text, size, 800, 3) + 18
    o = [f'<g data-tm="estado:{estado}">',
         f'<rect x="{x:.1f}" y="{top:.1f}" width="{w:.1f}" height="{h}" rx="{h / 2}" fill="{fill}"/>']
    tx = x + 18
    if pause_icon:
        o.append(f'<path d="M{tx:.1f},{top + 14:.1f} h7 v20 h-7 z M{tx + 13:.1f},{top + 14:.1f} h7 v20 h-7 z" fill="{NAVY}"/>')
        tx += iw + 10
    o.append(T(tx, top + h / 2 + CAP * size / 2, text, size, fill=NAVY, ls=3))
    o.append("</g>")
    return "".join(o), w


def pause_head(x, y, iid, icon_name=None, fin=None):
    """Rótulo del instrumento; en pausa lo reemplaza una placa naranja «PAUSA» (y en fin, otra menta, si se pide)."""
    states = "activo,sindatos" if fin else "activo,sindatos,fin"
    o = [label(x, y, LABELS[iid], icon_name=icon_name, estado=states)]
    p, _ = pill(x, y, "PAUSA", ORANGE, "pausa", pause_icon=True)
    o.append(p)
    if fin:
        p, _ = pill(x, y, fin, MINT, "fin")
        o.append(p)
    return "".join(o)


def pairs(x, y, items, size=LBL, anchor="end"):
    """«MÁX 172» (o varios pares) en un solo <text> alineado a la derecha. Son constantes de la actividad (máximo,
    mínimo, total), así que no cambian de ancho durante el video y se pueden alinear al borde."""
    o = [f'<text x="{x:.1f}" y="{y:.1f}" font-family="{F}" font-size="{size}" font-stretch="condensed" '
         f'text-anchor="{anchor}">']
    for k, (head, tm, sample) in enumerate(items):
        dx = ' dx="30"' if k else ""
        o.append(f'<tspan font-weight="700" fill="{MINT}" letter-spacing="2"{dx}>{head}</tspan>')
        o.append(f'<tspan dx="10" font-weight="800" fill="{WHITE}" data-tm="{tm}">{sample}</tspan>')
    o.append("</text>")
    return "".join(o)


def shadow_defs(W, H):
    """Contorno y sombra con cuatro primitivas (librsvg cobra cada primitiva sobre toda la región del filtro: con
    feMorphology + floods + composites el perfil costaba 240 ms por cuadro; así, unos 70). La alfa de la figura,
    desenfocada 2.2 px y subida con una tabla, da un contorno negro de ~3 px al 0.92; la misma, bajada 5 px y al 0.62,
    da la sombra. SourceAlpha ya es negra, así que no hace falta feFlood."""
    return (f'<filter id="contorno" filterUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}" '
            f'color-interpolation-filters="sRGB">'
            f'<feGaussianBlur in="SourceAlpha" stdDeviation="2.2" result="b"/>'
            f'<feComponentTransfer in="b" result="linea"><feFuncA type="table" tableValues="0 0.92 0.92 0.92 0.92 0.92"/>'
            f'</feComponentTransfer>'
            f'<feOffset in="b" dx="0" dy="5" result="bajo"/>'
            f'<feComponentTransfer in="bajo" result="caida"><feFuncA type="table" tableValues="0 0.62 0.62 0.62"/>'
            f'</feComponentTransfer>'
            f'<feMerge><feMergeNode in="caida"/><feMergeNode in="linea"/><feMergeNode in="SourceGraphic"/></feMerge>'
            f'</filter>')


SIZES, FILES, CHECKS = {}, {}, []


def write(iid, W, H, defs, body):
    W, H = int(math.ceil(W)), int(math.ceil(H))
    SIZES[iid] = (W, H)
    FILES[iid] = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">\n'
                  f'<defs>\n{shadow_defs(W, H)}\n{defs}\n</defs>\n<g filter="url(#contorno)">\n'
                  + "\n".join(body) + "\n</g>\n</svg>\n")


def fits(iid, what, left, right, lo, hi):
    if left < lo - 0.5 or right > hi + 0.5:
        CHECKS.append(f"{iid}: {what} se sale ({left:.0f}–{right:.0f} fuera de {lo:.0f}–{hi:.0f})")


# --- numéricos: fc, distancia, tiempo, hora, temperatura --------------------------------------------------------------
def fc():
    N, IC = 200, 128
    top = HEAD_Y + 26
    yb = top + CAP * N
    ix, iy = PAD, top + CAP * N / 2 - IC / 2
    xr = ix + IC + 34 + 3 * DIGIT * N
    ux = xr + 18
    zw = adv("Z5", 34) + 36
    W = ux + max(adv("LPM", 54, 700, 2), zw) + PAD
    H = yb + PAD + 14
    b = [label(PAD, HEAD_Y, LABELS["fc"])]
    b.append(pairs(W - PAD, HEAD_Y, [("MÁX", "texto:max", "172")]))
    b.append(icon("fc", ix, iy, IC, sw=8, attrs='data-tm="zona:stroke"'))
    b.append(T(xr, yb, "148", N, anchor="end", tm="texto:valor"))
    b.append(f'<rect x="{ux:.1f}" y="{top + 4:.1f}" width="{zw:.1f}" height="50" rx="25" fill="{ORANGE}" data-tm="zona:fill"/>')
    b.append(T(ux + zw / 2, top + 29 + CAP * 34 / 2, "Z3", 34, fill=NAVY, anchor="middle", tm="texto:zona"))
    b.append(T(ux, yb, UNITS["fc"], 54, fill=MINT, tm="texto:unidad", w=700, ls=2))
    fits("fc", "cifra", xr - 3 * DIGIT * N, xr, ix + IC + 20, W)
    write("fc", W, H, [], b)


def chain(x, y, parts):
    """Un <text> alineado a la izquierda con varios <tspan> seguidos (cifra, decimales, unidad): cada parte empieza
    donde acaba la anterior. Las cifras miden igual, así que solo se recorre al cambiar el número de cifras."""
    o = [f'<text x="{x:.1f}" y="{y:.1f}" font-family="{F}" font-stretch="condensed">']
    for text, size, fill, tm, w, dx, ls in parts:
        d = f' dx="{dx}"' if dx else ""
        sp = f' letter-spacing="{ls}"' if ls else ""
        o.append(f'<tspan font-size="{size}" font-weight="{w}" fill="{fill}" data-tm="{tm}"{d}{sp}>{text}</tspan>')
    o.append("</text>")
    return "".join(o)


def distancia():
    N, IC = 200, 128
    top = HEAD_Y + 26
    yb = top + CAP * N
    ix, iy = PAD, top + CAP * N / 2 - IC / 2
    x0 = ix + IC + 30
    dsz = 120
    W = x0 + adv("000", N) + adv(".00", dsz) + 14 + adv("KM", 54, 700, 2) + PAD
    by = yb + 30
    H = by + 10 + PAD + 8
    b = [pause_head(PAD, HEAD_Y, "distancia")]
    b.append(pairs(W - PAD, HEAD_Y, [("TOTAL", "texto:total", "37.13")]))
    b.append(icon("distancia", ix, iy, IC))
    b.append(chain(x0, yb, [("12", N, WHITE, "texto:entero", 800, 0, 0), (".34", dsz, WHITE, "texto:decimal", 800, 0, 0),
                            (UNITS["distancia"], 54, MINT, "texto:unidad", 700, 14, 2)]))
    L = W - 2 * PAD
    b.append(f'<rect x="{PAD}" y="{by}" width="{L:.1f}" height="10" rx="5" fill="{TRACK}" fill-opacity="{TRACK_OP}"/>')
    b.append(f'<rect x="{PAD}" y="{by}" width="{L:.1f}" height="10" rx="5" fill="{WHITE}" data-tm="barra:valor" '
             f'data-largo="{L:.1f}"/>')
    write("distancia", W, H, [], b)


def tiempo():
    N, IC = 200, 128
    top = HEAD_Y + 26
    yb = top + CAP * N
    ix, iy = PAD, top + CAP * N / 2 - IC / 2
    x0 = ix + IC + 34
    W = x0 + adv("00:00:00", N) + PAD
    H = yb + PAD + 14
    b = [pause_head(PAD, HEAD_Y, "tiempo", fin="FINAL")]
    b.append(f'<g data-tm="estado:activo,sindatos">{pairs(W - PAD, HEAD_Y, [("TOTAL", "texto:total", "57:58")])}</g>')
    b.append(icon("tiempo", ix, iy, IC))
    b.append(T(x0, yb, "1:23:45", N, tm="texto:valor; estado:activo,sindatos,fin"))
    b.append(T(x0, yb, "1:23:45", N, fill=ORANGE, tm="texto:valor; estado:pausa"))
    write("tiempo", W, H, [], b)


def hora():
    N, IC = 150, 104
    top = HEAD_Y + 26
    yb = top + CAP * N
    ix, iy = PAD, top + CAP * N / 2 - IC / 2
    x0 = ix + IC + 28
    W = x0 + adv("00:00", N) + PAD
    H = yb + PAD + 14
    b = [pause_head(PAD, HEAD_Y, "hora")]
    b.append(clock_icon(ix, iy, IC))
    b.append(T(x0, yb, "18:42", N, tm="texto:valor"))
    write("hora", W, H, [], b)


def temperatura():
    N, IC = 150, 104
    top = HEAD_Y + 26
    yb = top + CAP * N
    ix, iy = PAD, top + CAP * N / 2 - IC / 2
    # alineada a la derecha: la temperatura puede ir y venir entre 9 y 10 (o cruzar el cero) sin que se recorran
    # las cifras; se reserva «-00» para el frío de verdad
    xr = ix + IC + 24 + adv("-00", N)
    ux = xr + 10
    W = max(ux + adv("°C", 54, 700, 2), PAD + adv(LABELS["temperatura"], LBL, 700, LBL_LS)) + PAD
    H = yb + PAD + 14
    b = [label(PAD, HEAD_Y, LABELS["temperatura"])]
    b.append(thermo_icon(ix, iy, IC))
    b.append(T(xr, yb, "23", N, anchor="end", tm="texto:valor"))
    b.append(T(ux, yb, UNITS["temperatura"], 54, fill=MINT, tm="texto:unidad", w=700, ls=2))
    write("temperatura", W, H, [], b)


# --- anillo: velocidad y ritmo -----------------------------------------------------------------------------------------
def ring(iid, N, sample, typical, lim=""):
    R, SW = 196, 40
    c = PAD + 254
    a0, a1 = -135, 135
    W = 2 * c
    b = []
    b.append(f'<path d="{arc(c, c, R, a0, a1)}" fill="none" stroke="{TRACK}" stroke-opacity="{TRACK_OP}" '
             f'stroke-width="{SW}" stroke-linecap="round"/>')
    r0 = R + SW / 2 + 9
    b.append(f'<path d="{ticks(c, c, a0, a1, 24, r0, r0 + 12, every=6)}" stroke="{WHITE}" stroke-opacity="0.7" stroke-width="3"/>')
    b.append(f'<path d="{ticks(c, c, a0, a1, 24, r0, r0 + 22, every=6, only="major")}" stroke="{WHITE}" stroke-width="5"/>')
    b.append(f'<path d="" fill="none" stroke="{WHITE}" stroke-width="{SW}" stroke-linecap="round" data-tm="arco:valor" '
             f'data-cx="{c}" data-cy="{c}" data-r="{R}" data-a0="{a0}" data-a1="{a1}"{lim}/>')
    b.append(f'<g data-tm="girar:valor" data-cx="{c}" data-cy="{c}" data-a0="{a0}" data-a1="{a1}"{lim}>'
             f'<rect x="{c - 4.5}" y="{c - R - SW / 2 - 9}" width="9" height="{SW + 18}" rx="3" fill="{ORANGE}"/></g>')
    b.append(T(c, c - 108, LABELS[iid], 30, fill=MINT, anchor="middle", tm="texto:etiqueta", w=700, ls=4))
    yv = c + CAP * N / 2
    # alineada a la derecha en un punto fijo (el valor típico queda centrado): las cifras no se recorren
    xr = c + adv(typical, N) / 2
    b.append(T(xr, yv, sample, N, fill=ORANGE, anchor="end", tm="texto:valor"))
    b.append(T(c, yv + 52, UNITS[iid], 40, fill=MINT, anchor="middle", tm="texto:unidad", w=700, ls=3))
    ex, ey = pt(c, c, R, a1)
    ys = ey + SW / 2 + 44
    b.append(T(c - (ex - c), ys, "0", 30, fill=MINT, anchor="middle", tm="texto:escala_min", w=700))
    b.append(T(ex, ys, "60", 30, fill=MINT, anchor="middle", tm="texto:escala_max", w=700))
    if iid == "velocidad":
        b.append(pairs(c, ey + 30, [("MÁX", "texto:max", "54")], size=30, anchor="middle"))
    else:
        # flecha: más rápido hacia la derecha
        b.append(f'<path d="M{c - 34},{ey + 18} H{c + 30} M{c + 16},{ey + 6} L{c + 32},{ey + 18} L{c + 16},{ey + 30}" '
                 f'fill="none" stroke="{MINT}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>')
    H = ys + 12 + PAD
    inner = R - SW / 2
    half = math.sqrt(inner ** 2 - (CAP * N / 2) ** 2)
    longest = "000" if iid == "velocidad" else "00:00"     # 100 km/h o un ritmo de 10:00 o más
    fits(iid, "cifra", xr - adv(longest, N), xr, c - half, c + half)
    write(iid, W, H, [], b)


# --- cuarto de arco en la esquina: cadencia ----------------------------------------------------------------------------
def cadencia():
    R, SW = 290, 36
    ro = R + SW / 2
    cx = cy = PAD + ro + 34 + 4
    a0, a1 = -90, 0
    b = []
    b.append(f'<path d="{arc(cx, cy, R, a0, a1)}" fill="none" stroke="{TRACK}" stroke-opacity="{TRACK_OP}" '
             f'stroke-width="{SW}" stroke-linecap="round"/>')
    r0 = ro + 9
    b.append(f'<path d="{ticks(cx, cy, a0, a1, 16, r0, r0 + 12, every=4)}" stroke="{WHITE}" stroke-opacity="0.7" stroke-width="3"/>')
    b.append(f'<path d="{ticks(cx, cy, a0, a1, 16, r0, r0 + 22, every=4, only="major")}" stroke="{WHITE}" stroke-width="5"/>')
    b.append(f'<path d="" fill="none" stroke="{WHITE}" stroke-width="{SW}" stroke-linecap="round" data-tm="arco:valor" '
             f'data-cx="{cx}" data-cy="{cy}" data-r="{R}" data-a0="{a0}" data-a1="{a1}"/>')
    b.append(f'<g data-tm="girar:valor" data-cx="{cx}" data-cy="{cy}" data-a0="{a0}" data-a1="{a1}">'
             f'<rect x="{cx - 4.5}" y="{cy - ro - 9}" width="9" height="{SW + 18}" rx="3" fill="{ORANGE}"/></g>')
    N = 160
    xr = cx + SW / 2
    yv = cy - 16
    b.append(T(xr, yv, "172", N, fill=ORANGE, anchor="end", tm="texto:valor"))
    yl = cy + 56
    b.append(T(xr, yl, UNITS["cadencia"], 40, fill=MINT, anchor="end", tm="texto:unidad", w=700, ls=3))
    b.append(label(cx - ro, yl, LABELS["cadencia"], icon_name="cadencia"))
    W = xr + PAD + 6
    H = yl + 12 + PAD
    far = math.hypot(adv("000", N), CAP * N + 16)
    if far > R - SW / 2 - 10:
        CHECKS.append(f"cadencia: la cifra toca el arco ({far:.0f} > {R - SW / 2 - 10})")
    write("cadencia", W, H, [], b)


# --- barra de segmentos: potencia --------------------------------------------------------------------------------------
def potencia():
    W = 820
    N = 170
    yb = PAD + 10 + CAP * N
    ux = W - PAD - adv("W", 56, 700)
    xr = ux - 12
    sw, gap, h = 10, 7, 54
    L0 = W - 2 * PAD
    n = int((L0 + gap) // (sw + gap))
    L = n * (sw + gap) - gap
    x0 = PAD + (L0 - L) / 2
    by = yb + 30
    segs = "".join(f"M{x0 + k * (sw + gap):.1f},{by}h{sw}v{h}h{-sw}z" for k in range(n))
    defs = f'<clipPath id="segmentos"><path d="{segs}"/></clipPath>'
    b = [label(PAD, yb, LABELS["potencia"], icon_name="potencia")]
    b.append(T(xr, yb, "236", N, fill=ORANGE, anchor="end", tm="texto:valor"))
    b.append(T(ux, yb, UNITS["potencia"], 56, fill=MINT, tm="texto:unidad", w=700))
    b.append(f'<path d="{segs}" fill="{TRACK}" fill-opacity="{TRACK_OP}"/>')
    b.append(f'<g clip-path="url(#segmentos)"><rect x="{x0:.1f}" y="{by}" width="{L}" height="{h}" fill="{WHITE}" '
             f'data-tm="barra:valor" data-largo="{L}"/></g>')
    ys = by + h + 40
    b.append(T(x0, ys, "0", 30, fill=MINT, tm="texto:escala_min", w=700))
    b.append(T(x0 + L / 2, ys, "150", 30, fill=MINT, anchor="middle", tm="texto:escala_50", w=700))
    b.append(T(x0 + L, ys, "300", 30, fill=MINT, anchor="end", tm="texto:escala_max", w=700))
    H = ys + 10 + PAD
    fits("potencia", "cifra", xr - adv("0000", N), xr, PAD + adv(LABELS["potencia"], LBL, 700, LBL_LS) + 60, W)
    write("potencia", W, H, [defs], b)


# --- cuña: pendiente ---------------------------------------------------------------------------------------------------
def pendiente():
    R = 220
    G = 15                       # ±15 % llena la cuña (±30°, 2° por cada 1 %)
    A = 30
    top_ext = (R + 26) * math.sin(math.radians(A))
    px = PAD + 12
    py = HEAD_Y + 30 + top_ext
    up0, dn0 = 90 - A, 90 + A
    x1, y1 = pt(px, py, R, up0)
    x2, y2 = pt(px, py, R, dn0)
    b = [label(PAD, HEAD_Y, LABELS["pendiente"], icon_name="pendiente")]
    b.append(f'<path d="M{px},{py} L{x1:.1f},{y1:.1f} A{R},{R} 0 0 1 {x2:.1f},{y2:.1f} Z" fill="{TRACK}" '
             f'fill-opacity="{TRACK_OP}"/>')
    b.append(f'<path d="" fill="none" stroke="{ORANGE}" stroke-width="{R}" data-tm="arco:valor" data-cx="{px}" '
             f'data-cy="{py:.1f}" data-r="{R / 2}" data-a0="90" data-a1="{up0}" data-min="0" data-max="{G}"/>')
    b.append(f'<path d="" fill="none" stroke="{MINT}" stroke-width="{R}" data-tm="arco:valor" data-cx="{px}" '
             f'data-cy="{py:.1f}" data-r="{R / 2}" data-a0="90" data-a1="{dn0}" data-min="0" data-max="-{G}"/>')
    r0 = R + 8
    b.append(f'<path d="{ticks(px, py, up0, dn0, 6, r0, r0 + 12)}" stroke="{WHITE}" stroke-opacity="0.7" stroke-width="3"/>')
    b.append(f'<path d="{ticks(px, py, up0, dn0, 6, r0, r0 + 22, every=3, only="major")}" stroke="{WHITE}" stroke-width="5"/>')
    b.append(f'<path d="M{px},{py:.1f} H{px + R}" stroke="{WHITE}" stroke-opacity="0.55" stroke-width="3" stroke-dasharray="10 8"/>')
    b.append(f'<g data-tm="girar:valor" data-cx="{px}" data-cy="{py:.1f}" data-min="-{G}" data-max="{G}" '
             f'data-a0="{dn0}" data-a1="{up0}"><path d="M{px},{py:.1f} V{py - R - 14:.1f}" stroke="{WHITE}" '
             f'stroke-width="7" stroke-linecap="round"/></g>')
    b.append(f'<circle cx="{px}" cy="{py:.1f}" r="11" fill="{NAVY}" stroke="{ORANGE}" stroke-width="6"/>')
    N = 190
    xr = px + R + 56 + adv("+00", N)
    yv = py + CAP * N / 2
    b.append(T(xr, yv, "+6", N, anchor="end", tm="texto:valor"))
    b.append(T(xr + 10, yv, UNITS["pendiente"], 64, fill=MINT, tm="texto:unidad", w=700))
    W = xr + 10 + adv("%", 64, 700) + PAD
    H = py + top_ext + PAD + 8
    write("pendiente", W, H, [], b)


# --- perfil: altitud ---------------------------------------------------------------------------------------------------
def altitud():
    x0, w = 104, 1000
    y0, h = 100, 230
    W = x0 + w + 84
    geo = f'data-x="{x0}" data-y="{y0}" data-w="{w}" data-h="{h}"'
    # la etiqueta de la altitud va en una fila fija sobre el perfil y solo se mueve de lado: un perfil:punto con
    # data-h="0" da la x del punto con la y fija (así nunca pisa el relieve); una guía baja hasta el punto
    ly = y0 - 26
    lab = f'data-x="{x0}" data-y="{ly}" data-w="{w}" data-h="0"'
    b = []
    b.append(f'<g data-tm="perfil:punto" {lab}><path d="M0,14 V{y0 + h - ly}" stroke="{WHITE}" stroke-opacity="0.85" '
             f'stroke-width="3"/></g>')
    b.append(f'<path d="" fill="{GREY_D}" fill-opacity="0.82" data-tm="perfil:completo" data-relleno="1" {geo}/>')
    b.append(f'<path d="" fill="{GREY}" data-tm="perfil:hecho" data-relleno="1" {geo}/>')
    b.append(f'<path d="" fill="none" stroke="{GREY}" stroke-opacity="0.9" stroke-width="4" stroke-linejoin="round" '
             f'data-tm="perfil:completo" {geo}/>')
    b.append(f'<path d="" fill="none" stroke="{WHITE}" stroke-width="6" stroke-linejoin="round" stroke-linecap="round" '
             f'data-tm="perfil:hecho" {geo}/>')
    b.append(f'<path d="M{x0},{y0 + h} H{x0 + w}" stroke="{WHITE}" stroke-opacity="0.8" stroke-width="3"/>')
    vs = 54
    b.append(f'<g data-tm="perfil:punto" {geo}>'
             f'<circle cx="0" cy="0" r="19" fill="{NAVY}" stroke="{ORANGE}" stroke-width="7"/>'
             f'<circle cx="0" cy="0" r="7" fill="{WHITE}"/></g>')
    b.append(f'<g data-tm="perfil:punto" {lab}>'
             + T(22, 0, "2,295", vs, anchor="end", tm="texto:valor")
             + T(29, 0, UNITS["altitud"], 38, fill=MINT, tm="texto:unidad", w=700) + '</g>')
    yf = y0 + h + 58
    b.append(pause_head(x0, yf, "altitud", icon_name="altitud"))
    right = x0 + w
    b.append(pairs(right, yf, [("MÁX", "texto:max", "2,402"), ("MÍN", "texto:min", "2,110")]))
    H = yf + 12 + PAD
    write("altitud", W, H, [], b)


# --- ruta ----------------------------------------------------------------------------------------------------------------
def ruta():
    W = 640
    bx, by, bw, bh = 40, 96, 560, 540
    inset = 28
    geo = f'data-x="{bx + inset}" data-y="{by + inset}" data-w="{bw - 2 * inset}" data-h="{bh - 2 * inset}"'
    b = [pause_head(PAD, HEAD_Y, "ruta", icon_name="ruta")]
    b.append(T(W - PAD, HEAD_Y, "42%", 44, anchor="end", tm="texto:valor"))
    b.append(f'<path d="" fill="none" stroke="{ROUTE_D}" stroke-width="7" stroke-linejoin="round" stroke-linecap="round" '
             f'data-tm="ruta:completa" {geo}/>')
    b.append(f'<path d="" fill="none" stroke="{WHITE}" stroke-width="9" stroke-linejoin="round" stroke-linecap="round" '
             f'data-tm="ruta:hecha" {geo}/>')
    b.append(f'<g data-tm="ruta:punto" {geo}><circle cx="0" cy="0" r="21" fill="{NAVY}" stroke="{ORANGE}" stroke-width="8"/>'
             f'<circle cx="0" cy="0" r="7" fill="{WHITE}"/></g>')
    H = by + bh + PAD
    write("ruta", W, H, [], b)


fc()
distancia()
tiempo()
hora()
temperatura()
ring("velocidad", 176, "28", "00")
ring("ritmo", 140, "5:12", "0:00", lim=' data-min="480" data-max="180"')
cadencia()
potencia()
pendiente()
altitud()
ruta()

for iid, text in FILES.items():
    with open(os.path.join(OUT, "widgets", f"{iid}.svg"), "w") as f:
        f.write(text)

# --- disposición en 3840 × 2160: las esquinas, con el centro libre ------------------------------------------------------
CW, CH, M, G = 3840, 2160, 96, 40


def sz(k):
    return SIZES[k]


px = {}
px["tiempo"] = (M, M)
px["distancia"] = (M, M + sz("tiempo")[1] + G)
px["temperatura"] = (CW - M - sz("temperatura")[0], M)
px["hora"] = (px["temperatura"][0] - G - sz("hora")[0], M)
px["ruta"] = (CW - M - sz("ruta")[0], M + max(sz("hora")[1], sz("temperatura")[1]) + G)
px["velocidad"] = (M, CH - M - sz("velocidad")[1])
px["ritmo"] = (M, CH - M - sz("ritmo")[1])
px["cadencia"] = (M + sz("velocidad")[0] + G, CH - M - sz("cadencia")[1])
px["fc"] = (M, px["velocidad"][1] - G - sz("fc")[1])
px["altitud"] = (CW - M - sz("altitud")[0], CH - M - sz("altitud")[1])
px["potencia"] = (CW - M - sz("potencia")[0], px["altitud"][1] - G - sz("potencia")[1])
px["pendiente"] = (px["potencia"][0] - G - sz("pendiente")[0], px["altitud"][1] - G - sz("pendiente")[1])

tema = {
    "nombre": "Taller",
    "descripcion": ("Medidores flotantes sin paneles en azul noche, naranja quemado y menta: anillo de velocidad, barra "
                    "de potencia por segmentos, cuarto de arco de cadencia, cuña de pendiente, perfil y ruta con punto "
                    "naranja; cifras condensadas con contorno oscuro."),
    "autor": "frai",
    "version": 1,
    "lienzo": {"ancho": CW, "alto": CH},
    "colores_zonas": ["#8a9ca4", "#5fb6d6", "#5fd3a2", "#f0c04a", "#e8742f", "#e2403a"],
    "etiquetas": {"fc": LABELS["fc"]},
    "unidades": UNITS,
    "disposicion": {k: {"x": round(x / CW, 4), "y": round(y / CH, 4)} for k, (x, y) in px.items()},
    "en_pausa": "ocultar",
}
assert len(tema["descripcion"]) <= 280, len(tema["descripcion"])
assert "ovrley" not in tema["descripcion"].lower()
with open(os.path.join(OUT, "tema.json"), "w") as f:
    json.dump(tema, f, ensure_ascii=False, indent=2)
    f.write("\n")

boxes = {k: (x, y, x + sz(k)[0], y + sz(k)[1]) for k, (x, y) in px.items()}
for k, bb in boxes.items():
    if bb[0] < 0 or bb[1] < 0 or bb[2] > CW or bb[3] > CH:
        CHECKS.append(f"fuera del cuadro: {k} {bb}")
ks = sorted(boxes)
for i in range(len(ks)):
    for j in range(i + 1, len(ks)):
        a, bb = boxes[ks[i]], boxes[ks[j]]
        if {ks[i], ks[j]} != {"velocidad", "ritmo"} and a[0] < bb[2] and bb[0] < a[2] and a[1] < bb[3] and bb[1] < a[3]:
            CHECKS.append(f"solape: {ks[i]} y {ks[j]}")
for c in CHECKS:
    print("aviso:", c)
print(json.dumps(SIZES))
