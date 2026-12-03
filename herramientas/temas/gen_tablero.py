"""Genera el tema Tablero: relojes analógicos de tablero de auto (esferas, agujas, zona roja, odómetro)."""
import json
import math
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out", "tablero")
os.makedirs(os.path.join(OUT, "widgets"), exist_ok=True)

NUM = "Liberation Sans Narrow"
MONO = "Liberation Mono"
WHITE = "#f3f3ee"
GREY = "#9aa3ad"
RED = "#e8342b"
NEEDLE = "#ff5a1f"
AMBER = "#ffc96b"
BLUE = "#59a8ff"


def pt(cx, cy, r, a):
    rad = math.radians(a)
    return cx + r * math.sin(rad), cy - r * math.cos(rad)


def arc(cx, cy, r, a0, a1):
    x0, y0 = pt(cx, cy, r, a0)
    x1, y1 = pt(cx, cy, r, a1)
    large = 1 if abs(a1 - a0) > 180 else 0
    sweep = 1 if a1 >= a0 else 0
    return f"M{x0:.1f},{y0:.1f} A{r:.1f},{r:.1f} 0 {large} {sweep} {x1:.1f},{y1:.1f}"


DEFS = f'''<defs>
<linearGradient id="cromo" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="#fbfcfd"/><stop offset="0.3" stop-color="#8c9298"/><stop offset="0.5" stop-color="#eef0f2"/>
  <stop offset="0.75" stop-color="#4f545a"/><stop offset="1" stop-color="#c3c7cb"/></linearGradient>
<linearGradient id="cromo2" x1="1" y1="1" x2="0" y2="0">
  <stop offset="0" stop-color="#e9ecee"/><stop offset="0.5" stop-color="#5a5f65"/><stop offset="1" stop-color="#2a2d31"/></linearGradient>
<radialGradient id="cara" cx="0.5" cy="0.42" r="0.6">
  <stop offset="0" stop-color="#2a2f36"/><stop offset="0.7" stop-color="#121418"/><stop offset="1" stop-color="#07080a"/></radialGradient>
<radialGradient id="tapa" cx="0.4" cy="0.35" r="0.7">
  <stop offset="0" stop-color="#5b6067"/><stop offset="0.6" stop-color="#1b1d21"/><stop offset="1" stop-color="#050607"/></radialGradient>
<linearGradient id="vidrio" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#ffffff" stop-opacity="0.13"/><stop offset="0.45" stop-color="#ffffff" stop-opacity="0.02"/><stop offset="0.46" stop-color="#ffffff" stop-opacity="0"/></linearGradient>
<linearGradient id="rueda" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#000" stop-opacity="0.75"/><stop offset="0.22" stop-color="#000" stop-opacity="0"/>
  <stop offset="0.78" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity="0.75"/></linearGradient>
<filter id="sombra" x="-10%" y="-10%" width="120%" height="125%"><feGaussianBlur in="SourceAlpha" stdDeviation="6"/><feOffset dy="5" result="b"/><feComponentTransfer in="b" result="s"><feFuncA type="linear" slope="0.65"/></feComponentTransfer><feMerge><feMergeNode in="s"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
<filter id="brillo" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur in="SourceGraphic" stdDeviation="4" result="g"/><feMerge><feMergeNode in="g"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
'''


def svg_open(W, H, extra_defs="", root_attrs=""):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" {root_attrs}>',
            DEFS + extra_defs + "</defs>"]


def bezel_round(cx, cy, R, ring=18):
    return [f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="url(#cromo)" filter="url(#sombra)"/>',
            f'<circle cx="{cx}" cy="{cy}" r="{R - ring * 0.45:.1f}" fill="none" stroke="url(#cromo2)" stroke-width="{ring * 0.35:.1f}"/>',
            f'<circle cx="{cx}" cy="{cy}" r="{R - ring}" fill="url(#cara)"/>',
            f'<circle cx="{cx}" cy="{cy}" r="{R - ring - 3}" fill="none" stroke="#000" stroke-opacity="0.6" stroke-width="6"/>']


def glass_round(cx, cy, r):
    return [f'<ellipse cx="{cx}" cy="{cy - r * 0.42:.1f}" rx="{r * 0.8:.1f}" ry="{r * 0.5:.1f}" fill="url(#vidrio)"/>']


def ticks(cx, cy, r, a0, a1, nmaj, nmin, red=None, Lmaj=30, Lmin=14, wmaj=6, wmin=3, blue=None):
    """Marcas: nmaj divisiones mayores, cada una partida en nmin. red/blue: (f0, f1) en fracción."""
    out_w, out_r, out_b = [], [], []
    n = nmaj * nmin
    for k in range(n + 1):
        f = k / n
        a = a0 + (a1 - a0) * f
        major = k % nmin == 0
        L = Lmaj if major else (Lmin * 1.35 if nmin % 2 == 0 and k % (nmin // 2) == 0 else Lmin)
        x0, y0 = pt(cx, cy, r - L, a)
        x1, y1 = pt(cx, cy, r, a)
        seg = f"M{x0:.1f},{y0:.1f} L{x1:.1f},{y1:.1f}"
        tgt = out_w
        if red and red[0] - 1e-9 <= f <= red[1] + 1e-9:
            tgt = out_r
        elif blue and blue[0] - 1e-9 <= f <= blue[1] + 1e-9:
            tgt = out_b
        tgt.append((seg, major))
    o = []
    for lst, col in ((out_w, WHITE), (out_r, RED), (out_b, BLUE)):
        maj = " ".join(s for s, m in lst if m)
        mn = " ".join(s for s, m in lst if not m)
        if maj:
            o.append(f'<path d="{maj}" stroke="{col}" stroke-width="{wmaj}" stroke-linecap="butt"/>')
        if mn:
            o.append(f'<path d="{mn}" stroke="{col}" stroke-opacity="0.85" stroke-width="{wmin}"/>')
    return o


def band(cx, cy, r, a0, a1, f0, f1, w, col, op=1.0):
    b0, b1 = a0 + (a1 - a0) * f0, a0 + (a1 - a0) * f1
    return [f'<path d="{arc(cx, cy, r, b0, b1)}" fill="none" stroke="{col}" stroke-opacity="{op}" stroke-width="{w}"/>']


def label_at(cx, cy, r, a, text, size, bind=None, col=WHITE, weight="bold", family=NUM):
    x, y = pt(cx, cy, r, a)
    b = f' data-tm="{bind}"' if bind else ""
    return [f'<text x="{x:.1f}" y="{y + size * 0.36:.1f}" font-family="{family}" font-weight="{weight}" font-size="{size}" fill="{col}" text-anchor="middle"{b}>{text}</text>']


def needle(cx, cy, L, a0, a1, tail=46, w=16, attrs="", col=NEEDLE):
    """Aguja apuntando hacia arriba (0°) que gira con el valor."""
    return [f'<g data-tm="girar:valor" data-cx="{cx}" data-cy="{cy}" data-a0="{a0}" data-a1="{a1}" {attrs}>',
            f'<path d="M{cx - w / 2:.1f},{cy + tail} L{cx - w * 0.3:.1f},{cy} L{cx - 2.5:.1f},{cy - L} L{cx + 2.5:.1f},{cy - L} L{cx + w * 0.3:.1f},{cy} L{cx + w / 2:.1f},{cy + tail} Z" fill="{col}" filter="url(#brillo)"/>',
            f'<path d="M{cx},{cy - L + 8} L{cx},{cy - 20}" stroke="#ffd2b8" stroke-width="2" stroke-opacity="0.8"/>',
            '</g>']


def cap(cx, cy, r=26):
    return [f'<circle cx="{cx}" cy="{cy}" r="{r + 4}" fill="url(#cromo)"/>',
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#tapa)"/>']


def readout(cx, y, w, h, sample, bind="texto:valor", size=60, col=AMBER, unit=None):
    x = cx - w / 2
    o = [f'<rect x="{x:.1f}" y="{y}" width="{w}" height="{h}" rx="8" fill="#030405" stroke="#3b4047" stroke-width="2"/>',
         f'<rect x="{x + 4:.1f}" y="{y + 4}" width="{w - 8}" height="{h * 0.42:.1f}" rx="5" fill="#ffffff" fill-opacity="0.035"/>']
    base = y + h / 2 + size * 0.36
    o.append(f'<text x="{x + w - 14:.1f}" y="{base:.1f}" font-family="{MONO}" font-weight="bold" font-size="{size}" fill="{col}" text-anchor="end" data-tm="{bind}">{sample}</text>')
    return o


def write(name, parts):
    with open(os.path.join(OUT, "widgets", f"{name}.svg"), "w") as f:
        f.write("\n".join(parts + ["</svg>"]) + "\n")


sizes = {}


# --- esfera grande con aguja ---------------------------------------------------------------------------------------
def big_dial(name, label, unit, sample, labels, red, nmaj=10, nmin=5, W=600, value_digits=3, extra=None,
             root_attrs="", needle_attrs="", maxline=None, zone=False, a0=-135, a1=135, lsize=40, rsize=58, maxline_dy=76):
    """labels: lista de (fracción, texto, binding|None)."""
    cx = cy = W / 2
    R = W / 2 - 16
    rt = R - 30                   # radio exterior de las marcas
    o = svg_open(W, W, root_attrs=root_attrs)
    o += bezel_round(cx, cy, R)
    if red:
        o += band(cx, cy, rt - 6, a0, a1, red[0], red[1], 12, RED, 0.9)
    o += ticks(cx, cy, rt, a0, a1, nmaj, nmin, red=red)
    if zone:
        r_z = rt - 48
        o.append(f'<path d="{arc(cx, cy, r_z, a0, a1)}" fill="none" stroke="#ffffff" stroke-opacity="0.07" stroke-width="10"/>')
        o.append(f'<path d="" fill="none" stroke="{GREY}" stroke-width="10" data-tm="arco:valor; zona:stroke" data-cx="{cx}" data-cy="{cy}" data-r="{r_z}" data-a0="{a0}" data-a1="{a1}" {needle_attrs}/>')
    rl = rt - 64 if not zone else rt - 82
    for f, text, bind in labels:
        o += label_at(cx, cy, rl, a0 + (a1 - a0) * f, text, lsize, bind)
    # textos fijos: unidad arriba, etiqueta abajo
    o.append(f'<text x="{cx}" y="{cy - 92}" font-family="{NUM}" font-weight="bold" font-size="34" fill="{GREY}" text-anchor="middle" data-tm="texto:unidad">{unit}</text>')
    if maxline:
        o.append(f'<text x="{cx}" y="{cy + maxline_dy}" font-family="{NUM}" font-weight="bold" font-size="24" letter-spacing="1" fill="{GREY}" text-anchor="middle">{maxline}</text>')
    rw = rsize * 0.6 * value_digits + 30
    o += readout(cx, cy + 96, rw, 78, sample, size=rsize)
    o.append(f'<text x="{cx}" y="{cy + 214}" font-family="{NUM}" font-weight="bold" font-size="26" letter-spacing="3" fill="{GREY}" text-anchor="middle" data-tm="texto:etiqueta">{label}</text>')
    if extra:
        o += extra(cx, cy, R)
    o += needle(cx, cy, rt - 6, a0, a1, attrs=needle_attrs)
    o += cap(cx, cy)
    o += glass_round(cx, cy, R - 18)
    write(name, o)
    sizes[name] = (W, W)


ENDS = [(0, "0", "texto:escala_min"), (1, "60", "texto:escala_max")]

big_dial("velocidad", "VELOCIDAD", "km/h", "28", ENDS, red=(0.86, 1.0), W=640, nmaj=10, nmin=5,
         maxline='MÁX <tspan data-tm="texto:max">54</tspan>')

big_dial("ritmo", "RITMO", "min/km", "5:12",
         [(0, "8:00", "texto:escala_min"), (0.2, "7:00", None), (0.4, "6:00", None), (0.6, "5:00", None),
          (0.8, "4:00", None), (1, "3:00", "texto:escala_max")],
         red=(0.9, 1.0), W=600, nmaj=10, nmin=5, value_digits=5, lsize=34, rsize=50,
         root_attrs='data-min="480" data-max="180"', needle_attrs='data-min="480" data-max="180"')


def zone_pill(cx, cy, R):
    return [f'<rect x="{cx - 30}" y="{cy + 52}" width="60" height="34" rx="17" fill="{GREY}" data-tm="zona:fill"/>',
            f'<text x="{cx}" y="{cy + 79}" font-family="{NUM}" font-weight="bold" font-size="27" fill="#0b0c0e" text-anchor="middle" data-tm="texto:zona">Z3</text>']


big_dial("fc", "PULSO", "lpm", "148", [(0, "100", "texto:escala_min"), (1, "190", "texto:escala_max")],
         red=(0.9, 1.0), W=600, zone=True, extra=zone_pill, maxline='MÁX <tspan data-tm="texto:max">172</tspan>', maxline_dy=-50)
big_dial("cadencia", "CADENCIA", "rpm", "88", [(0, "0", "texto:escala_min"), (1, "120", "texto:escala_max")],
         red=(0.88, 1.0), W=560, nmaj=12, nmin=2)
big_dial("potencia", "POTENCIA", "W", "236", [(0, "0", "texto:escala_min"), (1, "300", "texto:escala_max")],
         red=(0.85, 1.0), W=560, nmaj=10, nmin=5, value_digits=4, rsize=52)


# --- relojes chicos tipo combustible ------------------------------------------------------------------------------
def small_dial(name, W, H, cx, cy, R, a0, a1, nmaj, nmin, labels, red=None, blue=None, icon=None, sample="", unit_sym="",
               root_attrs="", needle_attrs="", digits=3, lsize=30, label=None):
    o = svg_open(W, H, root_attrs=root_attrs)
    o += bezel_round(cx, cy, R, ring=14)
    rt = R - 26
    if red:
        for r0 in ([red] if isinstance(red[0], (int, float)) else red):
            o += band(cx, cy, rt - 5, a0, a1, r0[0], r0[1], 10, RED, 0.9)
    if blue:
        o += band(cx, cy, rt - 5, a0, a1, blue[0], blue[1], 10, BLUE, 0.9)
    rr = red if (red is None or not isinstance(red[0], (int, float))) else [red]
    o += ticks(cx, cy, rt, a0, a1, nmaj, nmin, red=None, Lmaj=24, Lmin=12, wmaj=5, wmin=2.5)
    for f, text, bind in labels:
        o += label_at(cx, cy, rt - 42, a0 + (a1 - a0) * f, text, lsize, bind)
    if icon:
        o += icon(cx, cy)
    if label:
        o.append(f'<text x="{cx}" y="{cy + R - 40}" font-family="{NUM}" font-weight="bold" font-size="22" letter-spacing="3" fill="{GREY}" text-anchor="middle" data-tm="texto:etiqueta">{label}</text>')
    w = 42 * 0.6 * digits + 26 * len(unit_sym) + 34
    o += readout(cx, cy + 34, w, 60, sample, size=42)
    if unit_sym:
        # la unidad va dentro de la lectura, a la derecha; el número se corre
        o[-1] = o[-1].replace(f'x="{cx - w / 2 + w - 14:.1f}"', f'x="{cx - w / 2 + w - 14 - 26 * len(unit_sym):.1f}"')
        o.append(f'<text x="{cx - w / 2 + w - 12:.1f}" y="{cy + 34 + 30 + 42 * 0.36:.1f}" font-family="{NUM}" font-weight="bold" font-size="30" fill="{GREY}" text-anchor="end" data-tm="texto:unidad">{unit_sym}</text>')
    o += needle(cx, cy, rt - 4, a0, a1, tail=30, w=12, attrs=needle_attrs)
    o += cap(cx, cy, r=18)
    o += glass_round(cx, cy, R - 14)
    write(name, o)
    sizes[name] = (W, H)


def thermo_icon(cx, cy):
    x, y = cx, cy - 62
    return [f'<g fill="none" stroke="{GREY}" stroke-width="4" stroke-linecap="round">'
            f'<path d="M{x - 5},{y + 14} V{y - 16} a5,5 0 0 1 10,0 V{y + 14}"/><circle cx="{x}" cy="{y + 21}" r="9"/>'
            f'<path d="M{x + 12},{y - 12} h8 M{x + 12},{y - 2} h8 M{x + 12},{y + 8} h8"/>'
            f'<path d="M{x - 22},{y + 34} q5,-5 10,0 t10,0 t10,0 t10,0 t10,0"/></g>']


small_dial("temperatura", 400, 400, 200, 200, 184, -90, 90, 4, 5,
           [(0, "0", "texto:escala_min"), (0.25, "10", None), (0.5, "20", None), (0.75, "30", None), (1, "40", "texto:escala_max")],
           red=(0.875, 1.0), blue=(0.0, 0.125), icon=thermo_icon, sample="23", unit_sym="°C",
           root_attrs='data-min="0" data-max="40"', needle_attrs='data-min="0" data-max="40"', digits=2, label="TEMP")


def grade_icon(cx, cy):
    x, y = cx, cy - 56
    return [f'<path d="M{x - 26},{y + 16} L{x + 26},{y + 16} L{x + 26},{y - 10} Z" fill="{GREY}"/>',
            f'<text x="{x - 10}" y="{y + 2}" font-family="{NUM}" font-weight="bold" font-size="20" fill="{GREY}" text-anchor="end">%</text>']


small_dial("pendiente", 400, 400, 200, 200, 184, -90, 90, 6, 5,
           [(0, "-15", "texto:escala_min"), (1 / 6, "-10", None), (2 / 6, "-5", None), (0.5, "0", None),
            (4 / 6, "+5", None), (5 / 6, "+10", None), (1, "+15", "texto:escala_max")],
           red=[(0.0, 1 / 6), (5 / 6, 1.0)], icon=grade_icon, sample="+6", unit_sym="%",
           root_attrs='data-min="-15" data-max="15"', needle_attrs='data-min="-15" data-max="15"', digits=3, lsize=26,
           label="PENDIENTE")


# --- hora: reloj analógico ------------------------------------------------------------------------------------------
def hora():
    W = 400
    cx = cy = W / 2
    R = 184
    o = svg_open(W, W)
    o += bezel_round(cx, cy, R, ring=14)
    rt = R - 26
    o += ticks(cx, cy, rt, 0, 360, 12, 5, Lmaj=22, Lmin=9, wmaj=6, wmin=2.5)
    for k in range(1, 13):
        o += label_at(cx, cy, rt - 44, k * 30, str(k), 34 if k % 3 == 0 else 26)
    o += readout(cx, cy + 42, 112, 44, "18:42", size=30)
    o.append(f'<text x="{cx}" y="{cy - 46}" font-family="{NUM}" font-weight="bold" font-size="20" letter-spacing="3" fill="{GREY}" text-anchor="middle" data-tm="texto:etiqueta">HORA</text>')
    o.append(f'<g data-tm="girar:valor" data-cx="{cx}" data-cy="{cy}" data-min="0" data-max="86400" data-a0="0" data-a1="720">'
             f'<path d="M{cx - 7},{cy + 16} L{cx - 5},{cy - 84} L{cx},{cy - 96} L{cx + 5},{cy - 84} L{cx + 7},{cy + 16} Z" fill="{WHITE}" filter="url(#brillo)"/></g>')
    o.append(f'<g data-tm="girar:valor" data-cx="{cx}" data-cy="{cy}" data-min="0" data-max="86400" data-a0="0" data-a1="8640">'
             f'<path d="M{cx - 5},{cy + 20} L{cx - 3.5},{cy - 128} L{cx},{cy - 140} L{cx + 3.5},{cy - 128} L{cx + 5},{cy + 20} Z" fill="{WHITE}" filter="url(#brillo)"/></g>')
    o += cap(cx, cy, r=13)
    o.append(f'<circle cx="{cx}" cy="{cy}" r="5" fill="{NEEDLE}"/>')
    o += glass_round(cx, cy, R - 14)
    write("hora", o)
    sizes["hora"] = (W, W)


hora()


# --- paneles rectangulares con cromo ---------------------------------------------------------------------------------
def panel(W, H, x=14, y=12, rx=30):
    w, h = W - 2 * x, H - 2 * y - 6
    return [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="url(#cromo)" filter="url(#sombra)"/>',
            f'<rect x="{x + 9}" y="{y + 9}" width="{w - 18}" height="{h - 18}" rx="{rx - 8}" fill="url(#cara)"/>',
            f'<rect x="{x + 12}" y="{y + 12}" width="{w - 24}" height="{h - 24}" rx="{rx - 10}" fill="none" stroke="#000" stroke-opacity="0.6" stroke-width="5"/>']


# distancia: odómetro de rodillos
def distancia():
    W, H = 640, 270
    o = svg_open(W, H)
    o += panel(W, H)
    size, adv, ls = 96, 96 * 0.6, 22
    P = adv + ls                      # paso de cada rodillo
    xe = W - 100                      # borde derecho de los decimales
    top, hh = 82, 118
    # rodillos: 2 decimales (blancos), un hueco con el punto, 3 enteros (negros)
    cells = []
    for i in range(2):
        cells.append((xe + ls / 2 - (i + 1) * P, "#ecebe4"))
    for i in range(3, 6):
        cells.append((xe + ls / 2 - (i + 1) * P, "#0b0c0e"))
    xmin = min(c[0] for c in cells) - 12
    o.append(f'<rect x="{xmin:.1f}" y="{top - 10}" width="{xe + ls / 2 + 12 - xmin:.1f}" height="{hh + 20}" rx="8" fill="#000" stroke="#4a4f56" stroke-width="2"/>')
    for x, col in cells:
        o.append(f'<rect x="{x + 3:.1f}" y="{top}" width="{P - 6:.1f}" height="{hh}" rx="3" fill="{col}"/>')
    base = top + hh / 2 + size * 0.36
    o.append(f'<text x="{xe:.1f}" y="{base:.1f}" font-family="{MONO}" font-weight="bold" font-size="{size}" letter-spacing="{ls}" fill="#141414" text-anchor="end" data-tm="texto:decimal">.34</text>')
    o.append(f'<text x="{xe - 3 * P:.1f}" y="{base:.1f}" font-family="{MONO}" font-weight="bold" font-size="{size}" letter-spacing="{ls}" fill="{WHITE}" text-anchor="end" data-tm="texto:entero">12</text>')
    o.append(f'<circle cx="{xe + ls / 2 - 2.5 * P:.1f}" cy="{base - 7:.1f}" r="6" fill="{WHITE}"/>')
    # sombra cilíndrica de los rodillos
    for x, col in cells:
        o.append(f'<rect x="{x + 3:.1f}" y="{top}" width="{P - 6:.1f}" height="{hh}" rx="3" fill="url(#rueda)"/>')
    o.append(f'<path d="M{xmin:.1f},{top + hh / 2:.1f} h{xe + ls / 2 + 12 - xmin:.1f}" stroke="#ffffff" stroke-opacity="0.05" stroke-width="2"/>')
    o.append(f'<text x="{xe + ls / 2 + 18:.1f}" y="{base:.1f}" font-family="{NUM}" font-weight="bold" font-size="30" fill="{GREY}" data-tm="texto:unidad">km</text>')
    o.append(f'<text x="44" y="60" font-family="{NUM}" font-weight="bold" font-size="24" letter-spacing="3" fill="{GREY}" data-tm="texto:etiqueta">DISTANCIA</text>')
    o.append(f'<text x="{W - 44}" y="60" font-family="{NUM}" font-weight="bold" font-size="24" letter-spacing="2" fill="{GREY}" text-anchor="end">TOTAL <tspan fill="{WHITE}" data-tm="texto:total">37.13</tspan></text>')
    # barra de avance fina abajo
    o.append(f'<rect x="44" y="{H - 52}" width="{W - 88}" height="6" rx="3" fill="#ffffff" fill-opacity="0.12"/>')
    o.append(f'<rect x="44" y="{H - 52}" width="{W - 88}" height="6" rx="3" fill="{NEEDLE}" data-tm="barra:valor" data-largo="{W - 88}"/>')
    write("distancia", o)
    sizes["distancia"] = (W, H)


distancia()


# tiempo: subesfera de cronógrafo + lectura digital; luz de pausa
def tiempo():
    W, H = 720, 270
    o = svg_open(W, H)
    o += panel(W, H)
    cx, cy, r = 140, 128, 92
    o.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#cromo)"/>')
    o.append(f'<circle cx="{cx}" cy="{cy}" r="{r - 8}" fill="#060708"/>')
    o += ticks(cx, cy, r - 14, 0, 360, 12, 5, Lmaj=14, Lmin=6, wmaj=4, wmin=2)
    o.append(f'<path d="" fill="none" stroke="{NEEDLE}" stroke-opacity="0.35" stroke-width="10" data-tm="arco:valor" data-cx="{cx}" data-cy="{cy}" data-r="{r - 46}" data-a0="0" data-a1="359.5"/>')
    o.append(f'<text x="{cx}" y="{cy + 40}" font-family="{NUM}" font-weight="bold" font-size="18" letter-spacing="2" fill="{GREY}" text-anchor="middle">TRIP</text>')
    o.append(f'<g data-tm="girar:valor" data-cx="{cx}" data-cy="{cy}" data-a0="0" data-a1="360">'
             f'<path d="M{cx - 4},{cy + 16} L{cx - 2},{cy - r + 18} L{cx + 2},{cy - r + 18} L{cx + 4},{cy + 16} Z" fill="{NEEDLE}" filter="url(#brillo)"/></g>')
    o += cap(cx, cy, r=10)
    # lectura
    o.append(f'<text x="262" y="62" font-family="{NUM}" font-weight="bold" font-size="24" letter-spacing="3" fill="{GREY}" data-tm="texto:etiqueta">TIEMPO</text>')
    o.append(f'<text x="{W - 46}" y="62" font-family="{NUM}" font-weight="bold" font-size="24" letter-spacing="2" fill="{GREY}" text-anchor="end">TOTAL <tspan fill="{WHITE}" data-tm="texto:total">57:58</tspan></text>')
    o += readout((262 + W - 46) / 2, 82, W - 46 - 262, 110, "1:23:45", size=88)
    # luz de pausa: apagada en marcha, encendida en pausa
    lx, ly, lw, lh = 262, 202, 150, 34
    o.append(f'<g data-tm="estado:activo,sindatos,fin"><rect x="{lx}" y="{ly}" width="{lw}" height="{lh}" rx="6" fill="#1a1408" stroke="#3a2f16" stroke-width="2"/>'
             f'<text x="{lx + lw / 2}" y="{ly + 25}" font-family="{NUM}" font-weight="bold" font-size="22" letter-spacing="4" fill="#4a3c1c" text-anchor="middle">PAUSA</text></g>')
    o.append(f'<g data-tm="estado:pausa"><rect x="{lx - 4}" y="{ly - 4}" width="{lw + 8}" height="{lh + 8}" rx="9" fill="{AMBER}" fill-opacity="0.35" filter="url(#brillo)"/>'
             f'<rect x="{lx}" y="{ly}" width="{lw}" height="{lh}" rx="6" fill="{AMBER}"/>'
             f'<rect x="{lx + 18}" y="{ly + 9}" width="6" height="16" fill="#1a1206"/><rect x="{lx + 28}" y="{ly + 9}" width="6" height="16" fill="#1a1206"/>'
             f'<text x="{lx + lw / 2 + 14}" y="{ly + 25}" font-family="{NUM}" font-weight="bold" font-size="22" letter-spacing="4" fill="#1a1206" text-anchor="middle">PAUSA</text></g>')
    write("tiempo", o)
    sizes["tiempo"] = (W, H)


tiempo()


# altitud: reloj tipo combustible + pantalla con perfil
def altitud():
    W, H = 1040, 420
    o = svg_open(W, H)
    o += panel(W, H, rx=40)
    # reloj a la izquierda
    cx, cy, R = 200, 232, 160
    a0, a1 = -70, 70
    o.append(f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="url(#cromo)"/>')
    o.append(f'<circle cx="{cx}" cy="{cy}" r="{R - 12}" fill="url(#cara)"/>')
    rt = R - 24
    o += band(cx, cy, rt - 5, a0, a1, 0.0, 0.1, 10, RED, 0.9)
    o += ticks(cx, cy, rt, a0, a1, 4, 2, Lmaj=24, Lmin=12, wmaj=5, wmin=2.5)
    o += label_at(cx, cy, rt - 50, a0 - 4, "2,110", 26, "texto:escala_min")
    o += label_at(cx, cy, rt - 50, a1 + 4, "2,402", 26, "texto:escala_max")
    o += label_at(cx, cy, rt - 46, 0, "½", 26)
    # ícono de montaña (como el surtidor del combustible)
    o.append(f'<path d="M{cx - 30},{cy - 28} L{cx - 10},{cy - 56} L{cx},{cy - 44} L{cx + 10},{cy - 60} L{cx + 32},{cy - 28} Z" fill="{GREY}"/>')
    o.append(f'<path d="M{cx - 14},{cy - 50} L{cx - 10},{cy - 56} L{cx - 6},{cy - 50} M{cx + 5},{cy - 52} L{cx + 10},{cy - 60} L{cx + 15},{cy - 52}" stroke="#0b0c0e" stroke-width="3" fill="none"/>')
    o.append(f'<text x="{cx}" y="{cy + 92}" font-family="{NUM}" font-weight="bold" font-size="22" letter-spacing="3" fill="{GREY}" text-anchor="middle" data-tm="texto:etiqueta">ALTITUD</text>')
    o += needle(cx, cy, rt - 4, a0, a1, tail=26, w=12)
    o += cap(cx, cy, r=18)
    # pantalla
    sx, sy, sw, sh = 392, 48, W - 392 - 48, H - 48 - 54
    o.append(f'<rect x="{sx}" y="{sy}" width="{sw}" height="{sh}" rx="14" fill="#030507" stroke="#3b4047" stroke-width="2"/>')
    o.append(f'<text x="{sx + sw - 24}" y="{sy + 92}" font-family="{MONO}" font-weight="bold" font-size="76" fill="{AMBER}" text-anchor="end" data-tm="texto:valor">2,295</text>')
    o.append(f'<text x="{sx + 24}" y="{sy + 50}" font-family="{NUM}" font-weight="bold" font-size="24" letter-spacing="2" fill="{GREY}">MÍN <tspan fill="{WHITE}" data-tm="texto:min">2,110</tspan> m</text>')
    o.append(f'<text x="{sx + 24}" y="{sy + 86}" font-family="{NUM}" font-weight="bold" font-size="24" letter-spacing="2" fill="{GREY}">MÁX <tspan fill="{WHITE}" data-tm="texto:max">2,402</tspan> m</text>')
    o.append(f'<text x="{sx + sw - 24}" y="{sy + 122}" font-family="{NUM}" font-weight="bold" font-size="26" fill="{GREY}" text-anchor="end">msnm</text>')
    px, py, pw, ph = sx + 22, sy + 140, sw - 44, sh - 140 - 24
    o.append('<path d="' + " ".join(f"M{px},{py + ph * k / 4:.1f} H{px + pw}" for k in range(5)) + '" stroke="#ffffff" stroke-opacity="0.07" stroke-width="2"/>')
    geo = f'data-x="{px}" data-y="{py}" data-w="{pw}" data-h="{ph}"'
    o.append(f'<path d="" fill="#ffffff" fill-opacity="0.06" data-tm="perfil:completo" data-relleno="1" {geo}/>')
    o.append(f'<path d="" fill="none" stroke="#7d8792" stroke-width="3" stroke-linejoin="round" data-tm="perfil:completo" {geo}/>')
    o.append(f'<path d="" fill="{AMBER}" fill-opacity="0.22" data-tm="perfil:hecho" data-relleno="1" {geo}/>')
    o.append(f'<path d="" fill="none" stroke="{AMBER}" stroke-width="4" stroke-linejoin="round" data-tm="perfil:hecho" {geo}/>')
    o.append(f'<g data-tm="perfil:punto" {geo}><circle r="15" fill="{NEEDLE}" fill-opacity="0.3"/><circle r="8" fill="{NEEDLE}" stroke="#fff" stroke-width="3"/></g>')
    write("altitud", o)
    sizes["altitud"] = (W, H)


altitud()


# ruta: pantalla de navegación
def ruta():
    W, H = 620, 580
    o = svg_open(W, H)
    o += panel(W, H, rx=34)
    sx, sy, sw, sh = 40, 40, W - 80, H - 86
    o.append(f'<rect x="{sx}" y="{sy}" width="{sw}" height="{sh}" rx="12" fill="#07111b" stroke="#3b4047" stroke-width="2"/>')
    # calles de fondo
    lines = []
    for k in range(1, 8):
        lines.append(f"M{sx + sw * k / 8:.1f},{sy + 54} V{sy + sh}")
    for k in range(1, 7):
        lines.append(f"M{sx},{sy + 54 + (sh - 54) * k / 7:.1f} H{sx + sw}")
    o.append(f'<path d="{" ".join(lines)}" stroke="#2a4660" stroke-opacity="0.45" stroke-width="2"/>')
    o.append(f'<rect x="{sx}" y="{sy}" width="{sw}" height="54" rx="12" fill="#0d1a27"/>')
    o.append(f'<text x="{sx + 20}" y="{sy + 37}" font-family="{NUM}" font-weight="bold" font-size="26" letter-spacing="3" fill="{GREY}" data-tm="texto:etiqueta">RUTA</text>')
    o.append(f'<text x="{sx + sw - 20}" y="{sy + 38}" font-family="{MONO}" font-weight="bold" font-size="30" fill="{AMBER}" text-anchor="end" data-tm="texto:valor">42%</text>')
    o.append(f'<path d="M{sx + sw / 2},{sy + 14} l-9,22 l9,-6 l9,6 z" fill="{WHITE}"/>')
    o.append(f'<text x="{sx + sw / 2 + 14}" y="{sy + 36}" font-family="{NUM}" font-weight="bold" font-size="20" fill="{WHITE}">N</text>')
    geo = f'data-x="{sx + 36}" data-y="{sy + 80}" data-w="{sw - 72}" data-h="{sh - 116}"'
    o.append(f'<path d="" fill="none" stroke="#5e6e7e" stroke-width="10" stroke-linejoin="round" stroke-linecap="round" data-tm="ruta:completa" {geo}/>')
    o.append(f'<path d="" fill="none" stroke="#0e3d73" stroke-width="16" stroke-linejoin="round" stroke-linecap="round" data-tm="ruta:hecha" {geo}/>')
    o.append(f'<path d="" fill="none" stroke="{BLUE}" stroke-width="8" stroke-linejoin="round" stroke-linecap="round" data-tm="ruta:hecha" {geo}/>')
    o.append(f'<g data-tm="ruta:punto" {geo}><circle r="26" fill="{BLUE}" fill-opacity="0.25"/><circle r="13" fill="#ffffff" stroke="{BLUE}" stroke-width="5"/></g>')
    # barra de avance
    o.append(f'<rect x="{sx}" y="{H - 40}" width="{sw}" height="8" rx="4" fill="#ffffff" fill-opacity="0.12"/>')
    o.append(f'<rect x="{sx}" y="{H - 40}" width="{sw}" height="8" rx="4" fill="{BLUE}" data-tm="barra:valor" data-largo="{sw}"/>')
    o.append(f'<rect x="{sx}" y="{sy}" width="{sw}" height="{sh * 0.45:.1f}" rx="12" fill="url(#vidrio)"/>')
    write("ruta", o)
    sizes["ruta"] = (W, H)


ruta()

# --- tema.json -----------------------------------------------------------------------------------------------------
CW, CH = 3840, 2160
place = {
    "tiempo":      (0.016, 0.023),
    "hora":        (0.880, 0.023),
    "ruta":        (0.828, 0.222),
    "velocidad":   (0.016, 0.685),
    "ritmo":       (0.021, 0.398),
    "fc":          (0.1875, 0.704),
    "potencia":    (0.193, 0.435),
    "cadencia":    (0.349, 0.722),
    "distancia":   (0.505, 0.662),
    "temperatura": (0.503, 0.796),
    "pendiente":   (0.612, 0.796),
    "altitud":     (0.721, 0.787),
}
cfg = {
    "nombre": "Tablero",
    "descripcion": "Tablero de auto: esferas con bisel cromado, escalas numeradas, agujas naranjas, zona roja, odómetro de rodillos y pantalla de perfil.",
    "autor": "frai",
    "version": 1,
    "lienzo": {"ancho": CW, "alto": CH},
    "colores_zonas": ["#9aa3ad", "#4fb3ff", "#3ddc84", "#ffd23f", "#ff8c1a", "#ff3b30"],
    "etiquetas": {"fc": "PULSO"},
    "disposicion": {k: {"x": v[0], "y": v[1]} for k, v in place.items()},
    "en_pausa": "ocultar",
}
with open(os.path.join(OUT, "tema.json"), "w") as f:
    json.dump(cfg, f, ensure_ascii=False, indent=2)
    f.write("\n")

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
