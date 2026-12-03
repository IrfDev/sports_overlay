"""Genera el tema «suizo» (Suizo): widgets SVG + tema.json.
Uso: python3 gen_suizo.py <carpeta_salida>

Estilo tipográfico internacional: bloques planos de rojo señal, negro y blanco (y un gris frío para lo que
falta por llenar), retícula asimétrica, filetes gruesos, rótulos en minúscula alineados a la izquierda y cifras
grotescas enormes en Nimbus Sans Bold (el clon de Helvetica que hay en fry). Sin brillos ni degradados: cada
cifra va sobre un bloque sólido, así se lee igual sobre cielo que sobre sombra.

Notas de librsvg que este script respeta (docs/TEMAS.md):
- las cifras van alineadas a la derecha (text-anchor="end") y la unidad en una posición fija;
- los espacios entre un texto y un <tspan> se hacen con dx, nunca con un espacio al final;
- dominant-baseline no existe: todo se coloca por la línea base, con la altura de las mayúsculas de Helvetica
  (0.718 em) para centrar a mano.
"""
import json
import math
import os
import sys

OUT = sys.argv[1]
os.makedirs(os.path.join(OUT, "widgets"), exist_ok=True)

ROJO = "#e30613"      # rojo señal
NEGRO = "#111111"
BLANCO = "#f6f5f1"    # papel
GRIS = "#c5cacf"      # gris frío: pistas vacías, ruta y perfil completos
GRIS_N = "#40464c"    # el mismo gris, oscurecido, para pistas sobre negro
F = "Nimbus Sans"     # OTF en /usr/share/fonts/opentype/urw-base35 (no la Narrow: esa resuelve a Type 1)
CAP = 0.718           # altura de mayúsculas y cifras, en em
RULE = 20             # filete grueso
TRACK = 0.035         # interletra de las cifras enormes, en em (negativo)
M = 32                # margen

# anchos AFM de Helvetica (= Nimbus Sans), en milésimas de em, para comprobar que nada se sale
_BOLD = {**{d: 556 for d in "0123456789"}, " ": 278, "%": 889, "+": 584, ",": 278, "-": 333, ".": 278, "/": 278,
         ":": 333, "°": 400, "C": 722, "W": 944, "Z": 611, "a": 556, "b": 611, "c": 556, "d": 611, "e": 556,
         "f": 333, "g": 611, "h": 611, "i": 278, "k": 556, "l": 278, "m": 889, "n": 611, "o": 611, "p": 611,
         "r": 389, "s": 556, "t": 333, "u": 611, "v": 556, "x": 556, "á": 556, "í": 278}
_REG = {**{d: 556 for d in "0123456789"}, " ": 278, ",": 278, ".": 278, ":": 278, "a": 556, "d": 556, "e": 556,
        "k": 500, "l": 222, "m": 833, "n": 556, "o": 556, "s": 500, "t": 278, "x": 500, "á": 556, "í": 222}


def width(s, size, bold=True, ls=0.0):
    tab = _BOLD if bold else _REG
    return sum(tab.get(c, 600) for c in s) * size / 1000 + ls * max(0, len(s) - 1)


WARN = []


def fits(iid, s, size, right, left_limit):
    """Avisa si la cadena más larga posible, alineada a la derecha en `right`, pasa de `left_limit`."""
    x0 = right - width(s, size, True, -round(size * TRACK))
    if x0 < left_limit:
        WARN.append(f"{iid}: «{s}» a {size}px empieza en x={x0:.0f} (< {left_limit})")


# --- piezas -------------------------------------------------------------------------------------------------------
def svg(W, H, body, defs=""):
    d = f"<defs>{defs}</defs>\n" if defs else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">\n'
            f'{d}{body}\n</svg>\n')


def rect(x, y, w, h, fill, extra=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}"{extra}/>'


def text(x, y, s, size, *, bold=True, fill=NEGRO, anchor="start", ls=None, tm=None, extra=""):
    a = [f'x="{x}" y="{y}"', f'font-family="{F}"', f'font-size="{size}"']
    if bold:
        a.append('font-weight="bold"')
    if ls:
        a.append(f'letter-spacing="{ls}"')
    a.append(f'fill="{fill}"')
    if anchor != "start":
        a.append(f'text-anchor="{anchor}"')
    if tm:
        a.append(f'data-tm="{tm}"')
    return f'<text {" ".join(a)}{extra}>{s}</text>'


def label(x, y, s, fill=NEGRO, extra=""):
    """Rótulo: minúscula, negrita, chico, a la izquierda; el texto sale de `etiquetas` en tema.json."""
    return text(x, y, s, 36, fill=fill, tm="texto:etiqueta", extra=extra)


def dato(x, y, head, tm, sample, fill=NEGRO, anchor="end", extra="", tail=None):
    """«máx 54»: la palabra en redonda y el valor en negrita, separados con dx (librsvg pierde el espacio)."""
    t = f'<tspan dx="10" font-weight="bold" data-tm="{tm}">{sample}</tspan>'
    if tail:
        t += f'<tspan dx="8" font-weight="bold">{tail}</tspan>'
    return (f'<text x="{x}" y="{y}" font-family="{F}" font-size="30" fill="{fill}" text-anchor="{anchor}"{extra}>'
            f'{head}{t}</text>')


def cifra(x, y, s, size, *, fill=NEGRO, tm="texto:valor", ls=None, extra=""):
    """Cifra enorme, alineada a la derecha para que no baile."""
    ls = ls if ls is not None else -round(size * TRACK)
    return text(x, y, s, size, fill=fill, anchor="end", ls=ls, tm=tm, extra=extra)


def pausa(W, w=226, h=100, y=0):
    """Vista de pausa de los acumulados: bloque rojo que sangra por la esquina superior derecha."""
    x = W - w
    gy = y + (h - 40) // 2
    base = y + h // 2 + round(36 * CAP / 2)
    return (f'<g data-tm="estado:pausa">{rect(x, y, w, h, ROJO)}'
            f'{rect(x + M, gy, 12, 40, BLANCO)}{rect(x + M + 22, gy, 12, 40, BLANCO)}'
            f'{text(x + M + 52, base, "pausa", 36, fill=BLANCO)}</g>')


ACTIVO = "estado:activo,sindatos,fin"
W_ = {}
SIZE = {}


# --- velocidad y ritmo: columna roja con el rótulo vertical, cifra enorme y una barra gruesa ----------------------
def principal(iid):
    W = 780 if iid == "velocidad" else 860
    H = 430
    col = 100
    size = 290 if iid == "velocidad" else 250
    base = 318
    bar = 60
    b = [rect(0, 0, col, H, ROJO), rect(col, 0, W - col, H, BLANCO), rect(col, 0, W - col, RULE, NEGRO)]
    # rótulo vertical, de abajo hacia arriba, pegado al pie (alineado «a la izquierda» en su propio eje)
    xb = col // 2 + round(36 * CAP / 2)
    b.append(label(xb, H - M, iid, fill=BLANCO, extra=f' transform="rotate(-90 {xb} {H - M})"'))
    b.append(text(col + M, 82, "km/h" if iid == "velocidad" else "min/km", 38, tm="texto:unidad"))
    if iid == "velocidad":
        b.append(dato(W - M, 82, "máx", "texto:max", "54"))
    else:
        # ritmo: los extremos de la barra (8:00 → 3:00), la barra se llena al ir más rápido
        b.append(f'<text x="{W - M}" y="82" font-family="{F}" font-size="30" fill="{NEGRO}" text-anchor="end">'
                 f'<tspan data-tm="texto:escala_min">8:00</tspan><tspan dx="10">–</tspan>'
                 f'<tspan dx="10" data-tm="texto:escala_max">3:00</tspan></text>')
    b.append(cifra(W - M, base, "28" if iid == "velocidad" else "5:12", size))
    fits(iid, "188" if iid == "velocidad" else "12:34", size, W - M, col + 20)
    lim = ' data-min="480" data-max="180"' if iid == "ritmo" else ""
    b.append(rect(col, H - bar, W - col, bar, GRIS))
    b.append(rect(col, H - bar, W - col, bar, NEGRO, f' data-tm="barra:valor" data-largo="{W - col}"{lim}'))
    SIZE[iid] = (W, H)
    return svg(W, H, "\n".join(b))


W_["velocidad"] = principal("velocidad")
W_["ritmo"] = principal("ritmo")


# --- fc: todo el bloque toma el color de la zona -----------------------------------------------------------------
def fc():
    W, H = 580, 450
    size = 300
    b = [rect(0, 0, W, H, ROJO, ' data-tm="zona:fill"')]
    tw, th = 124, 104
    b.append(rect(W - tw, 0, tw, th, NEGRO))
    b.append(text(W - tw // 2, th // 2 + round(50 * CAP / 2), "Z3", 50, fill=BLANCO, anchor="middle", tm="texto:zona"))
    b.append(label(M, 82, "pulso"))
    b.append(cifra(W - M, 346, "148", size))
    fits("fc", "188", size, W - M, 20)
    b.append(text(M, H - 34, "lpm", 38, tm="texto:unidad"))
    b.append(dato(W - M, H - 34, "máx", "texto:max", "172"))
    SIZE["fc"] = (W, H)
    return svg(W, H, "\n".join(b))


W_["fc"] = fc()


# --- cadencia: disco gris que se llena en rojo como un pastel (arco con trazo del grosor del radio) ---------------
def cadencia():
    W, H = 720, 340
    r = 130
    cx, cy = M + r, RULE + (H - RULE) // 2
    size = 220
    b = [rect(0, 0, W, H, BLANCO), rect(0, 0, W, RULE, NEGRO)]
    b.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{GRIS}"/>')
    b.append(f'<path d="" fill="none" stroke="{ROJO}" stroke-width="{r}" stroke-linecap="butt" '
             f'data-tm="arco:valor" data-cx="{cx}" data-cy="{cy}" data-r="{r / 2}" data-a0="0" data-a1="360"/>')
    b.append(rect(cx - 3, cy - r, 6, r, NEGRO))   # marca de las 12: donde empieza el pastel
    x = cx + r + 40
    b.append(label(x, 82, "cadencia"))
    b.append(text(W - M, 82, "rpm", 38, anchor="end", tm="texto:unidad"))
    b.append(cifra(W - M, H - 38, "88", size))
    fits("cadencia", "188", size, W - M, x - 10)
    SIZE["cadencia"] = (W, H)
    return svg(W, H, "\n".join(b))


W_["cadencia"] = cadencia()


# --- potencia: el bloque rojo crece de izquierda a derecha detrás de la cifra ------------------------------------
def potencia():
    W, H = 740, 340
    size = 250
    b = [rect(0, 0, W, H, BLANCO)]
    b.append(rect(0, 0, W, H, ROJO, f' data-tm="barra:valor" data-largo="{W}"'))
    b.append(rect(0, 0, W, RULE, NEGRO))
    # cuartos de la escala, marcados en el canto inferior
    for k in (1, 2, 3):
        b.append(rect(round(W * k / 4) - 3, H - 26, 6, 26, NEGRO))
    b.append(label(M, 82, "potencia"))
    b.append(dato(W - M, 82, "tope", "texto:escala_max", "300", tail="W"))
    b.append(cifra(W - 118, 292, "245", size))
    b.append(text(W - 104, 292, "W", 84, tm="texto:unidad"))
    fits("potencia", "1288", size, W - 118, 12)
    SIZE["potencia"] = (W, H)
    return svg(W, H, "\n".join(b))


W_["potencia"] = potencia()


# --- pendiente: un cuadrado rojo partido por el «suelo» negro, que se inclina con la pendiente -------------------
def pendiente():
    W, H = 790, 340
    q = H - RULE
    qx, qy = W - q, RULE
    cx, cy = qx + q / 2, qy + q / 2
    size = 200
    defs = f'<clipPath id="cuadro"><rect x="{qx}" y="{qy}" width="{q}" height="{q}"/></clipPath>'
    b = [rect(0, 0, W, H, BLANCO), rect(0, 0, W, RULE, NEGRO), rect(qx, qy, q, q, ROJO)]
    # ±20 % → ±40°: exagerado ×3.5 para que se vea; sube hacia la derecha cuando la pendiente es positiva
    b.append(f'<g clip-path="url(#cuadro)"><g data-tm="girar:valor" data-cx="{cx}" data-cy="{cy}" '
             f'data-min="-20" data-max="20" data-a0="40" data-a1="-40">'
             f'{rect(cx - q, cy, 2 * q, q, NEGRO)}</g></g>')
    b.append(f'<path d="M{qx},{cy} H{qx + 26} M{W - 26},{cy} H{W}" stroke="{BLANCO}" stroke-width="6"/>')
    b.append(f'<circle cx="{cx}" cy="{cy}" r="11" fill="{BLANCO}"/>')
    b.append(label(M, 82, "pendiente"))
    xr = qx - 92
    b.append(cifra(xr, H - 40, "+6", size))
    b.append(text(xr + 10, H - 40, "%", 64, tm="texto:unidad"))
    fits("pendiente", "+18", size, xr, 16)
    SIZE["pendiente"] = (W, H)
    return svg(W, H, "\n".join(b), defs)


W_["pendiente"] = pendiente()


# --- altitud: silueta del perfil, sólida, que sangra por abajo y por los lados -----------------------------------
def altitud():
    W, H = 1060, 480
    size = 200
    bx, by, bw, bh = 0, 300, W, H - 300
    box = f'data-x="{bx}" data-y="{by}" data-w="{bw}" data-h="{bh}"'
    defs = f'<clipPath id="tarjeta"><rect x="0" y="0" width="{W}" height="{H}"/></clipPath>'
    b = [rect(0, 0, W, H, BLANCO), rect(0, 0, W, RULE, NEGRO)]
    b.append(label(M, 82, "altitud"))
    b.append(f'<text x="{W - M}" y="82" font-family="{F}" font-size="30" fill="{NEGRO}" text-anchor="end" '
             f'data-tm="{ACTIVO}">mín<tspan dx="10" font-weight="bold" data-tm="texto:min">2,110</tspan>'
             f'<tspan dx="30">máx</tspan><tspan dx="10" font-weight="bold" data-tm="texto:max">2,402</tspan></text>')
    b.append(pausa(W))
    b.append(cifra(W - 96, 266, "2,295", size))
    b.append(text(W - 84, 266, "m", 64, tm="texto:unidad"))
    fits("altitud", "4,888", size, W - 96, 200)
    b.append(f'<path d="" fill="{GRIS}" data-tm="perfil:completo" data-relleno="1" {box}/>')
    b.append(f'<path d="" fill="{NEGRO}" data-tm="perfil:hecho" data-relleno="1" {box}/>')
    b.append(f'<g clip-path="url(#tarjeta)"><g data-tm="perfil:punto" {box}>{rect(-4, 0, 8, H, ROJO)}'
             f'<circle cx="0" cy="0" r="17" fill="{ROJO}"/></g></g>')
    SIZE["altitud"] = (W, H)
    return svg(W, H, "\n".join(b), defs)


W_["altitud"] = altitud()


# --- distancia: bloque negro, cifra blanca, la barra roja del avance sangra por el pie ---------------------------
def distancia():
    W, H = 800, 340
    size = 230
    bar = 30
    xr = 488
    b = [rect(0, 0, W, H, NEGRO)]
    b.append(label(M, 82, "distancia", fill=BLANCO))
    b.append(dato(W - M, 82, "de", "texto:total", "37.13", fill=GRIS, extra=f' data-tm="{ACTIVO}"', tail="km"))
    b.append(pausa(W))
    b.append(cifra(xr, H - bar - 44, "12", size, fill=BLANCO, tm="texto:entero"))
    b.append(text(xr + 4, H - bar - 44, ".34", 130, fill=GRIS, ls=-2, tm="texto:decimal"))
    b.append(text(xr + 4 + 186, H - bar - 44, "km", 40, fill=BLANCO, tm="texto:unidad"))
    fits("distancia", "188", size, xr, 16)
    b.append(rect(0, H - bar, W, bar, GRIS_N))
    b.append(rect(0, H - bar, W, bar, ROJO, f' data-tm="barra:valor" data-largo="{W}"'))
    SIZE["distancia"] = (W, H)
    return svg(W, H, "\n".join(b))


W_["distancia"] = distancia()


# --- ruta: línea negra sobre un cuadrado blanco, punto rojo ------------------------------------------------------
def ruta():
    W, H = 640, 776
    bx, by, bw, bh = 56, 176, W - 112, H - 176 - 56
    box = f'data-x="{bx}" data-y="{by}" data-w="{bw}" data-h="{bh}"'
    b = [rect(0, 0, W, H, BLANCO), rect(0, 0, W, RULE, NEGRO)]
    b.append(label(M, 82, "ruta"))
    b.append(text(W - M, 84, "42%", 44, anchor="end", tm=f"texto:valor; {ACTIVO}"))
    b.append(pausa(W))
    b.append(rect(M, 112, W - 2 * M, 22, GRIS))
    b.append(rect(M, 112, W - 2 * M, 22, ROJO, f' data-tm="barra:valor" data-largo="{W - 2 * M}"'))
    b.append(f'<path d="" fill="none" stroke="{GRIS}" stroke-width="12" stroke-linejoin="round" stroke-linecap="round" '
             f'data-tm="ruta:completa" {box}/>')
    b.append(f'<path d="" fill="none" stroke="{NEGRO}" stroke-width="16" stroke-linejoin="round" stroke-linecap="round" '
             f'data-tm="ruta:hecha" {box}/>')
    b.append(f'<g data-tm="ruta:punto" {box}><circle cx="0" cy="0" r="30" fill="{BLANCO}"/>'
             f'<circle cx="0" cy="0" r="23" fill="{ROJO}"/></g>')
    SIZE["ruta"] = (W, H)
    return svg(W, H, "\n".join(b))


W_["ruta"] = ruta()


# --- tiempo: bloque negro con cifra blanca; en pausa el bloque entero se vuelve rojo -----------------------------
def tiempo():
    W, H = 880, 300
    size = 210
    b = [rect(0, 0, W, H, NEGRO, f' data-tm="{ACTIVO}"'), rect(0, 0, W, H, ROJO, ' data-tm="estado:pausa"')]
    b.append(label(M, 82, "tiempo", fill=BLANCO))
    b.append(dato(W - M, 82, "total", "texto:total", "57:58", fill=GRIS, extra=f' data-tm="{ACTIVO}"'))
    gy = 82 - 36
    b.append(f'<g data-tm="estado:pausa">{rect(W - M - 150, gy, 12, 38, BLANCO)}{rect(W - M - 128, gy, 12, 38, BLANCO)}'
             f'{text(W - M, 82, "pausa", 36, fill=BLANCO, anchor="end")}</g>')
    b.append(cifra(W - M, H - 44, "1:23:45", size, fill=BLANCO))
    fits("tiempo", "18:88:88", size, W - M, M)
    SIZE["tiempo"] = (W, H)
    return svg(W, H, "\n".join(b))


W_["tiempo"] = tiempo()


# --- hora: reloj de estación (cara blanca, barras negras, centro rojo) y la hora en cifras ------------------------
def hora():
    W, H = 820, 300
    s = H
    cx = cy = s / 2
    R = 124
    size = 170
    b = [rect(0, 0, s, s, NEGRO), rect(s, 0, W - s, H, BLANCO), rect(s, 0, W - s, RULE, NEGRO)]
    b.append(f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="{BLANCO}"/>')
    marks = []
    for k in range(60):
        a = math.radians(k * 6)
        r0, r1, sw = (R - 38, R - 8, 10) if k % 5 == 0 else (R - 16, R - 8, 3.5)
        x0, y0 = cx + r0 * math.sin(a), cy - r0 * math.cos(a)
        x1, y1 = cx + r1 * math.sin(a), cy - r1 * math.cos(a)
        marks.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="{NEGRO}" stroke-width="{sw}"/>')
    b.append("".join(marks))
    # agujas: 2 vueltas al día la horaria, 24 la minutera (sin segundero: cambiaría todos los cuadros)
    b.append(f'<g data-tm="girar:valor" data-cx="{cx}" data-cy="{cy}" data-min="0" data-max="86400" data-a0="0" data-a1="720">'
             f'{rect(cx - 8, cy - 70, 16, 92, NEGRO)}</g>')
    b.append(f'<g data-tm="girar:valor" data-cx="{cx}" data-cy="{cy}" data-min="0" data-max="86400" data-a0="0" data-a1="8640">'
             f'{rect(cx - 6, cy - 108, 12, 132, NEGRO)}</g>')
    b.append(f'<circle cx="{cx}" cy="{cy}" r="13" fill="{ROJO}"/>')
    b.append(label(s + M, 82, "hora"))
    b.append(pausa(W))
    b.append(cifra(W - M, H - 44, "13:10", size))
    fits("hora", "18:88", size, W - M, s + 16)
    SIZE["hora"] = (W, H)
    return svg(W, H, "\n".join(b))


W_["hora"] = hora()


# --- temperatura: cifra y una columna roja que sube -------------------------------------------------------------
def temperatura():
    W, H = 500, 300
    size = 190
    base = H - 44
    b = [rect(0, 0, W, H, BLANCO), rect(0, 0, W, RULE, NEGRO)]
    b.append(label(M, 82, "temperatura"))
    xr = 318
    b.append(cifra(xr, base, "22", size))
    top = base - round(size * CAP)
    b.append(text(xr + 12, top + round(56 * CAP), "°C", 56, tm="texto:unidad"))
    fits("temperatura", "-18", size, xr, M)
    # columna del termómetro: sangra por la derecha y por el pie; de −10 a 40 °C
    tw = 72
    tx, ty, th = W - tw, RULE, H - RULE
    b.append(rect(tx, ty, tw, th, GRIS))
    b.append(rect(tx, ty, tw, th, ROJO,
                  f' data-tm="barra:valor" data-eje="y" data-largo="{th}" data-min="-10" data-max="40"'))
    SIZE["temperatura"] = (W, H)
    return svg(W, H, "\n".join(b))


W_["temperatura"] = temperatura()


for iid, body in W_.items():
    with open(os.path.join(OUT, "widgets", f"{iid}.svg"), "w") as f:
        f.write(body)

# --- disposición: esquina superior izquierda en px de 3840×2160 -------------------------------------------------
# retícula asimétrica: margen de 96, calles de 24; el centro del cuadro queda libre para el video
G = 24
px = {
    "tiempo": (96, 96),
    "hora": (3840 - 96 - SIZE["hora"][0], 96),
    "temperatura": (3840 - 96 - SIZE["hora"][0] - G - SIZE["temperatura"][0], 96),
    "ruta": (3840 - 96 - SIZE["ruta"][0], 96 + SIZE["hora"][1] + G),
    "velocidad": (96, 2064 - SIZE["velocidad"][1]),
    "ritmo": (96, 2064 - SIZE["ritmo"][1]),
    "fc": (96 + SIZE["ritmo"][0] + G, 2064 - SIZE["fc"][1]),
    "distancia": (96 + SIZE["ritmo"][0] + G + SIZE["fc"][0] + G, 2064 - SIZE["distancia"][1]),
    "altitud": (3840 - 96 - SIZE["altitud"][0], 2064 - SIZE["altitud"][1]),
}
px["pendiente"] = (3840 - 96 - SIZE["pendiente"][0], px["altitud"][1] - G - SIZE["pendiente"][1])
fila = min(px["velocidad"][1], px["ritmo"][1], px["fc"][1]) - G   # pie de la segunda fila
px["cadencia"] = (96, fila - SIZE["cadencia"][1])
px["potencia"] = (96 + SIZE["cadencia"][0] + G, fila - SIZE["potencia"][1])

boxes = {k: (x, y, x + SIZE[k][0], y + SIZE[k][1]) for k, (x, y) in px.items()}
for a in boxes:
    ax0, ay0, ax1, ay1 = boxes[a]
    if ax0 < 0 or ay0 < 0 or ax1 > 3840 or ay1 > 2160:
        WARN.append(f"disposición: {a} se sale del lienzo {boxes[a]}")
    for c in boxes:
        if a < c and {a, c} != {"velocidad", "ritmo"}:
            bx0, by0, bx1, by1 = boxes[c]
            if ax0 < bx1 + G and bx0 < ax1 + G and ay0 < by1 + G and by0 < ay1 + G:
                WARN.append(f"disposición: {a} y {c} quedan a menos de {G} px")

tema = {
    "nombre": "Suizo",
    "descripcion": ("Cartel del estilo tipográfico internacional: bloques planos rojo señal, negro y blanco, "
                    "retícula asimétrica, filetes gruesos, rótulos en minúscula a la izquierda y cifras grotescas "
                    "enormes en Nimbus Sans Bold."),
    "autor": "frai",
    "version": 1,
    "lienzo": {"ancho": 3840, "alto": 2160},
    "colores_zonas": ["#c5cacf", "#6fa8dc", "#3fbf7f", "#ffd400", "#ff8a1f", "#e30613"],
    "etiquetas": {"velocidad": "velocidad", "ritmo": "ritmo", "fc": "pulso", "cadencia": "cadencia",
                  "potencia": "potencia", "pendiente": "pendiente", "altitud": "altitud", "distancia": "distancia",
                  "ruta": "ruta", "tiempo": "tiempo", "hora": "hora", "temperatura": "temperatura"},
    "disposicion": {k: {"x": round(x / 3840, 4), "y": round(y / 2160, 4)} for k, (x, y) in px.items()},
    "en_pausa": "ocultar",
}
assert len(tema["descripcion"]) <= 280, len(tema["descripcion"])
with open(os.path.join(OUT, "tema.json"), "w") as f:
    json.dump(tema, f, ensure_ascii=False, indent=2)
    f.write("\n")
for w in WARN:
    print("aviso:", w)
print("ok", sorted(W_))
