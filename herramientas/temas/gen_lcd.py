"""Genera el tema LCD: pantallas de reloj de exteriores (LCD reflectivo gris verdoso, bisel oscuro, ventana redonda)."""
import json
import math
import os
import sys

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out", "lcd")
os.makedirs(os.path.join(OUT, "widgets"), exist_ok=True)

INK = "#1a2016"
P_TOP, P_BOT = "#cad6b7", "#a7b594"
W_TOP, W_BOT = "#bcc9a7", "#9dac8a"
B_TOP, B_BOT = "#4a5244", "#121510"
LAB = "'Px IBM VGA8'"
DIG = "'Px ToshibaLCD 8x8'"
GHOST = 0.09


def arc(cx, cy, r, a0, a1):
    def pt(a):
        rad = math.radians(a)
        return cx + r * math.sin(rad), cy - r * math.cos(rad)
    x0, y0 = pt(a0)
    x1, y1 = pt(a1)
    large = 1 if abs(a1 - a0) > 180 else 0
    sweep = 1 if a1 >= a0 else 0
    return f"M{x0:.1f},{y0:.1f} A{r:.1f},{r:.1f} 0 {large} {sweep} {x1:.1f},{y1:.1f}"


def pix(rows, cx, cy, u, fill=INK, extra=""):
    """Icono de píxeles (filas de '#' y '.') centrado en cx, cy con píxel de u."""
    h, w = len(rows), max(len(r) for r in rows)
    x0, y0 = cx - w * u / 2, cy - h * u / 2
    d = []
    for j, row in enumerate(rows):
        i = 0
        while i < len(row):
            if row[i] == "#":
                k = i
                while k < len(row) and row[k] == "#":
                    k += 1
                d.append(f"M{x0 + i * u:.1f},{y0 + j * u:.1f}h{(k - i) * u:.1f}v{u:.1f}h{-(k - i) * u:.1f}z")
                i = k
            else:
                i += 1
    return f'<path d="{" ".join(d)}" fill="{fill}" {extra}/>'


ICONS = {
    "chevron": ["##...##..", ".##...##.", "..##...##", "...##...#", "..##...##", ".##...##.", "##...##.."],
    "heart": [".##...##.", "####.####", "#########", "#########", ".#######.", "..#####..", "...###...", "....#...."],
    "shoe": ["...###.....", "...####....", "...#####...", "..########.", "###########", "###########"],
    "crank": ["...###...", ".##...##.", ".#.....#.", "#...#...#", "#..###..#", "#...#...#", ".#.....#.", ".##...##.", "...###..."],
    "bolt": ["....###", "...###.", "..###..", ".######", "...###.", "..###..", ".###...", "###....", "##....."],
    "mountain": [".....#......", "....###.....", "...#####.#..", "..#######.#.", ".###########", "############"],
    "flag": ["#.......", "######..", "#######.", "######..", "#.......", "#.......", "#.......", "#......."],
    "watch": ["..###..", "...#...", ".#####.", "#..#..#", "#..##.#", "#.....#", ".#####."],
    "pause": ["##.##", "##.##", "##.##", "##.##", "##.##", "##.##"],
}


DEFS = f'''<defs>
<linearGradient id="bz" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{B_TOP}"/><stop offset="1" stop-color="{B_BOT}"/></linearGradient>
<linearGradient id="lcd" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{P_TOP}"/><stop offset="1" stop-color="{P_BOT}"/></linearGradient>
<linearGradient id="win" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{W_TOP}"/><stop offset="1" stop-color="{W_BOT}"/></linearGradient>
<linearGradient id="brillo" x1="0" y1="0" x2="0.6" y2="1"><stop offset="0" stop-color="#ffffff" stop-opacity="0.20"/><stop offset="0.5" stop-color="#ffffff" stop-opacity="0"/></linearGradient>
<filter id="sombra" x="-8%" y="-8%" width="116%" height="122%"><feGaussianBlur in="SourceAlpha" stdDeviation="5"/><feOffset dy="4" result="b"/><feComponentTransfer in="b" result="s"><feFuncA type="linear" slope="0.6"/></feComponentTransfer><feMerge><feMergeNode in="s"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
'''


class Frame:
    """Bisel con la ventana redonda arriba a la derecha (sobresale del rectángulo), panel LCD y franja invertida."""

    def __init__(self, W, H, m=14, bump=44, Rb=86, ring=14):
        self.W, self.H, self.m = W, H, m
        self.bx, self.by, self.bw, self.bh = m, m + bump, W - 2 * m, H - 2 * m - bump
        self.px, self.py, self.pw, self.ph = self.bx + 12, self.by + 12, self.bw - 24, self.bh - 24
        self.cx, self.cy, self.Rb, self.R = W - m - Rb, m + Rb, Rb, Rb - ring
        self.sx0, self.sy0 = self.px + 14, self.py + 14
        self.sx1, self.sh = self.cx - Rb - 12, 50
        self.right = self.px + self.pw - 18          # borde derecho de las cifras
        self.sub_y = self.sy0 + self.sh + 42         # línea secundaria bajo la franja
        self.base = self.py + self.ph - 20           # línea base de las cifras grandes

    def back(self, extra_defs="", win_fill="url(#win)", win_bind=""):
        W, H = self.W, self.H
        o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
             DEFS + extra_defs + f'<clipPath id="panel"><rect x="{self.px}" y="{self.py}" width="{self.pw}" height="{self.ph}" rx="22"/></clipPath>\n</defs>',
             f'<g filter="url(#sombra)"><rect x="{self.bx}" y="{self.by}" width="{self.bw}" height="{self.bh}" rx="36" fill="url(#bz)"/>'
             f'<circle cx="{self.cx}" cy="{self.cy}" r="{self.Rb}" fill="url(#bz)"/></g>',
             f'<rect x="{self.bx + 1.5}" y="{self.by + 1.5}" width="{self.bw - 3}" height="{self.bh - 3}" rx="35" fill="none" stroke="#ffffff" stroke-opacity="0.10" stroke-width="2"/>',
             f'<rect x="{self.px}" y="{self.py}" width="{self.pw}" height="{self.ph}" rx="22" fill="url(#lcd)"/>',
             # sombra interior del cristal, arriba
             f'<rect x="{self.px}" y="{self.py}" width="{self.pw}" height="10" fill="{INK}" fill-opacity="0.10" clip-path="url(#panel)"/>',
             f'<circle cx="{self.cx}" cy="{self.cy}" r="{self.Rb}" fill="url(#bz)"/>',
             f'<circle cx="{self.cx}" cy="{self.cy}" r="{self.R}" fill="{win_fill}" {win_bind}/>',
             f'<circle cx="{self.cx}" cy="{self.cy}" r="{self.R - 2}" fill="none" stroke="{INK}" stroke-opacity="0.22" stroke-width="4"/>']
        return o

    def strip(self, label_bind="texto:etiqueta", label="", right=None, x1=None, extra=""):
        x1 = x1 or self.sx1
        o = [f'<rect x="{self.sx0}" y="{self.sy0}" width="{x1 - self.sx0}" height="{self.sh}" rx="6" fill="{INK}" {extra}/>']
        if label_bind is not None:
            o.append(f'<text x="{self.sx0 + 16}" y="{self.sy0 + 36}" font-family="{LAB}" font-size="32" letter-spacing="3" fill="{P_TOP}" data-tm="{label_bind}">{label}</text>')
        if right:
            o.append(f'<text x="{x1 - 14}" y="{self.sy0 + 36}" font-family="{LAB}" font-size="32" letter-spacing="1" fill="{P_TOP}" text-anchor="end" {right[0]}>{right[1]}</text>')
        return o

    def glare(self):
        return [f'<rect x="{self.px}" y="{self.py}" width="{self.pw}" height="{self.ph}" rx="22" fill="url(#brillo)"/>']

    def ring(self, bind="arco:valor", r=None, w=12, a0=-135, a1=135, nseg=20, attrs=""):
        r = r or self.R - 16
        L = r * math.radians(a1 - a0)
        per = L / nseg
        dash, gap = per * 0.74, per * 0.26
        da = f'stroke-dasharray="{dash:.2f} {gap:.2f}"'
        return [f'<path d="{arc(self.cx, self.cy, r, a0, a1)}" fill="none" stroke="{INK}" stroke-opacity="{GHOST + 0.04}" stroke-width="{w}" {da}/>',
                f'<path d="" fill="none" stroke="{INK}" stroke-width="{w}" {da} data-tm="{bind}" data-cx="{self.cx}" data-cy="{self.cy}" data-r="{r}" data-a0="{a0}" data-a1="{a1}" {attrs}/>']


def digits(xr, yb, size, ghost, sample, bind="texto:valor", sx=0.62, anchor="end"):
    X = xr / sx
    t = f'<text x="{X:.1f}" y="{yb}" transform="scale({sx} 1)" font-family="{DIG}" font-size="{size}" text-anchor="{anchor}" fill="{INK}"'
    return [f'{t} fill-opacity="{GHOST}">{ghost}</text>', f'{t} data-tm="{bind}">{sample}</text>']


def sub(F, html, x=None):
    x = x or F.sx0
    return [f'<text x="{x}" y="{F.sub_y}" font-family="{LAB}" font-size="32" letter-spacing="1" fill="{INK}">{html}</text>']


def write(name, parts):
    parts = parts + ["</svg>"]
    with open(os.path.join(OUT, "widgets", f"{name}.svg"), "w") as f:
        f.write("\n".join(parts) + "\n")


UNIT = ('data-tm="texto:unidad"', None)


def unit(sample):
    return ('data-tm="texto:unidad"', sample)


# --- instrumentos de una cifra grande ----------------------------------------------------------------------------
def gauge(name, label, unit_s, ghost, sample, icon, sub_html=None, sx=0.62, ring_attrs="", icon_u=6, size=192,
          win_fill="url(#win)", win_bind="", icon_extra=None, W=660, H=410):
    F = Frame(W, H)
    o = F.back(win_fill=win_fill, win_bind=win_bind)
    o += F.strip(label=label, right=unit(unit_s))
    if sub_html:
        o += sub(F, sub_html)
    o += F.ring(attrs=ring_attrs)
    if icon:
        o.append(pix(ICONS[icon], F.cx, F.cy, icon_u))
    if icon_extra:
        o += icon_extra(F)
    o += digits(F.right, F.base, size, ghost, sample, sx=sx)
    o += F.glare()
    write(name, o)
    return F


sizes = {}

F = gauge("velocidad", "VELOCIDAD", "km/h", "888", "28", "chevron", sub_html='MAX <tspan data-tm="texto:max">54</tspan>')
sizes["velocidad"] = (F.W, F.H)
F = gauge("ritmo", "RITMO", "min/km", "88:88", "5:12", "shoe", sx=0.56)
sizes["ritmo"] = (F.W, F.H)


def fc_extra(F):
    return [pix(ICONS["heart"], F.cx, F.cy - 12, 5),
            f'<text x="{F.cx}" y="{F.cy + 38}" font-family="{LAB}" font-size="32" fill="{INK}" text-anchor="middle" data-tm="texto:zona">Z3</text>']


F = gauge("fc", "PULSO", "lpm", "888", "148", None, sub_html='MAX <tspan data-tm="texto:max">172</tspan>',
          win_bind='data-tm="zona:fill"', icon_extra=fc_extra)
sizes["fc"] = (F.W, F.H)
F = gauge("cadencia", "CADENCIA", "rpm", "888", "88", "crank")
sizes["cadencia"] = (F.W, F.H)
F = gauge("potencia", "POTENCIA", "W", "8888", "236", "bolt")
sizes["potencia"] = (F.W, F.H)


# pendiente: inclinómetro en la ventana
def incl(F):
    r = F.R - 4
    return [f'<clipPath id="ventana"><circle cx="{F.cx}" cy="{F.cy}" r="{r}"/></clipPath>',
            f'<g clip-path="url(#ventana)"><g data-tm="girar:valor" data-cx="{F.cx}" data-cy="{F.cy}" data-min="-15" data-max="15" data-a0="32" data-a1="-32">',
            f'<rect x="{F.cx - 110}" y="{F.cy + 6}" width="220" height="110" fill="{INK}" fill-opacity="0.85"/>',
            f'<rect x="{F.cx - 110}" y="{F.cy - 2}" width="220" height="5" fill="{INK}"/>',
            f'<path d="M{F.cx - 20},{F.cy + 6} h40" stroke="{P_TOP}" stroke-width="4"/>',
            '</g></g>',
            # marcas fijas de nivel y de ±10 %
            f'<path d="M{F.cx - r},{F.cy} h14 M{F.cx + r},{F.cy} h-14" stroke="{INK}" stroke-width="5"/>',
            pix(["..#..", ".###.", "#####"], F.cx, F.cy - 30, 5)]


F = Frame(660, 410)
o = F.back()
o += F.strip(label="PENDIENTE", right=unit("%"))
o += incl(F)
o += digits(F.right, F.base, 192, "888", "+6")
o += F.glare()
write("pendiente", o)
sizes["pendiente"] = (F.W, F.H)


# temperatura: termómetro con barra vertical
def thermo(F):
    cx, cy = F.cx, F.cy
    top, bot = cy - 46, cy + 22
    return [f'<rect x="{cx - 11}" y="{top}" width="22" height="{bot - top + 10}" rx="11" fill="none" stroke="{INK}" stroke-width="5"/>',
            f'<circle cx="{cx}" cy="{cy + 34}" r="17" fill="{INK}"/>',
            f'<rect x="{cx - 4.5}" y="{top + 8}" width="9" height="{bot - top - 4}" fill="{INK}" fill-opacity="{GHOST + 0.05}"/>',
            f'<rect x="{cx - 4.5}" y="{top + 8}" width="9" height="{bot - top - 4}" fill="{INK}" data-tm="barra:valor" data-eje="y" data-min="0" data-max="40"/>',
            f'<path d="M{cx + 18},{top + 8} h12 M{cx + 18},{top + 8 + (bot - top - 4) / 4:.1f} h7 M{cx + 18},{top + 8 + (bot - top - 4) / 2:.1f} h12 M{cx + 18},{top + 8 + 3 * (bot - top - 4) / 4:.1f} h7 M{cx + 18},{bot + 4} h12" stroke="{INK}" stroke-width="3"/>']


F = Frame(660, 410)
o = F.back()
o += F.strip(label="TEMPERATURA", right=unit("°C"))
o += thermo(F)
o += digits(F.right, F.base, 192, "888", "23")
o += F.glare()
write("temperatura", o)
sizes["temperatura"] = (F.W, F.H)


# hora: reloj de agujas en la ventana
def clock(F):
    cx, cy, r = F.cx, F.cy, F.R - 8
    o = []
    for k in range(12):
        a = math.radians(k * 30)
        L = 12 if k % 3 == 0 else 6
        w = 6 if k % 3 == 0 else 4
        x0, y0 = cx + (r - L) * math.sin(a), cy - (r - L) * math.cos(a)
        x1, y1 = cx + r * math.sin(a), cy - r * math.cos(a)
        o.append(f'<path d="M{x0:.1f},{y0:.1f} L{x1:.1f},{y1:.1f}" stroke="{INK}" stroke-width="{w}"/>')
    o.append(f'<rect x="{cx - 4}" y="{cy - 32}" width="8" height="38" fill="{INK}" data-tm="girar:valor" data-cx="{cx}" data-cy="{cy}" data-min="0" data-max="86400" data-a0="0" data-a1="720"/>')
    o.append(f'<rect x="{cx - 3}" y="{cy - 50}" width="6" height="56" fill="{INK}" data-tm="girar:valor" data-cx="{cx}" data-cy="{cy}" data-min="0" data-max="86400" data-a0="0" data-a1="8640"/>')
    o.append(f'<rect x="{cx - 7}" y="{cy - 7}" width="14" height="14" fill="{INK}"/>')
    return o


F = Frame(660, 410)
o = F.back()
o += F.strip(label="HORA", right=('', '24H'))
o += clock(F)
o += digits(F.right, F.base, 192, "88:88", "18:42", sx=0.56)
o += F.glare()
write("hora", o)
sizes["hora"] = (F.W, F.H)


# distancia: entero grande + decimales chicos, anillo de avance
F = Frame(660, 410)
o = F.back()
o += F.strip(label="DISTANCIA", right=unit("km"))
o += sub(F, 'TOTAL <tspan data-tm="texto:total">37.13</tspan>')
o += F.ring()
o.append(pix(ICONS["flag"], F.cx + 4, F.cy, 6))
dec_w = 3 * 96 * 0.62
o += digits(F.right, F.base, 96, ".88", ".34", bind="texto:decimal")
o += digits(F.right - dec_w - 2, F.base, 192, "888", "12", bind="texto:entero")
o += F.glare()
write("distancia", o)
sizes["distancia"] = (F.W, F.H)


# tiempo: cronómetro, con vista de pausa
F = Frame(820, 410)
o = F.back()
o += F.strip(label="TIEMPO", label_bind="texto:etiqueta; estado:activo,sindatos,fin",
             right=('data-tm="estado:activo,sindatos,fin"', 'CRONO'))
# en pausa la franja dice PAUSA con el ícono
o.append(f'<g data-tm="estado:pausa">'
         f'<text x="{F.sx0 + 16}" y="{F.sy0 + 36}" font-family="{LAB}" font-size="32" letter-spacing="3" fill="{P_TOP}">PAUSA</text>'
         + pix(ICONS["pause"], F.sx1 - 34, F.sy0 + F.sh / 2, 5, fill=P_TOP) + '</g>')
o += sub(F, 'TOTAL <tspan data-tm="texto:total">57:58</tspan>')
o += F.ring()
o.append(pix(ICONS["watch"], F.cx, F.cy + 2, 7, extra='data-tm="estado:activo,sindatos,fin"'))
o.append(pix(ICONS["pause"], F.cx, F.cy, 8, extra='data-tm="estado:pausa"'))
o += digits(F.right, F.base, 192, "8:88:88", "1:23:45", sx=0.54)
o += F.glare()
write("tiempo", o)
sizes["tiempo"] = (F.W, F.H)


# altitud: cifra + perfil
F = Frame(880, 600)
o = F.back()
o += F.strip(label="ALTITUD", right=unit("m"))
o += sub(F, 'MIN <tspan data-tm="texto:min">2,110</tspan>  MAX <tspan data-tm="texto:max">2,402</tspan>')
o += F.ring()
o.append(pix(ICONS["mountain"], F.cx, F.cy + 2, 6))
base = F.sy0 + F.sh + 42 + 200
o += digits(F.right, base, 192, "8,888", "2,295", sx=0.62)
bx, by, bw, bh = F.sx0 + 4, base + 30, F.right - F.sx0 - 4, F.py + F.ph - (base + 30) - 22
o.append(f'<path d="M{bx},{by + bh} H{bx + bw}" stroke="{INK}" stroke-width="3"/>')
o.append('<path d="' + " ".join(f"M{bx + bw * k / 10:.1f},{by + bh} v{10 if k % 5 == 0 else 6}" for k in range(11)) + f'" stroke="{INK}" stroke-width="3"/>')
geo = f'data-x="{bx}" data-y="{by}" data-w="{bw}" data-h="{bh}"'
o.append(f'<path d="" fill="{INK}" fill-opacity="{GHOST}" data-tm="perfil:completo" data-relleno="1" {geo}/>')
o.append(f'<path d="" fill="none" stroke="{INK}" stroke-opacity="0.55" stroke-width="5" stroke-linecap="round" stroke-dasharray="0.1 11" data-tm="perfil:completo" {geo}/>')
o.append(f'<path d="" fill="{INK}" fill-opacity="0.82" data-tm="perfil:hecho" data-relleno="1" {geo}/>')
o.append(f'<g data-tm="perfil:punto" {geo}><rect x="-3" y="-{bh + 10}" width="6" height="{2 * bh + 20}" fill="{INK}" fill-opacity="0" />'
         f'<rect x="-13" y="-13" width="26" height="26" fill="{P_TOP}" stroke="{INK}" stroke-width="6"/><rect x="-5" y="-5" width="10" height="10" fill="{INK}"/></g>')
o += F.glare()
write("altitud", o)
sizes["altitud"] = (F.W, F.H)


# ruta: mapa con avance
F = Frame(620, 660)
o = F.back()
o += F.strip(label="RUTA", right=('data-tm="texto:valor"', '42%'))
# barra de avance segmentada en la línea secundaria
sx0, sw, sy, shh = F.sx0, F.sx1 - F.sx0, F.sub_y - 22, 24
nseg = 16
per = sw / nseg
segs = "".join(f'<rect x="{sx0 + k * per:.1f}" y="{sy}" width="{per - 5:.1f}" height="{shh}"/>' for k in range(nseg))
o[1] = o[1].replace("</defs>", f'<clipPath id="segs">{segs}</clipPath>\n</defs>')
o.append(f'<g clip-path="url(#segs)"><rect x="{sx0}" y="{sy}" width="{sw}" height="{shh}" fill="{INK}" fill-opacity="{GHOST + 0.04}"/>'
         f'<rect x="{sx0}" y="{sy}" width="{sw}" height="{shh}" fill="{INK}" data-tm="barra:valor" data-largo="{sw}"/></g>')
# brújula en la ventana
o.append(f'<text x="{F.cx}" y="{F.cy + 20}" font-family="{LAB}" font-size="48" fill="{INK}" text-anchor="middle">N</text>')
o.append(pix(["...#...", "..###..", ".#####.", "#######"], F.cx, F.cy - 40, 5))
o.append(f'<path d="M{F.cx},{F.cy + 32} v16 M{F.cx - 34},{F.cy} h-18 M{F.cx + 34},{F.cy} h18" stroke="{INK}" stroke-width="5"/>')
mx, my = F.sx0 + 10, F.cy + F.Rb + 26
mw, mh = F.right - mx, F.py + F.ph - 26 - my
# retícula de puntos
dots = []
for i in range(9):
    for j in range(9):
        dots.append(f"M{mx + mw * i / 8:.1f},{my + mh * j / 8:.1f}h0.1")
o.append(f'<path d="{" ".join(dots)}" stroke="{INK}" stroke-opacity="0.25" stroke-width="5" stroke-linecap="round"/>')
geo = f'data-x="{mx + 14}" data-y="{my + 14}" data-w="{mw - 28}" data-h="{mh - 28}"'
o.append(f'<path d="" fill="none" stroke="{INK}" stroke-opacity="0.55" stroke-width="6" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="0.1 12" data-tm="ruta:completa" {geo}/>')
o.append(f'<path d="" fill="none" stroke="{INK}" stroke-width="8" stroke-linecap="square" stroke-linejoin="miter" data-tm="ruta:hecha" {geo}/>')
o.append(f'<g data-tm="ruta:punto" {geo}><rect x="-20" y="-20" width="40" height="40" fill="{P_TOP}" stroke="{INK}" stroke-width="7"/>'
         f'<rect x="-7" y="-7" width="14" height="14" fill="{INK}"/></g>')
o += F.glare()
write("ruta", o)
sizes["ruta"] = (F.W, F.H)

# --- tema.json -----------------------------------------------------------------------------------------------------
CW, CH = 3840, 2160
place = {
    "tiempo":      (0.025, 0.03),
    "hora":        (0.80, 0.03),
    "ruta":        (0.825, 0.24),
    "velocidad":   (0.025, 0.79),
    "ritmo":       (0.025, 0.59),
    "fc":          (0.205, 0.79),
    "cadencia":    (0.205, 0.59),
    "potencia":    (0.385, 0.59),
    "distancia":   (0.385, 0.79),
    "pendiente":   (0.565, 0.79),
    "temperatura": (0.565, 0.59),
    "altitud":     (0.755, 0.71),
}
cfg = {
    "nombre": "LCD",
    "descripcion": "Reloj de exteriores: pantallas LCD reflectivas gris verdoso con bisel oscuro, cifras de bloques, ventana redonda y franjas invertidas.",
    "autor": "frai",
    "version": 1,
    "lienzo": {"ancho": CW, "alto": CH},
    "colores_zonas": ["#c3cfb0", "#9cc6da", "#9fd49a", "#ecd57a", "#f2a868", "#ee7d6c"],
    "etiquetas": {"fc": "PULSO"},
    "disposicion": {k: {"x": v[0], "y": v[1]} for k, v in place.items()},
    "en_pausa": "ocultar",
}
with open(os.path.join(OUT, "tema.json"), "w") as f:
    json.dump(cfg, f, ensure_ascii=False, indent=2)
    f.write("\n")

# comprobación de solapes en la composición
boxes = {k: (place[k][0] * CW, place[k][1] * CH, place[k][0] * CW + sizes[k][0], place[k][1] * CH + sizes[k][1]) for k in place}
for k, b in boxes.items():
    if b[2] > CW or b[3] > CH:
        print("fuera del cuadro:", k, [round(x) for x in b])
ks = list(boxes)
for i in range(len(ks)):
    for j in range(i + 1, len(ks)):
        a, b = boxes[ks[i]], boxes[ks[j]]
        if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
            print("solape:", ks[i], ks[j])
print(json.dumps(sizes))
