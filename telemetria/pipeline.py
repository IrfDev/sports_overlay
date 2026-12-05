"""Proyectos de video: clips elegidos + actividad + tema + instrumentos → secuencias PNG, manifiesto y vista previa.

Un proyecto es `datos/proyectos/<slug>/proyecto.json`; su avance, `estado.json` en la misma carpeta. Lo crean
la CLI o la sección Videos del tablero Fitness; lo procesa el servicio (`telemetria.py servicio`).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import unicodedata
from fractions import Fraction
from zoneinfo import ZoneInfo

import numpy as np

from . import clips as clipmod
from . import config, filmcraft, garmin, metrics, render, sync
from . import themes as th

VERSION = 3   # 2: desfase por paradas y rotación de la vista previa; 3: escala y rotación en el manifiesto, FilmCraft (2026-12-03)


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def slugify(text: str) -> str:
    s = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:48] or "proyecto"


def write_json(path: str, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.tmp-{os.getpid()}"
    with open(tmp, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)
        f.write("\n")
    os.replace(tmp, path)


def read_json(path: str, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return default


def local(iso: str, tz: str = config.ZONA_HORARIA) -> str:
    return dt.datetime.fromisoformat(iso).astimezone(ZoneInfo(tz)).strftime("%Y-%m-%d %H:%M:%S")


# --- catálogo ------------------------------------------------------------------------------------------------------

def project_dirs() -> list[str]:
    root = os.path.join(config.DATOS, "proyectos")
    if not os.path.isdir(root):
        return []
    return sorted(os.path.join(root, d) for d in os.listdir(root)
                  if os.path.exists(os.path.join(root, d, "proyecto.json")))


def build_catalog(rescan: bool = True) -> dict:
    cache_path = os.path.join(config.DATOS, "cache", "clips.json")
    cache = read_json(cache_path, {}) or {}
    roots = [r for r in config.VIDEOS if os.path.isdir(r)]
    if rescan and roots:
        found, cache = clipmod.scan(roots, cache)
        write_json(cache_path, cache)
    else:
        found = [clipmod.Clip.from_json(c) for c in cache.values()]
    acts = garmin.list_activities(config.GARMIN)
    in_projects: dict[str, list[str]] = {}
    for d in project_dirs():
        p = read_json(os.path.join(d, "proyecto.json"), {}) or {}
        for c in p.get("clips", []):
            in_projects.setdefault(c, []).append(os.path.basename(d))
    clips_out = []
    clip_count: dict[str, int] = {}
    for c in sorted(found, key=lambda c: c.start, reverse=True):
        cands = sync.candidates(c, acts)
        best = sync.best_match(c, acts)
        if best:
            clip_count[best] = clip_count.get(best, 0) + 1
        rel = config.rel_video(c.path)
        clips_out.append({
            "ruta": rel, "carpeta": os.path.dirname(rel), "nombre": c.name, "inicio_utc": c.start_utc,
            "inicio_local": local(c.start_utc), "duracion_s": round(c.duration, 1), "fps": c.fps,
            "ancho": c.width, "alto": c.height, "proxy": bool(c.proxy), "tiempo_real": c.real_time,
            "actividad_sugerida": best, "candidatas": cands[:4], "proyectos": in_projects.get(rel, []),
        })
    acts_out = [{"id": a.id, "deporte": a.sport, "inicio_utc": a.start_utc, "fin_utc": a.end_utc,
                 "inicio_local": local(a.start_utc), "duracion_s": round((a.end - a.start).total_seconds()),
                 "fc_media": a.hr_avg, "clips": clip_count.get(a.id, 0)} for a in reversed(acts)]
    themes = []
    sample_dir = os.path.join(config.DATOS, "muestras")
    os.makedirs(sample_dir, exist_ok=True)
    for t in th.list_themes(config.TEMAS):
        if th.validate(t):
            continue   # un tema a medio diseñar no se ofrece
        themes.append(t.summary())
        src = os.path.join(t.path, "muestra.png")
        if os.path.exists(src):   # el tablero solo ve datos/: la muestra se copia ahí
            shutil.copy2(src, os.path.join(sample_dir, f"{t.id}.png"))
    catalog = {
        "version": VERSION, "generado": now(), "raices": [config.rel_video(r) for r in roots],
        "clips": clips_out, "actividades": acts_out, "temas": themes,
        "instrumentos": [{"id": i.id, "etiqueta": i.label.capitalize(), "descripcion": i.description,
                          "requiere": i.requires} for i in metrics.INSTRUMENTS.values()],
        "predeterminados": metrics.DEFAULT_SET,
    }
    write_json(os.path.join(config.DATOS, "catalogo.json"), catalog)
    return catalog


# --- proyectos -----------------------------------------------------------------------------------------------------

def new_project(name: str, clip_paths: list[str], theme: str = "cinema", instruments: list[str] | None = None,
                activity: str = "auto", fps: str = "30000/1001", offset="auto", origin: str = "cli",
                preview: bool = True, rotation="auto") -> str:
    th.load(theme, config.TEMAS)  # falla si no existe
    bad = [i for i in (instruments or []) if i not in metrics.INSTRUMENTS]
    if bad:
        raise ValueError(f"instrumentos desconocidos: {', '.join(bad)}")
    slug = slugify(name)
    base, n = slug, 2
    while os.path.exists(os.path.join(config.DATOS, "proyectos", slug)):
        slug, n = f"{base}-{n}", n + 1
    data = {"version": VERSION, "nombre": name, "clips": [config.rel_video(p) for p in clip_paths],
            "actividad": activity, "tema": theme, "instrumentos": instruments or list(metrics.DEFAULT_SET),
            "fps": fps, "desfase_s": offset, "vista_previa": preview, "rotacion": rotation, "creado": now(), "origen": origin}
    write_json(os.path.join(config.DATOS, "proyectos", slug, "proyecto.json"), data)
    return slug


def signature(project: dict, theme: th.Theme) -> str:
    """Cambia si cambia el proyecto, el motor o lo que el tema usa para los instrumentos *de este proyecto*: el
    contenido de tema.json (sin etiquetas, unidades ni posiciones de los instrumentos que no lleva) y la fecha de
    sus SVG. Agregar un instrumento a un tema (los mapas, 2026-12-04) no vuelve a generar los proyectos que no lo usan."""
    used = set(project.get("instrumentos") or metrics.DEFAULT_SET)
    h = hashlib.sha256(json.dumps({k: v for k, v in project.items() if k not in ("creado",)}, sort_keys=True,
                                  default=str).encode())
    cfg = {k: ({i: x for i, x in v.items() if i in used} if k in ("etiquetas", "unidades", "disposicion")
               and isinstance(v, dict) else v) for k, v in theme.config.items()}
    h.update(json.dumps(cfg, sort_keys=True, default=str).encode())
    for iid in sorted(used):
        p = theme.widgets.get(iid)
        if p:
            try:
                h.update(f"{p}:{os.stat(p).st_mtime_ns}".encode())
            except OSError:
                pass
    h.update(f"motor:{VERSION}".encode())
    return h.hexdigest()[:16]


def pending_projects(interrupted: bool = False) -> list[str]:
    """Proyectos por procesar: nuevos, cambiados (proyecto o tema), marcados con `reintentar` o `borrar`, y con
    `interrupted` también los que quedaron en «procesando» porque el servicio se detuvo a medias."""
    out = []
    for d in project_dirs():
        slug = os.path.basename(d)
        p = read_json(os.path.join(d, "proyecto.json"))
        e = read_json(os.path.join(d, "estado.json"), {}) or {}
        if any(os.path.exists(os.path.join(d, m)) for m in ("borrar", "reintentar")):
            out.append(slug)
            continue
        if not p:
            continue
        if e.get("estado") in (None, "pendiente") or (interrupted and e.get("estado") == "procesando"):
            out.append(slug)
            continue
        try:
            sig = signature(p, th.load(p.get("tema", "cinema"), config.TEMAS))
        except (FileNotFoundError, ValueError):
            sig = "tema-invalido"
        if e.get("firma") != sig and e.get("estado") != "procesando":
            out.append(slug)
    return out


def delete_project(slug: str):
    if not re.match(r"^[a-z0-9-]+$", slug):
        raise ValueError("slug inválido")
    for root in (os.path.join(config.SALIDA, slug), os.path.join(config.DATOS, "proyectos", slug)):
        if os.path.isdir(root):
            shutil.rmtree(root)


def _fps_for(project: dict, clip: clipmod.Clip) -> Fraction:
    v = str(project.get("fps") or "30000/1001")
    if v == "clip":
        return Fraction(clip.fps)
    return Fraction(v) if "/" in v else Fraction(v).limit_denominator(1001)


def process_project(slug: str, log=print, verified_sync: bool = False) -> dict:
    pdir = os.path.join(config.DATOS, "proyectos", slug)
    if os.path.exists(os.path.join(pdir, "borrar")):
        delete_project(slug)
        log(f"{slug}: borrado (proyecto y salidas; los originales no se tocan)")
        return {"estado": "borrado"}
    project = read_json(os.path.join(pdir, "proyecto.json"))
    state = {"estado": "procesando", "inicio": now(), "actualizado": now(), "clips": [], "errores": [],
             "progreso": {"paso": "preparando", "hecho": 0, "total": 0}}
    state_path = os.path.join(pdir, "estado.json")

    def save(**kw):
        state.update(kw)
        state["actualizado"] = now()
        write_json(state_path, state)

    for marker in ("reintentar",):
        try:
            os.remove(os.path.join(pdir, marker))
        except OSError:
            pass
    try:
        try:
            theme = th.load(project.get("tema", "cinema"), config.TEMAS)
        except (FileNotFoundError, ValueError):
            state["firma"] = "tema-invalido"
            raise
        state["firma"] = signature(project, theme)
        problems = th.validate(theme)
        if problems:
            raise ValueError("el tema tiene problemas: " + "; ".join(problems[:3]))
        acts = garmin.list_activities(config.GARMIN)
        by_id = {a.id: a for a in acts}
        work = []
        for rel in project.get("clips", []):
            path = config.abs_video(rel)
            entry = {"clip": rel, "nombre": os.path.basename(rel), "estado": "pendiente"}
            state["clips"].append(entry)
            if not os.path.exists(path):
                entry.update(estado="error", error="no se encuentra el archivo (¿G: desmontado?)")
                continue
            clip = clipmod.inspect(path)
            entry.update(inicio_utc=clip.start_utc, inicio_local=local(clip.start_utc), duracion_s=round(clip.duration, 1),
                         fps_clip=clip.fps)
            if not clip.real_time:
                entry.update(estado="omitido", error="clip de cámara lenta ya alargado por la cámara: su tiempo no es real")
                continue
            act_id = project.get("actividad") or "auto"
            if act_id == "auto":
                act_id = sync.best_match(clip, acts)
            if not act_id or act_id not in by_id:
                entry.update(estado="sin_actividad", error="ninguna actividad de Garmin se cruza con este clip")
                continue
            work.append((entry, clip, by_id[act_id]))
        total_frames = 0
        for entry, clip, info in work:
            fps = _fps_for(project, clip)
            total_frames += int(np.floor(clip.duration * float(fps))) * len(project.get("instrumentos") or [])
        state["progreso"] = {"paso": "sincronizando", "hecho": 0, "total": total_frames}
        save()
        done_frames = 0
        for entry, clip, info in work:
            revisions = {"video": sync.source_revision(clip.path), "fit": sync.source_revision(info.fit)}
            act = garmin.load(info.fit)
            entry.update(actividad=info.id, deporte=act.sport)
            off_cfg = project.get("desfase_s", "auto")
            if isinstance(off_cfg, (int, float)):
                offset = {"offset_s": float(off_cfg), "accepted": True, "method": "manual"}
            else:
                state["progreso"]["paso"] = f"desfase de {clip.name}"
                save()
                if verified_sync:
                    from .sync_registry import resolve
                    offset = resolve(config.DATOS, clip, act, info.fit, revisions)
                else:
                    offset = sync.estimate_offset(clip, act)
            entry["desfase"] = offset
            if verified_sync and not offset.get("accepted"):
                entry.update(estado="sin_alineacion", error=offset.get("reason") or "Sin alineación verificada")
                continue
            fps = _fps_for(project, clip)
            times = sync.frame_times(clip, offset["offset_s"], float(fps))
            samples = sync.sample(act, times, float(fps), tz=config.ZONA_HORARIA)
            cov = {sync.STATE_NAMES[k]: round(float((samples.state == k).sum() / float(fps)), 1) for k in sync.STATE_NAMES}
            entry["cobertura_s"] = cov
            avail = set(metrics.available(act))
            wanted = project.get("instrumentos") or metrics.DEFAULT_SET
            skipped = []
            todo = []
            for iid in wanted:
                if iid not in metrics.INSTRUMENTS:
                    skipped.append({"id": iid, "motivo": "instrumento desconocido"})
                elif iid not in avail:
                    skipped.append({"id": iid, "motivo": "la actividad no tiene ese dato"})
                elif iid not in theme.widgets:
                    skipped.append({"id": iid, "motivo": f"el tema {theme.id} no tiene ese instrumento"})
                else:
                    todo.append(iid)
            entry["omitidos"] = skipped
            out_dir = os.path.join(config.SALIDA, slug, clip.stem)
            os.makedirs(out_dir, exist_ok=True)
            # lo de una pasada anterior se quita para no mezclar cuadros viejos
            for d in os.listdir(out_dir):
                full = os.path.join(out_dir, d)
                if os.path.isdir(full) and (d in metrics.INSTRUMENTS):
                    shutil.rmtree(full)
                elif d.startswith(".") and d.endswith(".png"):
                    os.remove(full)
            inst_out = []
            t_render = time.time()
            for iid in todo:
                state["progreso"]["paso"] = f"{clip.name}: {iid}"
                save()
                pattern = f"{clip.stem}-{iid}_%06d.png"
                base_done = done_frames

                def prog(d, n, base=base_done):
                    state["progreso"]["hecho"] = base + d
                    if d == n or d % 3000 < 600:
                        save()
                res = render.render_sequence(theme, iid, samples, os.path.join(out_dir, iid), pattern,
                                             workers=config.WORKERS, progress=prog)
                done_frames += res["frames"]
                place = theme.placement(iid)
                inst_out.append({"id": iid, "etiqueta": theme.label(iid), "carpeta": iid, "patron": pattern,
                                 "ancho": res["size"][0], "alto": res["size"][1], "cuadros": res["frames"],
                                 "cuadros_unicos": res["unique"], "cuadros_vacios": res["empty"],
                                 "segundos": res["seconds"], "posicion": place})
            manifest = {
                "version": VERSION, "proyecto": slug, "nombre_proyecto": project.get("nombre"),
                "clip": {"nombre": clip.name, "ruta": config.rel_video(clip.path), "inicio_utc": clip.start_utc,
                         "duracion_s": clip.duration, "fps": clip.fps, "cuadros": clip.frames,
                         "ancho": clip.width, "alto": clip.height, "rotacion": clip.rotation,
                         "rotacion_proyecto": str(project.get("rotacion", "auto"))},
                "actividad": {"id": info.id, "deporte": act.sport, "inicio_utc": info.start_utc, "fin_utc": info.end_utc,
                              "fit": info.fit},
                "sincronia": {"desfase_s": offset["offset_s"], "metodo": offset.get("method"),
                              "aceptado": offset.get("accepted"), "detalle": offset,
                              "version": sync.SYNC_VERSION, "fuentes": revisions},
                "salida": {"fps": f"{fps.numerator}/{fps.denominator}", "cuadros": len(times), "primer_cuadro": 0,
                           "lienzo": theme.config.get("lienzo"), "escala": float(theme.config.get("escala", 1.0))},
                "tema": {"id": theme.id, "nombre": theme.name, "version": theme.config.get("version")},
                "cobertura_s": cov, "instrumentos": inst_out, "omitidos": skipped, "generado": now(),
            }
            write_json(os.path.join(out_dir, "manifest.json"), manifest)
            entry.update(instrumentos=[i["id"] for i in inst_out], salida=os.path.relpath(out_dir, config.SALIDA),
                         cuadros=len(times), fps=manifest["salida"]["fps"],
                         segundos_render=round(time.time() - t_render, 1))
            if project.get("vista_previa", True) and inst_out:
                state["progreso"]["paso"] = f"{clip.name}: vista previa"
                save()
                prev = make_preview(clip, theme, out_dir, inst_out, fps, project.get("rotacion", "auto"))
                entry.update(vista_previa=os.path.relpath(prev["video"], config.SALIDA),
                             poster=os.path.relpath(prev["poster"], config.SALIDA), segundos_vista_previa=prev["seconds"])
            entry["estado"] = "listo"
            save()
        bad = [c for c in state["clips"] if c["estado"] == "error"]
        ok = [c for c in state["clips"] if c["estado"] == "listo"]
        if ok and filmcraft.disponible():
            state["progreso"]["paso"] = "proyecto de FilmCraft"
            save()
            try:
                state["filmcraft"] = filmcraft.armar(slug, log=log)
            except Exception as e:  # FilmCraft es un extra: el proyecto sigue listo sin él
                state["filmcraft"] = {"error": f"{type(e).__name__}: {e}"}
        if not ok and state["clips"] and all(c["estado"] == "sin_actividad" for c in state["clips"]):
            state["errores"].append("Ningún clip se cruza con una actividad de Garmin: bórralo y arma el proyecto con otros clips "
                                    "o elige la actividad a mano")
        final = "listo" if ok and not bad else ("error" if not ok else "parcial")
        state["progreso"] = {"paso": "terminado", "hecho": done_frames, "total": total_frames}
        save(estado=final, fin=now())
    except Exception as e:  # el servicio sigue con el siguiente proyecto
        state["errores"].append(f"{type(e).__name__}: {e}")
        save(estado="error", fin=now())
        log(f"{slug}: error {e}")
    return state


# --- vista previa --------------------------------------------------------------------------------------------------

ROTATE = {"90": "transpose=1", "-90": "transpose=2", "270": "transpose=2", "180": "hflip,vflip"}


def make_preview(clip: clipmod.Clip, theme: th.Theme, out_dir: str, inst_out: list[dict], fps: Fraction,
                 rotation="auto") -> dict:
    """El LRF (o el original reducido) con los instrumentos encima, en H.264 para el navegador y la TV.
    `rotation`: auto (la que diga el archivo) o 90 / -90 / 180 grados en sentido horario, para clips grabados con la
    cámara de lado y sin metadato de rotación. Solo afecta a la vista previa: los PNG son los mismos."""
    t0 = time.time()
    base = clip.proxy or clip.path
    info = clipmod.ffprobe(base)
    v = next(s for s in info["streams"] if s.get("codec_type") == "video" and s.get("codec_name") not in ("mjpeg", "png"))
    bw, bh = int(v["width"]), int(v["height"])
    rot = clip.rotation
    manual = ROTATE.get(str(rotation).replace("+", "")) if str(rotation) not in ("auto", "0", "") else None
    if rot in (90, 270) and not manual:
        bw, bh = bh, bw
    if manual and manual.startswith("transpose"):
        bw, bh = bh, bw
    target_w = min(config.ANCHO_VISTA_PREVIA, bw)
    target_h = int(round(bh * target_w / bw / 2) * 2)
    canvas_w = float((theme.config.get("lienzo") or {}).get("ancho") or 3840)
    s = target_w / canvas_w
    cmd = ["ffmpeg", "-y", "-v", "error"] + (["-noautorotate"] if manual else []) + ["-i", base]
    for ins in inst_out:
        cmd += ["-framerate", f"{fps.numerator}/{fps.denominator}", "-start_number", "0",
                "-i", os.path.join(out_dir, ins["carpeta"], ins["patron"])]
    filt = [f"[0:v]{manual + ',' if manual else ''}scale={target_w}:{target_h},setsar=1[b0]"]
    last = "b0"
    for k, ins in enumerate(inst_out, start=1):
        pos = ins.get("posicion") or {}
        x = int(round(float(pos.get("x", 0.03)) * target_w))
        y = int(round(float(pos.get("y", 0.05 + 0.12 * (k - 1))) * target_h))
        w = max(2, int(round(ins["ancho"] * s / 2) * 2))
        filt.append(f"[{k}:v]scale={w}:-2[w{k}]")
        filt.append(f"[{last}][w{k}]overlay=x={x}:y={y}:eof_action=pass:format=auto[b{k}]")
        last = f"b{k}"
    out = os.path.join(out_dir, "vista-previa.mp4")
    tmp = out + ".tmp.mp4"
    cmd += ["-filter_complex", ";".join(filt), "-map", f"[{last}]", "-map", "0:a?",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "28", "-pix_fmt", "yuv420p", "-profile:v", "high",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", tmp]
    subprocess.run(["nice", "-n", "10", *cmd], check=True)
    os.replace(tmp, out)
    poster = os.path.join(out_dir, "poster.jpg")
    t_poster = max(0.0, min(clip.duration - 1, clip.duration / 3))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t_poster:.2f}", "-i", out, "-frames:v", "1",
                    "-q:v", "4", poster], check=True)
    return {"video": out, "poster": poster, "seconds": round(time.time() - t0, 1)}


def status_summary() -> list[dict]:
    out = []
    for d in project_dirs():
        p = read_json(os.path.join(d, "proyecto.json"), {}) or {}
        e = read_json(os.path.join(d, "estado.json"), {}) or {}
        out.append({"slug": os.path.basename(d), "nombre": p.get("nombre"), "tema": p.get("tema"),
                    "clips": len(p.get("clips", [])), "estado": e.get("estado", "pendiente"),
                    "progreso": e.get("progreso"), "actualizado": e.get("actualizado")})
    return out
