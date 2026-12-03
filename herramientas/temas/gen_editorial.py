"""Genera el tema «editorial» (Editorial): widgets SVG + tema.json.
Uso: python3 gen_editorial.py <carpeta_salida>
"""
import json
import os
import sys

OUT = sys.argv[1]
os.makedirs(os.path.join(OUT, "widgets"), exist_ok=True)

INK = "#fbf7f0"       # blanco cálido
SOFT = "#f1e9da"      # rótulos
GOLD = "#e6c88e"      # acento único
F = "Noto Serif Display"
FT = "Noto Serif"       # rótulos y notas: el corte de texto aguanta mejor en tamaño chico
M = 44                # margen izquierdo del contenido


def defs(W, H, extra=""):
    region = f'filterUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}" color-interpolation-filters="sRGB"'
    return f'''<defs>
<filter id="sombra" {region}>
  <feGaussianBlur in="SourceAlpha" stdDeviation="1.6" result="b1"/>
  <feOffset in="b1" dy="1.5" result="o1"/>
  <feFlood flood-color="#0d0b08" flood-opacity="0.75"/><feComposite in2="o1" operator="in" result="s1"/>
  <feGaussianBlur in="SourceAlpha" stdDeviation="9" result="b2"/>
  <feOffset in="b2" dy="4" result="o2"/>
  <feFlood flood-color="#0d0b08" flood-opacity="0.6"/><feComposite in2="o2" operator="in" result="s2"/>
  <feGaussianBlur in="SourceAlpha" stdDeviation="22" result="b3"/>
  <feFlood flood-color="#0d0b08" flood-opacity="0.42"/><feComposite in2="b3" operator="in" result="s3"/>
  <feMerge><feMergeNode in="s3"/><feMergeNode in="s2"/><feMergeNode in="s1"/><feMergeNode in="SourceGraphic"/></feMerge>
</filter>
{extra}
</defs>'''


def svg(W, H, body, extra_defs="", under=""):
    """`under` va debajo y sin sombra (velos de relleno que con sombra se verían sucios)."""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">\n'
            f'{defs(W, H, extra_defs)}\n{under}\n<g filter="url(#sombra)">\n{body}\n</g>\n</svg>\n')


def header(W, text, right="", accent=True):
    """Rótulo en versalitas, filete fino a todo lo ancho y una nota en cursiva a la derecha."""
    r = W - M
    out = [f'<text x="{M}" y="92" font-family="{FT}" font-size="42" font-variant="small-caps" letter-spacing="5" '
           f'fill="{SOFT}" data-tm="texto:etiqueta">{text}</text>',
           f'<rect x="{M}" y="115" width="{r - M}" height="2" fill="{INK}" fill-opacity="0.8"/>']
    if accent:
        out.append(f'<rect x="{M}" y="113" width="56" height="6" fill="{GOLD}"/>')
    if right:
        out.append(right)
    return "\n".join(out)


def note(x, y, before, tm, sample, after="", anchor="end", extra=""):
    """Nota en cursiva con la cifra en redonda: «máx. 54», «de 37.13 km»."""
    return (f'<text x="{x}" y="{y}" font-family="{FT}" font-size="36" font-style="italic" fill="{SOFT}" '
            f'text-anchor="{anchor}"{extra}>{before}<tspan font-style="normal" fill="{INK}" data-tm="{tm}">{sample}</tspan>{after}</text>')


def value(x, y, sample, size, anchor="end", tm="texto:valor", extra=""):
    return (f'<text x="{x}" y="{y}" font-family="{F}" font-size="{size}" fill="{INK}" text-anchor="{anchor}" '
            f'data-tm="{tm}"{extra}>{sample}</text>')


def unit(x, y, sample, size=62, tm="texto:unidad", style="italic"):
    return (f'<text x="{x}" y="{y}" font-family="{F}" font-size="{size}" font-style="{style}" fill="{SOFT}" '
            f'data-tm="{tm}">{sample}</text>')


def hairbar(W, y, tm="barra:valor", extra=""):
    r = W - M
    return (f'<rect x="{M}" y="{y}" width="{r - M}" height="2" fill="{INK}" fill-opacity="0.35"/>\n'
            f'<rect x="{M}" y="{y - 1.5}" width="{r - M}" height="5" fill="{INK}" data-tm="{tm}" data-largo="{r - M}"{extra}/>')


W = {}

# --- velocidad / ritmo / fc ------------------------------------------------------------------------------------
w = 680
W["velocidad"] = svg(w, 360, "\n".join([
    header(w, "velocidad", note(w - M, 92, "máx. ", "texto:max", "54")),
    value(440, 300, "28", 200),
    unit(458, 300, "km/h"),
]))

w = 760
W["ritmo"] = svg(w, 360, "\n".join([
    header(w, "ritmo"),
    value(520, 300, "5:12", 180),
    unit(536, 300, "min/km", size=54),
]))

w = 680
W["fc"] = svg(w, 380, "\n".join([
    header(w, "pulso",
           f'<circle cx="{w - M - 74}" cy="78" r="10" fill="{GOLD}" data-tm="zona:fill"/>'
           f'\n<text x="{w - M}" y="92" font-family="{FT}" font-size="40" letter-spacing="3" fill="{GOLD}" text-anchor="end" '
           f'data-tm="texto:zona; zona:fill">Z3</text>'),
    value(440, 300, "148", 200),
    note(458, 214, "máx. ", "texto:max", "172", anchor="start", extra=' font-size="32"').replace('font-size="36" ', ''),
    unit(458, 300, "lpm"),
    hairbar(w, 338, tm="barra:valor; zona:fill"),
]))

# --- cadencia / potencia / pendiente / temperatura ----------------------------------------------------------
w = 580
W["cadencia"] = svg(w, 360, "\n".join([
    header(w, "cadencia"),
    value(400, 300, "88", 180),
    unit(416, 300, "rpm"),
]))

w = 620
W["potencia"] = svg(w, 360, "\n".join([
    header(w, "potencia"),
    value(460, 300, "245", 180),
    unit(476, 300, "W"),
]))

w = 580
cx, cy = 482, 236
W["pendiente"] = svg(w, 360, "\n".join([
    header(w, "pendiente"),
    value(320, 300, "+6", 180),
    unit(334, 300, "%", size=58, style="normal"),
    f'<path d="M{cx - 66},{cy} H{cx + 66}" stroke="{INK}" stroke-opacity="0.45" stroke-width="2" stroke-dasharray="4 7"/>',
    f'<g data-tm="girar:valor" data-cx="{cx}" data-cy="{cy}" data-min="-20" data-max="20" data-a0="30" data-a1="-30">'
    f'<path d="M{cx - 58},{cy} H{cx + 58}" stroke="{INK}" stroke-width="3" stroke-linecap="round"/>'
    f'<path d="M{cx + 58},{cy} l-14,-7 v14 z" fill="{INK}"/></g>',
    f'<circle cx="{cx}" cy="{cy}" r="6" fill="{GOLD}"/>',
]))

w = 480
W["temperatura"] = svg(w, 360, "\n".join([
    header(w, "temperatura"),
    value(320, 300, "22", 180),
    unit(336, 300, "°C"),
]))

# --- altitud ---------------------------------------------------------------------------------------------------
w = 1120
bx, by, bw, bh = 600, 150, 476, 206
box = f'data-x="{bx}" data-y="{by}" data-w="{bw}" data-h="{bh}"'
W["altitud"] = svg(w, 420, "\n".join([
    header(w, "altitud",
           f'<text x="{w - M}" y="92" font-family="{FT}" font-size="36" font-style="italic" fill="{SOFT}" text-anchor="end">'
           f'máx. <tspan font-style="normal" fill="{INK}" data-tm="texto:max">2,402</tspan>'
           f'<tspan dx="26">mín.</tspan><tspan dx="12" font-style="normal" fill="{INK}" data-tm="texto:min">2,110</tspan></text>'),
    value(480, 300, "2,295", 170),
    unit(494, 300, "m"),
    f'<path d="" fill="none" stroke="{INK}" stroke-opacity="0.5" stroke-width="2" stroke-linejoin="round" data-tm="perfil:completo" {box}/>',
    f'<path d="" fill="none" stroke="{INK}" stroke-width="3.5" stroke-linejoin="round" stroke-linecap="round" data-tm="perfil:hecho" {box}/>',
    f'<rect x="{bx}" y="{by + bh}" width="{bw}" height="2" fill="{INK}" fill-opacity="0.6"/>',
    f'<g data-tm="perfil:punto" {box}><circle cx="0" cy="0" r="18" fill="none" stroke="{INK}" stroke-width="2"/>'
    f'<circle cx="0" cy="0" r="8" fill="{GOLD}"/></g>',
]), under=(f'<path d="" fill="{INK}" fill-opacity="0.06" data-tm="perfil:completo" data-relleno="1" {box}/>\n'
           f'<path d="" fill="{INK}" fill-opacity="0.14" data-tm="perfil:hecho" data-relleno="1" {box}/>'))

# --- distancia -------------------------------------------------------------------------------------------------
w = 700
W["distancia"] = svg(w, 380, "\n".join([
    header(w, "distancia", note(w - M, 92, "de ", "texto:total", "37.13", after=" km")),
    value(380, 300, "12", 190, tm="texto:entero"),
    value(384, 300, ".34", 110, anchor="start", tm="texto:decimal"),
    unit(552, 300, "km"),
    hairbar(w, 338),
]))

# --- ruta ------------------------------------------------------------------------------------------------------
w = 620
bx, by, bw, bh = 96, 166, 428, 396
box = f'data-x="{bx}" data-y="{by}" data-w="{bw}" data-h="{bh}"'
x0, y0, x1, y1, k = 64, 142, w - 64, 588, 30
crop = (f"M{x0},{y0 + k} V{y0} H{x0 + k} M{x1 - k},{y0} H{x1} V{y0 + k} "
        f"M{x1},{y1 - k} V{y1} H{x1 - k} M{x0 + k},{y1} H{x0} V{y1 - k}")
W["ruta"] = svg(w, 620, "\n".join([
    header(w, "ruta", f'<text x="{w - M}" y="92" font-family="{F}" font-size="40" fill="{INK}" text-anchor="end" data-tm="texto:valor">42%</text>'),
    f'<path d="{crop}" fill="none" stroke="{INK}" stroke-opacity="0.85" stroke-width="3"/>',
    f'<text x="{w // 2}" y="{y0 + 10}" font-family="{FT}" font-size="32" font-variant="small-caps" letter-spacing="3" fill="{SOFT}" text-anchor="middle">n</text>',
    f'<path d="" fill="none" stroke="{INK}" stroke-opacity="0.5" stroke-width="3.5" stroke-linejoin="round" stroke-linecap="round" data-tm="ruta:completa" {box}/>',
    f'<path d="" fill="none" stroke="{INK}" stroke-width="6" stroke-linejoin="round" stroke-linecap="round" data-tm="ruta:hecha" {box}/>',
    f'<g data-tm="ruta:punto" {box}><circle cx="0" cy="0" r="20" fill="none" stroke="{INK}" stroke-width="2"/>'
    f'<circle cx="0" cy="0" r="9" fill="{GOLD}"/></g>',
]))

# --- tiempo / hora ---------------------------------------------------------------------------------------------
w = 680
W["tiempo"] = svg(w, 340, "\n".join([
    header(w, "tiempo",
           note(w - M, 92, "total ", "texto:total", "57:58", extra=' data-tm="estado:activo,sindatos,fin"')
           + f'\n<g data-tm="estado:pausa"><text x="{w - M}" y="92" font-family="{FT}" font-size="36" font-style="italic" '
             f'fill="{GOLD}" text-anchor="end">en pausa</text>'
             f'<rect x="{w - M - 196}" y="66" width="7" height="30" fill="{GOLD}"/><rect x="{w - M - 182}" y="66" width="7" height="30" fill="{GOLD}"/></g>'),
    value(M, 292, "1:23:45", 170, anchor="start", tm="texto:valor; estado:activo,sindatos,fin"),
    value(M, 292, "1:23:45", 170, anchor="start", tm="texto:valor; estado:pausa", extra=' fill-opacity="0.6"'),
]))

w = 500
W["hora"] = svg(w, 340, "\n".join([
    header(w, "hora"),
    value(w - M, 292, "13:10", 156),
]))

for iid, text in W.items():
    with open(os.path.join(OUT, "widgets", f"{iid}.svg"), "w") as f:
        f.write(text)

px = {
    "tiempo": (100, 60), "temperatura": (2760, 60), "hora": (3240, 60), "ruta": (3120, 420),
    "velocidad": (100, 1720), "ritmo": (100, 1720), "fc": (933, 1720), "distancia": (1766, 1720), "altitud": (2620, 1720),
    "cadencia": (100, 1350), "potencia": (933, 1350), "pendiente": (1766, 1350),
}
tema = {
    "nombre": "Editorial",
    "descripcion": "Revista mínima: rótulos en versalitas, filetes finos, cifras Noto Serif Display con unidades en cursiva, un solo acento dorado y sombra suave.",
    "autor": "frai",
    "version": 1,
    "lienzo": {"ancho": 3840, "alto": 2160},
    "colores_zonas": ["#d9d4ca", "#a3c6e2", "#acd6a4", "#f0d88e", "#f2ab80", "#ea857d"],
    "etiquetas": {"velocidad": "velocidad", "ritmo": "ritmo", "fc": "pulso", "cadencia": "cadencia", "potencia": "potencia",
                  "pendiente": "pendiente", "altitud": "altitud", "distancia": "distancia", "ruta": "ruta",
                  "tiempo": "tiempo", "hora": "hora", "temperatura": "temperatura"},
    "disposicion": {k: {"x": round(x / 3840, 4), "y": round(y / 2160, 4)} for k, (x, y) in px.items()},
    "en_pausa": "ocultar",
}
with open(os.path.join(OUT, "tema.json"), "w") as f:
    json.dump(tema, f, ensure_ascii=False, indent=2)
    f.write("\n")
print("ok", sorted(W))
