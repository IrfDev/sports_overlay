"""Genera el tema «lavanda» (Lavanda): widgets SVG + tema.json.
Uso: python3 gen_lavanda.py <carpeta_salida>

Rótulos sin paneles en lavanda suave y blanco: una etiqueta chica en mayúsculas espaciadas (Montserrat Medium)
SOBRE una cifra grande y ligera (URW Gothic Book, la geométrica de Avant Garde) con la unidad en minúscula a su
lado. Sin iconos. La ruta es una línea lavanda con un punto blanco, la pendiente un número chico con una barra fina
junto a la ruta, la altitud un perfil de trazo fino arriba a la derecha, y la hora y la temperatura van apiladas
abajo a la izquierda, sin etiqueta. Las zonas de FC se ven en un punto que cuelga a la izquierda de la etiqueta.

Legibilidad sin cajas: halo violeta oscuro ceñido (desenfoque de 2 px con el alfa ×2.6, 0.66; sin feMorphology,
que en librsvg es lento) más una sombra ancha (desenfoque 16 px, 0.30). FilmCraft mezcla en luz lineal: la sombra
ancha se aclara allí, la ceñida no.

Notas de librsvg que este script respeta (docs/TEMAS.md):
- URW Gothic Book tiene cifras tabulares (todas de 554/1000), así que las cifras van a la izquierda, bajo la
  etiqueta, como en la referencia, y no bailan. Montserrat no las tiene: solo se usa en etiquetas;
- los espacios entre un texto y un <tspan> se hacen con dx;
- dominant-baseline no existe: todo se coloca por la línea base (cifras de URW Gothic: 0.752 em con el rebase).
"""
import json
import math
import os
import sys

OUT = sys.argv[1]
os.makedirs(os.path.join(OUT, "widgets"), exist_ok=True)

LAV = "#c9b8ff"        # etiquetas, unidades, ruta y perfil
CIFRA = "#e2d8ff"      # cifras: lavanda muy clara, casi blanca
BLANCO = "#ffffff"     # punto de la ruta, barras finas, «en pausa»
SOMBRA = "#120a24"     # violeta casi negro
GOT = 'font-family="URW Gothic" font-weight="normal"'
MON = 'font-family="Montserrat" font-weight="500"'
FIG = 0.752            # alto de cifras de URW Gothic (con rebase)
CAPM = 0.700           # alto de mayúsculas de Montserrat
ACTIVO = "estado:activo,sindatos,fin"
PAUSA = "estado:pausa"

# anchos de avance medidos en fry con PIL (milésimas de em): URW Gothic Book y Montserrat Medium
_GOT = {**{d: 554 for d in "0123456789"}, ":": 277, ".": 277, ",": 277, "+": 606, "-": 332, "%": 775, "°": 400,
        "/": 437, " ": 277, "C": 813, "W": 960, "a": 683, "c": 647, "d": 685, "e": 650, "h": 610, "i": 200,
        "k": 502, "l": 200, "m": 938, "n": 610, "p": 682, "r": 301, "s": 388}
_MON = {" ": 269, "A": 732, "B": 757, "C": 723, "D": 826, "E": 670, "F": 635, "G": 772, "H": 812, "I": 310,
        "J": 513, "K": 719, "L": 594, "M": 955, "N": 812, "O": 840, "P": 722, "Q": 840, "R": 727, "S": 621,
        "T": 587, "U": 791, "V": 712, "W": 1126, "X": 673, "Y": 647, "Z": 657, "Á": 732, "É": 670, "Í": 310,
        "Ó": 840, "Ú": 791, "Ñ": 812}


def ancho(s, size, tab, ls=0.0):
    return sum(tab.get(c, 700) for c in s) * size / 1000 + ls * len(s)


ETIQ = {"velocidad": "VELOCIDAD", "ritmo": "RITMO", "fc": "FRECUENCIA CARDIACA", "cadencia": "CADENCIA",
        "potencia": "POTENCIA", "pendiente": "PENDIENTE", "altitud": "ALTITUD", "distancia": "DISTANCIA",
        "ruta": "RUTA", "tiempo": "TIEMPO", "hora": "HORA", "temperatura": "TEMPERATURA"}
WARN = []
W_ = {}
SIZE = {}


# --- piezas -------------------------------------------------------------------------------------------------------
def _sombra(fid, x, y, w, h, wide=16):
    return (f'<filter id="{fid}" filterUnits="userSpaceOnUse" x="{x}" y="{y}" width="{w}" height="{h}" '
            f'color-interpolation-filters="sRGB">'
            f'<feGaussianBlur in="SourceAlpha" stdDeviation="2" result="b1"/>'
            f'<feComponentTransfer in="b1" result="db"><feFuncA type="linear" slope="2.6"/></feComponentTransfer><feOffset in="db" dy="2" result="do"/>'
            f'<feFlood flood-color="{SOMBRA}" flood-opacity="0.66"/><feComposite in2="do" operator="in" result="dura"/>'
            f'<feGaussianBlur in="SourceAlpha" stdDeviation="{wide}" result="b"/>'
            f'<feFlood flood-color="{SOMBRA}" flood-opacity="0.30"/><feComposite in2="b" operator="in" result="suave"/>'
            f'<feMerge><feMergeNode in="suave"/><feMergeNode in="dura"/><feMergeNode in="SourceGraphic"/></feMerge>'
            f'</filter>')


def filtros(W, H):
    """`sombra`: textos y líneas, región = el widget. `sombra-movil`: lo que va en un grupo que se traslada
    (ruta:punto, perfil:punto), con una región en las coordenadas del grupo, ajustada al punto (una región
    grande cuesta mucho en cada cuadro)."""
    return _sombra("sombra", 0, 0, W, H) + _sombra("sombra-movil", -70, -70, 140, 140, wide=8)


def svg(W, H, body, defs=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">\n'
            f'<defs>{filtros(W, H)}{defs}</defs>\n{body}\n</svg>\n')


def etiqueta(x, y, size, texto, *, fill=LAV, tm="texto:etiqueta", extra=""):
    ls = round(size * 0.2, 1)
    t = f' data-tm="{tm}"' if tm else ""
    return (f'<text x="{x}" y="{y}" {MON} font-size="{size}" letter-spacing="{ls}" fill="{fill}"{t}{extra}>'
            f'{texto}</text>')


def cifra(x, y, size, sample, unit=None, us=None, dx=None, *, extra="", op=None, cola=""):
    o = f' fill-opacity="{op}"' if op else ""
    t = f'<tspan data-tm="texto:valor">{sample}</tspan>'
    if unit is not None:
        t += f'<tspan dx="{dx}" font-size="{us}" fill="{LAV}" data-tm="texto:unidad">{unit}</tspan>'
    return f'<text x="{x}" y="{y}" {GOT} font-size="{size}" fill="{CIFRA}"{o}{extra}>{t}{cola}</text>'


# --- rótulo: etiqueta arriba, cifra grande abajo ---------------------------------------------------------------------
def rotulo(iid, sample, maxs, unit, unit_max, size=180, ls_=40, pad=40, *, acumulado=False, cuelga=0):
    yl = pad + round(CAPM * ls_)
    yn = yl + round(0.62 * ls_) + round(FIG * size)
    H = yn + pad + round(0.05 * size)
    us = round(size * 0.32)
    dx = round(size * 0.07)
    x = pad + cuelga
    wl = ancho(ETIQ[iid], ls_, _MON, round(ls_ * 0.2, 1))
    wn = ancho(maxs, size, _GOT) + (dx + ancho(unit_max, us, _GOT) if unit is not None else 0)
    W = math.ceil(x + max(wl, wn, ancho("EN PAUSA", ls_, _MON, round(ls_ * 0.2, 1))) + pad)
    b = ['<g filter="url(#sombra)">']
    if acumulado:
        # el texto:etiqueta y el estado van en el mismo data-tm
        b.append(etiqueta(x, yl, ls_, ETIQ[iid], tm=f"texto:etiqueta; {ACTIVO}"))
        b.append(etiqueta(x, yl, ls_, "EN PAUSA", fill=BLANCO, tm=PAUSA))
        b.append(cifra(x, yn, size, sample, unit, us, dx, extra=f' data-tm="{ACTIVO}"'))
        b.append(cifra(x, yn, size, sample, unit, us, dx, extra=f' data-tm="{PAUSA}"', op="0.55"))
    else:
        b.append(etiqueta(x, yl, ls_, ETIQ[iid]))
        b.append(cifra(x, yn, size, sample, unit, us, dx))
    if cuelga:
        # FC: un punto con el color de la zona cuelga a la izquierda de la etiqueta
        b.append(f'<circle cx="{pad + 9}" cy="{yl - CAPM * ls_ / 2:.1f}" r="10" fill="{LAV}" data-tm="zona:fill"/>')
    b.append("</g>")
    SIZE[iid] = (W, H)
    return svg(W, H, "\n".join(b))


COLG = 34   # sangría del punto de zona de la FC
W_["velocidad"] = rotulo("velocidad", "29", "188", "km/h", "km/h")
W_["ritmo"] = rotulo("ritmo", "5:12", "18:88", "min/km", "min/km")
W_["fc"] = rotulo("fc", "148", "188", "lpm", "lpm", cuelga=COLG)
W_["cadencia"] = rotulo("cadencia", "88", "188", "rpm", "ppm")
W_["potencia"] = rotulo("potencia", "245", "1888", "W", "W")
W_["distancia"] = rotulo("distancia", "12.34", "188.88", "km", "km", acumulado=True)
W_["tiempo"] = rotulo("tiempo", "1:23:45", "18:88:88", None, None, acumulado=True)


# --- líneas sueltas, abajo a la izquierda: temperatura y hora (como la fecha y la hora de la referencia) ------------
def linea(iid, sample, maxs, unit, size=88, pad=36, *, acumulado=False):
    yb = pad + round(FIG * size)
    H = yb + pad + 4
    us = round(size * 0.72)
    dx = round(size * 0.12)
    wn = ancho(maxs, size, _GOT) + (dx + ancho(unit, us, _GOT) if unit else 0)
    cola_w = 0
    b = ['<g filter="url(#sombra)">']
    if acumulado:
        cs = 30
        cola = (f'<tspan dx="24" {MON} font-size="{cs}" letter-spacing="{cs * 0.2:.0f}" fill="{BLANCO}" '
                f'fill-opacity="1">EN PAUSA</tspan>')
        cola_w = 24 + ancho("EN PAUSA", cs, _MON, cs * 0.2)
        b.append(cifra(pad, yb, size, sample, unit, us, dx, extra=f' data-tm="{ACTIVO}"'))
        b.append(cifra(pad, yb, size, sample, unit, us, dx, extra=f' data-tm="{PAUSA}"', op="0.6", cola=cola))
    else:
        b.append(cifra(pad, yb, size, sample, unit, us, dx))
    b.append("</g>")
    W = math.ceil(pad + wn + cola_w + pad)
    SIZE[iid] = (W, H)
    return svg(W, H, "\n".join(b))


W_["temperatura"] = linea("temperatura", "22", "-18", "°C")
W_["hora"] = linea("hora", "07:21", "88:88", None, acumulado=True)


# --- ruta: línea lavanda, punto blanco -----------------------------------------------------------------------------
def ruta():
    W = H = 600
    p = 44
    box = f'data-x="{p}" data-y="{p}" data-w="{W - 2 * p}" data-h="{H - 2 * p}"'
    b = [f'<g filter="url(#sombra)" fill="none" stroke-linejoin="round" stroke-linecap="round">',
         f'<path d="" stroke="{LAV}" stroke-opacity="0.45" stroke-width="4" data-tm="ruta:completa" {box}/>',
         f'<path d="" stroke="{LAV}" stroke-width="7" data-tm="ruta:hecha" {box}/></g>',
         f'<g data-tm="ruta:punto" {box}><g filter="url(#sombra-movil)">'
         f'<circle cx="0" cy="0" r="17" fill="{BLANCO}" stroke="#b9b4c8" stroke-width="5"/></g></g>',
         # en pausa: un rótulo chico en la esquina, como el resto del tema
         f'<g filter="url(#sombra)">{etiqueta(p, 30, 26, "EN PAUSA", fill=BLANCO, tm=PAUSA)}</g>']
    SIZE["ruta"] = (W, H)
    return svg(W, H, "\n".join(b))


W_["ruta"] = ruta()


# --- pendiente: número chico y una barra fina que crece desde el centro --------------------------------------------
def pendiente():
    size = 124
    pad = 36
    yb = pad + round(FIG * size)
    bw = 360                                  # barra: 180 px a cada lado del centro, tope a ±15 %
    ybar = yb + 40
    H = ybar + 12 + pad
    us = round(size * 0.6)
    W = math.ceil(max(pad + ancho("-18", size, _GOT) + 6 + ancho("%", us, _GOT), pad + bw) + pad)
    c = pad + bw / 2
    # alineado a la derecha, al final de la barra: el «%» no se mueve y el signo no empuja las cifras
    b = ['<g filter="url(#sombra)">',
         cifra(pad + bw, yb, size, "+7", "%", us, 6, extra=' text-anchor="end"'),
         f'<rect x="{pad}" y="{ybar - 2}" width="{bw}" height="4" rx="2" fill="{BLANCO}" fill-opacity="0.45"/>',
         f'<rect x="{c - 2}" y="{ybar - 12}" width="4" height="24" rx="2" fill="{BLANCO}"/>',
         # subida: crece a la derecha del centro
         f'<rect x="{c}" y="{ybar - 4}" width="{bw / 2}" height="8" rx="4" fill="{BLANCO}" '
         f'data-tm="barra:valor" data-min="0" data-max="15"/>',
         # bajada: el mismo rect reflejado, crece a la izquierda (data-min 0 → data-max −15)
         f'<rect x="{c}" y="{ybar - 4}" width="{bw / 2}" height="8" rx="4" fill="{BLANCO}" '
         f'transform="translate({2 * c} 0) scale(-1 1)" data-tm="barra:valor" data-min="0" data-max="-15"/>',
         '</g>']
    SIZE["pendiente"] = (W, H)
    return svg(W, H, "\n".join(b))


W_["pendiente"] = pendiente()


# --- altitud: rótulo y, debajo, el perfil en trazo fino -------------------------------------------------------------
def altitud():
    size, ls_, pad = 150, 40, 40
    W = 1080
    yl = pad + round(CAPM * ls_)
    yn = yl + round(0.62 * ls_) + round(FIG * size)
    py, ph = yn + 46, 190
    H = py + ph + pad
    x0, pw = pad, W - 2 * pad
    us = round(size * 0.32)
    box = f'data-x="{x0}" data-y="{py}" data-w="{pw}" data-h="{ph}"'
    defs = (f'<linearGradient id="velo" gradientUnits="userSpaceOnUse" x1="0" y1="{py}" x2="0" y2="{py + ph}">'
            f'<stop offset="0" stop-color="{LAV}" stop-opacity="0.30"/>'
            f'<stop offset="1" stop-color="{LAV}" stop-opacity="0"/></linearGradient>')
    b = ['<g filter="url(#sombra)">',
         etiqueta(pad, yl, ls_, ETIQ["altitud"], tm=f"texto:etiqueta; {ACTIVO}"),
         etiqueta(pad, yl, ls_, "EN PAUSA", fill=BLANCO, tm=PAUSA),
         cifra(pad, yn, size, "2,295", "m", us, round(size * 0.07), extra=f' data-tm="{ACTIVO}"'),
         cifra(pad, yn, size, "2,295", "m", us, round(size * 0.07), extra=f' data-tm="{PAUSA}"', op="0.55"),
         '</g>',
         f'<path d="" fill="url(#velo)" data-tm="perfil:hecho" data-relleno="1" {box}/>',
         f'<g filter="url(#sombra)" fill="none" stroke-linejoin="round" stroke-linecap="round">'
         f'<path d="" stroke="{LAV}" stroke-opacity="0.6" stroke-width="3" data-tm="perfil:completo" {box}/>'
         f'<path d="" stroke="{LAV}" stroke-width="5" data-tm="perfil:hecho" {box}/></g>',
         f'<g data-tm="perfil:punto" {box}><g filter="url(#sombra-movil)">'
         f'<circle cx="0" cy="0" r="13" fill="{BLANCO}" stroke="#b9b4c8" stroke-width="4"/></g></g>']
    wn = pad + ancho("4,888", size, _GOT) + round(size * 0.07) + ancho("m", us, _GOT)
    if wn > W - pad:
        WARN.append(f"altitud: «4,888 m» llega a x={wn:.0f}")
    SIZE["altitud"] = (W, H)
    return svg(W, H, "\n".join(b), defs)


W_["altitud"] = altitud()


for iid, body in W_.items():
    with open(os.path.join(OUT, "widgets", f"{iid}.svg"), "w") as f:
        f.write(body)

# --- disposición: esquina superior izquierda en px de 3840×2160 ----------------------------------------------------
# contenido visible a 120 px de los lados, 96 arriba y 84 abajo; cada widget trae su margen para la sombra
MX, MY, MB = 120, 96, 84
px = {}
px["ruta"] = (MX - 44, MY - 44)
px["pendiente"] = (MX - 36, px["ruta"][1] + SIZE["ruta"][1])
px["altitud"] = (3840 - (MX - 40) - SIZE["altitud"][0], MY - 40)
# columna derecha, de arriba abajo: potencia, cadencia, velocidad (o ritmo) y FC; lo que casi siempre hay (FC y
# velocidad) queda pegado al pie, y la potencia y la cadencia, que no siempre vienen, arriba
col = ["potencia", "cadencia", "velocidad", "fc"]
xr = 3840 - (MX - 40) - max(SIZE[k][0] - (COLG if k == "fc" else 0) for k in col + ["ritmo"])
y = 2160 - (MB - 40)
for k in reversed(col):
    y -= SIZE[k][1]
    px[k] = (xr - (COLG if k == "fc" else 0), y)
px["ritmo"] = px["velocidad"]
# columna izquierda, de abajo hacia arriba: hora, temperatura, tiempo, distancia
y = 2160 - (MB - 36)
for k in ("hora", "temperatura"):
    y -= SIZE[k][1]
    px[k] = (MX - 36, y)
y += 36 - 40
for k in ("tiempo", "distancia"):
    y -= SIZE[k][1]
    px[k] = (MX - 40, y)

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
    "nombre": "Lavanda",
    "descripcion": ("Overlays modernos sin paneles en lavanda suave y blanco: etiquetas chicas espaciadas sobre "
                    "cifras grandes y ligeras, ruta lavanda con punto blanco, pendiente con una barra fina, perfil "
                    "en trazo fino y la hora y la temperatura apiladas abajo a la izquierda."),
    "autor": "frai",
    "version": 1,
    "lienzo": {"ancho": 3840, "alto": 2160},
    "colores_zonas": ["#d8d2e8", "#a9c8ff", "#9be3c4", "#ffe3a3", "#ffb38a", "#ff8fb1"],
    "etiquetas": ETIQ,
    "unidades": {"velocidad": "km/h", "ritmo": "min/km", "fc": "lpm", "cadencia": "rpm", "potencia": "W",
                 "pendiente": "%", "altitud": "m", "distancia": "km", "temperatura": "°C"},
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
