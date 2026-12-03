"""FilmCraft: la telemetría como proyecto `.fcproj`, sin abrir la app.

Dos usos:

- `armar(slug)`: al terminar un proyecto, deja `~/Videos/Telemetria/<slug>/<slug>.fcproj` con una carpeta por
  proyecto, el clip original, una secuencia PNG por instrumento y una secuencia por clip (el clip en V1 y cada
  instrumento en su pista, colocado como en la vista previa).
- `colocar(origen)`: toma un proyecto de FilmCraft del usuario, busca en sus secuencias los clips que ya tienen
  telemetría y pone cada instrumento encima, alineado con el tramo del clip que se usó (sirve con cortes). Escribe
  un proyecto NUEVO junto al original; el original no se toca.

Usa el motor sin ventana de FilmCraft (`filmcraft-cli … mcp`: JSON-RPC por stdio). Los medios se referencian donde
están (G: en solo lectura, ~/Videos/Telemetria): nada se copia ni se sube.
"""
from __future__ import annotations

import base64
import glob
import json
import os
import shutil
import subprocess
from fractions import Fraction

from . import config

TICKS = 254_016_000_000          # ticks por segundo del motor de FilmCraft
CLI = shutil.which("filmcraft-cli") or "/usr/bin/filmcraft-cli"
# Cuadros por segundo con los que FilmCraft importa secuencias de imágenes (preferencia media.indeterminateTimebase)
TIMEBASES = {Fraction(24000, 1001): "23.976", Fraction(24): "24", Fraction(25): "25", Fraction(30000, 1001): "29.97",
             Fraction(30): "30", Fraction(50): "50", Fraction(60000, 1001): "59.94", Fraction(60): "60"}
ROTATION = {"90": 90.0, "-90": -90.0, "270": -90.0, "180": 180.0}


class FilmCraftError(RuntimeError):
    pass


def disponible() -> bool:
    return os.path.exists(CLI)


class Sesion:
    """Una sesión del motor de FilmCraft. `run(id, **params)` corre un comando y devuelve su resultado."""

    def __init__(self, proyecto: str | None = None, timeout: float = 900):
        args = [CLI] + (["--project", proyecto] if proyecto else []) + ["mcp"]
        self.p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  text=True, bufsize=1)
        self.n = 0
        self.timeout = timeout
        self._rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                 "clientInfo": {"name": "telemetria", "version": "1"}})
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def _send(self, msg: dict):
        self.p.stdin.write(json.dumps(msg, ensure_ascii=False) + "\n")
        self.p.stdin.flush()

    def _rpc(self, method: str, params: dict):
        self.n += 1
        self._send({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params})
        while True:
            line = self.p.stdout.readline()
            if not line:
                err = self.p.stderr.read()[-800:] if self.p.poll() is not None else ""
                raise FilmCraftError(f"FilmCraft terminó sin responder a {method}: {err}")
            msg = json.loads(line)
            if msg.get("id") != self.n:
                continue
            if "error" in msg:
                raise FilmCraftError(f"{method}: {msg['error']}")
            return msg["result"]

    def tool(self, name: str, **args):
        res = self._rpc("tools/call", {"name": name, "arguments": args})
        content = res.get("content") or []
        text = next((c.get("text", "") for c in content if c.get("type") == "text"), "")
        if res.get("isError"):
            raise FilmCraftError(f"{name} {args.get('id', '')}: {text}")
        images = [base64.b64decode(c["data"]) for c in content if c.get("type") == "image"]
        if images:
            return images[0]
        try:
            return json.loads(text) if text else None
        except json.JSONDecodeError:
            return text

    def run(self, cid: str, **params):
        return self.tool("command_run", id=cid, params=params)

    def proyecto(self) -> dict:
        return self.tool("project_inspect")

    def secuencia(self) -> dict:
        return self.tool("sequence_inspect")

    def close(self):
        if self.p.poll() is None:
            try:
                self.p.stdin.close()
                self.p.wait(timeout=60)
            except (OSError, subprocess.TimeoutExpired):
                self.p.kill()


# --- manifiestos y geometría ---------------------------------------------------------------------------------------

def manifests(slug: str | None = None) -> list[dict]:
    """Los manifiestos de un proyecto (o de todos), con `_dir` = su carpeta."""
    out = []
    for path in sorted(glob.glob(os.path.join(config.SALIDA, slug or "*", "*", "manifest.json"))):
        try:
            with open(path) as f:
                m = json.load(f)
        except (OSError, ValueError):
            continue
        m["_dir"] = os.path.dirname(path)
        out.append(m)
    return out


def latest_by_clip() -> dict[str, dict]:
    """El manifiesto más reciente de cada clip original, por nombre de archivo."""
    out: dict[str, dict] = {}
    for m in manifests():
        name = m["clip"]["nombre"]
        if name not in out or m.get("generado", "") > out[name].get("generado", ""):
            out[name] = m
    return out


def fps_of(m: dict) -> Fraction:
    return Fraction(m["salida"]["fps"])


def first_frame(m: dict, ins: dict) -> str:
    return os.path.join(m["_dir"], ins["carpeta"], ins["patron"] % m["salida"].get("primer_cuadro", 0))


def layout(m: dict, ins: dict, seq_w: int, seq_h: int) -> tuple[list[float], float]:
    """Posición (centro, en píxeles de la secuencia) y escala (%) de un instrumento, como en la vista previa.

    El PNG mide ancho×alto = SVG × escala del tema; el tema se diseñó para un lienzo (3840 de ancho), así que en una
    secuencia de otro ancho se reduce en proporción.

    La esquina superior izquierda va en un píxel entero (como en la vista previa): con la posición en fracción del
    cuadro caía entre píxeles y FilmCraft remuestreaba el PNG (bordes y degradados apenas borrosos).
    """
    canvas = (m["salida"].get("lienzo") or {}).get("ancho") or 3840
    k = seq_w / canvas / float(m["salida"].get("escala") or 1.0)
    w, h = ins["ancho"] * k, ins["alto"] * k
    pos = ins.get("posicion") or {"x": 0.05, "y": 0.05}
    left, top = round(pos["x"] * seq_w), round(pos["y"] * seq_h)
    return [round(left + w / 2, 4), round(top + h / 2, 4)], round(k * 100, 4)


def clip_fit(m: dict, seq_w: int, seq_h: int) -> tuple[float, float | None]:
    """Rotación del proyecto (grados, horario) y, si gira, la escala (%) para que el cuadro quepa completo."""
    rot = ROTATION.get(str(m["clip"].get("rotacion_proyecto") or "auto"), 0.0)
    if not rot or rot == 180.0:
        return rot, None
    w, h = m["clip"]["alto"], m["clip"]["ancho"]     # girado 90°
    return rot, round(min(seq_w / w, seq_h / h) * 100, 4)


def _timebase(m: dict) -> str:
    tb = TIMEBASES.get(fps_of(m))
    if not tb:
        raise FilmCraftError(f"FilmCraft solo importa secuencias de imágenes a 23.976–60 cuadros por segundo; "
                             f"este proyecto salió a {float(fps_of(m)):.3f}")
    return tb


def _import_overlays(s: Sesion, m: dict, bin_id: int, prefix: str) -> dict[str, int]:
    s.run("prefs.set", key="media.indeterminateTimebase", value=_timebase(m))
    items = {}
    for ins in m["instrumentos"]:
        res = s.run("file.importImageSequence", path=first_frame(m, ins), bin=bin_id)
        seqs = res.get("imageSequences") or []
        if res.get("errors") or not seqs or seqs[0].get("missing"):
            raise FilmCraftError(f"no se pudo importar {ins['id']}: {res.get('errors') or seqs}")
        if seqs[0]["frames"] != ins["cuadros"]:
            raise FilmCraftError(f"{ins['id']}: FilmCraft ve {seqs[0]['frames']} cuadros y el manifiesto dice {ins['cuadros']}")
        item = seqs[0]["item"]
        s.run("clip.rename", item=item, name=f"{prefix} · {ins['etiqueta'].lower()}")
        items[ins["id"]] = item
    return items


def _place_overlay(s: Sesion, m: dict, ins: dict, item: int, track, start_ticks: int, source_s: float,
                   duration_ticks: int, seq_w: int, seq_h: int) -> int:
    res = s.run("timeline.place", item=item, track=track, time=int(start_ticks), audio=False,
                sourceIn={"seconds": source_s}, duration=int(duration_ticks))
    clip = res["clips"][0]
    pos, scale = layout(m, ins, seq_w, seq_h)
    s.run("effects.setParam", clip=clip, effect="motion", param="position", value=pos)
    s.run("effects.setParam", clip=clip, effect="motion", param="scale", value=scale)
    return clip


def _track_of(seq: dict, clip_id: int):
    for tr in seq.get("video", []):
        if any(it.get("clip") == clip_id for it in tr.get("items", [])):
            return tr["id"]
    return None


# --- armar: un .fcproj por proyecto --------------------------------------------------------------------------------

def destino_de(slug: str) -> str:
    return os.path.join(config.SALIDA, slug, f"{slug}.fcproj")


def armar(slug: str, destino: str | None = None, log=print) -> dict:
    """Arma el proyecto de FilmCraft de un proyecto de telemetría. Devuelve un resumen (también para el estado)."""
    ms = [m for m in manifests(slug) if m.get("instrumentos")]
    if not ms:
        raise FilmCraftError(f"{slug}: no hay manifiestos con instrumentos")
    destino = os.path.abspath(destino or destino_de(slug))
    # Se guarda directo en su lugar: FilmCraft guarda las rutas de los medios relativas al archivo del proyecto,
    # así que moverlo después a otra carpeta los deja sin conexión. El nombre del proyecto sale del archivo.
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    resumen = {"ruta": os.path.relpath(destino, config.SALIDA), "secuencias": [], "avisos": []}
    with Sesion() as s:
        s.run("file.newProject", name=ms[0].get("nombre_proyecto") or slug)
        root_bin = s.run("file.newBin", name=ms[0].get("nombre_proyecto") or slug)["bin"]
        for m in ms:
            clip = m["clip"]
            canvas = m["salida"].get("lienzo") or {"ancho": 3840, "alto": 2160}
            W, H = int(canvas["ancho"]), int(canvas["alto"])
            stem = os.path.splitext(clip["nombre"])[0]
            short = stem.split("_")[2] if stem.count("_") >= 2 else stem
            b = s.run("file.newBin", name=stem, parent=root_bin)["bin"]
            src = config.abs_video(clip["ruta"])
            clip_item = None
            if os.path.exists(src):
                res = s.run("file.import", paths=[src], bin=b)
                clip_item = (res.get("items") or [None])[0]
                if res.get("errors") or clip_item is None:
                    resumen["avisos"].append(f"{clip['nombre']}: FilmCraft no importó el original ({res.get('errors')})")
            else:
                resumen["avisos"].append(f"{clip['nombre']}: no está el original ({src}); la secuencia solo trae la telemetría")
            items = _import_overlays(s, m, b, short)
            n = len(m["instrumentos"])
            seq_id = s.run("file.newSequence", name=f"{stem} · telemetría", width=W, height=H,
                           fps=round(float(fps_of(m)), 3), video=n + 1, audio=1, bin=b)["sequence"]
            dur = round(m["salida"]["cuadros"] / float(fps_of(m)) * TICKS)
            if clip_item is not None:
                placed = s.run("timeline.place", item=clip_item, track="V1", time=0)["clips"]
                rot, scale = clip_fit(m, W, H)
                if rot:
                    s.run("effects.setParam", clip=placed[0], effect="motion", param="rotation", value=rot)
                if scale:
                    s.run("effects.setParam", clip=placed[0], effect="motion", param="scale", value=scale)
            for k, ins in enumerate(m["instrumentos"]):
                _place_overlay(s, m, ins, items[ins["id"]], f"V{k + 2}", 0, 0.0, dur, W, H)
                s.run("timeline.setTrack", track=f"V{k + 2}", name=ins["etiqueta"].capitalize())
            resumen["secuencias"].append({"clip": clip["nombre"], "secuencia": seq_id, "instrumentos": n,
                                          "original": clip_item is not None})
        s.run("file.saveAs", path=destino)
    log(f"{slug}: FilmCraft → {destino}")
    return resumen


# --- colocar: sobre un proyecto del usuario -------------------------------------------------------------------------

def _walk(node: dict):
    yield node
    for ch in node.get("children", []) or []:
        yield from _walk(ch)


def colocar(origen: str, destino: str | None = None, solo_secuencia: str | None = None, log=print) -> dict:
    """Pone la telemetría sobre los clips de un proyecto de FilmCraft existente. Escribe un proyecto nuevo."""
    origen = os.path.abspath(origen)
    if not os.path.exists(origen):
        raise FilmCraftError(f"no existe {origen}")
    base, ext = os.path.splitext(origen)
    destino = os.path.abspath(destino or f"{base} (telemetría){ext}")
    if destino == origen:
        raise FilmCraftError("el destino tiene que ser otro archivo: el original no se toca")
    by_name = latest_by_clip()
    informe = {"origen": origen, "destino": destino, "secuencias": [], "omitidos": []}
    with Sesion(origen) as s:
        tree = s.proyecto()["root"]
        status = s.run("media.status") or []
        path_of = {st["item"]: st.get("path") or "" for st in status}
        item_of_path = {p: i for i, p in path_of.items() if p}
        seqs = [n for n in _walk(tree) if n.get("type") == "Sequence"
                and (not solo_secuencia or n.get("name") == solo_secuencia)]
        bins: dict[str, int] = {}
        imported: dict[tuple, int] = {}
        for node in seqs:
            s.run("sequence.open", item=node["item"])
            seq = s.secuencia()
            W, H = int(seq["settings"]["width"]), int(seq["settings"]["height"])
            fr = seq["settings"]["frame_rate"]
            seq_fps = Fraction(fr["num"], fr["den"])
            used = []
            for tr in seq.get("video", []):
                for it in tr.get("items", []):
                    name = os.path.basename(path_of.get(it.get("item"), "") or it.get("name", ""))
                    if name in by_name:
                        used.append((it, by_name[name]))
            if not used:
                continue
            info = {"secuencia": node.get("name"), "clips": 0, "instrumentos": 0}
            tracks: dict[str, list] = {}     # instrumento → [(track, [(start, end)])]
            for it, m in used:
                if abs(float(it.get("speed", 1.0)) - 1.0) > 1e-6 or it.get("reverse"):
                    informe["omitidos"].append(f"{node.get('name')}: {it.get('name')} va a {it.get('speed')}× "
                                               "o en reversa; la telemetría solo se alinea a velocidad normal")
                    continue
                if Fraction(m["salida"]["fps"]) != seq_fps:
                    informe["avisos"] = informe.get("avisos", []) + [
                        f"{node.get('name')}: la telemetría de {m['clip']['nombre']} es de {m['salida']['fps']} y la "
                        f"secuencia de {fr['num']}/{fr['den']}; FilmCraft la reproduce a tiempo real"]
                key_bin = m["proyecto"]
                if key_bin not in bins:
                    root_bin = bins.get("_") or s.run("file.newBin", name="Telemetría")["bin"]
                    bins["_"] = root_bin
                    bins[key_bin] = s.run("file.newBin", name=m.get("nombre_proyecto") or key_bin, parent=root_bin)["bin"]
                start, dur, src_in = int(it["start"]), int(it["duration"]), int(it["sourceIn"])
                # FilmCraft lleva la entrada de la secuencia PNG al cuadro entero de abajo; un clip a 119.88 puede
                # entrar entre dos cuadros de la telemetría (29.97). Se pide el cuadro MÁS CERCANO (con un margen
                # mínimo para que no caiga al de abajo): el desfase queda en ±½ cuadro en vez de 0 a 1 cuadro.
                ov_fps = float(fps_of(m))
                k0 = round(src_in / TICKS * ov_fps)
                src_s = (k0 + 0.001) / ov_fps
                for ins in m["instrumentos"]:
                    key = (m["_dir"], ins["id"])
                    if key not in imported:
                        first = first_frame(m, ins)
                        if first in item_of_path:
                            imported[key] = item_of_path[first]
                        else:
                            s.run("prefs.set", key="media.indeterminateTimebase", value=_timebase(m))
                            res = s.run("file.importImageSequence", path=first, bin=bins[key_bin])
                            imported[key] = res["imageSequences"][0]["item"]
                            stem = os.path.splitext(m["clip"]["nombre"])[0]
                            short = stem.split("_")[2] if stem.count("_") >= 2 else stem
                            s.run("clip.rename", item=imported[key], name=f"{short} · {ins['etiqueta'].lower()}")
                    lanes = tracks.setdefault(ins["id"], [])
                    lane = next((ln for ln in lanes if all(e <= start or s0 >= start + dur for s0, e in ln[1])), None)
                    target = lane[0] if lane else "new"
                    clip = _place_overlay(s, m, ins, imported[key], target, start, src_s, dur, W, H)
                    if lane is None:
                        seq = s.secuencia()
                        tid = _track_of(seq, clip)
                        lane = [tid, []]
                        lanes.append(lane)
                        n_v = len(seq.get("video", []))
                        s.run("timeline.setTrack", track=f"V{n_v}", name=f"Telemetría · {ins['etiqueta'].capitalize()}")
                    lane[1].append((start, start + dur))
                    info["instrumentos"] += 1
                info["clips"] += 1
            informe["secuencias"].append(info)
        if not informe["secuencias"]:
            raise FilmCraftError("ninguna secuencia del proyecto usa clips con telemetría generada")
        s.run("file.saveAs", path=destino)
    log(f"FilmCraft: {sum(x['instrumentos'] for x in informe['secuencias'])} instrumentos colocados → {destino}")
    return informe


# --- verificación --------------------------------------------------------------------------------------------------

def render(proyecto: str, segundos: float, salida: str, escala: float = 0.25, secuencia: str | None = None) -> str:
    """Un cuadro de la secuencia activa (o de `secuencia`) a PNG, con el motor de FilmCraft."""
    with Sesion(proyecto) as s:
        if secuencia:
            node = next(n for n in _walk(s.proyecto()["root"]) if n.get("type") == "Sequence" and n.get("name") == secuencia)
            s.run("sequence.open", item=node["item"])
    args = [CLI, "--project", proyecto, "render", "--seconds", f"{segundos:.6f}", "--out", salida,
            "--scale", str(escala), "--allow-offline"]
    r = subprocess.run(args, capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        raise FilmCraftError(f"render: {r.stderr[-500:]}")
    return salida
