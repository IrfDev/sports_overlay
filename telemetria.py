#!/usr/bin/env python3
"""telemetria: instrumentos de Garmin como secuencias PNG transparentes para los videos de la Osmo.

Uso rápido (en fry, con el venv del repo):
  .venv/bin/python telemetria.py clips --dia 2026-11-21
  .venv/bin/python telemetria.py proyecto nuevo "Bici 21 nov" --clips "Videos Osmo Action 5 pro/Misc/DJI_…MP4"
  .venv/bin/python telemetria.py proyecto procesar bici-21-nov
  .venv/bin/python telemetria.py tema nuevo mi-tema --desde cinema
"""
from __future__ import annotations

import argparse
import json
import os
import signal
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from telemetria import clips as clipmod  # noqa: E402
from telemetria import config, garmin, metrics, muestras, pipeline, render, sync  # noqa: E402
from telemetria import themes as th  # noqa: E402


def cmd_clips(a):
    cat = pipeline.build_catalog(rescan=not a.sin_escanear)
    for c in cat["clips"]:
        if a.dia and not c["inicio_local"].startswith(a.dia):
            continue
        if a.carpeta and a.carpeta not in c["carpeta"]:
            continue
        print(f"{c['inicio_local']}  {c['duracion_s']:7.1f}s  {c['fps']:>10}  {c['nombre']:<40} "
              f"{c['actividad_sugerida'] or '—':<32} {','.join(c['proyectos'])}")


def cmd_actividades(a):
    acts = garmin.list_activities(config.GARMIN)[-a.ultimas:]
    for x in acts:
        print(f"{pipeline.local(x.start_utc)}  {x.sport:<12} {(x.end - x.start).total_seconds() / 60:6.1f} min  {x.id}")


def cmd_temas(a):
    for t in th.list_themes(config.TEMAS):
        probs = th.validate(t)
        print(f"{t.id:<14} {t.name:<16} v{t.config.get('version', 1)}  {len(t.widgets)} instrumentos  "
              f"{'OK' if not probs else str(len(probs)) + ' problemas'}  — {t.config.get('descripcion', '')[:70]}")


def cmd_tema(a):
    if a.accion == "nuevo":
        t = th.create(a.id, a.desde, a.nombre, config.TEMAS)
        print(f"Tema creado en {t.path}. Edita widgets/*.svg (Inkscape, VectorCraft…) y tema.json; luego:\n"
              f"  telemetria.py tema validar {t.id}\n  telemetria.py tema muestra {t.id}")
    elif a.accion == "validar":
        t = th.load(a.id, config.TEMAS)
        probs = th.validate(t)
        print("\n".join(probs) if probs else f"{t.id}: sin problemas ({', '.join(sorted(t.widgets))})")
        sys.exit(1 if probs else 0)
    elif a.accion == "muestra":
        t = th.load(a.id, config.TEMAS)
        act = garmin.load(os.path.join(config.GARMIN, a.actividad + ".fit")) if a.actividad else None
        out = a.salida or os.path.join(t.path, "muestra.png")
        print(muestras.sheet(t, out, act, at=a.momento))


def cmd_desfase(a):
    clip = clipmod.inspect(config.abs_video(a.clip))
    acts = garmin.list_activities(config.GARMIN)
    aid = a.actividad or sync.best_match(clip, acts)
    if not aid:
        sys.exit("ninguna actividad se cruza con el clip")
    act = garmin.load(os.path.join(config.GARMIN, aid + ".fit"))
    print(json.dumps({"clip": clip.name, "actividad": aid, **sync.estimate_offset(clip, act)}, ensure_ascii=False, indent=2))


def cmd_render(a):
    """Render suelto (sin proyecto): un tramo de un clip, para probar temas o el desfase."""
    clip = clipmod.inspect(config.abs_video(a.clip))
    acts = garmin.list_activities(config.GARMIN)
    aid = a.actividad or sync.best_match(clip, acts)
    act = garmin.load(os.path.join(config.GARMIN, aid + ".fit"))
    theme = th.load(a.tema, config.TEMAS)
    fps = float(eval(a.fps)) if "/" in a.fps else float(a.fps)  # noqa: S307 — solo fracciones de la CLI
    times = sync.frame_times(clip, a.desfase, fps)
    i0, i1 = int(a.inicio * fps), int(min(len(times), (a.inicio + a.duracion) * fps))
    samples = sync.sample(act, times[i0:i1], fps, tz=config.ZONA_HORARIA)
    os.makedirs(a.salida, exist_ok=True)
    for iid in a.instrumentos.split(","):
        res = render.render_sequence(theme, iid, samples, os.path.join(a.salida, iid), f"{iid}_%06d.png")
        print(iid, res)


def cmd_proyecto(a):
    if a.accion == "nuevo":
        paths = []
        if a.clips:
            paths += [config.abs_video(p.strip()) for p in a.clips.split(",") if p.strip()]
        if a.carpeta:
            folder = config.abs_video(a.carpeta)
            paths += sorted(os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(".mp4"))
        if not paths:
            sys.exit("indica --clips o --carpeta")
        offset = a.desfase if a.desfase == "auto" else float(a.desfase)
        slug = pipeline.new_project(a.nombre, paths, a.tema, a.instrumentos.split(",") if a.instrumentos else None,
                                    a.actividad, a.fps, offset, origin="cli", rotation=a.rotacion)
        print(slug)
    elif a.accion == "procesar":
        st = pipeline.process_project(a.slug)
        print(json.dumps(st, ensure_ascii=False, indent=2, default=str))
    elif a.accion == "borrar":
        pipeline.delete_project(a.slug)
        print(f"{a.slug}: borrado (salidas y proyecto; los videos originales no se tocan)")


def cmd_proyectos(a):
    for p in pipeline.status_summary():
        pr = p.get("progreso") or {}
        print(f"{p['slug']:<28} {p['estado']:<11} {p['tema']:<12} {p['clips']} clips  "
              f"{pr.get('paso', '')} {pr.get('hecho', '')}/{pr.get('total', '')}")


def cmd_catalogo(a):
    cat = pipeline.build_catalog(rescan=True)
    print(f"{len(cat['clips'])} clips, {len(cat['actividades'])} actividades, {len(cat['temas'])} temas")


def cmd_resolve(a):
    """Copia el script del menú Workspace › Scripts de Resolve (por usuario, sin sudo)."""
    import shutil
    dst = os.path.expanduser("~/.local/share/DaVinciResolve/Fusion/Scripts/Utility")
    os.makedirs(dst, exist_ok=True)
    src = os.path.join(config.REPO, "resolve", "Telemetria - importar.py")
    shutil.copy2(src, os.path.join(dst, os.path.basename(src)))
    print(f"Instalado en {dst}. En Resolve: Workspace › Scripts › Utility › Telemetria - importar")


def cmd_filmcraft(a):
    """Proyecto de FilmCraft de un proyecto de telemetría, o telemetría sobre un proyecto de FilmCraft del usuario."""
    from telemetria import filmcraft
    if a.accion == "armar":
        print(json.dumps(filmcraft.armar(a.objetivo), ensure_ascii=False, indent=2))
    elif a.accion == "colocar":
        print(json.dumps(filmcraft.colocar(a.objetivo, a.destino, a.secuencia), ensure_ascii=False, indent=2))
    elif a.accion == "cuadro":
        print(filmcraft.render(a.objetivo, a.segundos, a.salida or "cuadro.png", a.escala, a.secuencia))


def cmd_servicio(a):
    """Bucle del servicio de usuario: catálogo cada 30 min (o al pedirlo) y proyectos pendientes cada 10 s."""
    stop = {"now": False}
    signal.signal(signal.SIGTERM, lambda *_: stop.update(now=True))
    req = os.path.join(config.DATOS, "solicitudes")
    os.makedirs(req, exist_ok=True)
    last_cat = 0.0
    first = True
    print(f"telemetria servicio: datos={config.DATOS} salida={config.SALIDA} videos={config.VIDEOS}", flush=True)
    while not stop["now"]:
        try:
            flag = os.path.join(req, "catalogo")
            if time.time() - last_cat > 1800 or os.path.exists(flag):
                if os.path.exists(flag):
                    os.remove(flag)
                done = muestras.refresh_theme_samples(config.TEMAS)
                cat = pipeline.build_catalog(rescan=True)
                last_cat = time.time()
                print(f"catálogo: {len(cat['clips'])} clips, {len(cat['actividades'])} actividades"
                      + (f"; muestras: {', '.join(done)}" if done else ""), flush=True)
            for slug in pipeline.pending_projects(interrupted=first):
                print(f"procesando {slug}", flush=True)
                st = pipeline.process_project(slug, log=lambda m: print(m, flush=True))
                print(f"{slug}: {st.get('estado')}", flush=True)
                pipeline.build_catalog(rescan=False)
                if stop["now"]:
                    break
            first = False
        except Exception as e:  # el servicio no se cae por un proyecto
            print(f"error en el bucle: {type(e).__name__}: {e}", flush=True)
        for _ in range(10):
            if stop["now"]:
                break
            time.sleep(1)


def main():
    ap = argparse.ArgumentParser(prog="telemetria.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("clips", help="clips encontrados y su actividad sugerida")
    p.add_argument("--dia"), p.add_argument("--carpeta"), p.add_argument("--sin-escanear", action="store_true")
    p.set_defaults(f=cmd_clips)
    p = sub.add_parser("actividades", help="últimas actividades de Garmin")
    p.add_argument("--ultimas", type=int, default=30)
    p.set_defaults(f=cmd_actividades)
    p = sub.add_parser("temas", help="temas disponibles")
    p.set_defaults(f=cmd_temas)
    p = sub.add_parser("tema", help="crear, validar o ver un tema")
    p.add_argument("accion", choices=["nuevo", "validar", "muestra"])
    p.add_argument("id")
    p.add_argument("--desde", default="cinema"), p.add_argument("--nombre"), p.add_argument("--actividad"),
    p.add_argument("--salida")
    p.add_argument("--momento", type=float, default=0.42, help="punto de la actividad, de 0 a 1 (muestra)")
    p.set_defaults(f=cmd_tema)
    p = sub.add_parser("desfase", help="estimar el desfase reloj de Garmin − cámara de un clip")
    p.add_argument("clip"), p.add_argument("--actividad")
    p.set_defaults(f=cmd_desfase)
    p = sub.add_parser("render", help="render suelto de un tramo (pruebas)")
    p.add_argument("clip"), p.add_argument("--actividad"), p.add_argument("--tema", default="cinema")
    p.add_argument("--instrumentos", default="fc"), p.add_argument("--inicio", type=float, default=0)
    p.add_argument("--duracion", type=float, default=30), p.add_argument("--fps", default="30000/1001")
    p.add_argument("--desfase", type=float, default=0.0), p.add_argument("--salida", required=True)
    p.set_defaults(f=cmd_render)
    p = sub.add_parser("proyecto", help="crear, procesar o borrar un proyecto")
    p.add_argument("accion", choices=["nuevo", "procesar", "borrar"])
    p.add_argument("nombre_o_slug", metavar="NOMBRE|SLUG")
    p.add_argument("--clips"), p.add_argument("--carpeta"), p.add_argument("--tema", default="cinema")
    p.add_argument("--instrumentos"), p.add_argument("--actividad", default="auto"), p.add_argument("--fps", default="30000/1001")
    p.add_argument("--desfase", default="auto")
    p.add_argument("--rotacion", default="auto", help="vista previa: auto, 90, -90 o 180 (grados, sentido horario)")
    p.set_defaults(f=cmd_proyecto)
    p = sub.add_parser("proyectos", help="proyectos y su estado")
    p.set_defaults(f=cmd_proyectos)
    p = sub.add_parser("catalogo", help="reescanear clips, actividades y temas")
    p.set_defaults(f=cmd_catalogo)
    p = sub.add_parser("resolve", help="instalar el script de importación en Resolve")
    p.add_argument("accion", choices=["instalar"])
    p.set_defaults(f=cmd_resolve)
    p = sub.add_parser("filmcraft", help="proyecto de FilmCraft: armar <proyecto> | colocar <archivo.fcproj> | cuadro <archivo.fcproj>")
    p.add_argument("accion", choices=["armar", "colocar", "cuadro"])
    p.add_argument("objetivo", help="slug del proyecto (armar) o ruta de un .fcproj (colocar, cuadro)")
    p.add_argument("--destino", help="colocar: archivo nuevo (por omisión «<nombre> (telemetría).fcproj» junto al original)")
    p.add_argument("--secuencia", help="solo esta secuencia (por nombre)")
    p.add_argument("--segundos", type=float, default=0.0, help="cuadro: tiempo en la secuencia")
    p.add_argument("--salida", help="cuadro: PNG de salida")
    p.add_argument("--escala", type=float, default=0.25, help="cuadro: fracción del tamaño (0.25 = 960 de ancho)")
    p.set_defaults(f=cmd_filmcraft)
    p = sub.add_parser("servicio", help="bucle del servicio (systemd --user)")
    p.set_defaults(f=cmd_servicio)
    a = ap.parse_args()
    if a.cmd == "proyecto":
        a.nombre = a.slug = a.nombre_o_slug
    a.f(a)


if __name__ == "__main__":
    main()
