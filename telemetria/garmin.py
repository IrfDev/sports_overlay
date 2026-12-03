"""Actividades de Garmin desde los FIT unidos de garmin-auto (`~/garmin-data/joined`, FC de la banda ya aplicada).

Solo lectura. Del FIT se usan los `record` (la Instinct 2X graba en modo inteligente: cada 1–6 s), los eventos
`timer` (start / stop_all) para las pausas, las vueltas y los límites de zona de FC (`time_in_zone`).
"""
from __future__ import annotations

import csv
import datetime as dt
import functools
import os
from dataclasses import dataclass, field

import numpy as np

SEMI = 180.0 / 2 ** 31
DEFAULT_DIR = os.path.expanduser("~/garmin-data/joined")


@dataclass
class ActivityInfo:
    id: str               # nombre del FIT unido sin extensión, p. ej. 2026-11-21_1145_cycling
    sport: str
    start_utc: str
    end_utc: str
    fit: str
    hr_avg: int | None = None
    hr_max: int | None = None

    @property
    def start(self) -> dt.datetime:
        return dt.datetime.fromisoformat(self.start_utc)

    @property
    def end(self) -> dt.datetime:
        return dt.datetime.fromisoformat(self.end_utc)

    def to_json(self) -> dict:
        return dict(self.__dict__)


def _utc(s: str) -> dt.datetime:
    t = dt.datetime.fromisoformat(s)
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def list_activities(folder: str = DEFAULT_DIR) -> list[ActivityInfo]:
    index = os.path.join(folder, "index.csv")
    out = []
    if not os.path.exists(index):
        return out
    with open(index, newline="") as f:
        for row in csv.DictReader(f):
            fit = os.path.join(folder, row.get("unido") or "")
            if not row.get("unido") or not os.path.exists(fit):
                continue
            def num(k):
                try:
                    return int(float(row.get(k) or ""))
                except ValueError:
                    return None
            out.append(ActivityInfo(
                id=os.path.splitext(row["unido"])[0], sport=row.get("sport") or "",
                start_utc=_utc(row["inicio_utc"]).isoformat(), end_utc=_utc(row["fin_utc"]).isoformat(),
                fit=fit, hr_avg=num("fc_avg"), hr_max=num("fc_max")))
    out.sort(key=lambda a: a.start)
    return out


@dataclass
class Activity:
    info: ActivityInfo
    t: np.ndarray                      # segundos epoch de cada record
    series: dict[str, np.ndarray]      # hr, speed, altitude, distance, lat, lon, cadence, power, temperature
    active: list[tuple[float, float]]  # tramos con el cronómetro corriendo (epoch)
    laps: list[float]
    hr_zones: list[int]                # límites superiores (Garmin): [z0, z1, z2, z3, z4, max]
    sport: str
    totals: dict = field(default_factory=dict)

    @property
    def start(self) -> float:
        return self.active[0][0] if self.active else float(self.t[0])

    @property
    def end(self) -> float:
        return self.active[-1][1] if self.active else float(self.t[-1])

    def has(self, key: str) -> bool:
        s = self.series.get(key)
        return s is not None and np.isfinite(s).sum() >= 10


FIELDS = {
    "heart_rate": "hr", "enhanced_speed": "speed", "speed": "speed", "enhanced_altitude": "altitude",
    "altitude": "altitude", "distance": "distance", "position_lat": "lat", "position_long": "lon",
    "cadence": "cadence", "power": "power", "temperature": "temperature",
}


@functools.lru_cache(maxsize=16)
def load(fit_path: str) -> Activity:
    import fitdecode  # dependencia del venv

    rows: list[dict] = []
    events: list[tuple[float, str]] = []
    laps: list[float] = []
    zones: list[int] = []
    sport = ""
    totals: dict = {}
    frac: dict[float, float] = {}
    with fitdecode.FitReader(fit_path) as fr:
        for f in fr:
            if not isinstance(f, fitdecode.FitDataMessage):
                continue
            if f.name == "record":
                d = {}
                ts = None
                for fl in f.fields:
                    if fl.value is None:
                        continue
                    if fl.name == "timestamp":
                        ts = fl.value.timestamp()
                    elif fl.name == "fractional_cadence":
                        d["_frac"] = float(fl.value)
                    elif fl.name in FIELDS:
                        key = FIELDS[fl.name]
                        if key in d and not fl.name.startswith("enhanced"):
                            continue
                        d[key] = float(fl.value)
                if ts is not None:
                    d["t"] = ts
                    rows.append(d)
            elif f.name == "event":
                v = {fl.name: fl.value for fl in f.fields}
                if v.get("event") == "timer" and v.get("timestamp"):
                    events.append((v["timestamp"].timestamp(), str(v.get("event_type"))))
            elif f.name == "lap":
                v = {fl.name: fl.value for fl in f.fields}
                if v.get("start_time"):
                    laps.append(v["start_time"].timestamp())
            elif f.name == "time_in_zone" and not zones:
                v = {fl.name: fl.value for fl in f.fields}
                b = [x for x in (v.get("hr_zone_high_boundary") or ()) if x]
                if len(b) >= 5:
                    zones = [int(x) for x in b]
            elif f.name == "session":
                v = {fl.name: fl.value for fl in f.fields}
                sport = str(v.get("sport") or sport)
                for k in ("total_distance", "total_timer_time", "total_elapsed_time", "total_ascent",
                          "total_descent", "max_speed", "enhanced_max_speed", "avg_heart_rate", "max_heart_rate"):
                    if v.get(k) is not None:
                        totals[k] = float(v[k])
            elif f.name == "sport" and not sport:
                v = {fl.name: fl.value for fl in f.fields}
                sport = str(v.get("sport") or "")
    if not rows:
        raise ValueError(f"{fit_path}: sin records")
    rows.sort(key=lambda r: r["t"])
    t = np.array([r["t"] for r in rows])
    series = {}
    for key in set(FIELDS.values()):
        arr = np.array([r.get(key, np.nan) for r in rows], dtype=float)
        if np.isfinite(arr).any():
            series[key] = arr
    if "cadence" in series:
        fr_ = np.array([r.get("_frac", 0.0) for r in rows])
        series["cadence"] = series["cadence"] + np.nan_to_num(fr_)
        if sport in ("running", "walking", "hiking", "trail_running"):
            series["cadence"] = series["cadence"] * 2  # el FIT guarda zancadas por minuto de una pierna
    for k in ("lat", "lon"):
        if k in series:
            series[k] = series[k] * SEMI
    active = _active_intervals(events, float(t[0]), float(t[-1]))
    info = ActivityInfo(id=os.path.splitext(os.path.basename(fit_path))[0], sport=sport,
                        start_utc=dt.datetime.fromtimestamp(float(t[0]), dt.timezone.utc).isoformat(),
                        end_utc=dt.datetime.fromtimestamp(float(t[-1]), dt.timezone.utc).isoformat(), fit=fit_path)
    return Activity(info=info, t=t, series=series, active=active, laps=sorted(laps),
                    hr_zones=zones or [], sport=sport, totals=totals)


def _active_intervals(events: list[tuple[float, str]], first: float, last: float) -> list[tuple[float, float]]:
    """Tramos con el cronómetro corriendo, a partir de los eventos timer. Sin eventos: todo el registro."""
    out: list[tuple[float, float]] = []
    running_since = None
    for ts, kind in sorted(events):
        if kind == "start":
            if running_since is None:
                running_since = ts
        elif kind.startswith("stop"):
            if running_since is not None and ts > running_since:
                out.append((running_since, ts))
            running_since = None
    if running_since is not None:
        out.append((running_since, max(last, running_since)))
    return out or [(first, last)]
