"""Genera el tema «lima» (Lima): widgets SVG + tema.json.
Uso: python3 gen_lima.py <carpeta_salida>

Telemetría técnica y plana en verde lima (#d4ff3a) con cifras monoespaciadas (Ubuntu Sans Mono), sin paneles,
sin brillo y sin íconos: una columna de cifras grandes alineadas a la derecha en el borde derecho (potencia,
pulso, velocidad o ritmo) con unidades diminutas en gris; una fila de datos secundarios abajo a la izquierda (valor
lima, unidad gris, rótulo gris debajo); una cinta de altitud a todo lo ancho del borde inferior, rellena de lima en
lo hecho y gris tenue en lo que falta, con un punto y la altitud «320 M»; y la ruta en lima arriba a la derecha.

Notas (docs/TEMAS.md y pruebas en fry, 2026-12-03):
- Ubuntu Sans Mono: todas las letras miden 0.55 em, así que las cifras no bailan aunque vayan a la izquierda; las
  columnas grandes van además alineadas a la derecha para que las unidades queden en una sola vertical.
- Legibilidad sobre cielo: una sombra plana y dura (la letra engordada 1.5 px, corrida 3×4 px, sin difuminar).
  Sin difuminado no hay semitransparencias anchas que FilmCraft (luz lineal) vuelva más claras o más anchas.
- Rellenos de la cinta a 0.26 (lima) y 0.13 (gris): en luz lineal (FilmCraft) se ven como ~0.4 y ~0.2 en la
  vista previa sRGB; probado con una composición lineal sobre video real.
- La etiqueta de la cinta se desliza con el avance usando `perfil:punto` con data-h="0" (solo se mueve en x).
- texto:valor va en el <tspan> de la cifra, nunca en el <text> que también lleva la unidad (lo reemplazaría todo).
- Los espacios entre <tspan> se hacen con dx (librsvg pierde el espacio final).
"""
import json
import os
import sys

OUT = sys.argv[1]
os.makedirs(os.path.join(OUT, "widgets"), exist_ok=True)

LIMA = "#d4ff3a"
GRIS = "#e2e6dc"       # unidades y rótulos
GRIS_L = "#c9cec2"     # perfil y ruta que faltan
OSCURO = "#0a0d04"     # sombra plana
F = "Ubuntu Sans Mono"
ADV = 0.55             # avance de cada carácter, en em (medido con librsvg)
DIG = 0.71             # alto de las cifras, en em
P = 24                 # margen interno (cabe la sombra corrida)
FRAME_W, FRAME_H = 3840, 2160
MARGEN = 96
WARN = []


def width(s, size, ls=0.0):
    return len(s) * ADV * size + ls * max(0, len(s) - 1)


# --- piezas ---------------------------------------------------------------------------------------------------------
def svg(W, H, body, defs=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">\n'
            f'<defs>{defs}</defs>\n{body}\n</svg>\n')


def sombra(fid, x, y, w, h, dx=3, dy=4, r=1.5, a=0.62):
    """Sombra plana: la silueta engordada r px, corrida (dx, dy), sin difuminar."""
    return (f'<filter id="{fid}" filterUnits="userSpaceOnUse" x="{x}" y="{y}" width="{w}" height="{h}" '
            f'color-interpolation-filters="sRGB">'
            f'<feMorphology in="SourceAlpha" operator="dilate" radius="{r}" result="d"/>'
            f'<feOffset in="d" dx="{dx}" dy="{dy}" result="o"/>'
            f'<feFlood flood-color="{OSCURO}" flood-opacity="{a}"/>'
            f'<feComposite in2="o" operator="in" result="s"/>'
            f'<feMerge><feMergeNode in="s"/><feMergeNode in="SourceGraphic"/></feMerge></filter>')


def text(x, y, s, size, *, fill=LIMA, weight=600, anchor="start", ls=None, tm=None, extra=""):
    a = [f'x="{x}" y="{y}"', f'font-family="{F}"', f'font-size="{size}"', f'font-weight="{weight}"', f'fill="{fill}"']
    if ls:
        a.append(f'letter-spacing="{ls}"')
    if anchor != "start":
        a.append(f'text-anchor="{anchor}"')
    if tm:
        a.append(f'data-tm="{tm}"')
    return f'<text {" ".join(a)}{extra}>{s}</text>'


def unidad(x, y, s, size=40, tm="texto:unidad", anchor="start", fill=GRIS):
    return text(x, y, s, size, fill=fill, weight=500, ls=2, tm=tm, anchor=anchor)


ACTIVO = "estado:activo,sindatos,fin"
W_ = {}
SIZE = {}

# --- columna derecha: cifra grande alineada a la derecha, unidad chica en gris a su derecha -----------------------
NUM = 168
UNI = 40
COL_NUM = 5                           # «12:34» es lo más largo (ritmo); «1288» W
COL_UNI = round(width("MIN/KM", UNI, 2))
X_R = P + round(width("8" * COL_NUM, NUM))     # borde derecho de la cifra
COL_W = X_R + 20 + COL_UNI + P
Y_BASE = P + round(NUM * DIG) + 4
COL_H = Y_BASE + 4 + P


def columna(iid, sample, unit, extra=""):
    W, H = COL_W, COL_H
    b = ['<g filter="url(#sombra)">',
         text(X_R, Y_BASE, sample, NUM, anchor="end", tm="texto:valor"),
         unidad(X_R + 20, Y_BASE, unit),
         extra,
         "</g>"]
    SIZE[iid] = (W, H)
    return svg(W, H, "\n".join(b), sombra("sombra", 0, 0, W, H))


W_["potencia"] = columna("potencia", "245", "W")
# fc: la zona («Z3») en su color, arriba de la unidad, a la altura de la parte alta de la cifra
W_["fc"] = columna("fc", "148", "LPM",
                   extra=text(X_R + 20, Y_BASE - round(NUM * DIG) + round(UNI * DIG), "Z3", UNI, weight=600,
                              tm="texto:zona; zona:fill"))
W_["velocidad"] = columna("velocidad", "38", "KM/H")
W_["ritmo"] = columna("ritmo", "5:12", "MIN/KM")


# --- fila de datos secundarios abajo a la izquierda: valor lima, unidad gris, rótulo gris debajo ------------------
VAL = 76
LAB = 28
Y_VAL = P + round(VAL * DIG)          # línea base del valor
Y_LAB = Y_VAL + 18 + round(LAB * DIG)  # línea base del rótulo
FILA_H = Y_LAB + 8 + P


def rotulo(x, y, tm="texto:etiqueta", s="", fill=GRIS, extra=""):
    return text(x, y, s, LAB, fill=fill, weight=500, ls=3, tm=tm, extra=extra)


def pausa_rotulo(x, y):
    """En pausa el rótulo gris se cambia por «PAUSA» en lima (vista de pausa de los acumulados)."""
    return (f'<g data-tm="{ACTIVO}">{rotulo(x, y, s="ETIQUETA")}</g>'
            f'<g data-tm="estado:pausa">{rotulo(x, y, tm=None, s="PAUSA", fill=LIMA)}</g>')


def dato(iid, sample, longest, unit=None, label_longest="", derecha=False, pausa=False):
    """Un dato secundario. Mono a la izquierda (no baila); con signo (pendiente, temperatura) va a la derecha."""
    vw = round(width(longest, VAL))
    uw = round(width(unit, 30, 2)) + 10 if unit else 0
    W = P + max(vw + uw, round(width(label_longest, LAB, 3))) + P
    H = FILA_H
    b = ['<g filter="url(#sombra)">']
    if derecha:
        xr = P + vw
        b.append(text(xr, Y_VAL, sample, VAL, anchor="end", tm="texto:valor"))
        if unit:
            b.append(unidad(xr + 10, Y_VAL, unit, 30))
    else:
        u = (f'<tspan dx="10" font-size="30" font-weight="500" letter-spacing="2" fill="{GRIS}" '
             f'data-tm="texto:unidad">{unit}</tspan>') if unit else ""
        b.append(f'<text x="{P}" y="{Y_VAL}" font-family="{F}" font-size="{VAL}" font-weight="600" fill="{LIMA}">'
                 f'<tspan data-tm="texto:valor">{sample}</tspan>{u}</text>')
    b.append(pausa_rotulo(P, Y_LAB) if pausa else rotulo(P, Y_LAB, s="ETIQUETA"))
    b.append("</g>")
    SIZE[iid] = (W, H)
    return svg(W, H, "\n".join(b), sombra("sombra", 0, 0, W, H, dx=2, dy=3, r=0.8, a=0.6))


W_["distancia"] = dato("distancia", "12.34", "188.88", "KM", "DISTANCIA", pausa=True)
W_["tiempo"] = dato("tiempo", "1:23:45", "18:88:88", None, "TIEMPO", pausa=True)
W_["cadencia"] = dato("cadencia", "88", "188", "RPM", "CADENCIA")
W_["pendiente"] = dato("pendiente", "+6", "+18", "%", "PENDIENTE", derecha=True)
W_["temperatura"] = dato("temperatura", "22", "-18", "°C", "TEMPERATURA", derecha=True)
W_["hora"] = dato("hora", "09:46", "88:88", None, "HORA", pausa=True)


# --- cinta de altitud a todo lo ancho del borde inferior ---------------------------------------------------------
ALT_H = 214
BAND_Y, BAND_H = 86, 72
LBL_W = round(width("8,888", 38)) + 12 + round(width("M", 26)) + 24 + round(width("PAUSA", 24, 3))


def altitud():
    W, H = FRAME_W, ALT_H
    box = f'data-x="0" data-y="{BAND_Y}" data-w="{W}" data-h="{BAND_H}"'
    bottom = BAND_Y + BAND_H
    defs = (f'<clipPath id="cinta"><rect x="0" y="0" width="{W}" height="{H}"/></clipPath>'
            + sombra("sombra-e", -20, 0, LBL_W + 60, 100, dx=2, dy=3, r=1.2))
    b = []
    # lo que falta: relleno gris muy tenue hasta el borde (perfil completo + franja fija bajo la caja)
    b.append(f'<g opacity="0.13" fill="{GRIS_L}"><path d="" data-tm="perfil:completo" data-relleno="1" {box}/>'
             f'<rect x="0" y="{bottom}" width="{W}" height="{H - bottom}"/></g>')
    # lo hecho: relleno lima; el relleno del perfil cierra en la base de la caja y la «cortina» (que sigue al punto
    # en x) sigue hasta el borde; el grupo con opacidad compone las dos piezas de una vez, sin costura
    b.append(f'<g opacity="0.26" fill="{LIMA}"><path d="" data-tm="perfil:hecho" data-relleno="1" {box}/>'
             f'<g clip-path="url(#cinta)"><g data-tm="perfil:punto" data-x="0" data-y="{bottom}" data-w="{W}" data-h="0">'
             f'<rect x="-{W}" y="0" width="{W}" height="{H - bottom}"/></g></g></g>')
    # lo que falta: línea gris sobre un filete oscuro tenue, para que se lea también sobre cielo
    b.append(f'<path d="" fill="none" stroke="{OSCURO}" stroke-opacity="0.3" stroke-width="8" stroke-linejoin="round" '
             f'data-tm="perfil:completo" {box}/>')
    b.append(f'<path d="" fill="none" stroke="{GRIS_L}" stroke-opacity="0.75" stroke-width="3.5" stroke-linejoin="round" '
             f'data-tm="perfil:completo" {box}/>')
    # sombra plana de la línea: la misma línea corrida (2, 3) en oscuro; un filtro sobre 3840 px costaba ~80 ms
    b.append(f'<path d="" fill="none" stroke="{OSCURO}" stroke-opacity="0.55" stroke-width="7.5" stroke-linejoin="round" '
             f'stroke-linecap="round" transform="translate(2 3)" data-tm="perfil:hecho" {box}/>')
    b.append(f'<path d="" fill="none" stroke="{LIMA}" stroke-width="5.5" stroke-linejoin="round" stroke-linecap="round" '
             f'data-tm="perfil:hecho" {box}/>')
    b.append(f'<g data-tm="perfil:punto" {box}><circle cx="0" cy="0" r="11" fill="#ffffff" stroke="{OSCURO}" '
             f'stroke-opacity="0.55" stroke-width="2.5"/></g>')
    # «320 M»: se desliza; a la derecha del punto al empezar, a la izquierda al final
    xp = round(width("8,888", 38)) + 12 + round(width("M", 26)) + 24
    b.append(f'<g data-tm="perfil:punto" data-x="18" data-y="0" data-w="{W - LBL_W - 36}" data-h="0">'
             f'<g filter="url(#sombra-e)">'
             f'<text x="0" y="62" font-family="{F}" font-size="38" font-weight="600" fill="{LIMA}">'
             f'<tspan data-tm="texto:valor">2,295</tspan>'
             f'<tspan dx="12" font-size="26" font-weight="500" fill="{GRIS}" data-tm="texto:unidad">M</tspan></text>'
             f'<g data-tm="estado:pausa">{text(xp, 62, "PAUSA", 24, fill=GRIS, weight=500, ls=3)}</g>'
             f'</g></g>')
    SIZE["altitud"] = (W, H)
    return svg(W, H, "\n".join(b), defs)


W_["altitud"] = altitud()


# --- ruta: línea lima arriba a la derecha, con el avance en una línea chica debajo -------------------------------
def ruta():
    W, H = 600, 640
    pad = 34
    bx, by, bw, bh = pad, pad, W - 2 * pad, H - 2 * pad - 70
    box = f'data-x="{bx}" data-y="{by}" data-w="{bw}" data-h="{bh}"'
    yl = H - pad
    som = f'fill="none" stroke="{OSCURO}" stroke-linejoin="round" stroke-linecap="round" transform="translate(2 3)"'
    b = [f'<path d="" {som} stroke-opacity="0.4" stroke-width="5.5" data-tm="ruta:completa" {box}/>',
         f'<path d="" {som} stroke-opacity="0.55" stroke-width="8" data-tm="ruta:hecha" {box}/>',
         f'<path d="" fill="none" stroke="{GRIS_L}" stroke-opacity="0.75" stroke-width="3.5" stroke-linejoin="round" '
         f'stroke-linecap="round" data-tm="ruta:completa" {box}/>',
         f'<path d="" fill="none" stroke="{LIMA}" stroke-width="6" stroke-linejoin="round" stroke-linecap="round" '
         f'data-tm="ruta:hecha" {box}/>',
         f'<g data-tm="ruta:punto" {box}><circle cx="0" cy="0" r="11" fill="#ffffff" stroke="{OSCURO}" '
         f'stroke-opacity="0.55" stroke-width="2.5"/></g>',
         f'<g filter="url(#sombra)">',
         # «RUTA 42 %» alineado a la derecha; en pausa el rótulo dice «PAUSA» en lima
         f'<g data-tm="{ACTIVO}">{text(W - pad - round(width("188 %", 40)) - 24, yl, "RUTA", LAB, fill=GRIS, weight=500, ls=3, anchor="end")}</g>'
         f'<g data-tm="estado:pausa">{text(W - pad - round(width("188 %", 40)) - 24, yl, "PAUSA", LAB, fill=LIMA, weight=500, ls=3, anchor="end")}</g>',
         text(W - pad, yl, "42%", 40, anchor="end", tm="texto:valor"),
         "</g>"]
    SIZE["ruta"] = (W, H)
    return svg(W, H, "\n".join(b), sombra("sombra", 0, H - 110, W, 110, dx=2, dy=3, r=1))


W_["ruta"] = ruta()

for iid, body in W_.items():
    with open(os.path.join(OUT, "widgets", f"{iid}.svg"), "w") as f:
        f.write(body)

# --- disposición (px de 3840×2160; esquina superior izquierda de cada widget, con su margen P) ------------------
px = {"altitud": (0, FRAME_H - ALT_H)}
fila_y = FRAME_H - ALT_H - 6 - FILA_H
x = MARGEN - P
for iid in ("distancia", "tiempo", "cadencia", "pendiente", "temperatura", "hora"):
    px[iid] = (x, fila_y)
    x += SIZE[iid][0] + 36
col_x = FRAME_W - MARGEN + P - COL_W
paso = 250                                             # de línea base a línea base en la columna
px["velocidad"] = (col_x, FRAME_H - ALT_H - 6 - COL_H)
px["ritmo"] = px["velocidad"]
px["fc"] = (col_x, px["velocidad"][1] - paso)
px["potencia"] = (col_x, px["fc"][1] - paso)
px["ruta"] = (FRAME_W - MARGEN + 34 - SIZE["ruta"][0], MARGEN - 34)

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
    "nombre": "Lima",
    "descripcion": ("Técnico y plano en verde lima, sin paneles ni brillo: cifras monoespaciadas alineadas a la "
                    "derecha en una columna al borde, datos secundarios chicos abajo a la izquierda, cinta de altitud "
                    "a todo lo ancho del borde inferior y ruta lima arriba a la derecha."),
    "autor": "frai",
    "version": 1,
    "lienzo": {"ancho": FRAME_W, "alto": FRAME_H},
    "colores_zonas": ["#9aa39a", "#7fd6ff", "#8dff6a", "#d4ff3a", "#ffb02e", "#ff4d5e"],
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
