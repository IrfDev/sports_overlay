"""Hoja de muestra de un tema: cada instrumento pintado con datos de ejemplo (o de una actividad real), sobre un
fondo oscuro y otro claro para ver la transparencia y la legibilidad. Sirve para diseñar sin tener un video."""
from __future__ import annotations

import datetime as dt
import os
import tempfile

import numpy as np

from . import config, garmin, render, sync
from . import themes as th
from .metrics import INSTRUMENTS


def synthetic_activity(sport: str = "cycling") -> garmin.Activity:
    """Una hora de bici inventada: subida, bajada, una pausa de 2 min y una vuelta casi cerrada."""
    t0 = dt.datetime(2026, 11, 21, 18, 0, tzinfo=dt.timezone.utc).timestamp()
    t = t0 + np.arange(0, 3600, 2.0)
    x = (t - t0) / 3600
    speed = 7.5 + 3.5 * np.sin(x * 9) + 1.2 * np.sin(x * 37)
    hr = 135 + 22 * np.sin(x * 6 + 1) + 6 * np.sin(x * 29)
    alt = 2250 + 140 * np.sin(x * np.pi) + 12 * np.sin(x * 23)
    dist = np.cumsum(np.r_[0, np.diff(t)] * speed)
    ang = x * 2 * np.pi * 0.92
    lat = 23.0 + 0.03 * np.sin(ang) + 0.004 * np.sin(ang * 5)
    lon = -105.0 + 0.045 * np.cos(ang)
    cad = 82 + 8 * np.sin(x * 17)
    series = {"speed": speed, "hr": hr, "altitude": alt, "distance": dist, "lat": lat, "lon": lon,
              "cadence": cad, "power": 180 + 60 * np.sin(x * 13), "temperature": 22 + 3 * x}
    active = [(t0, t0 + 1800), (t0 + 1920, t0 + 3598)]
    info = garmin.ActivityInfo(id="muestra", sport=sport, start_utc=dt.datetime.fromtimestamp(t0, dt.timezone.utc).isoformat(),
                               end_utc=dt.datetime.fromtimestamp(t[-1], dt.timezone.utc).isoformat(), fit="")
    return garmin.Activity(info=info, t=t, series=series, active=active, laps=[t0], sport=sport,
                           hr_zones=[118, 140, 154, 167, 181, 192],
                           totals={"total_distance": float(dist[-1]), "total_timer_time": 3478.0})


def sheet(theme: th.Theme, out: str, activity: garmin.Activity | None = None, at: float = 0.42) -> str:
    """Hoja PNG con todos los instrumentos del tema en estado activo, y el tiempo también en pausa."""
    from PIL import Image, ImageDraw, ImageFont

    act = activity or synthetic_activity()
    t = np.array([act.t[0] + (act.t[-1] - act.t[0]) * at])
    s = sync.sample(act, t, 30.0, tz=config.ZONA_HORARIA)
    pause_t = np.array([act.active[0][1] + 30]) if len(act.active) > 1 else t
    sp = sync.sample(act, pause_t, 30.0, tz=config.ZONA_HORARIA)
    tiles = []
    with tempfile.TemporaryDirectory() as tmp:
        for iid in sorted(theme.widgets, key=lambda k: list(INSTRUMENTS).index(k)):
            for label, smp in ((iid, s),) + (((f"{iid} · pausa", sp),) if iid == "tiempo" else ()):
                p = os.path.join(tmp, f"{len(tiles)}.png")
                try:
                    render.render_still(theme, iid, smp, 0, p)
                    tiles.append((label, Image.open(p).convert("RGBA").copy()))
                except Exception as e:  # una pieza rota no tumba la hoja
                    tiles.append((f"{label}: {e}", None))
    scale = 0.5
    cols = 3
    # un widget del ancho del cuadro (una franja de altitud abajo, 3840 px) no fija el ancho de las celdas: va en
    # su propia fila al final, reducido al ancho de la hoja
    wide = [(lb, im) for lb, im in tiles if im is not None and im.width > 1400]
    tiles = [t for t in tiles if t not in wide]
    cell_w = int(max((im.width for _, im in tiles if im), default=600) * scale) + 40
    cell_h = int(max((im.height for _, im in tiles if im), default=300) * scale) + 70
    rows = (len(tiles) + cols - 1) // cols
    W = cols * cell_w + 40
    wide_rows = []
    for lb, im in wide:
        k = min(scale, (W - 52) / im.width)
        wide_rows.append((lb, im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)))
    H = rows * cell_h + 120 + sum(im.height + 70 for _, im in wide_rows)
    bg = Image.new("RGBA", (W, H), (18, 20, 24, 255))
    # mitad derecha de cada celda en gris claro para ver legibilidad sobre cielo o nieve
    draw = ImageDraw.Draw(bg)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 22)
        big = ImageFont.truetype("DejaVuSans-Bold.ttf", 34)
    except OSError:
        font = big = ImageFont.load_default()
    draw.text((24, 24), f"{theme.name} · {theme.id} v{theme.config.get('version', 1)}", fill=(240, 240, 240), font=big)
    # la descripción en una o dos líneas, cortada por palabras al ancho de la hoja
    words, lines = theme.config.get("descripcion", "").split(), [""]
    for w in words:
        test = (lines[-1] + " " + w).strip()
        if draw.textlength(test, font=font) > W - 48 and lines[-1]:
            if len(lines) == 2:
                lines[-1] = lines[-1].rstrip(".,;") + "…"
                break
            lines.append(w)
        else:
            lines[-1] = test
    for n, line in enumerate(lines):
        draw.text((24, 62 + n * 24), line, fill=(170, 175, 185), font=font)
    for k, (label, im) in enumerate(tiles):
        cx, cy = 20 + (k % cols) * cell_w, 120 + (k // cols) * cell_h
        # fondo de la celda: de oscuro a claro, para ver el instrumento sobre sombra y sobre cielo
        for xx in range(cell_w - 20):
            g = int(22 + (232 - 22) * xx / max(1, cell_w - 21))
            draw.line([(cx + xx, cy), (cx + xx, cy + cell_h - 40)], fill=(g, min(255, g + 5), min(255, g + 10), 255))
        draw.text((cx + 6, cy + cell_h - 34), label, fill=(200, 205, 215), font=font)
        if im is not None:
            im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.LANCZOS)
            bg.alpha_composite(im, (cx + 6, cy + 4))
    cy = 120 + rows * cell_h
    for label, im in wide_rows:
        row_w = W - 40
        for xx in range(row_w - 20):
            g = int(22 + (232 - 22) * xx / max(1, row_w - 21))
            draw.line([(20 + xx, cy), (20 + xx, cy + im.height + 30)], fill=(g, min(255, g + 5), min(255, g + 10), 255))
        draw.text((26, cy + im.height + 36), label, fill=(200, 205, 215), font=font)
        bg.alpha_composite(im, (26, cy + 4))
        cy += im.height + 70
    bg.convert("RGB").save(out, optimize=True)
    return out


def refresh_theme_samples(root: str = config.TEMAS) -> list[str]:
    """Rehace muestra.png de los temas que cambiaron desde la última."""
    done = []
    for theme in th.list_themes(root):
        out = os.path.join(theme.path, "muestra.png")
        newest = max([os.stat(p).st_mtime for p in [os.path.join(theme.path, "tema.json"), *theme.widgets.values()]])
        if not os.path.exists(out) or os.stat(out).st_mtime < newest:
            if th.validate(theme):
                continue
            sheet(theme, out)
            done.append(theme.id)
    return done
