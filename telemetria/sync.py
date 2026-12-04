"""Sincronía clip ↔ actividad con tiempo absoluto.

- Nunca se comprime el tiempo: el cuadro i del clip es el instante `inicio + desfase + i / fps`.
- Cada cuadro tiene un estado: antes de la actividad, activo, en pausa (cronómetro detenido), sin datos (hueco
  de registros) o después de la actividad.
- El desfase (reloj de Garmin − reloj de la cámara) se estima alineando los inicios de las paradas del video con
  los de Garmin. Solo se acepta con ≥ 3 paradas que coinciden; si no, 0 s (el reloj de la cámara) o el que se
  escriba a mano en el proyecto.
"""
from __future__ import annotations

import datetime as dt
import os
import subprocess
from dataclasses import dataclass, field
from zoneinfo import ZoneInfo

import numpy as np

from .clips import Clip
from .garmin import Activity, ActivityInfo

BEFORE, ACTIVE, PAUSED, NODATA, AFTER = 0, 1, 2, 3, 4
SYNC_VERSION = 2
STATE_NAMES = {BEFORE: "antes", ACTIVE: "activo", PAUSED: "pausa", NODATA: "sindatos", AFTER: "despues"}


def source_revision(path):
    stat = os.stat(path)
    return [stat.st_size, stat.st_mtime_ns]


# --- Qué actividad corresponde a cada clip -------------------------------------------------------------------

def overlap(clip: Clip, act: ActivityInfo, offset: float = 0.0) -> float:
    a0 = clip.start.timestamp() + offset
    a1 = a0 + clip.duration
    return max(0.0, min(a1, act.end.timestamp()) - max(a0, act.start.timestamp()))


def candidates(clip: Clip, activities: list[ActivityInfo], margin: float = 600.0) -> list[dict]:
    """Actividades que se cruzan con el clip (o quedan a menos de `margin` s), la de más traslape primero."""
    out = []
    c0, c1 = clip.start.timestamp(), clip.end.timestamp()
    for a in activities:
        ov = overlap(clip, a)
        gap = max(a.start.timestamp() - c1, c0 - a.end.timestamp(), 0.0)
        if ov > 0 or gap <= margin:
            out.append({"id": a.id, "sport": a.sport, "overlap_s": round(ov, 1), "gap_s": round(gap, 1)})
    out.sort(key=lambda x: (-x["overlap_s"], x["gap_s"]))
    return out


def best_match(clip: Clip, activities: list[ActivityInfo]) -> str | None:
    c = candidates(clip, activities, margin=0)
    if not c:
        return None
    if len(c) > 1 and c[1]["overlap_s"] > 0.5 * c[0]["overlap_s"]:
        # dos actividades se reparten el clip: se queda la de más traslape, igual que Garmin cuando encadena
        pass
    return c[0]["id"]


# --- Desfase por movimiento ---------------------------------------------------------------------------------

def motion_energy(video: str, fps: int = 5, w: int = 64, h: int = 48) -> np.ndarray:
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-an", "-vf",
                        f"fps={fps},scale={w}:{h},format=gray", "-f", "rawvideo", "-"],
                       capture_output=True, check=True)
    fr = np.frombuffer(p.stdout, np.uint8).reshape(-1, h, w).astype(np.float32)
    if len(fr) < 2:
        return np.zeros(0)
    return np.abs(np.diff(fr, axis=0)).mean(axis=(1, 2))


def _runs(mask: np.ndarray, step: float, min_len: float, min_before: float) -> list[float]:
    """Inicios (en s) de los tramos verdaderos de al menos `min_len` s precedidos por `min_before` s de falsos."""
    out, i, n = [], 0, len(mask)
    last_end = -1e9
    while i < n:
        if mask[i]:
            j = i
            while j < n and mask[j]:
                j += 1
            if (j - i) * step >= min_len:   # los parpadeos cortos no cuentan como parada
                if (i * step - last_end) >= min_before:
                    out.append(i * step)
                last_end = j * step
            i = j
        else:
            i += 1
    return out


def estimate_offset(clip: Clip, act: Activity, fps: int = 5, window: float = 60.0,
                    *, use_proxy: bool = True) -> dict:
    """Desfase = reloj de Garmin − reloj de la cámara, en segundos, alineando los **inicios de las paradas**: el
    video se queda quieto (la imagen casi no cambia ≥ 3 s) y Garmin marca velocidad < 2.5 km/h o pausa.

    Se usan solo los inicios porque al arrancar la velocidad del reloj tarda 14–27 s en subir (medido el 2026-12-03
    en la bici del 21-nov), y eso sesgaba la correlación de todo el clip hacia +14 s cuando el reloj de la cámara
    coincidía. Se acepta con ≥ 3 paradas que coinciden (MAD ≤ 4 s, sin las que se alejan > 15 s de la mediana);
    si no, 0 s: la Osmo toma la hora del teléfono (DJI Mimo)."""
    result = {"offset_s": 0.0, "accepted": False, "method": "paradas", "events": [], "reason": ""}
    if not act.has("speed"):
        result["reason"] = "la actividad no tiene velocidad: se usa el reloj de la cámara"
        return result
    if clip.duration < 60:
        result["reason"] = "clip de menos de 1 min: se usa el reloj de la cámara"
        return result
    source = clip.proxy if use_proxy and clip.proxy else clip.path
    motion = motion_energy(source, fps=fps)
    if len(motion) < fps * 60:
        result["reason"] = "clip de menos de 1 min: se usa el reloj de la cámara"
        return result
    ms = np.convolve(motion, np.ones(fps) / fps, "same")
    still = ms < 0.35 * float(np.median(ms))
    video_stops = _runs(still, 1.0 / fps, 3.0, 5.0)
    step = 0.2
    grid = np.arange(-window, clip.duration + window, step)
    t = clip.start.timestamp() + grid
    ok = np.isfinite(act.series["speed"])
    g = np.interp(t, act.t[ok], act.series["speed"][ok], left=np.nan, right=np.nan)
    paused = np.ones(len(t), dtype=bool)
    for a, b in act.active:
        paused &= ~((t >= a) & (t <= b))
    inside = (t >= act.start) & (t <= act.end)
    stopped = inside & (paused | (g < 0.7))
    garmin_stops = [x + grid[0] for x in _runs(stopped, step, 3.0, 5.0)]
    diffs = []
    for v in video_stops:
        near = [gs - v for gs in garmin_stops if abs(gs - v) <= window]
        if near:
            d = min(near, key=abs)
            diffs.append(d)
            result["events"].append({"video_s": round(v, 1), "garmin_s": round(v + d, 1)})
    if len(diffs) < 3:
        result["reason"] = f"{len(diffs)} paradas que se puedan comparar (hacen falta 3): se usa el reloj de la cámara"
        return result
    d = np.array(diffs)
    med = float(np.median(d))
    d = d[np.abs(d - med) <= 15]
    if len(d) < 3:
        result["reason"] = "las paradas no coinciden entre sí: se usa el reloj de la cámara"
        return result
    med = float(np.median(d))
    mad = float(np.median(np.abs(d - med)))
    result.update(candidate_s=round(med, 1), mad_s=round(mad, 1), matched=int(len(d)))
    if mad <= 4.0:
        result.update(offset_s=round(med, 1), accepted=True, reason=f"{len(d)} paradas coinciden (±{mad:.1f} s)")
    else:
        result["reason"] = f"las paradas se dispersan ±{mad:.1f} s: se usa el reloj de la cámara"
    return result


# --- Muestras por cuadro ------------------------------------------------------------------------------------

@dataclass
class Samples:
    times: np.ndarray                  # epoch (reloj de Garmin) de cada cuadro
    state: np.ndarray                  # BEFORE…AFTER
    values: dict[str, np.ndarray]      # métricas por cuadro (nan = sin dato)
    activity: Activity
    tz: str = "America/Mexico_City"
    stats: dict = field(default_factory=dict)


def _interp_series(t_rec: np.ndarray, v_rec: np.ndarray, times: np.ndarray, max_gap: float) -> np.ndarray:
    ok = np.isfinite(v_rec)
    tr, vr = t_rec[ok], v_rec[ok]
    if len(tr) == 0:
        return np.full(len(times), np.nan)
    if len(tr) == 1:
        return np.where(times == tr[0], vr[0], np.nan)
    out = np.interp(times, tr, vr, left=np.nan, right=np.nan)
    idx = np.clip(np.searchsorted(tr, times), 1, len(tr) - 1)
    gap = tr[idx] - tr[idx - 1]
    near = np.minimum(np.abs(times - tr[idx - 1]), np.abs(times - tr[idx]))
    out[(gap > max_gap) & (near > 1.5)] = np.nan
    return out


def _sample_intervals(act: Activity, arr: np.ndarray, times: np.ndarray, gap: float,
                      smoothing: float = 0, carry: bool = False) -> np.ndarray:
    values = np.full(len(times), np.nan)
    for start, end in act.active:
        a, b = np.searchsorted(act.t, [start, end])
        if b < len(act.t) and act.t[b] == end:
            b += 1
        valid = (times >= start) & (times <= end)
        if not valid.any():
            continue
        record_t, records = act.t[a:b], arr[a:b]
        if smoothing:
            records = _smooth_records(record_t, records, smoothing)
        query = times[valid]
        if carry and np.isfinite(records).any():
            last = record_t[np.isfinite(records)][-1]
            query = np.where(query - last <= gap, np.minimum(query, last), query)
        values[valid] = _interp_series(record_t, records, query, gap)
    return values


def _smooth_records(t: np.ndarray, v: np.ndarray, secs: float) -> np.ndarray:
    """Media móvil en el tiempo sobre los registros (que llegan cada 1–6 s), antes de interpolar por cuadro."""
    if secs <= 0:
        return v
    ok = np.isfinite(v)
    tt, vv = t[ok], v[ok]
    if len(tt) < 3:
        return v
    cs = np.r_[0.0, np.cumsum(vv)]
    lo = np.searchsorted(tt, tt - secs / 2, "left")
    hi = np.searchsorted(tt, tt + secs / 2, "right")
    out = v.copy()
    out[ok] = (cs[hi] - cs[lo]) / np.maximum(hi - lo, 1)
    return out


def _grade(act: Activity, window_m: float = 40.0) -> np.ndarray | None:
    if not (act.has("altitude") and act.has("distance")):
        return None
    d, a = act.series["distance"], act.series["altitude"]
    ok = np.isfinite(d) & np.isfinite(a)
    out = np.full(len(d), np.nan)
    di, ai = d[ok], a[ok]
    if len(di) < 5:
        return out
    lo = np.searchsorted(di, di - window_m / 2)
    hi = np.clip(np.searchsorted(di, di + window_m / 2), 0, len(di) - 1)
    run = di[hi] - di[lo]
    g = np.where(run > window_m * 0.5, (ai[hi] - ai[lo]) / np.maximum(run, 1e-6) * 100, np.nan)
    out[np.where(ok)[0]] = g
    return out


def sample(act: Activity, times: np.ndarray, fps: float, max_gap: float = 12.0,
           smooth_s: dict | None = None, tz: str = "America/Mexico_City") -> Samples:
    smooth_s = {"speed": 5.0, "cadence": 5.0, "power": 5.0, **(smooth_s or {})}
    n = len(times)
    state = np.full(n, ACTIVE, dtype=np.int8)
    active = np.zeros(n, dtype=bool)
    timer = np.zeros(n)
    last_active_end = np.full(n, np.nan)   # para congelar acumulados en pausa
    for a, b in act.active:
        inside = (times >= a) & (times <= b)
        active |= inside
        timer += np.clip(times - a, 0, b - a)
        last_active_end = np.where(times > b, b, last_active_end)
    state[~active] = PAUSED
    state[times < act.start] = BEFORE
    state[times > act.end] = AFTER

    values: dict[str, np.ndarray] = {}
    # instante en el que se evalúan los acumulados: el propio cuadro si está activo; si no, el fin del último tramo
    eval_t = np.where(active, times, np.where(np.isfinite(last_active_end), last_active_end, act.start))
    for key, arr in act.series.items():
        if key in ("distance", "altitude", "lat", "lon"):
            values[key] = _sample_intervals(act, arr, eval_t, max_gap * 3, carry=True)
        else:
            values[key] = _sample_intervals(act, arr, times, max_gap, smooth_s.get(key, 0))
    g = _grade(act)
    if g is not None:
        values["grade"] = _sample_intervals(act, g, times, max_gap)
    # nada antes de empezar; después de terminar, solo los acumulados congelados
    for key in values:
        if key not in ("distance", "altitude", "lat", "lon"):
            values[key][(state == BEFORE) | (state == AFTER)] = np.nan
        else:
            values[key][state == BEFORE] = np.nan
    if "speed" in values:
        sp = values["speed"]
        values["pace"] = np.where(sp > 0.5, 1000.0 / np.maximum(sp, 1e-6), np.nan)
    values["timer"] = np.where(state == BEFORE, np.nan, timer)
    values["elapsed"] = np.where(state == BEFORE, np.nan, np.clip(times - act.start, 0, act.end - act.start))
    zone = ZoneInfo(tz)
    midnight = np.array([dt.datetime.fromtimestamp(t, zone).replace(hour=0, minute=0, second=0, microsecond=0)
                         .timestamp() for t in (times[0], times[-1])])
    values["clock"] = times - midnight[0]       # segundos desde la medianoche local del primer cuadro
    if "hr" in values and act.hr_zones:
        b = np.array(act.hr_zones[:5], dtype=float)
        hz = np.searchsorted(b, values["hr"], side="right").astype(float)
        hz[~np.isfinite(values["hr"])] = np.nan
        values["hr_zone"] = hz
    total_d = act.totals.get("total_distance") or (np.nanmax(act.series["distance"]) if act.has("distance") else None)
    if total_d and "distance" in values:
        values["progress"] = values["distance"] / total_d
    instant = [v for k, v in values.items()
               if k in ("hr", "speed", "cadence", "power", "temperature")]
    if instant:
        state[active & ~np.logical_or.reduce([np.isfinite(v) for v in instant])] = NODATA
    stats = activity_stats(act)
    return Samples(times=times, state=state, values=values, activity=act, tz=tz, stats=stats)


def activity_stats(act: Activity) -> dict:
    def mx(k):
        s = act.series.get(k)
        return float(np.nanmax(s)) if s is not None and np.isfinite(s).any() else None

    def mn(k):
        s = act.series.get(k)
        return float(np.nanmin(s)) if s is not None and np.isfinite(s).any() else None
    st = {"hr_max": mx("hr"), "hr_min": mn("hr"), "speed_max": mx("speed"), "altitude_max": mx("altitude"),
          "altitude_min": mn("altitude"), "distance_total": act.totals.get("total_distance") or mx("distance"),
          "cadence_max": mx("cadence"), "power_max": mx("power"), "timer_total": act.totals.get("total_timer_time"),
          "hr_zones": act.hr_zones}
    return st


def frame_times(clip: Clip, offset: float, fps: float, frames: int | None = None) -> np.ndarray:
    n = frames if frames is not None else int(np.floor(clip.duration * fps + 1e-6))
    return clip.start.timestamp() + offset + np.arange(n) / fps
