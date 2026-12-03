"""DaVinci Resolve · Workspace › Scripts › Utility › «Telemetria - importar».

Lee los manifiestos de ~/Videos/Telemetria/<proyecto>/<clip>/manifest.json y:

- si el timeline actual usa clips con telemetría, pone cada instrumento en su propia pista encima, alineado con el
  tramo del clip que se usó (un ítem por cada corte), en su lugar y a su tamaño (como la vista previa);
- si no, arma un timeline «<clip> · telemetría» por cada clip del proyecto de telemetría más reciente: el original
  en V1 y cada instrumento encima.

Deja un informe en ~/Videos/Telemetria/resolve-informe.json (qué encontró, qué pidió y qué hizo Resolve) para revisar
el resultado sin abrir Resolve.

Instalar en fry: `~/telemetria/.venv/bin/python ~/telemetria/telemetria.py resolve instalar`.
Corre dentro de Resolve (también el gratuito); el acceso externo por Python es solo de Studio.
Probado contra la referencia oficial de la API de Resolve 21.2.1 (DaVinciResolveScript.pyi) con un Resolve simulado;
falta la primera corrida en Resolve de verdad (2026-12-03).
"""
import datetime
import glob
import json
import os
import traceback

ROOT = os.environ.get("TELEMETRIA_SALIDA") or os.path.expanduser("~/Videos/Telemetria")
RAIZ_VIDEOS = os.environ.get("TELEMETRIA_RAIZ") or "/mnt/fotos"
VERSION = 3


# --- lógica pura (se prueba sin Resolve) ------------------------------------------------------------------------------

def fraction(text):
    """'30000/1001', '29.97', 29.97 o '29.97 DF' → 29.97..."""
    a, b = (str(text).strip().split(" ")[0] + "/1").split("/")[:2]
    return float(a) / float(b or 1)


def settings(obj):
    """Timeline.GetSettings() / Project.GetSettings() (Resolve 21 ya no tiene GetSetting en singular)."""
    try:
        s = obj.GetSettings() if obj else None
    except Exception:
        s = None
    return s if isinstance(s, dict) else {}


def manifests(root=None):
    out = []
    for path in sorted(glob.glob(os.path.join(root or ROOT, "*", "*", "manifest.json"))):
        try:
            with open(path) as f:
                m = json.load(f)
        except (OSError, ValueError):
            continue
        if m.get("instrumentos"):
            m["_dir"] = os.path.dirname(path)
            out.append(m)
    return out


def latest_by_clip(ms):
    """El manifiesto más reciente de cada clip original, por nombre de archivo."""
    out = {}
    for m in ms:
        name = m["clip"]["nombre"]
        if name not in out or m.get("generado", "") > out[name].get("generado", ""):
            out[name] = m
    return out


def layout(m, ins, width, height):
    """Pan/Tilt/Zoom de un instrumento con «Scaling: crop» (1 píxel del PNG = 1 píxel del timeline antes del zoom).

    El tema se diseñó para un lienzo (3840 de ancho) y su PNG mide SVG × escala; en un timeline de otro ancho se
    reduce en proporción. Pan/Tilt mueven el centro del PNG desde el centro del cuadro (Tilt positivo = arriba).
    """
    canvas = (m["salida"].get("lienzo") or {}).get("ancho") or 3840
    k = width / float(canvas) / float(m["salida"].get("escala") or 1.0)
    w, h = ins["ancho"] * k, ins["alto"] * k
    pos = ins.get("posicion") or {"x": 0.05, "y": 0.05}
    # esquina superior izquierda en un píxel entero, como la vista previa y FilmCraft (si no, se remuestrea)
    cx, cy = round(pos["x"] * width) + w / 2.0, round(pos["y"] * height) + h / 2.0
    return {"Pan": round(cx - width / 2.0, 4), "Tilt": round(height / 2.0 - cy, 4), "ZoomX": round(k, 5),
            "ZoomY": round(k, 5)}


def plan(cuts, by_name, tl_fps):
    """Qué poner y dónde. `cuts`: los ítems del timeline como dicts {name, record, duration (cuadros del timeline),
    source_s (segundo del clip donde empieza el corte), speed (1.0 = normal), track}.

    Devuelve (colocaciones, omitidos). Cada instrumento va en su propia pista; los cortes que no se encimen
    comparten pista («carril»), los que se encimen abren otra.
    """
    placements, skipped, lanes = [], [], {}
    for cut in sorted(cuts, key=lambda c: (c["record"], c.get("track", 0))):
        m = by_name.get(cut["name"])
        if not m:
            continue
        if abs(cut.get("speed", 1.0) - 1.0) > 0.01:
            skipped.append("%s en %s va a %.2f×: la telemetría solo se alinea a velocidad normal"
                           % (cut["name"], cut["record"], cut.get("speed", 1.0)))
            continue
        ov = fraction(m["salida"]["fps"])
        dur_s = cut["duration"] / float(tl_fps)
        start = int(round(cut["source_s"] * ov))
        count = max(1, int(round(dur_s * ov)))
        rec0, rec1 = cut["record"], cut["record"] + cut["duration"]
        for ins in m["instrumentos"]:
            if start >= ins["cuadros"]:
                skipped.append("%s: el corte empieza después del final de %s" % (cut["name"], ins["id"]))
                continue
            end = min(ins["cuadros"], start + count) - 1
            ins_lanes = lanes.setdefault(ins["id"], [])
            lane = None
            for i, busy in enumerate(ins_lanes):
                if all(e <= rec0 or s >= rec1 for s, e in busy):
                    lane = i
                    break
            if lane is None:
                ins_lanes.append([])
                lane = len(ins_lanes) - 1
            ins_lanes[lane].append((rec0, rec1))
            placements.append({"clip": cut["name"], "manifest": m, "ins": ins, "start": start, "end": end,
                               "frames": end - start + 1, "record": cut["record"], "lane": (ins["id"], lane),
                               "timeline_frames": cut["duration"]})
    return placements, skipped


# --- Resolve ------------------------------------------------------------------------------------------------------

def get_resolve():
    g = globals()
    if g.get("resolve"):
        return g["resolve"]
    if g.get("app"):
        return g["app"].GetResolve()
    if g.get("bmd"):
        return g["bmd"].scriptapp("Resolve")
    import DaVinciResolveScript as dvr  # noqa: N813
    return dvr.scriptapp("Resolve")


def folder(media_pool, names):
    current = media_pool.GetRootFolder()
    for name in names:
        sub = next((f for f in (current.GetSubFolderList() or []) if f.GetName() == name), None)
        current = sub or media_pool.AddSubFolder(current, name)
    return current


def import_overlay(media_pool, m, ins, report):
    pattern = os.path.join(m["_dir"], ins["carpeta"], ins["patron"])
    first = m["salida"].get("primer_cuadro", 0)
    got = media_pool.ImportMedia([{"FilePath": pattern, "StartIndex": first, "EndIndex": first + ins["cuadros"] - 1}])
    if not got:
        report["errores"].append("Resolve no importó %s" % pattern)
        return None
    item = got[0]
    fps = m["salida"]["fps"]
    want = "%g" % round(fraction(fps), 3)
    have = item.GetClipProperty("FPS")
    info = {"instrumento": ins["id"], "archivo": pattern, "fps_resolve": have, "fps_telemetria": want}
    if str(have) != want:
        info["fps_cambiado"] = bool(item.SetClipProperty("FPS", want))
    report["importados"].append(info)
    return item


def timeline_size(timeline, project):
    tl, pr = settings(timeline), settings(project)

    def setting(key):
        return tl.get(key) or pr.get(key)
    return int(float(setting("timelineResolutionWidth") or 1920)), int(float(setting("timelineResolutionHeight") or 1080))


def timeline_fps(timeline, project=None):
    return fraction(settings(timeline).get("timelineFrameRate") or settings(project).get("timelineFrameRate") or 30)


def read_cuts(timeline, project, report):
    tl_fps = timeline_fps(timeline, project)
    cuts = []
    for track in range(1, timeline.GetTrackCount("video") + 1):
        for item in timeline.GetItemListInTrack("video", track) or []:
            mpi = item.GetMediaPoolItem()
            if not mpi:
                continue
            name = os.path.basename(mpi.GetClipProperty("File Path") or "") or item.GetName()
            clip_fps = fraction(mpi.GetClipProperty("FPS") or tl_fps)
            s0, s1 = item.GetSourceStartFrame(), item.GetSourceEndFrame()
            dur = item.GetDuration()
            src_span = (s1 - s0) / clip_fps
            speed = src_span / (dur / tl_fps) if dur else 1.0
            cuts.append({"name": name, "record": int(item.GetStart()), "duration": int(dur), "track": track,
                         "source_s": s0 / clip_fps, "speed": speed, "_item": item,
                         "_detalle": {"source_start_frame": s0, "source_end_frame": s1, "fps_clip": clip_fps,
                                      "source_start_time": item.GetSourceStartTime()}})
    return cuts, tl_fps


def apply_layout(resolve, ti, m, ins, width, height):
    props = layout(m, ins, width, height)
    scale_crop = getattr(resolve, "SCALE_CROP", None)
    if scale_crop is not None:
        props["Scaling"] = scale_crop
    ok = ti.SetProperties(props)
    if not ok and "Scaling" in props:          # si Resolve no acepta la clave, al menos la posición
        props.pop("Scaling")
        ok = ti.SetProperties(props)
    return ok, props


def place(resolve, timeline, media_pool, placements, imported, width, height, report):
    tracks = {}
    for p in placements:
        if p["lane"] in tracks:
            continue
        timeline.AddTrack("video")
        idx = timeline.GetTrackCount("video")
        tracks[p["lane"]] = idx
        label = p["ins"].get("etiqueta") or p["ins"]["id"]
        timeline.SetTrackName("video", idx, "Telemetría · " + label.capitalize() + ("" if p["lane"][1] == 0 else " %d" % (p["lane"][1] + 1)))
    placed = 0
    for p in placements:
        key = (p["manifest"]["_dir"], p["ins"]["id"])
        mpi = imported.get(key)
        if not mpi:
            continue
        track = tracks[p["lane"]]
        got = media_pool.AppendToTimeline([{"mediaPoolItem": mpi, "startFrame": p["start"], "endFrame": p["end"],
                                            "trackIndex": track, "recordFrame": p["record"], "mediaType": 1}])
        entry = {"clip": p["clip"], "instrumento": p["ins"]["id"], "pista": track, "pedido": {
            "startFrame": p["start"], "endFrame": p["end"], "recordFrame": p["record"], "cuadros": p["frames"]}}
        if not got:
            entry["error"] = "AppendToTimeline no devolvió nada"
            report["colocados"].append(entry)
            continue
        ti = got[0]
        start, dur = ti.GetStart(), ti.GetDuration()
        if int(dur) != int(p["timeline_frames"]) and abs(int(dur) - int(p["timeline_frames"])) <= 2:
            entry["ajuste_final"] = bool(ti.SetEnd(int(start) + int(p["timeline_frames"])))
            dur = ti.GetDuration()
        ok, props = apply_layout(resolve, ti, p["manifest"], p["ins"], width, height)
        entry["resultado"] = {"inicio": start, "duracion": dur, "source_start_frame": ti.GetSourceStartFrame(),
                              "propiedades": ok, "valores": props}
        report["colocados"].append(entry)
        placed += 1
    return placed


def build_timelines(resolve, project, media_pool, ms, report):
    """Sin timeline con clips de telemetría: un timeline por clip del proyecto más reciente."""
    newest = max(ms, key=lambda m: m.get("generado", ""))["proyecto"]
    made = 0
    for m in [x for x in ms if x["proyecto"] == newest]:
        media_pool.SetCurrentFolder(folder(media_pool, ["Telemetría", m.get("nombre_proyecto") or m["proyecto"]]))
        src = m["clip"]["ruta"]
        src = src if src.startswith("/") else os.path.join(RAIZ_VIDEOS, src)
        originals = media_pool.ImportMedia([src]) if os.path.exists(src) else None
        if not originals:
            report["avisos"].append("sin el original %s: el timeline solo trae la telemetría" % src)
        imported = {}
        for ins in m["instrumentos"]:
            item = import_overlay(media_pool, m, ins, report)
            if item:
                imported[(m["_dir"], ins["id"])] = item
        stem = os.path.splitext(m["clip"]["nombre"])[0]
        timeline = media_pool.CreateEmptyTimeline("%s · telemetría" % stem)
        if not timeline:
            report["errores"].append("no se pudo crear el timeline de %s" % stem)
            continue
        project.SetCurrentTimeline(timeline)
        tl_fps = timeline_fps(timeline, project)
        start = timeline.GetStartFrame()
        frames = int(round(m["salida"]["cuadros"] / fraction(m["salida"]["fps"]) * tl_fps))
        if originals:
            media_pool.AppendToTimeline([{"mediaPoolItem": originals[0], "startFrame": 0,
                                          "endFrame": int(round(m["clip"]["duracion_s"] * fraction(m["clip"]["fps"]))) - 1,
                                          "trackIndex": 1, "recordFrame": start}])
        cut = {"name": m["clip"]["nombre"], "record": start, "duration": frames, "source_s": 0.0, "speed": 1.0}
        placements, skipped = plan([cut], {m["clip"]["nombre"]: m}, tl_fps)
        report["omitidos"] += skipped
        width, height = timeline_size(timeline, project)
        n = place(resolve, timeline, media_pool, placements, imported, width, height, report)
        report["timelines"].append({"nombre": "%s · telemetría" % stem, "instrumentos": n, "fps": tl_fps,
                                    "resolucion": [width, height]})
        made += 1
    return made


def main():
    report = {"version": VERSION, "fecha": datetime.datetime.now().isoformat(timespec="seconds"), "errores": [],
              "avisos": [], "omitidos": [], "importados": [], "colocados": [], "timelines": [], "cortes": []}
    try:
        resolve = get_resolve()
        report["resolve"] = "%s %s" % (resolve.GetProductName(), resolve.GetVersionString())
        project = resolve.GetProjectManager().GetCurrentProject()
        if not project:
            print("Telemetria: abre un proyecto primero")
            report["errores"].append("sin proyecto abierto")
            return report
        report["proyecto"] = project.GetName()
        media_pool = project.GetMediaPool()
        ms = manifests()
        if not ms:
            print("Telemetria: no hay manifiestos en %s" % ROOT)
            report["errores"].append("sin manifiestos")
            return report
        by_name = latest_by_clip(ms)
        timeline = project.GetCurrentTimeline()
        placements = []
        if timeline:
            report["timeline"] = timeline.GetName()
            cuts, tl_fps = read_cuts(timeline, project, report)
            report["cortes"] = [dict({k: v for k, v in c.items() if not k.startswith("_")}, **c["_detalle"])
                                for c in cuts if c["name"] in by_name]
            placements, skipped = plan(cuts, by_name, tl_fps)
            report["omitidos"] += skipped
        if placements:
            width, height = timeline_size(timeline, project)
            report["resolucion"] = [width, height]
            imported = {}
            for p in placements:
                key = (p["manifest"]["_dir"], p["ins"]["id"])
                if key not in imported:
                    m = p["manifest"]
                    media_pool.SetCurrentFolder(folder(media_pool, ["Telemetría", m.get("nombre_proyecto") or m["proyecto"]]))
                    imported[key] = import_overlay(media_pool, m, p["ins"], report)
            n = place(resolve, timeline, media_pool, placements, imported, width, height, report)
            print("Telemetria: %d instrumentos colocados sobre %d cortes del timeline «%s»"
                  % (n, len(report["cortes"]), report["timeline"]))
        else:
            made = build_timelines(resolve, project, media_pool, ms, report)
            print("Telemetria: el timeline actual no usa clips con telemetría; armé %d timeline(s) del proyecto «%s»"
                  % (made, ms[-1].get("nombre_proyecto")))
    except Exception as e:  # el informe sirve justo cuando algo falla
        report["errores"].append("%s: %s" % (type(e).__name__, e))
        report["traza"] = traceback.format_exc()
        print("Telemetria: error %s (detalle en %s)" % (e, os.path.join(ROOT, "resolve-informe.json")))
    finally:
        for c in report.get("colocados", []):
            c.pop("manifest", None)
        try:
            with open(os.path.join(ROOT, "resolve-informe.json"), "w") as f:
                json.dump(report, f, ensure_ascii=False, indent=2, default=str)
        except OSError:
            pass
    return report


if os.environ.get("TELEMETRIA_SIN_MAIN") != "1":
    main()
