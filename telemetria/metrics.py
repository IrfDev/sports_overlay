"""Los instrumentos: qué valor muestran, cómo se escribe y si es instantáneo o acumulado.

Instantáneo (FC, velocidad, ritmo, cadencia, potencia, pendiente): sin dato o en pausa, se oculta salvo que el
widget tenga su propia vista de pausa. Acumulado (distancia, tiempo, altitud y perfil, ruta y mapas): se congela.
"""
from __future__ import annotations

import math
from dataclasses import dataclass


def _num(fmt: str):
    return lambda v: "--" if v is None or not math.isfinite(v) else fmt.format(v)


def _signed(v):
    """Pendiente: redondea primero, así nunca sale «-0» ni «+0»."""
    if v is None or not math.isfinite(v):
        return "--"
    r = int(round(v))
    return "0" if r == 0 else f"{r:+d}"


def _hms(v):
    if v is None or not math.isfinite(v):
        return "--:--"
    v = int(v)
    h, m, s = v // 3600, (v % 3600) // 60, v % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def _pace(v):
    if v is None or not math.isfinite(v) or v > 59 * 60:
        return "--:--"
    v = int(round(v))
    return f"{v // 60}:{v % 60:02d}"


def _clock(v):
    if v is None or not math.isfinite(v):
        return "--:--"
    v = int(v) % 86400
    return f"{v // 3600:02d}:{(v % 3600) // 60:02d}"


@dataclass(frozen=True)
class Instrument:
    id: str
    label: str
    unit: str
    key: str              # valor en Samples.values
    kind: str             # instantaneo | acumulado
    fmt: object
    scale: float = 1.0    # de la unidad de Garmin a la que se muestra
    requires: str | None = None
    description: str = ""

    def display(self, v: float | None) -> str:
        if v is None or not math.isfinite(v):
            return self.fmt(None)
        return self.fmt(v * self.scale)


INSTRUMENTS: dict[str, Instrument] = {i.id: i for i in [
    Instrument("velocidad", "VELOCIDAD", "km/h", "speed", "instantaneo", _num("{:.0f}"), 3.6, "speed",
               "Velocidad de Garmin, suavizada 5 s"),
    Instrument("ritmo", "RITMO", "min/km", "pace", "instantaneo", _pace, 1.0, "speed", "Ritmo para correr o caminar"),
    Instrument("fc", "FRECUENCIA CARDIACA", "lpm", "hr", "instantaneo", _num("{:.0f}"), 1.0, "hr",
               "FC (la de la banda HRM 600 cuando la hubo) con zona del reloj"),
    Instrument("cadencia", "CADENCIA", "rpm", "cadence", "instantaneo", _num("{:.0f}"), 1.0, "cadence",
               "rpm en bici, pasos/min corriendo"),
    Instrument("potencia", "POTENCIA", "W", "power", "instantaneo", _num("{:.0f}"), 1.0, "power", ""),
    Instrument("pendiente", "PENDIENTE", "%", "grade", "instantaneo", _signed, 1.0, "altitude",
               "Pendiente en una ventana de 40 m"),
    Instrument("altitud", "ALTITUD", "m", "altitude", "acumulado", _num("{:,.0f}"), 1.0, "altitude",
               "Altitud y perfil de la actividad"),
    Instrument("distancia", "DISTANCIA", "km", "distance", "acumulado", _num("{:.2f}"), 0.001, "distance", ""),
    Instrument("ruta", "RUTA", "", "progress", "acumulado", _num("{:.0%}"), 1.0, "lat", "Mapa GPS con el avance"),
    Instrument("mapa", "MAPA", "", "progress", "acumulado", _num("{:.0%}"), 1.0, "lat",
               "Mapa que sigue la posición: la ruta alrededor, girada hacia donde vas"),
    Instrument("mapa3d", "MAPA 3D", "", "progress", "acumulado", _num("{:.0%}"), 1.0, "lat",
               "Mapa en perspectiva detrás de ti, con la ruta por delante"),
    Instrument("tiempo", "TIEMPO", "", "timer", "acumulado", _hms, 1.0, None, "Cronómetro activo (sin pausas)"),
    Instrument("hora", "HORA", "", "clock", "acumulado", _clock, 1.0, None, "Hora local del momento"),
    Instrument("temperatura", "TEMPERATURA", "°C", "temperature", "instantaneo", _num("{:.0f}"), 1.0, "temperature",
               "Temperatura del reloj (la calienta la muñeca)"),
]}

DEFAULT_SET = ["velocidad", "fc", "altitud", "distancia", "ruta", "tiempo"]
FOOT_SPORTS = {"running", "walking", "hiking", "trail_running", "treadmill_running"}
ZONE_NAMES = ["Z0", "Z1", "Z2", "Z3", "Z4", "Z5"]


def available(activity) -> list[str]:
    out = []
    for iid, ins in INSTRUMENTS.items():
        if ins.requires is None or activity.has(ins.requires):
            out.append(iid)
    return out
