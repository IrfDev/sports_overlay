"""Genera el tema «neon» (Neón): widgets SVG + tema.json.
Uso: python3 gen_neon.py <carpeta_salida>
"""
import json
import math
import os
import sys

OUT = sys.argv[1]
os.makedirs(os.path.join(OUT, "widgets"), exist_ok=True)

MAG = "#ff2bd6"
VIO = "#9b5cff"
CYAN = "#22e8ff"
WHITE = "#f7fbff"
LBL = "#ff8cf0"      # rótulos
UNIT = "#8ff5ff"     # unidades
DARK = "#0a0220"
SUN1, SUN2, SUN3 = "#ffe45c", "#ff8a3d", "#ff2bd6"
F = "Future Earth"


def arc(cx, cy, r, a0, a1):
    def pt(a):
        rad = math.radians(a)
        return cx + r * math.sin(rad), cy - r * math.cos(rad)
    x0, y0 = pt(a0)
    x1, y1 = pt(a1)
    large = 1 if abs(a1 - a0) > 180 else 0
    sweep = 1 if a1 >= a0 else 0
    return f"M{x0:.1f},{y0:.1f} A{r:.1f},{r:.1f} 0 {large} {sweep} {x1:.1f},{y1:.1f}"


def ticks(cx, cy, r0, r1, a0, a1, n, skip_every=None):
    d = []
    for k in range(n + 1):
        if skip_every and k % skip_every == 0:
            continue
        a = math.radians(a0 + (a1 - a0) * k / n)
        x0, y0 = cx + r0 * math.sin(a), cy - r0 * math.cos(a)
        x1, y1 = cx + r1 * math.sin(a), cy - r1 * math.cos(a)
        d.append(f"M{x0:.1f},{y0:.1f} L{x1:.1f},{y1:.1f}")
    return " ".join(d)


def defs(W, H, extra=""):
    region = f'filterUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}" color-interpolation-filters="sRGB"'
    return f'''<defs>
<linearGradient id="borde" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{W}" y2="{H}">
  <stop offset="0" stop-color="{MAG}"/><stop offset="0.55" stop-color="{VIO}"/><stop offset="1" stop-color="{CYAN}"/>
</linearGradient>
<linearGradient id="placa" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#1e0640" stop-opacity="0.74"/><stop offset="1" stop-color="#06011a" stop-opacity="0.84"/>
</linearGradient>
<linearGradient id="raya" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{W}" y2="0">
  <stop offset="0" stop-color="{CYAN}"/><stop offset="0.5" stop-color="{VIO}"/><stop offset="1" stop-color="{MAG}"/>
</linearGradient>
<filter id="tubo" {region}>
  <feGaussianBlur in="SourceGraphic" stdDeviation="3.5" result="a"/>
  <feGaussianBlur in="SourceGraphic" stdDeviation="11" result="b"/>
  <feMerge><feMergeNode in="b"/><feMergeNode in="a"/><feMergeNode in="SourceGraphic"/></feMerge>
</filter>
<filter id="cifra" {region}>
  <feGaussianBlur in="SourceAlpha" stdDeviation="12" result="sb"/>
  <feFlood flood-color="{DARK}" flood-opacity="0.7"/><feComposite in2="sb" operator="in" result="halo"/>
  <feGaussianBlur in="SourceAlpha" stdDeviation="4" result="b1"/>
  <feFlood flood-color="{CYAN}" flood-opacity="0.95"/><feComposite in2="b1" operator="in" result="g1"/>
  <feGaussianBlur in="SourceAlpha" stdDeviation="13" result="b2"/>
  <feFlood flood-color="{CYAN}" flood-opacity="0.55"/><feComposite in2="b2" operator="in" result="g2"/>
  <feMerge><feMergeNode in="halo"/><feMergeNode in="g2"/><feMergeNode in="g1"/><feMergeNode in="SourceGraphic"/></feMerge>
</filter>
<filter id="cifraM" {region}>
  <feGaussianBlur in="SourceAlpha" stdDeviation="12" result="sb"/>
  <feFlood flood-color="{DARK}" flood-opacity="0.7"/><feComposite in2="sb" operator="in" result="halo"/>
  <feGaussianBlur in="SourceAlpha" stdDeviation="4" result="b1"/>
  <feFlood flood-color="{MAG}" flood-opacity="0.95"/><feComposite in2="b1" operator="in" result="g1"/>
  <feGaussianBlur in="SourceAlpha" stdDeviation="13" result="b2"/>
  <feFlood flood-color="{MAG}" flood-opacity="0.6"/><feComposite in2="b2" operator="in" result="g2"/>
  <feMerge><feMergeNode in="halo"/><feMergeNode in="g2"/><feMergeNode in="g1"/><feMergeNode in="SourceGraphic"/></feMerge>
</filter>
<filter id="rotulo" {region}>
  <feGaussianBlur in="SourceGraphic" stdDeviation="4" result="a"/>
  <feMerge><feMergeNode in="a"/><feMergeNode in="SourceGraphic"/></feMerge>
</filter>
<filter id="difuso" {region}>
  <feGaussianBlur in="SourceGraphic" stdDeviation="5" result="a"/>
  <feGaussianBlur in="SourceGraphic" stdDeviation="16" result="b"/>
  <feMerge><feMergeNode in="b"/><feMergeNode in="a"/></feMerge>
</filter>
{extra}
</defs>'''


def svg(W, H, body, extra_defs=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">\n'
            f'{defs(W, H, extra_defs)}\n{body}\n</svg>\n')


def panel(W, H, m=24, rx=26):
    w, h = W - 2 * m, H - 2 * m
    return (f'<rect x="{m}" y="{m}" width="{w}" height="{h}" rx="{rx}" fill="url(#placa)"/>\n'
            f'<rect x="{m}" y="{m}" width="{w}" height="{h}" rx="{rx}" fill="none" stroke="url(#borde)" stroke-width="3" filter="url(#tubo)"/>')


def label(x, y, text="", anchor="start", size=32, spacing=6, tm="texto:etiqueta", fill=LBL, extra=""):
    t = f' data-tm="{tm}"' if tm else ""
    return (f'<text x="{x}" y="{y}" font-family="{F}" font-size="{size}" letter-spacing="{spacing}" fill="{fill}" '
            f'text-anchor="{anchor}" filter="url(#rotulo)"{t}{extra}>{text}</text>')


def value(x, y, text, size, anchor="end", tm="texto:valor", filt="cifra", extra=""):
    return (f'<text x="{x}" y="{y}" font-family="{F}" font-size="{size}" fill="{WHITE}" text-anchor="{anchor}" '
            f'filter="url(#{filt})" data-tm="{tm}"{extra}>{text}</text>')


def unit(x, y, text, size=34, anchor="start", tm="texto:unidad"):
    t = f' data-tm="{tm}"' if tm else ""
    return (f'<text x="{x}" y="{y}" font-family="{F}" font-size="{size}" letter-spacing="2" fill="{UNIT}" '
            f'text-anchor="{anchor}" filter="url(#rotulo)"{t}>{text}</text>')


def small(x, y, head, val_tm, val_text, anchor="start", size=28, extra=""):
    return (f'<text x="{x}" y="{y}" font-family="{F}" font-size="{size}" letter-spacing="3" fill="{LBL}" '
            f'text-anchor="{anchor}" filter="url(#rotulo)"{extra}>{head}<tspan fill="{WHITE}" data-tm="{val_tm}">{val_text}</tspan></text>')


def sun(cx, cy, r, gid):
    """Sol de atardecer synthwave: degradado amarillo→magenta con franjas en la mitad baja."""
    bands = []
    y = cy + r * 0.05
    k = 0
    while y < cy + r:
        hgt = 1.5 + k * 1.6 * r / 60
        bands.append(f'<rect x="{cx - r - 2:.1f}" y="{y:.1f}" width="{2 * r + 4:.1f}" height="{hgt:.1f}" fill="#000"/>')
        y += hgt + r * 0.16
        k += 1
    defs_ = (f'<linearGradient id="{gid}g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{SUN1}"/>'
             f'<stop offset="0.5" stop-color="{SUN2}"/><stop offset="1" stop-color="{SUN3}"/></linearGradient>'
             f'<mask id="{gid}m" maskUnits="userSpaceOnUse" x="{cx - r - 4}" y="{cy - r - 4}" width="{2 * r + 8}" height="{2 * r + 8}">'
             f'<rect x="{cx - r - 4}" y="{cy - r - 4}" width="{2 * r + 8}" height="{2 * r + 8}" fill="#fff"/>{"".join(bands)}</mask>')
    body = f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#{gid}g)" mask="url(#{gid}m)" filter="url(#rotulo)"/>'
    return defs_, body


W = {}


# --- anillos: velocidad, ritmo, fc ------------------------------------------------------------------------
def ring(iid, *, vmin=None, vmax=None, value_size=190, unit_text="KM/H", bottom="", zona=False):
    S = 560
    c = 280
    r = 218
    a0, a1 = -135, 135
    lim = ""
    if vmin is not None:
        lim = f' data-min="{vmin}" data-max="{vmax}"'
    extra = (f'<radialGradient id="disco" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#22074a" stop-opacity="0.72"/>'
             f'<stop offset="1" stop-color="#05011a" stop-opacity="0.86"/></radialGradient>'
             f'<linearGradient id="aro" gradientUnits="userSpaceOnUse" x1="{c - r}" y1="0" x2="{c + r}" y2="0">'
             f'<stop offset="0" stop-color="{CYAN}"/><stop offset="0.5" stop-color="{VIO}"/><stop offset="1" stop-color="{MAG}"/></linearGradient>')
    b = []
    b.append(f'<circle cx="{c}" cy="{c}" r="256" fill="url(#disco)"/>')
    b.append(f'<circle cx="{c}" cy="{c}" r="256" fill="none" stroke="url(#borde)" stroke-width="3" filter="url(#tubo)"/>')
    b.append(f'<path d="{arc(c, c, r, a0, a1)}" fill="none" stroke="#ffffff" stroke-opacity="0.09" stroke-width="22" stroke-linecap="round"/>')
    b.append(f'<path d="{ticks(c, c, 238, 246, a0, a1, 36, skip_every=6)}" stroke="{VIO}" stroke-opacity="0.8" stroke-width="2.5"/>')
    b.append(f'<path d="{ticks(c, c, 234, 250, a0, a1, 6)}" stroke="{LBL}" stroke-width="4" filter="url(#rotulo)"/>')
    stroke = f'stroke="{MAG}"' if zona else 'stroke="url(#aro)"'
    tm = "arco:valor; zona:stroke" if zona else "arco:valor"
    b.append(f'<path d="" fill="none" {stroke} stroke-width="22" stroke-linecap="round" filter="url(#tubo)" '
             f'data-tm="{tm}" data-cx="{c}" data-cy="{c}" data-r="{r}" data-a0="{a0}" data-a1="{a1}"{lim}/>')
    b.append(f'<g data-tm="girar:valor" data-cx="{c}" data-cy="{c}" data-a0="{a0}" data-a1="{a1}"{lim}>'
             f'<circle cx="{c}" cy="{c - r}" r="8" fill="#ffffff" filter="url(#tubo)"/></g>')
    b.append(label(c, 172, {"velocidad": "VELOCIDAD", "ritmo": "RITMO", "fc": "PULSO"}[iid], anchor="middle"))
    if zona:
        # brillo del color de la zona detrás de la cifra
        b.append(f'<text x="{c}" y="338" font-family="{F}" font-size="{value_size}" fill="{MAG}" text-anchor="middle" '
                 f'filter="url(#difuso)" data-tm="texto:valor; zona:fill">148</text>')
        b.append(f'<text x="{c}" y="338" font-family="{F}" font-size="{value_size}" fill="{WHITE}" text-anchor="middle" '
                 f'filter="url(#rotulo)" data-tm="texto:valor">148</text>')
    else:
        b.append(value(c, 338 if value_size > 160 else 330, {"velocidad": "28", "ritmo": "5:12"}[iid], value_size, anchor="middle"))
    b.append(unit(c, 394, unit_text, anchor="middle", size=34))
    b.append(bottom)
    return svg(S, S, "\n".join(b), extra)


W["velocidad"] = ring(
    "velocidad",
    bottom=(small(280, 486, "MÁX ", "texto:max", "54", anchor="middle")
            + f'\n<text x="118" y="482" font-family="{F}" font-size="26" fill="{UNIT}" text-anchor="middle" data-tm="texto:escala_min">0</text>'
            + f'\n<text x="442" y="482" font-family="{F}" font-size="26" fill="{UNIT}" text-anchor="middle" data-tm="texto:escala_max">60</text>'))
W["ritmo"] = ring(
    "ritmo", vmin=480, vmax=180, value_size=140, unit_text="MIN/KM",
    bottom=(f'<text x="118" y="482" font-family="{F}" font-size="26" fill="{UNIT}" text-anchor="middle" data-tm="texto:escala_min">8:00</text>'
            f'\n<text x="442" y="482" font-family="{F}" font-size="26" fill="{UNIT}" text-anchor="middle" data-tm="texto:escala_max">3:00</text>'
            f'\n<path d="M238,474 H318 M306,466 L320,474 L306,482" fill="none" stroke="{LBL}" stroke-width="3" filter="url(#rotulo)"/>'))
W["fc"] = ring(
    "fc", unit_text="LPM", zona=True,
    bottom=(f'<rect x="146" y="444" width="88" height="46" rx="23" fill="{MAG}" filter="url(#rotulo)" data-tm="zona:fill"/>'
            f'\n<text x="190" y="478" font-family="{F}" font-size="30" fill="{DARK}" text-anchor="middle" data-tm="texto:zona">Z3</text>'
            + "\n" + small(250, 478, "MÁX ", "texto:max", "172")))


# --- cadencia: medio anillo -------------------------------------------------------------------------------
def cadencia():
    Wd, Hd = 480, 420
    c, cy, r = 240, 280, 170
    extra = (f'<linearGradient id="aro" gradientUnits="userSpaceOnUse" x1="{c - r}" y1="0" x2="{c + r}" y2="0">'
             f'<stop offset="0" stop-color="{CYAN}"/><stop offset="0.5" stop-color="{VIO}"/><stop offset="1" stop-color="{MAG}"/></linearGradient>')
    b = [panel(Wd, Hd)]
    b.append(f'<path d="{arc(c, cy, r, -90, 90)}" fill="none" stroke="#ffffff" stroke-opacity="0.09" stroke-width="18" stroke-linecap="round"/>')
    b.append(f'<path d="{ticks(c, cy, 188, 196, -90, 90, 24, skip_every=4)}" stroke="{VIO}" stroke-opacity="0.8" stroke-width="2.5"/>')
    b.append(f'<path d="{ticks(c, cy, 184, 200, -90, 90, 6)}" stroke="{LBL}" stroke-width="4" filter="url(#rotulo)"/>')
    b.append(f'<path d="" fill="none" stroke="url(#aro)" stroke-width="18" stroke-linecap="round" filter="url(#tubo)" '
             f'data-tm="arco:valor" data-cx="{c}" data-cy="{cy}" data-r="{r}" data-a0="-90" data-a1="90"/>')
    b.append(f'<g data-tm="girar:valor" data-cx="{c}" data-cy="{cy}" data-a0="-90" data-a1="90">'
             f'<circle cx="{c}" cy="{cy - r}" r="7" fill="#ffffff" filter="url(#tubo)"/></g>')
    b.append(value(c, 266, "88", 130, anchor="middle"))
    b.append(unit(c, 318, "RPM", anchor="middle", size=32))
    b.append(f'<text x="{c - r}" y="322" font-family="{F}" font-size="26" fill="{UNIT}" text-anchor="middle" data-tm="texto:escala_min">0</text>')
    b.append(f'<text x="{c + r}" y="322" font-family="{F}" font-size="26" fill="{UNIT}" text-anchor="middle" data-tm="texto:escala_max">120</text>')
    b.append(f'<path d="M64,350 H416" stroke="url(#borde)" stroke-opacity="0.5" stroke-width="2"/>')
    b.append(label(c, 386, "CADENCIA", anchor="middle", size=30, spacing=6))
    return svg(Wd, Hd, "\n".join(b), extra)


W["cadencia"] = cadencia()


# --- potencia: barra de LED ---------------------------------------------------------------------------------
def potencia():
    Wd, Hd = 640, 320
    x0, x1, y, h, n, gap = 52, 588, 214, 28, 24, 6
    segw = (x1 - x0 - (n - 1) * gap) / n
    segs = "".join(f'<rect x="{x0 + k * (segw + gap):.1f}" y="{y}" width="{segw:.1f}" height="{h}" rx="3"/>' for k in range(n))
    extra = f'<clipPath id="segmentos">{segs}</clipPath>'
    b = [panel(Wd, Hd)]
    b.append(label(52, 80, "POTENCIA"))
    b.append(value(520, 190, "245", 150))
    b.append(unit(534, 190, "W", size=44))
    b.append(f'<g clip-path="url(#segmentos)"><rect x="{x0}" y="{y}" width="{x1 - x0}" height="{h}" fill="#ffffff" fill-opacity="0.10"/></g>')
    b.append(f'<g filter="url(#tubo)"><g clip-path="url(#segmentos)"><rect x="{x0}" y="{y}" width="{x1 - x0}" height="{h}" '
             f'fill="url(#raya)" data-tm="barra:valor" data-largo="{x1 - x0}"/></g></g>')
    b.append(f'<text x="{x0}" y="276" font-family="{F}" font-size="26" fill="{UNIT}" data-tm="texto:escala_min">0</text>')
    b.append(f'<text x="{x1}" y="276" font-family="{F}" font-size="26" fill="{UNIT}" text-anchor="end" data-tm="texto:escala_max">300</text>')
    return svg(Wd, Hd, "\n".join(b), extra)


W["potencia"] = potencia()


# --- pendiente: horizonte synthwave que se inclina ---------------------------------------------------------
def pendiente():
    Wd, Hd = 620, 320
    cx, cy, r = 470, 168, 102
    sd, sb = sun(cx, cy - 22, 56, "sol")
    extra = sd + f'<clipPath id="ventana"><circle cx="{cx}" cy="{cy}" r="{r}"/></clipPath>'
    grid = []
    for yy in (cy + 10, cy + 24, cy + 44, cy + 72, cy + 110):
        grid.append(f"M{cx - 160},{yy} H{cx + 160}")
    for k in range(-6, 7):
        grid.append(f"M{cx},{cy} L{cx + k * 70},{cy + 140}")
    b = [panel(Wd, Hd)]
    b.append(label(52, 80, "PENDIENTE"))
    b.append(value(300, 236, "+6", 160))
    b.append(unit(314, 236, "%", size=52))
    b.append(f'<g clip-path="url(#ventana)">'
             f'<rect x="{cx - r}" y="{cy - r}" width="{2 * r}" height="{2 * r}" fill="#12032e" fill-opacity="0.9"/>'
             f'{sb}'
             f'<g data-tm="girar:valor" data-cx="{cx}" data-cy="{cy}" data-min="-20" data-max="20" data-a0="30" data-a1="-30">'
             f'<rect x="{cx - 160}" y="{cy}" width="320" height="160" fill="#1b0540"/>'
             f'<path d="{" ".join(grid)}" stroke="{MAG}" stroke-width="2.5" stroke-opacity="0.85"/>'
             f'<path d="M{cx - 160},{cy} H{cx + 160}" stroke="{CYAN}" stroke-width="5" filter="url(#tubo)"/>'
             f'</g></g>')
    b.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="url(#borde)" stroke-width="3" filter="url(#tubo)"/>')
    b.append(f'<path d="M{cx - r - 14},{cy} H{cx - r + 8} M{cx + r - 8},{cy} H{cx + r + 14}" stroke="{WHITE}" stroke-width="4" filter="url(#rotulo)"/>')
    return svg(Wd, Hd, "\n".join(b), extra)


W["pendiente"] = pendiente()


# --- altitud: perfil sobre rejilla ---------------------------------------------------------------------------
def altitud():
    Wd, Hd = 1000, 440
    bx, by, bw, bh = 52, 206, 896, 186
    extra = (f'<linearGradient id="relleno" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{MAG}" stop-opacity="0.30"/>'
             f'<stop offset="1" stop-color="{MAG}" stop-opacity="0"/></linearGradient>'
             f'<linearGradient id="rellenoH" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{CYAN}" stop-opacity="0.42"/>'
             f'<stop offset="1" stop-color="{CYAN}" stop-opacity="0.02"/></linearGradient>'
             f'<clipPath id="caja"><rect x="{bx}" y="{by - 30}" width="{bw}" height="{bh + 30}"/></clipPath>')
    box = f'data-x="{bx}" data-y="{by}" data-w="{bw}" data-h="{bh}"'
    lines = " ".join(f"M{bx},{by + bh - d} H{bx + bw}" for d in (0, 22, 50, 86, 132, 186))
    b = [panel(Wd, Hd)]
    b.append(label(52, 80, "ALTITUD"))
    b.append(value(560, 186, "2,295", 130))
    b.append(unit(574, 186, "M", size=40))
    b.append(small(948, 80, "MÁX ", "texto:max", "2,402", anchor="end"))
    b.append(small(948, 120, "MÍN ", "texto:min", "2,110", anchor="end"))
    b.append(f'<path d="{lines}" stroke="{VIO}" stroke-opacity="0.35" stroke-width="2"/>')
    b.append(f'<path d="" fill="url(#relleno)" data-tm="perfil:completo" data-relleno="1" {box}/>')
    b.append(f'<path d="" fill="none" stroke="{MAG}" stroke-opacity="0.75" stroke-width="3" stroke-linejoin="round" data-tm="perfil:completo" {box}/>')
    b.append(f'<path d="" fill="url(#rellenoH)" data-tm="perfil:hecho" data-relleno="1" {box}/>')
    b.append(f'<path d="" fill="none" stroke="{CYAN}" stroke-width="5" stroke-linejoin="round" stroke-linecap="round" filter="url(#tubo)" data-tm="perfil:hecho" {box}/>')
    b.append(f'<g clip-path="url(#caja)"><g data-tm="perfil:punto" {box}><line x1="0" y1="0" x2="0" y2="{bh + 20}" stroke="{WHITE}" stroke-opacity="0.6" stroke-width="2" stroke-dasharray="6 6"/></g></g>')
    b.append(f'<g data-tm="perfil:punto" {box}><circle cx="0" cy="0" r="20" fill="none" stroke="{MAG}" stroke-width="4" filter="url(#tubo)"/>'
             f'<circle cx="0" cy="0" r="9" fill="#ffffff" filter="url(#tubo)"/></g>')
    return svg(Wd, Hd, "\n".join(b), extra)


W["altitud"] = altitud()


# --- distancia ------------------------------------------------------------------------------------------------
def distancia():
    Wd, Hd = 720, 290
    b = [panel(Wd, Hd)]
    b.append(label(52, 80, "DISTANCIA"))
    b.append(small(668, 80, "DE ", "texto:total", "37.13", anchor="end", extra="") .replace("</text>", " KM</text>"))
    b.append(value(388, 200, "12", 150, tm="texto:entero"))
    b.append(value(392, 200, ".34", 92, anchor="start", tm="texto:decimal"))
    b.append(unit(556, 200, "KM", size=40))
    b.append(f'<rect x="52" y="226" width="616" height="10" rx="5" fill="#ffffff" fill-opacity="0.10"/>')
    b.append(f'<rect x="52" y="226" width="616" height="10" rx="5" fill="url(#raya)" filter="url(#tubo)" data-tm="barra:valor" data-largo="616"/>')
    return svg(Wd, Hd, "\n".join(b))


W["distancia"] = distancia()


# --- ruta -----------------------------------------------------------------------------------------------------
def ruta():
    S = 640
    bx, by, bw, bh = 72, 140, 496, 444
    box = f'data-x="{bx}" data-y="{by}" data-w="{bw}" data-h="{bh}"'
    grid = []
    for k in range(9):
        x = 52 + k * (536 / 8)
        grid.append(f"M{x:.1f},124 V600")
    for k in range(8):
        y = 124 + k * (476 / 7)
        grid.append(f"M52,{y:.1f} H588")
    b = [panel(S, S)]
    b.append(f'<path d="{" ".join(grid)}" stroke="{VIO}" stroke-opacity="0.16" stroke-width="2"/>')
    b.append(label(52, 80, "RUTA"))
    b.append(value(588, 84, "42%", 46))
    b.append(f'<rect x="52" y="102" width="536" height="6" rx="3" fill="#ffffff" fill-opacity="0.10"/>')
    b.append(f'<rect x="52" y="102" width="536" height="6" rx="3" fill="url(#raya)" filter="url(#tubo)" data-tm="barra:valor" data-largo="536"/>')
    b.append(f'<path d="" fill="none" stroke="{MAG}" stroke-opacity="0.6" stroke-width="4" stroke-linejoin="round" stroke-linecap="round" data-tm="ruta:completa" {box}/>')
    b.append(f'<path d="" fill="none" stroke="{CYAN}" stroke-width="7" stroke-linejoin="round" stroke-linecap="round" filter="url(#tubo)" data-tm="ruta:hecha" {box}/>')
    b.append(f'<g data-tm="ruta:punto" {box}><circle cx="0" cy="0" r="22" fill="none" stroke="{MAG}" stroke-width="4" filter="url(#tubo)"/>'
             f'<circle cx="0" cy="0" r="10" fill="#ffffff" filter="url(#tubo)"/></g>')
    return svg(S, S, "\n".join(b))


W["ruta"] = ruta()


# --- tiempo ---------------------------------------------------------------------------------------------------
def tiempo():
    Wd, Hd = 760, 250
    m = 24
    b = [panel(Wd, Hd)]
    b.append(f'<g data-tm="estado:pausa"><rect x="{m}" y="{m}" width="{Wd - 2 * m}" height="{Hd - 2 * m}" rx="26" fill="none" '
             f'stroke="{MAG}" stroke-width="5" filter="url(#tubo)"/>'
             f'<rect x="560" y="48" width="152" height="44" rx="22" fill="{MAG}" filter="url(#rotulo)"/>'
             f'<text x="636" y="80" font-family="{F}" font-size="24" letter-spacing="5" fill="{DARK}" text-anchor="middle">PAUSA</text></g>')
    b.append(label(52, 80, "TIEMPO"))
    b.append(small(708, 80, "TOTAL ", "texto:total", "57:58", anchor="end", extra=' data-tm="estado:activo,sindatos,fin"'))
    b.append(value(708, 202, "1:23:45", 140, tm="texto:valor; estado:activo,sindatos,fin"))
    b.append(value(708, 202, "1:23:45", 140, filt="cifraM", tm="texto:valor; estado:pausa"))
    return svg(Wd, Hd, "\n".join(b))


W["tiempo"] = tiempo()


# --- hora -----------------------------------------------------------------------------------------------------
def hora():
    Wd, Hd = 480, 230
    sd, sb = sun(398, 66, 26, "sol")
    b = [panel(Wd, Hd)]
    b.append(label(52, 80, "HORA"))
    b.append(sb)
    b.append(f'<path d="M360,70 H436" stroke="{MAG}" stroke-width="3" filter="url(#rotulo)"/>')
    b.append(value(428, 184, "13:10", 120))
    return svg(Wd, Hd, "\n".join(b), sd)


W["hora"] = hora()


# --- temperatura ----------------------------------------------------------------------------------------------
def temperatura():
    Wd, Hd = 460, 230
    extra = (f'<linearGradient id="termo" gradientUnits="userSpaceOnUse" x1="0" y1="178" x2="0" y2="108">'
             f'<stop offset="0" stop-color="{CYAN}"/><stop offset="0.5" stop-color="{VIO}"/><stop offset="1" stop-color="{MAG}"/></linearGradient>')
    b = [panel(Wd, Hd)]
    b.append(label(52, 80, "TEMPERATURA", size=30, spacing=5))
    b.append(value(292, 184, "22", 120))
    b.append(f'<circle cx="312" cy="164" r="7" fill="none" stroke="{UNIT}" stroke-width="3.5" filter="url(#rotulo)"/>')
    b.append(unit(326, 184, "C", size=44))
    tx = 404
    b.append(f'<rect x="{tx - 9}" y="104" width="18" height="84" rx="9" fill="#ffffff" fill-opacity="0.10" stroke="url(#borde)" stroke-width="2"/>')
    b.append(f'<rect x="{tx - 5}" y="108" width="10" height="70" rx="5" fill="url(#termo)" filter="url(#tubo)" '
             f'data-tm="barra:valor" data-eje="y" data-largo="70" data-min="-5" data-max="40"/>')
    b.append(f'<circle cx="{tx}" cy="188" r="15" fill="{CYAN}" filter="url(#tubo)"/>')
    return svg(Wd, Hd, "\n".join(b), extra)


W["temperatura"] = temperatura()


for iid, text in W.items():
    with open(os.path.join(OUT, "widgets", f"{iid}.svg"), "w") as f:
        f.write(text)

# disposición: esquina superior izquierda en fracción de 3840×2160
px = {
    "tiempo": (100, 70), "temperatura": (2820, 70), "hora": (3260, 70), "ruta": (3100, 300),
    "velocidad": (100, 1530), "ritmo": (100, 1530), "fc": (660, 1530),
    "cadencia": (1220, 1390), "potencia": (1700, 1450),
    "distancia": (1220, 1800), "pendiente": (1940, 1770),
    "altitud": (2740, 1650),
}
tema = {
    "nombre": "Neón",
    "descripcion": "Synthwave nocturno: neón magenta y cian con brillo, anillos de medidor, horizonte con sol rayado y cifras Future Earth sobre vidrio oscuro.",
    "autor": "frai",
    "version": 1,
    "lienzo": {"ancho": 3840, "alto": 2160},
    "colores_zonas": ["#9d92c9", "#3aa8ff", "#22f0c8", "#ffe14d", "#ff8f3a", "#ff2b6e"],
    "etiquetas": {"fc": "PULSO"},
    "unidades": {"velocidad": "KM/H", "ritmo": "MIN/KM", "fc": "LPM", "cadencia": "RPM", "potencia": "W",
                 "altitud": "M", "distancia": "KM", "temperatura": "C"},
    "disposicion": {k: {"x": round(x / 3840, 4), "y": round(y / 2160, 4)} for k, (x, y) in px.items()},
    "en_pausa": "ocultar",
}
with open(os.path.join(OUT, "tema.json"), "w") as f:
    json.dump(tema, f, ensure_ascii=False, indent=2)
    f.write("\n")
print("ok", sorted(W))
