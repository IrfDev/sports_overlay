"""Prueba de integración en fry: cada tema, del SVG al PNG y del PNG a FilmCraft.

Para cada tema (todos los que validan, o los de `--temas`):

1. **SVG → PNG.** El motor (librsvg) pinta un tramo de `--segundos` de un clip ya sincronizado (el de un proyecto,
   por omisión la carrera: su actividad trae los 12 instrumentos) en cada instrumento que el tema y la actividad
   tienen. Se revisa cada secuencia: un PNG por cuadro, RGBA, del tamaño del SVG × escala del tema, con algo
   dibujado y con fondo transparente.
2. **PNG → FilmCraft.** Arma un proyecto de FilmCraft con esas secuencias, con las mismas funciones que `armar`
   (importar a la tasa de la telemetría, colocar con posición y escala) sobre el clip original en V1, en una
   secuencia del lienzo del tema.
   - Cuadro exacto: con V1 apagada, renderiza justo antes y justo después de cambios visibles del PNG; tiene que
     ganar el PNG esperado (mismo criterio que `verificar_filmcraft.py`).
   - Transparencia: renderiza el mismo instante con y sin las pistas de telemetría. Donde el PNG es transparente,
     FilmCraft tiene que dejar ver el video intacto; donde es opaco, tiene que pintar el color del PNG.

Uso (en fry, con el venv del repo):
  .venv/bin/python tests/verificar_temas_filmcraft.py [--temas neon,lcd] [--proyecto carrera-26-nov]
      [--segundos 30] [--por-instrumento 1] [--muestras carpeta]

`--muestras` guarda, por tema, un cuadro de FilmCraft (video + telemetría) a 960 de ancho.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile
import time

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from telemetria import clips as clipmod  # noqa: E402
from telemetria import config, garmin, metrics, render, sync  # noqa: E402
from telemetria import filmcraft as fc  # noqa: E402
from telemetria import themes as th  # noqa: E402
import verificar_filmcraft as vf  # noqa: E402


# --- 1. SVG → PNG --------------------------------------------------------------------------------------------------

def base_samples(slug: str, seconds: float):
    """El manifiesto del proyecto base, sus muestras completas y un tramo de `seconds` con el cronómetro corriendo."""
    m0 = next(x for x in fc.manifests(slug) if x.get("instrumentos"))
    clip = clipmod.inspect(config.abs_video(m0["clip"]["ruta"]))
    act = garmin.load(m0["actividad"]["fit"])
    fps = fc.fps_of(m0)
    times = sync.frame_times(clip, m0["sincronia"]["desfase_s"], float(fps))
    full = sync.sample(act, times, float(fps), tz=config.ZONA_HORARIA)
    n = int(round(seconds * float(fps)))
    active = full.state == sync.ACTIVE
    # el primer tramo con todo activo a partir de un tercio del clip (lejos del arranque y del final)
    start = len(times) // 3
    run = np.convolve(active.astype(np.int32), np.ones(n, dtype=np.int32), mode="valid")
    ok = np.nonzero(run[start:] == n)[0]
    if not len(ok):
        ok = np.nonzero(run == n)[0]
        start = 0
    if not len(ok):
        raise SystemExit(f"{slug}: no hay {seconds} s seguidos con el cronómetro corriendo")
    i0 = start + int(ok[0])
    part = sync.Samples(times=full.times[i0:i0 + n], state=full.state[i0:i0 + n],
                        values={k: v[i0:i0 + n] for k, v in full.values.items()},
                        activity=full.activity, tz=full.tz, stats=full.stats)
    return m0, act, part, i0, fps


def render_theme(theme: th.Theme, act, samples, fps, m0: dict, i0: int, out: str) -> dict:
    """Pinta el tramo con el tema y devuelve un manifiesto como el del pipeline (con `_dir`)."""
    avail = set(metrics.available(act))
    insts = []
    for iid in metrics.INSTRUMENTS:
        if iid not in theme.widgets or iid not in avail:
            continue
        pattern = f"{theme.id}-{iid}_%06d.png"
        res = render.render_sequence(theme, iid, samples, os.path.join(out, iid), pattern, workers=config.WORKERS)
        insts.append({"id": iid, "etiqueta": theme.label(iid), "carpeta": iid, "patron": pattern,
                      "ancho": res["size"][0], "alto": res["size"][1], "cuadros": res["frames"],
                      "cuadros_unicos": res["unique"], "cuadros_vacios": res["empty"], "segundos": res["seconds"],
                      "posicion": theme.placement(iid)})
    return {"_dir": out, "clip": dict(m0["clip"]), "inicio_en_clip": i0,
            "salida": {"fps": f"{fps.numerator}/{fps.denominator}", "cuadros": len(samples.times), "primer_cuadro": 0,
                       "lienzo": theme.config.get("lienzo"), "escala": float(theme.config.get("escala", 1.0))},
            "tema": {"id": theme.id}, "instrumentos": insts}


def check_pngs(m: dict) -> tuple[bool, list[str]]:
    """Cada secuencia: un PNG por cuadro, RGBA del tamaño del manifiesto, con algo dibujado y fondo transparente."""
    ok, notes = True, []
    for ins in m["instrumentos"]:
        d = os.path.join(m["_dir"], ins["carpeta"])
        files = sorted(f for f in os.listdir(d) if f.endswith(".png"))
        want = [ins["patron"] % i for i in range(ins["cuadros"])]
        if files != want:
            ok = False
            notes.append(f"{ins['id']}: {len(files)} PNG y se esperaban {len(want)} con el patrón del manifiesto")
            continue
        alpha_min, alpha_max, bad = 255, 0, []
        for i in np.linspace(0, ins["cuadros"] - 1, 8).round().astype(int):
            img = Image.open(os.path.join(d, want[i]))
            if img.mode != "RGBA" or img.size != (ins["ancho"], ins["alto"]):
                bad.append(f"cuadro {i}: {img.mode} {img.size}")
                continue
            a = np.asarray(img)[..., 3]
            alpha_min, alpha_max = min(alpha_min, int(a.min())), max(alpha_max, int(a.max()))
        if bad:
            ok = False
            notes.append(f"{ins['id']}: " + "; ".join(bad[:2]))
        if alpha_max == 0:
            ok = False
            notes.append(f"{ins['id']}: los PNG salen vacíos en un tramo activo")
        if alpha_min > 0:
            notes.append(f"{ins['id']}: sin un solo píxel transparente (tapa un rectángulo completo del video)")
    return ok, notes


# --- 2. PNG → FilmCraft --------------------------------------------------------------------------------------------

def build_project(m: dict, path: str) -> tuple[int, int]:
    """Clip original en V1 (desde el cuadro del tramo) y cada instrumento en su pista, como `armar`."""
    canvas = m["salida"].get("lienzo") or {"ancho": 3840, "alto": 2160}
    W, H = int(canvas["ancho"]), int(canvas["alto"])
    fps = float(fc.fps_of(m))
    dur = round(m["salida"]["cuadros"] / fps * fc.TICKS)
    n = len(m["instrumentos"])
    with fc.Sesion() as s:
        s.run("file.newProject", name=f"Tema {m['tema']['id']}")
        b = s.run("file.newBin", name=m["tema"]["id"])["bin"]
        clip_item = s.run("file.import", paths=[config.abs_video(m["clip"]["ruta"])], bin=b)["items"][0]
        items = fc._import_overlays(s, m, b, m["tema"]["id"])
        s.run("file.newSequence", name=f"Tema {m['tema']['id']}", width=W, height=H, fps=round(fps, 3),
              video=n + 1, audio=1, bin=b)
        placed = s.run("timeline.place", item=clip_item, track="V1", time=0, audio=False,
                       sourceIn={"seconds": (m["inicio_en_clip"] + 0.001) / fps}, duration=dur)["clips"]
        rot, scale = fc.clip_fit(m, W, H)
        if rot:
            s.run("effects.setParam", clip=placed[0], effect="motion", param="rotation", value=rot)
        if scale:
            s.run("effects.setParam", clip=placed[0], effect="motion", param="scale", value=scale)
        for k, ins in enumerate(m["instrumentos"]):
            fc._place_overlay(s, m, ins, items[ins["id"]], f"V{k + 2}", 0, 0.0, dur, W, H)
            s.run("timeline.setTrack", track=f"V{k + 2}", name=ins["etiqueta"].capitalize())
        s.run("file.saveAs", path=path)
    return W, H


def variant(src: str, dst: str, off: list[str]):
    with fc.Sesion(src) as s:
        for t in off:
            s.run("timeline.setTrack", track=t, enabled=False)
        s.run("file.saveAs", path=dst)


def _erode(mask: np.ndarray, r: int = 2) -> np.ndarray:
    out = mask.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out &= np.roll(np.roll(mask, dy, axis=0), dx, axis=1)
    return out


def check_alpha(full: str, clip_only: str, m: dict, W: int, H: int, n: int, tmp: str) -> tuple[bool, list[str]]:
    """Mismo instante con y sin telemetría: donde el PNG es transparente se ve el video intacto, donde es opaco el
    color del PNG."""
    fps = float(fc.fps_of(m))
    t = (n + 0.5) / fps
    a_path, b_path = os.path.join(tmp, "con.png"), os.path.join(tmp, "sin.png")
    fc.render(full, t, a_path, escala=1.0)
    fc.render(clip_only, t, b_path, escala=1.0)
    with_ov = np.asarray(Image.open(a_path).convert("RGB"), dtype=np.float32)
    video = np.asarray(Image.open(b_path).convert("RGB"), dtype=np.float32)
    ok, notes = True, []
    # cada widget en coordenadas del cuadro; los que comparten lugar (velocidad y ritmo nunca salen juntos en un
    # proyecto, aquí sí) se tapan entre sí, así que «transparente» = ningún widget pinta ahí, y «opaco» = este
    # widget pinta del todo y ninguno de una pista de arriba lo tapa
    boxes = []
    for ins in m["instrumentos"]:
        pos, sc = fc.layout(m, ins, W, H)
        s = sc / 100
        w, h = round(ins["ancho"] * s), round(ins["alto"] * s)
        left, top = round(pos[0] - ins["ancho"] * s / 2), round(pos[1] - ins["alto"] * s / 2)
        x0, y0, x1, y1 = max(0, left), max(0, top), min(W, left + w), min(H, top + h)
        if x1 - x0 < 4 or y1 - y0 < 4:
            notes.append(f"{ins['id']}: queda fuera del cuadro en la disposición del tema")
            boxes.append(None)
            continue
        png = Image.open(os.path.join(m["_dir"], ins["carpeta"], ins["patron"] % n)).convert("RGBA")
        if (w, h) != png.size:
            png = png.resize((w, h), Image.BILINEAR)
        p = np.asarray(png, dtype=np.float32)[y0 - top:y1 - top, x0 - left:x1 - left]
        boxes.append((x0, y0, x1, y1, p))
    any_alpha = np.zeros((H, W), dtype=np.uint8)
    above = [None] * len(boxes)
    for k in range(len(boxes) - 1, -1, -1):          # de la pista más alta a la más baja
        if boxes[k] is None:
            continue
        x0, y0, x1, y1, p = boxes[k]
        above[k] = any_alpha[y0:y1, x0:x1].copy()
        any_alpha[y0:y1, x0:x1] = np.maximum(any_alpha[y0:y1, x0:x1], p[..., 3].astype(np.uint8))
    blend = [0.0, 0.0, 0]                            # error contra mezcla sRGB, contra lineal, valores
    for k, ins in enumerate(m["instrumentos"]):
        if boxes[k] is None:
            continue
        x0, y0, x1, y1, p = boxes[k]
        A, V = with_ov[y0:y1, x0:x1], video[y0:y1, x0:x1]
        clear = _erode(any_alpha[y0:y1, x0:x1] == 0)
        solid = _erode((p[..., 3] >= 250) & (above[k] == 0), r=1)
        # semitransparentes (bordes, sombras, brillos): ¿FilmCraft mezcla en sRGB o en luz lineal?
        semi = (p[..., 3] > 25) & (p[..., 3] < 230) & (above[k] == 0) & (any_alpha[y0:y1, x0:x1] == p[..., 3])
        if semi.sum() > 200:
            al = p[..., 3:4][semi] / 255.0
            pc, vv, got = p[..., :3][semi], V[semi], A[semi]
            srgb = pc * al + vv * (1 - al)
            lin = _encode(_decode(pc) * al + _decode(vv) * (1 - al))
            blend[0] += float(np.abs(got - srgb).sum())
            blend[1] += float(np.abs(got - lin).sum())
            blend[2] += got.size
        d_clear = float(np.abs(A[clear] - V[clear]).mean()) if clear.sum() > 50 else None
        d_solid = float(np.abs(A[solid] - p[..., :3][solid]).mean()) if solid.sum() > 50 else None
        good = (d_clear is None or d_clear < 3.0) and (d_solid is None or d_solid < 6.0)
        ok &= good
        fmt = lambda v: "—" if v is None else f"{v:5.2f}"  # noqa: E731
        print(f"  alfa {ins['id']:<11} transparente: video {fmt(d_clear)} de diferencia ({int(clear.sum())} px)  "
              f"opaco: PNG {fmt(d_solid)} ({int(solid.sum())} px)  {'OK' if good else 'FALLA'}")
    if blend[2]:
        e_srgb, e_lin = blend[0] / blend[2], blend[1] / blend[2]
        print(f"  mezcla de semitransparentes: error {e_srgb:.2f} si fuera sRGB, {e_lin:.2f} si fuera lineal "
              f"→ FilmCraft mezcla {'en sRGB' if e_srgb < e_lin else 'en luz lineal'}")
    return ok, notes


def _decode(c: np.ndarray) -> np.ndarray:
    c = c / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _encode(c: np.ndarray) -> np.ndarray:
    c = np.clip(c, 0, 1)
    return 255.0 * np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--temas", default="", help="ids separados por coma (por omisión, todos los que validan)")
    ap.add_argument("--proyecto", default="carrera-26-nov", help="proyecto ya generado del que sale el clip y la sincronía")
    ap.add_argument("--segundos", type=float, default=30.0)
    ap.add_argument("--por-instrumento", type=int, default=1)
    ap.add_argument("--muestras", default="")
    a = ap.parse_args()
    ids = [t for t in a.temas.split(",") if t] or [t.id for t in th.list_themes(config.TEMAS)]
    m0, act, samples, i0, fps = base_samples(a.proyecto, a.segundos)
    print(f"base: {a.proyecto}, {m0['clip']['nombre']} desde el cuadro {i0} ({i0 / float(fps):.1f} s), "
          f"{len(samples.times)} cuadros a {m0['salida']['fps']}")
    if a.muestras:
        os.makedirs(a.muestras, exist_ok=True)
    tabla, all_ok = [], True
    for tid in ids:
        theme = th.load(tid, config.TEMAS)
        problems = th.validate(theme)
        print(f"\n=== {tid} ({theme.name})")
        if problems:
            print("  no valida:", "; ".join(problems[:3]))
            tabla.append((tid, "no valida", "", "", ""))
            all_ok = False
            continue
        tmp = tempfile.mkdtemp(prefix=f"temas-filmcraft-{tid}-")
        ok = True
        try:
            t0 = time.time()
            m = render_theme(theme, act, samples, fps, m0, i0, os.path.join(tmp, "png"))
            png_ok, notes = check_pngs(m)
            print(f"  SVG → PNG: {len(m['instrumentos'])} instrumentos, "
                  f"{sum(i['cuadros_unicos'] for i in m['instrumentos'])} PNG distintos en {time.time() - t0:.0f} s  "
                  f"{'OK' if png_ok else 'FALLA'}")
            for note in notes:
                print("   ·", note)
            full = os.path.join(tmp, "tema.fcproj")
            W, H = build_project(m, full)
            no_clip, clip_only = os.path.join(tmp, "sin-clip.fcproj"), os.path.join(tmp, "solo-clip.fcproj")
            variant(full, no_clip, ["V1"])
            variant(full, clip_only, [f"V{k + 2}" for k in range(len(m["instrumentos"]))])
            cases = [(ins, n, 0.0) for ins in m["instrumentos"]
                     for n in vf.transitions(m, ins, 2, m["salida"]["cuadros"] - 2, a.por_instrumento)]
            sin_cambio = [i["id"] for i in m["instrumentos"] if not any(c[0] is i for c in cases)]
            print(f"  FilmCraft: {len(cases)} cambios de cuadro ({W}×{H})"
                  + (f"; sin cambio visible en el tramo: {', '.join(sin_cambio)}" if sin_cambio else ""))
            frames_ok = vf.check(no_clip, m, W, H, cases, tmp, tid)
            mid = m["salida"]["cuadros"] // 2
            alpha_ok, alpha_notes = check_alpha(full, clip_only, m, W, H, mid, tmp)
            for note in alpha_notes:
                print("   ·", note)
            if a.muestras:
                img = Image.open(os.path.join(tmp, "con.png")).convert("RGB")
                img.resize((960, round(960 * img.height / img.width)), Image.LANCZOS).save(
                    os.path.join(a.muestras, f"filmcraft-{tid}.png"))
            ok = png_ok and frames_ok and alpha_ok
            tabla.append((tid, "OK" if png_ok else "FALLA", f"{2 * len(cases)}", "OK" if frames_ok else "FALLA",
                          "OK" if alpha_ok else "FALLA"))
        finally:
            if ok:
                shutil.rmtree(tmp, ignore_errors=True)
            else:
                print("  archivos de la prueba en", tmp)
        all_ok &= ok
    print("\ntema         SVG→PNG  cuadros  FilmCraft  transparencia")
    for row in tabla:
        print(f"{row[0]:<12} {row[1]:<8} {row[2]:>7}  {row[3]:<10} {row[4]}")
    print("RESULTADO:", "OK" if all_ok else "FALLA")
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
