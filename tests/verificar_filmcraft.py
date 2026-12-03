"""Prueba de integración en fry (FilmCraft instalado y un proyecto ya generado): ¿FilmCraft muestra el cuadro
correcto de cada instrumento, en su lugar?

1. `armar`: arma el .fcproj del proyecto y, con la pista del clip apagada, renderiza justo antes y justo después de
   cuadros donde el PNG cambia (los repetidos son enlaces duros: cambia el inode). Compara la zona del instrumento
   contra los PNG n-1, n y n+1: gana el más parecido y tiene que ser el esperado.
2. `colocar`: arma un proyecto «del usuario» (secuencia 1920×1080 con dos cortes del clip original en otras
   posiciones), coloca la telemetría y repite la comparación en los cortes.

Uso: .venv/bin/python tests/verificar_filmcraft.py <slug> [--instrumentos velocidad,tiempo] [--por-instrumento 2]
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from telemetria import filmcraft as fc  # noqa: E402


def transitions(m: dict, ins: dict, lo: int, hi: int, k: int) -> list[int]:
    """Cuadros n en [lo, hi) donde el PNG cambia a la vista (un dígito, la barra que avanza): el n-1 y el n difieren
    en muchos píxeles. Los repetidos son enlaces duros, así que primero se mira el inode."""
    d = os.path.join(m["_dir"], ins["carpeta"])

    def path(i):
        return os.path.join(d, ins["patron"] % i)

    def visible_change(i):
        a = np.asarray(Image.open(path(i - 1)).convert("RGBA"), dtype=np.int16)
        b = np.asarray(Image.open(path(i)).convert("RGBA"), dtype=np.int16)
        return int((np.abs(a - b).max(axis=-1) > 96).sum()) >= 150
    found = []
    step = max(1, (hi - lo) // (k * 3))
    i = lo + 3
    while i < hi - 3 and len(found) < k:
        if os.stat(path(i)).st_ino != os.stat(path(i - 1)).st_ino and visible_change(i):
            found.append(i)
            i += step
        else:
            i += 1
    return found


def over_black(img: Image.Image) -> np.ndarray:
    a = np.asarray(img.convert("RGBA"), dtype=np.float32)
    return a[..., :3] * (a[..., 3:4] / 255.0)


def png_frame(m, ins, i, scale):
    img = Image.open(os.path.join(m["_dir"], ins["carpeta"], ins["patron"] % i))
    if abs(scale - 1.0) > 1e-6:
        img = img.convert("RGBA").resize((round(img.width * scale), round(img.height * scale)), Image.BILINEAR)
    return over_black(img)


def crop(render_path, m, ins, W, H):
    pos, sc = fc.layout(m, ins, W, H)
    s = sc / 100
    w, h = round(ins["ancho"] * s), round(ins["alto"] * s)
    left, top = round(pos[0] - ins["ancho"] * s / 2), round(pos[1] - ins["alto"] * s / 2)
    img = Image.open(render_path).convert("RGBA")
    return over_black(img.crop((left, top, left + w, top + h))), s


def best(render_path, m, ins, W, H, n):
    """El cuadro (n-1, n o n+1) que mejor explica lo que FilmCraft pintó, mirando solo los píxeles que cambian
    entre esos tres cuadros (el resto es igual en los tres y no ayuda a distinguirlos)."""
    region, s = crop(render_path, m, ins, W, H)
    cand = list(range(n - 2, n + 3))
    refs = {j: png_frame(m, ins, j, s) for j in cand}
    hh = min(min(r.shape[0] for r in refs.values()), region.shape[0])
    ww = min(min(r.shape[1] for r in refs.values()), region.shape[1])
    stack = np.stack([refs[j][:hh, :ww] for j in cand])
    mask = (stack.max(axis=0) - stack.min(axis=0)).max(axis=-1) > 96
    if mask.sum() < 20:
        return None, {}
    reg = region[:hh, :ww][mask]
    scores = {j: float(np.abs(refs[j][:hh, :ww][mask] - reg).mean()) for j in cand}
    return min(scores, key=scores.get), scores


def without_clip_track(src: str, dst: str):
    with fc.Sesion(src) as s:
        s.run("timeline.setTrack", track="V1", enabled=False)
        s.run("file.saveAs", path=dst)


def check(proj, m, W, H, cases, tmp, label):
    fps = float(fc.fps_of(m))
    ok = True
    for ins, n, t0 in cases:            # t0: segundo de la secuencia donde cae el cuadro 0 del overlay en ese corte
        for want, t in ((n - 1, t0 + (n - 0.5) / fps), (n, t0 + (n + 0.5) / fps)):
            out = os.path.join(tmp, f"{label}-{ins['id']}-{want}.png")
            fc.render(proj, t, out, escala=1.0)
            got, scores = best(out, m, ins, W, H, want)
            if got is None:
                print(f"  {label} {ins['id']:<11} t={t:9.4f}s  sin píxeles que distingan los cuadros: se omite")
                continue
            # cuadros iguales al esperado (mismo inode: enlace duro) cuentan como el mismo; el del otro lado del
            # cambio (n si se esperaba n-1, n-1 si se esperaba n) tiene que quedar claramente peor
            d = os.path.join(m["_dir"], ins["carpeta"])
            same = {j for j in scores if os.stat(os.path.join(d, ins["patron"] % j)).st_ino ==
                    os.stat(os.path.join(d, ins["patron"] % want)).st_ino}
            other = n if want == n - 1 else n - 1
            # empate con un cuadro de idéntico aspecto (dos PNG iguales sin enlace duro) cuenta como acierto;
            # lo que importa es que el cuadro del otro lado del cambio quede claramente peor
            good = scores[want] <= min(scores.values()) + 1.0 and scores[other] > scores[want] + 20.0
            ok &= good
            print(f"  {label} {ins['id']:<11} t={t:9.4f}s  esperado {want}  ganó {got}{'≡' if got in same else ''}  "
                  f"dif {scores[want]:5.2f}  otro lado ({other}) {scores[other]:5.2f}  {'OK' if good else 'FALLA'}")
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--instrumentos", default="")
    ap.add_argument("--por-instrumento", type=int, default=2)
    a = ap.parse_args()
    m = next(x for x in fc.manifests(a.slug) if x.get("instrumentos"))
    insts = [i for i in m["instrumentos"] if not a.instrumentos or i["id"] in a.instrumentos.split(",")]
    tmp = tempfile.mkdtemp(prefix="verificar-filmcraft-")
    all_ok = True
    try:
        # 1. armar
        proj = os.path.join(tmp, "armado.fcproj")
        fc.armar(a.slug, destino=proj, log=lambda *_: None)
        off = os.path.join(tmp, "armado-sin-clip.fcproj")
        without_clip_track(proj, off)
        canvas = m["salida"]["lienzo"]
        W, H = int(canvas["ancho"]), int(canvas["alto"])
        n_all = m["salida"]["cuadros"]
        cases = [(i, n, 0.0) for i in insts for n in transitions(m, i, n_all // 6, n_all - 10, a.por_instrumento)]
        print(f"armar: {len(cases)} cambios de cuadro en {len(insts)} instrumentos ({W}×{H})")
        all_ok &= check(off, m, W, H, cases, tmp, "armar")

        # 2. colocar sobre una edición con dos cortes en una secuencia de otro tamaño
        fps = float(fc.fps_of(m))
        src = fc.config.abs_video(m["clip"]["ruta"])
        dur_clip = m["salida"]["cuadros"] / fps
        # (en la secuencia, en el clip, duración): dos cortes del clip en otro orden y lugar que en el original
        cuts = [(10.0, round(dur_clip * 0.17, 1), round(min(40.0, dur_clip * 0.08), 1)),
                (55.0, round(dur_clip * 0.59, 1), round(min(20.0, dur_clip * 0.04), 1))]
        user = os.path.join(tmp, "edicion.fcproj")
        with fc.Sesion() as s:
            s.run("file.newProject", name="Edición de prueba")
            item = s.run("file.import", paths=[src])["items"][0]
            s.run("file.newSequence", name="Corte", width=1920, height=1080, fps=round(fps, 3), video=1, audio=1)
            for at, src_s, dur in cuts:
                s.run("timeline.place", item=item, track="V1", seconds=at, sourceIn={"seconds": src_s},
                      duration={"seconds": dur})
            s.run("file.saveAs", path=user)
        # dónde quedaron de verdad los cortes (FilmCraft ajusta la posición a la rejilla de la secuencia)
        with fc.Sesion(user) as s:
            items = sorted((it for tr in s.secuencia()["video"] for it in tr["items"]), key=lambda it: it["start"])
        real = [(it["start"] / fc.TICKS, it["sourceIn"] / fc.TICKS, it["duration"] / fc.TICKS) for it in items]
        res = fc.colocar(user, log=lambda *_: None)
        print("colocar:", json.dumps(res["secuencias"], ensure_ascii=False), res.get("omitidos") or "")
        placed = res["destino"]
        off2 = os.path.join(tmp, "colocado-sin-clip.fcproj")
        without_clip_track(placed, off2)
        cases = []
        for i in insts:
            for at, src_s, dur in real:
                k0 = round(src_s * fps)            # el cuadro de entrada que pide colocar (el más cercano)
                lo, hi = k0 + 3, int((src_s + dur) * fps) - 3
                for n in transitions(m, i, lo, hi, 1):
                    cases.append((i, n, at - k0 / fps))
        worst = max(abs(src_s * fps - round(src_s * fps)) for _, src_s, _ in real)
        print(f"colocar: entrada de la telemetría a {worst:.2f} cuadros del video en el peor corte (máximo posible 0.5)")
        print(f"colocar: {len(cases)} cambios de cuadro (1920×1080, dos cortes)")
        all_ok &= check(off2, m, 1920, 1080, cases, tmp, "colocar")
    finally:
        if all_ok:
            shutil.rmtree(tmp, ignore_errors=True)
        else:
            print("archivos de la prueba en", tmp)
    print("RESULTADO:", "OK" if all_ok else "FALLA")
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
