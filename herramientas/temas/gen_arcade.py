"""Genera el tema «arcade» (Arcade): HUD de videojuego de 16 bits para cámara de acción. Widgets SVG + tema.json.

Todo es vector: cada píxel del arte es un trozo de <path> (corridas de celdas), sin <image> ni mapas de bits.
Marcos de píxeles con contorno negro, borde blanco y sombra dura de 1 P; pestañas de color con ícono; cifras en la
fuente 8x8 «Px TandyNew TV» (cero con punto, monoespaciada) con sombra dura de un píxel de la fuente.

Uso: python3 gen_arcade.py <carpeta_salida>
"""
import json
import math
import os
import re
import sys

OUT = sys.argv[1]
os.makedirs(os.path.join(OUT, "widgets"), exist_ok=True)

P = 8                        # píxel del arte (marcos, barras, íconos grandes)
FONT = "'Px TandyNew TV'"    # 8x8: a font-size S, píxel p = S/8, cifra de 7p de alto y avance de 8p
INK = "#000000"
FRAME = "#ffffff"
PANEL, PANEL_OP = "#170f3c", 0.80
SHADOW_OP = 0.55
WHITE = "#ffffff"
DIM = "#9a94d6"              # rótulos secundarios (lavanda)
TAB_INK = "#12082a"          # texto oscuro sobre las pestañas
GROOVE = "#06031a"           # canal de las barras
OFF = "#2e2766"              # segmento apagado

RED, ORANGE, YELLOW = "#ff4458", "#ff9a2e", "#ffd23c"
GREEN, LIME, CYAN = "#46e65c", "#a6f04a", "#3fd8ff"
BLUE, PURPLE, PINK = "#5b8cff", "#b57bff", "#ff66d6"
BROWN, BROWN_D = "#c8642c", "#8a3a18"

LABELS = {"velocidad": "VELOCIDAD", "ritmo": "RITMO", "fc": "PULSO", "cadencia": "CADENCIA", "potencia": "POTENCIA",
          "pendiente": "PENDIENTE", "altitud": "ALTITUD", "distancia": "DISTANCIA", "ruta": "RUTA",
          "tiempo": "TIEMPO", "hora": "HORA", "temperatura": "TEMPERATURA"}
UNITS = {"velocidad": "KM/H", "ritmo": "MIN/KM", "fc": "LPM", "cadencia": "RPM", "potencia": "W", "pendiente": "%",
         "altitud": "M", "distancia": "KM", "temperatura": "°C"}

# --- íconos de 7 filas para las pestañas (celda de 5 px = píxel de la fuente a 40 px) ---------------------------------
ICONS = {
    "velocidad": ["#..#...", "##.##..", ".##.##.", "..##.##", ".##.##.", "##.##..", "#..#..."],
    "ritmo": ["........", ".##.....", ".###....", ".####.#.", ".#######", "########", "#.#.#.#."],
    "fc": [".##.##.", "#######", "#######", "#######", ".#####.", "..###..", "...#..."],
    "cadencia": ["..###.#", ".#...##", "#...###", "#......", "#.....#", ".#...#.", "..###.."],
    "potencia": ["...###", "..###.", ".###..", "######", "..###.", ".###..", "###..."],
    "pendiente": ["......#", ".....##", "....###", "...####", "..#####", ".######", "#######"],
    "altitud": ["........", "...#....", "..###...", "..####.#", ".#######", "########", "########"],
    "distancia": ["######.", "#######", "######.", "#......", "#......", "#......", "#......"],
    "ruta": [".###.", "##.##", "##.##", ".###.", ".###.", "..#..", "..#.."],
    "tiempo": ["#######", ".#...#.", "..#.#..", "...#...", "..###..", ".#####.", "#######"],
    "hora": ["..###..", ".#.#.#.", "#..#..#", "#..##.#", "#.....#", ".#...#.", "..###.."],
    "temperatura": ["..#..", ".#.#.", ".#.#.", ".#.#.", ".###.", "#####", ".###."],
    "pausa": ["##.##", "##.##", "##.##", "##.##", "##.##", "##.##", "##.##"],
    "meta": ["#.#.#.", ".#.#.#", "#.#.#.", ".#.#.#", "#.....", "#.....", "#....."],
}

# corazón grande: k contorno, f relleno (color de la zona), w brillo, s sombra (negro translúcido sobre el relleno)
HEART = [
    "..kk...kk..",
    ".kwfk.kffk.",
    "kwfffkfffsk",
    "kfffffffffk",
    "kffffffffsk",
    ".kffffffsk.",
    "..kffffsk..",
    "...kfffk...",
    "....kfk....",
    ".....k.....",
]


# --- primitivas ------------------------------------------------------------------------------------------------------
def runs(rows, x, y, c, ch):
    """Las celdas `ch` de un sprite como corridas horizontales en un solo trazo (sin costuras)."""
    d = []
    for j, row in enumerate(rows):
        i = 0
        while i < len(row):
            if row[i] == ch:
                k = i
                while k < len(row) and row[k] == ch:
                    k += 1
                d.append(f"M{x + i * c:g},{y + j * c:g}h{(k - i) * c:g}v{c:g}h{-(k - i) * c:g}z")
                i = k
            else:
                i += 1
    return "".join(d)


def sprite(rows, x, y, c, pal, extra=None):
    """pal: carácter → color (o «#rrggbb@opacidad»); extra: carácter → atributos (p. ej. data-tm)."""
    out = []
    for ch, color in pal.items():
        d = runs(rows, x, y, c, ch)
        if not d:
            continue
        op = ""
        if "@" in color:
            color, a = color.split("@")
            op = f' fill-opacity="{a}"'
        ex = (extra or {}).get(ch, "")
        out.append(f'<path d="{d}" fill="{color}"{op} {ex}/>')
    return "\n".join(out)


def stepped(x, y, w, h, r=1, s=P):
    """Rectángulo con las esquinas escalonadas en r píxeles."""
    d = f"M{x + r * s},{y} H{x + w - r * s}"
    d += f" v{s} h{s}" * r
    d += f" V{y + h - r * s}"
    d += f" h{-s} v{s}" * r
    d += f" H{x + r * s}"
    d += f" v{-s} h{-s}" * r
    d += f" V{y + r * s}"
    d += f" h{s} v{-s}" * r
    return d + " Z"


def box(x, y, w, h, fill, fill_op=1.0, border=FRAME, r=2, shadow=True, attrs="", fill_attrs=""):
    """Caja de píxeles: sombra dura de 1 P, contorno negro de 1 P, borde de 1 P (opcional) e interior."""
    r1 = max(r - 1, 0)
    o = []
    if shadow:
        o.append(f'<path d="{stepped(x + P, y + P, w, h, r)} {stepped(x, y, w, h, r)}" fill="{INK}" '
                 f'fill-opacity="{SHADOW_OP}" fill-rule="evenodd" {attrs}/>')
    o.append(f'<path d="{stepped(x, y, w, h, r)} {stepped(x + P, y + P, w - 2 * P, h - 2 * P, r1)}" fill="{INK}" '
             f'fill-rule="evenodd" {attrs}/>')
    if border:
        o.append(f'<path d="{stepped(x + P, y + P, w - 2 * P, h - 2 * P, r1)} '
                 f'{stepped(x + 2 * P, y + 2 * P, w - 4 * P, h - 4 * P, r1)}" fill="{border}" fill-rule="evenodd" {attrs}/>')
        inner = (x + 2 * P, y + 2 * P, w - 4 * P, h - 4 * P)
    else:
        inner = (x + P, y + P, w - 2 * P, h - 2 * P)
    o.append(f'<path d="{stepped(*inner, r1)}" fill="{fill}" fill-opacity="{fill_op}" {attrs} {fill_attrs}/>')
    return o


def text(x, y, s, size, fill=WHITE, anchor="start", tm=None, shadow=True, attrs=""):
    """Texto en la fuente de píxeles con sombra dura de un píxel de la fuente (abajo a la derecha)."""
    p = size // 8
    a = "" if anchor == "start" else f' text-anchor="{anchor}"'
    t = f' data-tm="{tm}"' if tm else ""
    base = f'font-family="{FONT}" font-size="{size}"{a}{t} {attrs}'.rstrip()
    o = []
    if shadow:
        flat = re.sub(r' fill="[^"]*"', "", s)
        o.append(f'<text x="{x + p}" y="{y + p}" {base} fill="{INK}">{flat}</text>')
    o.append(f'<text x="{x}" y="{y}" {base} fill="{fill}">{s}</text>')
    return "\n".join(o)


def ink(n, size):
    """Ancho de la tinta de n caracteres (la última columna de la celda 8x8 va vacía)."""
    return (n * 8 - 1) * size // 8


def ceilp(v):
    return int(math.ceil(v / P) * P)


TAB_H = 10 * P   # pestaña: contorno, brillo, 6 P de texto, sombra interior, contorno
TOP = TAB_H // 2  # el marco empieza a media pestaña


def tab(x, y, label, color, icon=None, tm="texto:etiqueta", estado=None, size=40):
    """Pestaña de color que monta el borde superior del marco: ícono + rótulo oscuro. Devuelve (partes, ancho)."""
    p = size // 8
    iw = len(ICONS[icon][0]) * p if icon else 0
    tw = ink(len(label), size)
    w = ceilp(P + 2 * P + (iw + 3 * p if icon else 0) + tw + 2 * P + P)
    attrs = f'data-tm="estado:{estado}"' if estado else ""
    o = [f'<g {attrs}>'] if estado else []
    o += box(x, y, w, TAB_H, color, border=None, r=1)
    o.append(f'<rect x="{x + P}" y="{y + P}" width="{w - 2 * P}" height="{P}" fill="#ffffff" fill-opacity="0.45"/>')
    o.append(f'<rect x="{x + P}" y="{y + TAB_H - 2 * P}" width="{w - 2 * P}" height="{P}" fill="#000000" fill-opacity="0.22"/>')
    base = y + P + (TAB_H - 2 * P - 7 * p) // 2 + 7 * p
    tx = x + 3 * P
    if icon:
        o.append(sprite(ICONS[icon], tx, base - 7 * p, p, {"#": TAB_INK}))
        tx += iw + 3 * p
    o.append(text(tx, base, label, size, fill=TAB_INK, tm=tm, shadow=False))
    if estado:
        o.append("</g>")
    return o, w


def frame(W, H):
    """Marco del widget: ocupa todo el ancho menos la sombra; arriba deja media pestaña."""
    return box(0, TOP, W - P, H - TOP - P, PANEL, PANEL_OP, r=2)


def bands(n, stops):
    """Color de cada segmento por tramos (como las barras de los juegos): stops = [(fracción, color), …]."""
    out = []
    for k in range(n):
        f = (k + 0.5) / n
        c = stops[0][1]
        for t, col in stops:
            if f >= t:
                c = col
        out.append(c)
    return out


def seg_bar(cid, x, y, n, sw, gap, h, colors, bind="barra:valor", attrs="", vertical=False, mirror=False,
            groove=True):
    """Barra de energía por segmentos dentro de un canal negro. El relleno se recorta con un rect que mueve el motor
    (barra:valor), así que los segmentos de color no se deforman. Devuelve (defs, partes)."""
    o = []
    L = n * sw + (n - 1) * gap
    if vertical:
        if groove:
            o.append(f'<rect x="{x - P}" y="{y - P}" width="{h + 2 * P}" height="{L + 2 * P}" fill="{GROOVE}"/>')
        cells = [(x, y + L - (k + 1) * sw - k * gap, h, sw) for k in range(n)]
    else:
        if groove:
            o.append(f'<rect x="{x - P}" y="{y - P}" width="{L + 2 * P}" height="{h + 2 * P}" fill="{GROOVE}"/>')
        cells = [(x + k * (sw + gap), y, sw, h) for k in range(n)]
        if mirror:
            cells = cells[::-1]
    for cx, cy, cw, ch in cells:
        o.append(f'<rect x="{cx}" y="{cy}" width="{cw}" height="{ch}" fill="{OFF}"/>')
    lit = []
    for k, (cx, cy, cw, ch) in enumerate(cells):
        lit.append(f'<rect x="{cx}" y="{cy}" width="{cw}" height="{ch}" fill="{colors[k]}"/>')
        hl = max(P // 2, ch // 4)
        lit.append(f'<rect x="{cx}" y="{cy}" width="{cw}" height="{hl}" fill="#ffffff" fill-opacity="0.45"/>')
        lit.append(f'<rect x="{cx}" y="{cy + ch - hl}" width="{cw}" height="{hl}" fill="#000000" fill-opacity="0.25"/>')
    if vertical:
        clip = (f'<rect x="{x}" y="{y}" width="{h}" height="{L}" data-tm="{bind}" data-eje="y" {attrs}/>')
    elif mirror:
        # crece hacia la izquierda desde x + L: el rect se refleja sobre ese punto
        clip = (f'<rect x="{x + L}" y="{y}" width="{L}" height="{h}" transform="matrix(-1 0 0 1 {2 * (x + L)} 0)" '
                f'data-tm="{bind}" {attrs}/>')
    else:
        clip = f'<rect x="{x}" y="{y}" width="{L}" height="{h}" data-tm="{bind}" {attrs}/>'
    defs = f'<clipPath id="{cid}">{clip}</clipPath>'
    o.append(f'<g clip-path="url(#{cid})">' + "".join(lit) + "</g>")
    return defs, o


def svg(W, H, defs, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">\n'
            f'<defs>\n{defs}\n</defs>\n' + "\n".join(body) + "\n</svg>\n")


def small(x, y, head, tm, sample, anchor="start", size=32, head_fill=DIM, attrs=""):
    """«MAX 54»: rótulo lavanda + valor blanco, separados con dx (un espacio al final de un tspan se pierde)."""
    p = size // 8
    s = f'{head}<tspan dx="{8 * p}" fill="{WHITE}" data-tm="{tm}">{sample}</tspan>'
    return text(x, y, s, size, fill=head_fill, anchor=anchor, attrs=attrs)


SIZES = {}
FILES = {}


def write(iid, W, H, defs, body):
    SIZES[iid] = (W, H)
    FILES[iid] = svg(W, H, "\n".join(defs), body)


# medidas comunes
PAD = 3 * P                    # del borde interior al contenido
X0 = 2 * P + PAD               # primera columna de contenido
ROW = TAB_H + 3 * P            # tope de las cifras (debajo de la pestaña y su sombra)


def pause_tab(x, label="PAUSA"):
    """Pestaña amarilla «▌▌PAUSA» que reemplaza a la del instrumento cuando el cronómetro está detenido."""
    return tab(x, 0, label, YELLOW, icon="pausa", tm=None, estado="pausa")


# --- velocidad, cadencia: cifra + unidad + barra de energía ----------------------------------------------------------
def meter(iid, size, nchars, sample, unit_size=40, max_line=False, stops=None, lim=""):
    p = size // 8
    acc = {"velocidad": GREEN, "ritmo": GREEN, "cadencia": CYAN}[iid]
    xv = X0 + nchars * size                      # borde derecho del texto (la tinta acaba en xv - p)
    base = ROW + 7 * p
    ux = xv + P
    unit_w = ink(len(UNITS[iid]), unit_size)
    right = ux + max(unit_w, ink(7, 32) if max_line else 0)
    pitch = 4 * P
    n = math.ceil((right - X0 + P) / pitch)
    right = X0 + n * pitch - P
    W = right + PAD + 2 * P + P
    by = base + 4 * P
    H = by + 4 * P + PAD + 2 * P + P
    body = frame(W, H)
    t, _ = tab(3 * P, 0, LABELS[iid], acc, icon=iid)
    body += t
    body.append(text(xv, base, sample, size, anchor="end", tm="texto:valor"))
    body.append(text(ux, base, UNITS[iid], unit_size, fill=acc, tm="texto:unidad"))
    if max_line:
        body.append(small(ux, ROW + 28, "MAX", "texto:max", "54"))
    d, b = seg_bar(f"{iid}-lleno", X0, by, n, 3 * P, P, 4 * P, bands(n, stops or [(0, GREEN), (0.6, YELLOW), (0.85, RED)]),
                   attrs=lim)
    body += b
    write(iid, W, H, [d], body)


meter("velocidad", 128, 3, "28", max_line=True)
meter("ritmo", 112, 5, "5:12", unit_size=32, lim='data-min="480" data-max="180"')
meter("cadencia", 128, 3, "88", stops=[(0, CYAN), (0.55, BLUE), (0.85, PURPLE)])


# --- fc: corazón del color de la zona + fila de corazones de vida -----------------------------------------------------
def fc():
    size, p = 128, 16
    c = 12
    hx, hy = X0, ROW
    hw = len(HEART[0]) * c
    xv = hx + hw + 4 * P + 3 * size
    base = ROW + 7 * p
    col = xv + P
    # placa de zona: Z0–Z5 sobre el color de la zona
    zw = ceilp(ink(2, 40) + 4 * P)
    right = col + max(zw, ink(3, 40))
    # fila de vida: 5 corazones chicos; el relleno avanza con la FC (de la mínima redondeada a la máxima del reloj)
    small_heart = HEART
    hc = 6
    sh_w = len(small_heart[0]) * hc
    gap = P
    ly = base + 4 * P
    lives = 5
    fill_d, k_d, w_d = [], [], []
    for n in range(lives):
        x = X0 + n * (sh_w + gap)
        fill_d.append(runs(small_heart, x, ly, hc, "f") + runs(small_heart, x, ly, hc, "s") + runs(small_heart, x, ly, hc, "w"))
        k_d.append(runs(small_heart, x, ly, hc, "k"))
        w_d.append(runs(small_heart, x, ly, hc, "w"))
    lives_w = lives * sh_w + (lives - 1) * gap
    right = max(right, X0 + lives_w + 4 * P + ink(7, 32))
    W = right + PAD + 2 * P + P
    H = ly + len(small_heart) * hc + PAD + 2 * P + P
    body = frame(W, H)
    t, _ = tab(3 * P, 0, LABELS["fc"], RED, icon="fc")
    body += t
    body.append(sprite(HEART, hx, hy, c, {"f": RED, "k": INK, "w": WHITE, "s": "#000000@0.28"},
                       extra={"f": 'data-tm="zona:fill"'}))
    body.append(text(xv, base, "148", size, anchor="end", tm="texto:valor"))
    # placa de zona
    zx, zy = col, ROW
    body += box(zx, zy, zw, 8 * P, RED, border=None, r=1, fill_attrs='data-tm="zona:fill"')
    body.append(f'<rect x="{zx + P}" y="{zy + P}" width="{zw - 2 * P}" height="{P}" fill="#ffffff" fill-opacity="0.4"/>')
    body.append(text(zx + 2 * P, zy + P + (6 * P - 35) // 2 + 35, "Z3", 40, fill=TAB_INK, tm="texto:zona", shadow=False))
    body.append(text(col, base, UNITS["fc"], 40, fill=RED, tm="texto:unidad"))
    # corazones de vida
    body.append(f'<path d="{"".join(fill_d)}" fill="{OFF}"/>')
    defs = [f'<clipPath id="vida"><path d="{"".join(fill_d)}"/></clipPath>']
    body.append(f'<g clip-path="url(#vida)"><rect x="{X0}" y="{ly}" width="{lives_w}" height="{len(small_heart) * hc}" '
                f'fill="{RED}" data-tm="barra:valor; zona:fill"/>'
                f'<rect x="{X0}" y="{ly + 5 * hc}" width="{lives_w}" height="{5 * hc}" fill="#000000" fill-opacity="0.22"/></g>')
    body.append(f'<path d="{"".join(w_d)}" fill="{WHITE}" fill-opacity="0.85"/>')
    body.append(f'<path d="{"".join(k_d)}" fill="{INK}"/>')
    body.append(small(right, ly + 6 * hc + 28 // 2, "MAX", "texto:max", "172", anchor="end"))
    write("fc", W, H, defs, body)


fc()


# --- sprites calculados ----------------------------------------------------------------------------------------------
def grid(n, m, layers):
    """Sprite de n×m celdas a partir de capas [(celdas, carácter)]; las últimas pisan a las primeras."""
    g = [["."] * n for _ in range(m)]
    for cells, ch in layers:
        for i, j in cells:
            if 0 <= i < n and 0 <= j < m:
                g[j][i] = ch
    return ["".join(r) for r in g]


def disc(n, cx, cy, r):
    return {(i, j) for j in range(n) for i in range(n) if (i - cx) ** 2 + (j - cy) ** 2 <= r * r}


SUN = grid(11, 11, [
    ({(5, 0), (0, 5), (10, 5), (5, 10), (1, 1), (9, 1), (1, 9), (9, 9)}, "o"),
    (disc(11, 5, 5, 3.7), "y"),
    ({(6, 8), (7, 7), (8, 6), (7, 8), (8, 7)}, "o"),
    ({(3, 4), (4, 3), (3, 5)}, "w"),
])
MOON = grid(11, 11, [
    (disc(11, 5, 5, 4.6) - disc(11, 7.4, 3.4, 4.1), "m"),
    ({(2, 4), (2, 5)}, "w"),
])
ORB = [
    "..kkk..",
    ".kyyyk.",
    "kywyyyk",
    "kyyyyyk",
    "kyyyyok",
    ".kyyok.",
    "..kkk..",
]
ORB_PAL = {"k": INK, "y": YELLOW, "w": WHITE, "o": ORANGE}
FLAG = ["#w#w#w", "w#w#w#", "#w#w#w", "w#w#w#", "k.....", "k.....", "k.....", "k....."]
FLAG_PAL = {"#": INK, "w": WHITE, "k": WHITE}
RAMP_UP = ["".join("h" if i == 7 - j else ("#" if i > 7 - j else ".") for i in range(8)) for j in range(8)]
RAMP_DN = [r[::-1] for r in RAMP_UP]
THERMO = [
    "..kkk..",
    ".kgggk.",
    ".kgggk.",
    ".kgggk.",
    ".kgggk.",
    ".kgggk.",
    ".kgggk.",
    ".kgggk.",
    ".kgggk.",
    ".kgggk.",
    ".krrrk.",
    "krrrrrk",
    "krwrrrk",
    "krrrrrk",
    ".kkkkk.",
]


def player(cell=6, tag=True):
    """El jugador: orbe de píxeles con destellos en las esquinas (el «parpadeo» quieto) y «1P» encima."""
    w = len(ORB[0]) * cell
    o = [sprite(ORB, -w / 2, -w / 2, cell, ORB_PAL)]
    s = cell
    d = w / 2 + s
    sp = "".join(f"M{x:g},{y:g}h{s}v{s}h{-s}z" for x, y in ((-d - s, -d - s), (d, -d - s), (-d - s, d), (d, d)))
    o.append(f'<path d="{sp}" fill="{WHITE}"/>')
    if tag:
        o.append(text(-ink(2, 32) / 2, -d - 2 * s, "1P", 32, fill=WHITE))
    return "".join(o)


# --- potencia: barra vertical de energía (tipo Mega Man) + cifra -------------------------------------------------------
def potencia():
    size, p = 112, 14                          # cuatro cifras: un sprint puede pasar de 999 W
    base = ROW + 7 * p
    n, sw, gap, bw = 8, P, P // 2, 6 * P
    L = n * sw + (n - 1) * gap
    bx, by = X0 + P, base - L
    xv = bx + bw + P + 3 * P + 4 * size
    ux = xv + P
    right = ceilp(ux + ink(1, 40))
    W = right + PAD + 2 * P + P
    H = max(by + L + P, base) + PAD + 2 * P + P
    body = frame(W, H)
    t, _ = tab(3 * P, 0, LABELS["potencia"], YELLOW, icon="potencia")
    body += t
    d, b = seg_bar("energia", bx, by, n, sw, gap, bw, bands(n, [(0, YELLOW), (0.5, ORANGE), (0.8, RED)]), vertical=True)
    body += b
    body.append(text(xv, base, "236", size, anchor="end", tm="texto:valor"))
    body.append(text(ux, base, UNITS["potencia"], 40, fill=YELLOW, tm="texto:unidad"))
    write("potencia", W, H, [d], body)


potencia()


# --- pendiente: rampa que cambia (sube, baja, plano) + barra con el cero al centro ------------------------------------
def pendiente():
    size, p = 128, 16
    base = ROW + 7 * p
    c = 12
    rw = 8 * c
    sx, sy = X0, ROW + (7 * p - rw) // 2
    xv = sx + rw + 4 * P + 3 * size
    ux = xv + P
    pitch = 4 * P
    n = math.ceil((ux + ink(1, 40) - X0 + P) / pitch)
    n += 1 - n % 2                                   # impar: el segmento del centro es el cero
    m = n // 2
    right = X0 + n * pitch - P
    W = right + PAD + 2 * P + P
    by = base + 4 * P
    H = by + 4 * P + PAD + 2 * P + P
    body = frame(W, H)
    t, _ = tab(3 * P, 0, LABELS["pendiente"], ORANGE, icon="pendiente")
    body += t
    # tres rampas en el mismo lugar; opacidad:valor con un escalón de 0.01 % hace de interruptor
    up = sprite(RAMP_UP, sx, sy, c, {"#": ORANGE, "h": YELLOW})
    dn = sprite(RAMP_DN, sx, sy, c, {"#": CYAN, "h": WHITE})
    flat = (f'<rect x="{sx}" y="{sy + rw - 2 * c}" width="{rw}" height="{2 * c}" fill="{WHITE}"/>'
            f'<rect x="{sx}" y="{sy + rw - 2 * c}" width="{rw}" height="{c // 2}" fill="{YELLOW}"/>')
    body.append(f'<g data-tm="opacidad:valor" data-min="0.49" data-max="0.5">{up}</g>')
    body.append(f'<g data-tm="opacidad:valor" data-min="-0.49" data-max="-0.5">{dn}</g>')
    body.append(f'<g data-tm="opacidad:valor" data-min="0.5" data-max="0.49"><g data-tm="opacidad:valor" '
                f'data-min="-0.5" data-max="-0.49">{flat}</g></g>')
    body.append(text(xv, base, "+6", size, anchor="end", tm="texto:valor"))
    body.append(text(ux, base, UNITS["pendiente"], 40, fill=ORANGE, tm="texto:unidad"))
    # barra: canal, cero al centro, bajada hacia la izquierda y subida hacia la derecha (±15 %); bajo ±0.5 se ve el 0
    L = n * pitch - P
    body.append(f'<rect x="{X0 - P}" y="{by - P}" width="{L + 2 * P}" height="{4 * P + 2 * P}" fill="{GROOVE}"/>')
    cx0 = X0 + m * pitch
    body.append(f'<rect x="{cx0}" y="{by}" width="{3 * P}" height="{4 * P}" fill="{WHITE}"/>')
    body.append(f'<rect x="{cx0}" y="{by + 3 * P}" width="{3 * P}" height="{P}" fill="#000000" fill-opacity="0.25"/>')
    d1, b1 = seg_bar("sube", cx0 + pitch, by, m, 3 * P, P, 4 * P, bands(m, [(0, YELLOW), (0.45, ORANGE), (0.75, RED)]),
                     attrs='data-min="0.5" data-max="15"', groove=False)
    d2, b2 = seg_bar("baja", X0, by, m, 3 * P, P, 4 * P, bands(m, [(0, CYAN), (0.45, BLUE), (0.75, PURPLE)]),
                     attrs='data-min="-0.5" data-max="-15"', mirror=True, groove=False)
    body += b1 + b2
    write("pendiente", W, H, [d1, d2], body)


pendiente()


# --- temperatura: termómetro de píxeles que se llena ------------------------------------------------------------------
def temperatura():
    size, p = 128, 16
    base = ROW + 7 * p
    c = P
    tw, th = len(THERMO[0]) * c, len(THERMO) * c
    sx, sy = X0, base - th + 2 * P
    xv = sx + tw + 4 * P + 3 * size
    ux = xv + P
    right = ceilp(ux + ink(2, 40))
    W = right + PAD + 2 * P + P
    H = max(sy + th, base) + PAD + 2 * P + P
    body = frame(W, H)
    t, _ = tab(3 * P, 0, LABELS["temperatura"], ORANGE, icon="temperatura")
    body += t
    body.append(sprite(THERMO, sx, sy, c, {"k": WHITE, "g": OFF, "r": RED, "w": WHITE}))
    # columna: de 0 a 40 °C, crece hacia arriba desde el bulbo
    body.append(f'<rect x="{sx + 2 * c}" y="{sy + c}" width="{3 * c}" height="{10 * c}" fill="{RED}" '
                f'data-tm="barra:valor" data-eje="y" data-min="0" data-max="40"/>')
    body.append(f'<rect x="{sx + 2 * c}" y="{sy + c}" width="{c}" height="{10 * c}" fill="#ffffff" fill-opacity="0.35"/>')
    ticks = "".join(f"M{sx + tw},{sy + c + k * 2 * c}h{c if k % 2 else 2 * c}v{c // 2}h{-(c if k % 2 else 2 * c)}z" for k in range(5))
    body.append(f'<path d="{ticks}" fill="{WHITE}" fill-opacity="0.7"/>')
    body.append(text(xv, base, "23", size, anchor="end", tm="texto:valor"))
    body.append(text(ux, base, UNITS["temperatura"], 40, fill=ORANGE, tm="texto:unidad"))
    write("temperatura", W, H, [], body)


temperatura()


# --- hora: sol o luna según la hora + cifra ---------------------------------------------------------------------------
def hora():
    size, p = 112, 14
    base = ROW + 7 * p
    c = 10
    sw = 11 * c
    sx, sy = X0, ROW + (7 * p - sw) // 2
    xv = sx + sw + 4 * P + 5 * size
    right = ceilp(xv - p)
    W = right + PAD + 2 * P + P
    H = base + PAD + 2 * P + P + P
    body = frame(W, H)
    t, _ = tab(3 * P, 0, LABELS["hora"], PURPLE, icon="hora", estado="activo,sindatos,fin")
    body += t
    t, _ = pause_tab(3 * P)
    body += t
    sun = sprite(SUN, sx, sy, c, {"o": ORANGE, "y": YELLOW, "w": WHITE})
    moon = sprite(MOON, sx, sy, c, {"m": "#fff1b8", "w": WHITE})
    # sol de 7:00 a 18:30 y luna de 19:00 a 6:30, con media hora de fundido (opacidad con data-min/max en segundos)
    body.append(f'<g data-tm="opacidad:valor" data-min="68400" data-max="66600"><g data-tm="opacidad:valor" '
                f'data-min="23400" data-max="25200">{sun}</g></g>')
    body.append(f'<g data-tm="opacidad:valor" data-min="66600" data-max="68400">{moon}</g>')
    body.append(f'<g data-tm="opacidad:valor" data-min="25200" data-max="23400">{moon}</g>')
    body.append(text(xv, base, "18:42", size, anchor="end", tm="texto:valor"))
    write("hora", W, H, [], body)


hora()


# --- distancia: marcador con ceros a la izquierda + avance hacia la meta -----------------------------------------------
def distancia():
    size, p = 112, 14
    dsz, dp = 80, 10
    base = ROW + 7 * p
    cells = 4
    xe = X0 + cells * size                       # fin de la parte entera (text-anchor end)
    xd = xe - 3 * dp                             # los decimales empiezan con el punto pegado a la cifra
    ux = xd + 3 * dsz + P
    right = ceilp(ux + ink(2, 40))
    W = right + PAD + 2 * P + P
    by = base + 4 * P
    H = by + 2 * P + P + PAD + 2 * P + P
    body = frame(W, H)
    t, _ = tab(3 * P, 0, LABELS["distancia"], YELLOW, icon="distancia", estado="activo,sindatos,fin")
    body += t
    t, _ = pause_tab(3 * P)
    body += t
    # ceros de relleno: cada uno se ve solo mientras la cifra entera no llega a esa columna (opacidad como interruptor)
    for k, lim in ((2, 9.995), (3, 99.995), (4, 999.995)):
        z = text(xe - k * size, base, "0", size, fill="#5d55a8", shadow=False)
        body.append(f'<g data-tm="opacidad:valor" data-min="{lim}" data-max="{lim - 0.0001:.4f}">{z}</g>')
    body.append(text(xe, base, "12", size, anchor="end", tm="texto:entero"))
    body.append(text(xd, base, ".34", dsz, tm="texto:decimal"))
    body.append(text(ux, base, UNITS["distancia"], 40, fill=YELLOW, tm="texto:unidad"))
    # fila de abajo: avance (de 0 al total) + bandera + total como «HI»
    hi_w = ink(9, 32)
    fx = right - hi_w - 2 * P - 6 * 5
    n = (fx - 3 * P - X0 + P) // (3 * P)
    d, b = seg_bar("avance", X0, by, n, 2 * P, P, 2 * P, [YELLOW] * n)
    body += b
    body.append(sprite(FLAG, fx, by + P - 4 * 5, 5, FLAG_PAL))
    body.append(small(right, by + 2 * P - 2, "HI", "texto:total", "37.13", anchor="end", head_fill=RED))
    write("distancia", W, H, [d], body)


distancia()


# --- ruta: mapa de puntos que el jugador se va comiendo ---------------------------------------------------------------
def ruta():
    mw, mh = 520, 456
    right = X0 + mw
    W = right + PAD + 2 * P + P
    my = ROW + 5 * P + 2 * P
    H = my + mh + PAD + 2 * P + P
    body = frame(W, H)
    t, _ = tab(3 * P, 0, LABELS["ruta"], PINK, icon="ruta", estado="activo,sindatos,fin")
    body += t
    t, _ = pause_tab(3 * P)
    body += t
    # avance: segmentos + porcentaje
    pct_w = ink(4, 40)
    n = (mw - pct_w - 2 * P + P) // (2 * P)
    d0, b0 = seg_bar("avance", X0, ROW + P, n, P + P // 2, P // 2, 3 * P, [PINK] * n)
    body += b0
    body.append(text(right + 5, ROW + 4 * P, "42%", 40, anchor="end", tm="texto:valor"))
    # fondo del mapa con retícula
    body.append(f'<rect x="{X0 - P}" y="{my - P}" width="{mw + 2 * P}" height="{mh + 2 * P}" fill="{GROOVE}" fill-opacity="0.55"/>')
    gl = "".join(f"M{x},{my}v{mh}" for x in range(X0 + 4 * P, right, 8 * P)) + \
        "".join(f"M{X0},{y}h{mw}" for y in range(my + 4 * P, my + mh, 8 * P))
    body.append(f'<path d="{gl}" stroke="{WHITE}" stroke-opacity="0.07" stroke-width="2"/>')
    inset = 5 * P
    geo = f'data-x="{X0 + inset}" data-y="{my + inset}" data-w="{mw - 2 * inset}" data-h="{mh - 2 * inset}"'
    defs = [d0,
            f'<mask id="comido" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}">'
            f'<rect x="0" y="0" width="{W}" height="{H}" fill="#ffffff"/>'
            f'<path d="" fill="none" stroke="#000000" stroke-width="26" stroke-linecap="round" stroke-linejoin="round" '
            f'data-tm="ruta:hecha" {geo}/></mask>']
    # bolitas por delante (se borran donde ya pasó el jugador), rastro por detrás
    body.append(f'<path d="" fill="none" stroke="#ffe7a8" stroke-width="10" stroke-dasharray="10 20" '
                f'mask="url(#comido)" data-tm="ruta:completa" {geo}/>')
    body.append(f'<path d="" fill="none" stroke="{INK}" stroke-width="18" stroke-linecap="square" stroke-linejoin="bevel" '
                f'data-tm="ruta:hecha" {geo}/>')
    body.append(f'<path d="" fill="none" stroke="{PINK}" stroke-width="8" stroke-linecap="square" stroke-linejoin="bevel" '
                f'data-tm="ruta:hecha" {geo}/>')
    body.append(f'<g data-tm="ruta:punto" {geo}>{player()}</g>')
    write("ruta", W, H, defs, body)


ruta()


# --- altitud: cifra + terreno de bloques con pasto + el jugador -------------------------------------------------------
def altitud():
    size, p = 112, 14
    base = ROW + 7 * p
    xv = X0 + 5 * size
    ux = xv + P
    right = ceilp(ux + ink(1, 40) + 7 * P + ink(9, 32))
    W = right + PAD + 2 * P + P
    bx, by, bw, bh = X0, base + 5 * P, right - X0, 25 * P
    H = by + bh + PAD + 2 * P + P
    body = frame(W, H)
    t, _ = tab(3 * P, 0, LABELS["altitud"], LIME, icon="altitud", estado="activo,sindatos,fin")
    body += t
    t, _ = pause_tab(3 * P)
    body += t
    body.append(text(xv, base, "2,295", size, anchor="end", tm="texto:valor"))
    body.append(text(ux, base, UNITS["altitud"], 40, fill=LIME, tm="texto:unidad"))
    body.append(small(right, ROW + 28, "MAX", "texto:max", "2,402", anchor="end"))
    body.append(small(right, base, "MIN", "texto:min", "2,110", anchor="end"))
    geo = f'data-x="{bx}" data-y="{by}" data-w="{bw}" data-h="{bh}"'
    defs = [f'<pattern id="bloque" patternUnits="userSpaceOnUse" x="{bx}" y="{by}" width="{2 * P}" height="{2 * P}">'
            f'<rect width="{2 * P - 2}" height="{2 * P - 2}" fill="#ffffff"/></pattern>',
            f'<mask id="bloques" maskUnits="userSpaceOnUse" x="{bx}" y="{by - P}" width="{bw}" height="{bh + P}">'
            f'<rect x="{bx}" y="{by - P}" width="{bw}" height="{bh + P}" fill="url(#bloque)"/></mask>',
            f'<clipPath id="caja"><rect x="{bx}" y="{by}" width="{bw}" height="{bh}"/></clipPath>']
    body.append(f'<rect x="{bx - P}" y="{by - P}" width="{bw + 2 * P}" height="{bh + 2 * P}" fill="{GROOVE}" fill-opacity="0.55"/>')
    body.append(f'<g mask="url(#bloques)">'
                f'<path d="" fill="#ffffff" fill-opacity="0.16" data-tm="perfil:completo" data-relleno="1" {geo}/>'
                f'<path d="" fill="{BROWN}" data-tm="perfil:hecho" data-relleno="1" {geo}/></g>')
    body.append(f'<path d="" fill="none" stroke="#ffffff" stroke-opacity="0.55" stroke-width="6" stroke-dasharray="6 14" '
                f'data-tm="perfil:completo" {geo}/>')
    body.append(f'<path d="" fill="none" stroke="{GREEN}" stroke-width="12" stroke-linecap="square" stroke-linejoin="bevel" data-tm="perfil:hecho" {geo}/>')
    # la guía vertical va recortada a la caja; el jugador puede asomar por arriba
    body.append(f'<g clip-path="url(#caja)"><g data-tm="perfil:punto" {geo}>'
                f'<rect x="-2" y="0" width="4" height="{bh}" fill="#ffffff" fill-opacity="0.5"/></g></g>')
    body.append(f'<g data-tm="perfil:punto" {geo}>{player(cell=5, tag=False)}</g>')
    write("altitud", W, H, defs, body)


altitud()


# --- tiempo: cronómetro de nivel, con pantallas de pausa y de meta ----------------------------------------------------
def tiempo():
    size, p = 112, 14
    base = ROW + 7 * p
    xv = X0 + 7 * size
    right = ceilp(xv - p)
    W = right + PAD + 2 * P + P
    by = base + 4 * P
    H = by + 2 * P + P + PAD + 2 * P + P
    body = frame(W, H)
    t, _ = tab(3 * P, 0, LABELS["tiempo"], CYAN, icon="tiempo", estado="activo,sindatos")
    body += t
    t, _ = pause_tab(3 * P)
    body += t
    t, _ = tab(3 * P, 0, "META", GREEN, icon="meta", tm=None, estado="fin")
    body += t
    body.append(text(xv, base, "1:23:45", size, anchor="end", tm="texto:valor; estado:activo,sindatos,fin"))
    body.append(text(xv, base, "1:23:45", size, anchor="end", fill=DIM, tm="texto:valor; estado:pausa"))
    # fila de abajo: avance del nivel (cronómetro / total) + bandera + total
    tot_w = ink(7, 32)
    fx = right - tot_w - 2 * P - 6 * 5
    n = (fx - 3 * P - X0 + P) // (3 * P)
    d, b = seg_bar("nivel", X0, by, n, 2 * P, P, 2 * P, bands(n, [(0, CYAN), (0.25, BLUE), (0.5, PURPLE), (0.75, PINK)]))
    body.append('<g data-tm="estado:activo,sindatos,fin">')
    body += b
    body.append(sprite(FLAG, fx, by + P - 4 * 5, 5, FLAG_PAL))
    body.append(text(right + 4, by + 2 * P - 2, "57:58", 32, anchor="end", tm="texto:total"))
    body.append("</g>")
    body.append(f'<g data-tm="estado:pausa">{text(X0, by + 2 * P + 2, "PULSA START", 40, fill=YELLOW)}</g>')
    write("tiempo", W, H, [d], body)


tiempo()


# --- escribir ---------------------------------------------------------------------------------------------------------
for iid, svg_text in FILES.items():
    with open(os.path.join(OUT, "widgets", f"{iid}.svg"), "w") as f:
        f.write(svg_text)

# disposición en 3840×2160 como un HUD: marcadores arriba, mapa a la derecha, vida y energía abajo
CW, CH, M, G = 3840, 2160, 96, 48


def sz(k):
    return SIZES[k]


px = {}
px["tiempo"] = (M, M)
px["distancia"] = (CW - M - sz("distancia")[0], M)
px["hora"] = (M + sz("tiempo")[0] + G, M)
px["temperatura"] = (px["hora"][0] + sz("hora")[0] + G, M)
px["ruta"] = (CW - M - sz("ruta")[0], M + sz("distancia")[1] + G)
px["altitud"] = (CW - M - sz("altitud")[0], CH - M - sz("altitud")[1])
px["fc"] = (M, CH - M - sz("fc")[1])
px["velocidad"] = (M + sz("fc")[0] + G, CH - M - sz("velocidad")[1])
px["ritmo"] = (M + sz("fc")[0] + G, CH - M - sz("ritmo")[1])
px["cadencia"] = (px["ritmo"][0] + max(sz("velocidad")[0], sz("ritmo")[0]) + G, CH - M - sz("cadencia")[1])
px["potencia"] = (M, px["fc"][1] - G - sz("potencia")[1])
px["pendiente"] = (CW - M - sz("pendiente")[0], px["altitud"][1] - G - sz("pendiente")[1])

tema = {
    "nombre": "Arcade",
    "descripcion": ("HUD de videojuego de 16 bits: marcos de píxeles con sombra dura, pestañas de colores, corazón del "
                    "color de la zona, barras de energía por segmentos, marcador con ceros, mapa de bolitas con el "
                    "jugador 1P y pantalla de PAUSA."),
    "autor": "frai",
    "version": 1,
    "lienzo": {"ancho": CW, "alto": CH},
    "colores_zonas": ["#9aa6c8", "#3d8bff", "#33e05a", "#ffd23c", "#ff9a2e", "#ff3a4c"],
    "etiquetas": {k: v for k, v in LABELS.items() if k == "fc"},
    "unidades": UNITS,
    "disposicion": {k: {"x": round(x / CW, 4), "y": round(y / CH, 4)} for k, (x, y) in px.items()},
    "en_pausa": "ocultar",
}
assert len(tema["descripcion"]) <= 280, len(tema["descripcion"])
with open(os.path.join(OUT, "tema.json"), "w") as f:
    json.dump(tema, f, ensure_ascii=False, indent=2)
    f.write("\n")

# comprobación: nada fuera del cuadro ni encimado (velocidad y ritmo nunca van juntos)
boxes = {k: (x, y, x + sz(k)[0], y + sz(k)[1]) for k, (x, y) in px.items()}
for k, b in boxes.items():
    if b[0] < 0 or b[1] < 0 or b[2] > CW or b[3] > CH:
        print("fuera del cuadro:", k, b)
ks = sorted(boxes)
for i in range(len(ks)):
    for j in range(i + 1, len(ks)):
        a, b = boxes[ks[i]], boxes[ks[j]]
        if {ks[i], ks[j]} != {"velocidad", "ritmo"} and a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
            print("solape:", ks[i], ks[j])
print(json.dumps(SIZES))
