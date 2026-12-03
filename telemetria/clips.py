"""Clips de video: lo que dice ffprobe y el nombre del archivo, sin tocar el original.

La hora de inicio sale de `creation_time` (UTC en la Osmo Action 5 Pro: el nombre `DJI_AAAAMMDDhhmmss` trae la
hora local de la cámara y `creation_time` la misma hora en UTC, ±1 s; comprobado el 2026-12-02 en cuatro clips).
El reloj de la cámara puede ir desfasado respecto a Garmin: eso lo corrige `sync`, no este módulo.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import subprocess
from dataclasses import asdict, dataclass
from fractions import Fraction

DJI_RE = re.compile(r"^DJI_(\d{14})_(\d{4})_D(?P<extra>_.+)?$")
VIDEO_EXT = (".mp4", ".mov")


@dataclass
class Clip:
    path: str
    name: str
    start_utc: str            # ISO 8601 con zona
    start_source: str         # creation_time | nombre | mtime
    duration: float
    fps: str                  # fracción exacta, p. ej. "30000/1001"
    frames: int
    width: int
    height: int
    rotation: int
    codec: str
    proxy: str | None         # el LRF de la Osmo, si existe
    camera: str | None
    name_time: str | None     # hora local que trae el nombre (sin zona)
    real_time: bool           # False en los cortes de cámara lenta que la cámara ya alargó
    size: int
    mtime: float

    @property
    def fps_value(self) -> float:
        return float(Fraction(self.fps))

    @property
    def start(self) -> dt.datetime:
        return dt.datetime.fromisoformat(self.start_utc)

    @property
    def end(self) -> dt.datetime:
        return self.start + dt.timedelta(seconds=self.duration)

    @property
    def stem(self) -> str:
        return os.path.splitext(self.name)[0]

    def to_json(self) -> dict:
        return asdict(self)

    @classmethod
    def from_json(cls, d: dict) -> "Clip":
        return cls(**{k: d.get(k) for k in cls.__dataclass_fields__})


def ffprobe(path: str) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", path],
        capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def _parse_time(s: str | None) -> dt.datetime | None:
    if not s:
        return None
    try:
        t = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    if t.tzinfo is None:
        t = t.replace(tzinfo=dt.timezone.utc)
    # 1970/1904: cámaras sin reloj
    return t if t.year > 2000 else None


def _rotation(stream: dict) -> int:
    for sd in stream.get("side_data_list") or []:
        if "rotation" in sd:
            return int(round(float(sd["rotation"]))) % 360
    tag = (stream.get("tags") or {}).get("rotate")
    return int(tag) % 360 if tag else 0


def proxy_for(path: str) -> str | None:
    base, _ = os.path.splitext(path)
    for ext in (".LRF", ".lrf"):
        if os.path.exists(base + ext):
            return base + ext
    return None


def inspect(path: str, info: dict | None = None) -> Clip:
    info = info or ffprobe(path)
    fmt = info.get("format") or {}
    video = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"
                  and s.get("codec_name") not in ("mjpeg", "png")), None)
    if video is None:
        raise ValueError(f"{path}: sin pista de video")
    fps = video.get("avg_frame_rate") or video.get("r_frame_rate") or "0/1"
    if fps in ("0/0", "0/1"):
        fps = video.get("r_frame_rate") or "30/1"
    fr = Fraction(fps)
    duration = float(video.get("duration") or fmt.get("duration") or 0)
    frames = int(video.get("nb_frames") or round(duration * float(fr)))
    stem = os.path.splitext(os.path.basename(path))[0]
    m = DJI_RE.match(stem)
    name_time = dt.datetime.strptime(m.group(1), "%Y%m%d%H%M%S") if m else None
    tags = fmt.get("tags") or {}
    start = _parse_time(tags.get("creation_time")) or _parse_time((video.get("tags") or {}).get("creation_time"))
    source = "creation_time"
    st = os.stat(path)
    if start is None and name_time is not None:
        start, source = name_time.astimezone(dt.timezone.utc), "nombre"
    if start is None:
        start, source = dt.datetime.fromtimestamp(st.st_mtime, dt.timezone.utc) - dt.timedelta(seconds=duration), "mtime"
    extra = (m.group("extra") or "") if m else ""
    return Clip(
        path=path, name=os.path.basename(path), start_utc=start.isoformat(), start_source=source,
        duration=duration, fps=f"{fr.numerator}/{fr.denominator}", frames=frames,
        width=int(video.get("width") or 0), height=int(video.get("height") or 0), rotation=_rotation(video),
        codec=video.get("codec_name") or "", proxy=proxy_for(path), camera=tags.get("encoder"),
        name_time=name_time.isoformat() if name_time else None, real_time="slow_motion" not in extra.lower(),
        size=st.st_size, mtime=st.st_mtime)


def scan(roots: list[str], cache: dict | None = None) -> tuple[list[Clip], dict]:
    """Recorre las carpetas y devuelve los clips. `cache` evita volver a llamar a ffprobe si el archivo no cambió
    (misma ruta, tamaño y mtime). Devuelve también la caché actualizada."""
    cache = dict(cache or {})
    seen, clips = set(), []
    for root in roots:
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
            for fn in sorted(filenames):
                if not fn.lower().endswith(VIDEO_EXT) or fn.startswith("._"):
                    continue
                p = os.path.join(dirpath, fn)
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                key = p
                c = cache.get(key)
                if c and c.get("size") == st.st_size and c.get("mtime") == st.st_mtime:
                    clip = Clip.from_json(c)
                    clip.proxy = proxy_for(p)
                else:
                    try:
                        clip = inspect(p)
                    except (subprocess.CalledProcessError, ValueError, json.JSONDecodeError):
                        continue
                cache[key] = clip.to_json()
                seen.add(key)
                clips.append(clip)
    for k in list(cache):
        if k not in seen and any(k.startswith(r.rstrip("/") + "/") for r in roots):
            del cache[k]
    return clips, cache


def chapters(clips: list[Clip], tolerance: float = 3.0) -> list[list[Clip]]:
    """Agrupa los archivos que la cámara partió de una misma grabación (el siguiente empieza donde acaba el otro)."""
    out: list[list[Clip]] = []
    for c in sorted(clips, key=lambda c: c.start):
        if out and abs((c.start - out[-1][-1].end).total_seconds()) <= tolerance \
                and os.path.dirname(c.path) == os.path.dirname(out[-1][-1].path):
            out[-1].append(c)
        else:
            out.append([c])
    return out
