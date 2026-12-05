"""Mapas que siguen la posición: la ruta alrededor del punto actual, girada hacia donde se va (`mapa`) o en
perspectiva, con la cámara detrás y arriba del corredor (`mapa3d`).

El tema dibuja el marco, los colores y el marcador; aquí solo se calcula la geometría de cada cuadro:

- la ruta en metros locales (proyección equirectangular alrededor del centro de la actividad);
- la posición sobre la ruta y el rumbo de cada cuadro, suavizado en el tiempo para que la cámara no tiemble;
- la cámara: 2D centrada (rumbo arriba o norte arriba) o 3D inclinada detrás del punto, con perspectiva real;
- lo que cae dentro de la caja del mapa (lo de fuera no se escribe en el SVG).

La configuración va en la raíz del SVG: `data-mapa="vista:3d; metros:220; inclinacion:40"` (ver docs/TEMAS.md).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

R_TIERRA = 6371008.8
VISTAS = ("sigue", "norte", "3d")
CAPAS = {"completa", "hecha", "pendiente", "rejilla", "punto", "norte", "inicio", "meta"}
NUMERICAS = {"metros": (20.0, 20000.0), "inclinacion": (5.0, 85.0), "ancla": (0.05, 0.95), "relieve": (0.0, 20.0),
             "campo": (15.0, 120.0), "lejos": (100.0, 50000.0), "paso": (5.0, 10000.0), "giro": (0.0, 10.0)}


def parse(spec: str | None) -> dict[str, str]:
    out = {}
    for part in (spec or "").split(";"):
        k, _, v = part.partition(":")
        if k.strip():
            out[k.strip()] = v.strip()
    return out


def problemas(spec: str | None) -> list[str]:
    """Lo que está mal en `data-mapa` (lista vacía = bien)."""
    out = []
    for k, v in parse(spec).items():
        if k == "vista":
            if v not in VISTAS:
                out.append(f"data-mapa vista:{v} no existe (usa {', '.join(VISTAS)})")
        elif k == "caja":
            try:
                nums = [float(x) for x in v.replace(",", " ").split()]
                if len(nums) != 4 or nums[2] <= 0 or nums[3] <= 0:
                    raise ValueError
            except ValueError:
                out.append(f"data-mapa caja:{v} necesita x y ancho alto (cuatro números)")
        elif k in NUMERICAS:
            lo, hi = NUMERICAS[k]
            try:
                x = float(v)
                if not lo <= x <= hi:
                    out.append(f"data-mapa {k}:{v} fuera de rango ({lo:g}–{hi:g})")
            except ValueError:
                out.append(f"data-mapa {k}:{v} no es un número")
        else:
            out.append(f"data-mapa: clave desconocida «{k}»")
    return out


@dataclass
class Camara:
    vista: str = "sigue"
    metros: float = 300.0      # medio ancho de la caja en metros (en 3D: a la distancia del punto)
    inclinacion: float = 40.0  # 3D: grados de la mirada bajo el horizonte
    ancla: float = 0.5         # fracción del alto de la caja donde queda el punto
    relieve: float = 1.5       # 3D: exageración de la altitud
    campo: float = 60.0        # 3D: campo de visión horizontal, grados
    lejos: float = 2500.0      # 3D: más allá (en metros, hacia delante) no se dibuja
    paso: float = 0.0          # rejilla en metros (0 = automático)
    giro: float = 1.2          # segundos de suavizado del rumbo
    caja: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)

    @classmethod
    def desde(cls, spec: str | None, ancho: float, alto: float) -> "Camara":
        d = parse(spec)
        cam = cls(caja=(0.0, 0.0, ancho, alto))
        if d.get("vista") in VISTAS:
            cam.vista = d["vista"]
        if cam.vista == "3d":
            cam.ancla, cam.metros = 0.7, 200.0
        for k in NUMERICAS:
            if k in d:
                try:
                    setattr(cam, k, float(d[k]))
                except ValueError:
                    pass
        if "caja" in d:
            try:
                nums = [float(x) for x in d["caja"].replace(",", " ").split()]
                if len(nums) == 4:
                    cam.caja = tuple(nums)
            except ValueError:
                pass
        if not cam.paso:
            cam.paso = _bonito(cam.metros / 2.5)
        return cam


def _bonito(x: float) -> float:
    """El número «redondo» (1, 2, 2.5 o 5 × 10ⁿ) más cercano por debajo."""
    e = 10 ** math.floor(math.log10(max(x, 1e-9)))
    for m in (5, 2.5, 2, 1):
        if x >= m * e:
            return m * e
    return e


def _suavizar(x: np.ndarray, sigma: float) -> np.ndarray:
    """Gaussiana de `sigma` muestras, con los extremos fijos (el inicio y la meta no se mueven)."""
    r = int(3 * sigma)
    if r < 1 or len(x) < 3:
        return x
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    y = np.convolve(np.r_[np.full(r, x[0]), x, np.full(r, x[-1])], k, "valid")
    y[0], y[-1] = x[0], x[-1]
    return y


class Recorrido:
    """La ruta de la actividad en metros locales: la de los registros (para saber dónde se está a cada instante) y
    una versión cada 2 m, suavizada, que es la que se dibuja."""
    PASO = 2.0     # metros entre puntos de la ruta dibujada
    SUAVE = 5.0    # sigma del suavizado, en metros

    def __init__(self, act):
        lat, lon = act.series.get("lat"), act.series.get("lon")
        if lat is None or lon is None:
            raise ValueError("la actividad no tiene posición")
        ok = np.isfinite(lat) & np.isfinite(lon)
        if ok.sum() < 2:
            raise ValueError("la actividad tiene menos de dos posiciones")
        self.t = act.t[ok].astype(float)
        la, lo = lat[ok], lon[ok]
        self.lat0, self.lon0 = float(np.mean(la)), float(np.mean(lo))
        k = math.cos(math.radians(self.lat0))
        self.E = np.radians(lo - self.lon0) * R_TIERRA * k
        self.N = np.radians(la - self.lat0) * R_TIERRA
        alt = act.series.get("altitude")
        if alt is not None and np.isfinite(alt[ok]).sum() >= 2:
            a = alt[ok]
            good = np.isfinite(a)
            self.alt = np.interp(self.t, self.t[good], a[good])
        else:
            self.alt = np.zeros(len(self.t))
        seg = np.hypot(np.diff(self.E), np.diff(self.N))
        # distancia estrictamente creciente (parado, el GPS repite el punto) para poder interpolar por distancia
        self.s_t = np.r_[0.0, np.cumsum(seg)] + np.arange(len(self.t)) * 1e-6
        self.largo = float(self.s_t[-1])
        # para dibujar: la ruta cada PASO metros y suavizada (el GPS a 1 Hz zigzaguea 1–2 m, y de cerca se nota)
        s_u = np.r_[np.arange(0.0, self.largo, self.PASO), self.largo]
        E_u, N_u = np.interp(s_u, self.s_t, self.E), np.interp(s_u, self.s_t, self.N)
        self.E, self.N = _suavizar(E_u, self.SUAVE / self.PASO), _suavizar(N_u, self.SUAVE / self.PASO)
        self.alt = _suavizar(np.interp(s_u, self.s_t, self.alt), 10.0 / self.PASO)
        self.s = s_u + np.arange(len(s_u)) * 1e-9

    def en(self, s):
        """(E, N, altitud) a la distancia s (escalar o arreglo) sobre la ruta."""
        s = np.clip(s, 0.0, self.s[-1])
        return np.interp(s, self.s, self.E), np.interp(s, self.s, self.N), np.interp(s, self.s, self.alt)


def tiempos_eval(act, times: np.ndarray) -> np.ndarray:
    """El instante que muestra cada cuadro: el propio si el cronómetro corre; en pausa, el fin del último tramo
    activo (como los acumulados de sync.sample); antes de empezar, nan."""
    active = np.zeros(len(times), dtype=bool)
    last_end = np.full(len(times), np.nan)
    for a, b in act.active:
        active |= (times >= a) & (times <= b)
        last_end = np.where(times > b, b, last_end)
    ev = np.where(active, times, np.where(np.isfinite(last_end), last_end, act.start))
    ev = ev.astype(float)
    ev[times < act.start] = np.nan
    return ev


class Seguimiento:
    """Posición sobre la ruta y rumbo suavizado de cada cuadro de un clip."""

    def __init__(self, rec: Recorrido, act, times: np.ndarray, cam: Camara):
        self.rec = rec
        ev = tiempos_eval(act, times)
        ok = np.isfinite(ev)
        s = np.full(len(times), np.nan)
        s[ok] = np.interp(ev[ok], rec.t, rec.s_t)
        self.s = s
        E, N, A = rec.en(np.nan_to_num(s))
        self.E, self.N, self.A = E, N, A
        # rumbo: del punto un poco atrás al punto un poco adelante sobre la ruta (anticipa las vueltas)
        ade = max(12.0, 0.12 * cam.metros)
        Ea, Na, _ = rec.en(np.nan_to_num(s) + ade)
        Eb, Nb, _ = rec.en(np.nan_to_num(s) - 0.4 * ade)
        rumbo = np.arctan2(Ea - Eb, Na - Nb)
        quieto = np.hypot(Ea - Eb, Na - Nb) < 1.0
        if quieto.all():
            rumbo[:] = 0.0
        elif quieto.any():
            idx = np.where(~quieto)[0]
            rumbo[quieto] = rumbo[idx[np.clip(np.searchsorted(idx, np.where(quieto)[0]), 0, len(idx) - 1)]]
        rumbo = np.unwrap(rumbo)
        if len(times) > 3 and cam.giro > 0:
            fps = 1.0 / max(float(np.median(np.diff(times))), 1e-6)
            sigma = cam.giro * fps
            r = int(3 * sigma)
            if r >= 1:
                k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
                k /= k.sum()
                pad = np.r_[np.full(r, rumbo[0]), rumbo, np.full(r, rumbo[-1])]
                rumbo = np.convolve(pad, k, "valid")
        self.rumbo = rumbo


class Vista:
    """La cámara de un cuadro: convierte metros locales en píxeles del SVG."""

    def __init__(self, cam: Camara, seg: Seguimiento, i: int):
        self.cam = cam
        bx, by, bw, bh = cam.caja
        self.box = (bx, by, bw, bh)
        self.cx, self.cy = bx + bw / 2, by + bh * cam.ancla
        self.k = (bw / 2) / cam.metros
        self.P = (float(seg.E[i]), float(seg.N[i]), float(seg.A[i]))
        self.s = float(seg.s[i])
        self.rumbo = float(seg.rumbo[i])
        self.beta = 0.0 if cam.vista == "norte" else self.rumbo   # lo que queda «arriba» en la caja
        self.tres = cam.vista == "3d"
        if self.tres:
            self.phi = math.radians(cam.inclinacion)
            self.F = (bw / 2) / math.tan(math.radians(cam.campo) / 2)
            self.D = self.F / self.k          # de la cámara al punto
            self.near = 0.08 * self.D

    def _camara(self, E, N, A=None):
        """Coordenadas de cámara: u (derecha), v (adelante, sobre el suelo), z (profundidad) y yc (arriba)."""
        E, N = np.asarray(E, float), np.asarray(N, float)
        dx, dy = E - self.P[0], N - self.P[1]
        cb, sb = math.cos(self.beta), math.sin(self.beta)
        u = dx * cb - dy * sb
        v = dx * sb + dy * cb
        if not self.tres:
            return u, v, None, None
        dz = (np.asarray(A, float) - self.P[2]) * self.cam.relieve if A is not None else np.zeros(u.shape)
        yf = v + self.D * math.cos(self.phi)
        zu = dz - self.D * math.sin(self.phi)
        z = yf * math.cos(self.phi) - zu * math.sin(self.phi)
        yc = yf * math.sin(self.phi) + zu * math.cos(self.phi)
        return u, v, z, yc

    def proyectar(self, E, N, A=None):
        """(x, y, visible) en píxeles. En 3D, visible = delante de la cámara y dentro de `lejos`."""
        u, v, z, yc = self._camara(E, N, A)
        if not self.tres:
            return self.cx + self.k * u, self.cy - self.k * v, np.ones(u.shape, dtype=bool)
        vis = (z > self.near) & (v < self.cam.lejos) & (np.abs(u) < self.cam.lejos)
        zz = np.where(vis, z, 1.0)
        return self.cx + self.F * u / zz, self.cy - self.F * yc / zz, vis

    def _dentro(self, x0, y0, x1, y1, margen: float):
        bx, by, bw, bh = self.box
        m = margen * max(bw, bh)
        return (np.maximum(x0, x1) >= bx - m) & (np.minimum(x0, x1) <= bx + bw + m) & \
               (np.maximum(y0, y1) >= by - m) & (np.minimum(y0, y1) <= by + bh + m)

    def trazo(self, E, N, A=None, ancho: float | None = None) -> str:
        """Path SVG de una polilínea en metros: una línea (o una cinta de `ancho` metros, rellena) con solo los
        tramos que caen cerca de la caja."""
        E, N = np.asarray(E, float), np.asarray(N, float)
        if len(E) < 2:
            return ""
        x, y, vis = self.proyectar(E, N, A)
        bx, by, bw, bh = self.box
        lim = 20 * max(bw, bh)
        vis = vis & (np.abs(x - self.cx) < lim) & (np.abs(y - self.cy) < lim)
        keep = vis[:-1] & vis[1:] & self._dentro(x[:-1], y[:-1], x[1:], y[1:], 0.15)
        if not keep.any():
            return ""
        # corridas de tramos seguidos
        k = keep.astype(np.int8)
        starts = np.where(np.diff(np.r_[0, k]) == 1)[0]
        ends = np.where(np.diff(np.r_[k, 0]) == -1)[0]     # último tramo de la corrida
        out = []
        if ancho is None:
            for a, b in zip(starts, ends):
                pts = " L".join(f"{x[j]:.1f},{y[j]:.1f}" for j in range(a, b + 2))
                out.append("M" + pts)
            return " ".join(out)
        # cinta: bordes izquierdo y derecho en el mundo, luego proyectados (el ancho se achica con la distancia)
        nE, nN = self._normales(E, N)
        h = ancho / 2
        xl, yl, vl = self.proyectar(E - nE * h, N - nN * h, A)
        xr, yr, vr = self.proyectar(E + nE * h, N + nN * h, A)
        for a, b in zip(starts, ends):
            idx = [j for j in range(a, b + 2) if vl[j] and vr[j]]
            if len(idx) < 2:
                continue
            izq = " L".join(f"{xl[j]:.1f},{yl[j]:.1f}" for j in idx)
            der = " L".join(f"{xr[j]:.1f},{yr[j]:.1f}" for j in reversed(idx))
            out.append(f"M{izq} L{der} Z")
        return " ".join(out)

    @staticmethod
    def _normales(E, N):
        if len(E) > 2:
            dE, dN = np.gradient(E), np.gradient(N)
        else:
            dE, dN = np.full(len(E), E[-1] - E[0]), np.full(len(N), N[-1] - N[0])
        n = np.hypot(dE, dN)
        n[n == 0] = 1.0
        return dN / n, -dE / n

    def rejilla(self, origen: tuple[float, float]) -> str:
        """Líneas fijas al terreno cada `paso` metros (norte-sur y este-oeste): dan la sensación de avance."""
        paso = self.cam.paso
        bx, by, bw, bh = self.box
        if self.tres:
            R = self.cam.lejos * 1.05
        else:
            R = self.cam.metros * math.hypot(1.0, bh / bw) * 1.2
        Pe, Pn = self.P[0] - origen[0], self.P[1] - origen[1]
        segs = []
        for eje in (0, 1):
            c = Pe if eje == 0 else Pn
            for m in range(int(math.floor((c - R) / paso)), int(math.ceil((c + R) / paso)) + 1):
                fijo = m * paso + (origen[0] if eje == 0 else origen[1])
                otro = self.P[1] if eje == 0 else self.P[0]
                t = np.array([otro - R, otro + R])
                if eje == 0:
                    E, N = np.full(2, fijo), t
                else:
                    E, N = t, np.full(2, fijo)
                segs.append((E, N))
        out = []
        for E, N in segs:
            d = self._linea_recortada(E, N) if self.tres else self.trazo(E, N)
            if d:
                out.append(d)
        return " ".join(out)

    def _linea_recortada(self, E, N) -> str:
        """Una recta del suelo en 3D, recortada exactamente al plano cercano y a `lejos` (sigue siendo recta)."""
        u, v, z, yc = self._camara(E, N, np.full(2, self.P[2]))
        t0, t1 = 0.0, 1.0
        L = self.cam.lejos * 0.999
        near = self.near * 1.01
        bx, by, bw, bh = self.box
        m = 0.1 * max(bw, bh)
        A = bw / 2 + m                       # medio ancho de la caja con margen, desde el centro
        top, bot = self.cy - (by - m), self.cy - (by + bh + m)
        F = self.F
        # cada restricción es lineal a lo largo de la recta: g(t) = g0 + (g1 − g0)·t ≥ 0. Además del plano cercano y
        # de `lejos`, la pirámide de la caja: |F·u/z| ≤ A y bot ≤ F·yc/z ≤ top (así no salen coordenadas enormes)
        cons = [z - near, L - v, L - u, L + u, A * z - F * u, A * z + F * u, top * z - F * yc, F * yc - bot * z]
        for g0, g1 in cons:
            if g0 < 0 and g1 < 0:
                return ""
            if g0 < 0:
                t0 = max(t0, g0 / (g0 - g1))
            elif g1 < 0:
                t1 = min(t1, g0 / (g0 - g1))
        if t1 - t0 < 1e-6:
            return ""
        Ec = E[0] + (E[1] - E[0]) * np.array([t0, t1])
        Nc = N[0] + (N[1] - N[0]) * np.array([t0, t1])
        x, y, vis = self.proyectar(Ec, Nc, np.full(2, self.P[2]))
        if not self._dentro(x[:1], y[:1], x[1:], y[1:], 0.05)[0]:
            return ""
        return f"M{x[0]:.1f},{y[0]:.1f} L{x[1]:.1f},{y[1]:.1f}"

    def punto(self, E, N, A=None):
        """(x, y) de un punto o None si queda detrás de la cámara o lejos de la caja."""
        x, y, vis = self.proyectar(np.array([E]), np.array([N]), None if A is None else np.array([A]))
        if not vis[0] or not self._dentro(x, y, x, y, 0.1)[0]:
            return None
        return float(x[0]), float(y[0])


def partir(rec: Recorrido, s: float, largo_atras: float | None = None, largo_adelante: float | None = None):
    """La ruta hecha (hasta s) y la pendiente (desde s), con el punto actual en la unión. `largo_*` recorta a los
    últimos / siguientes metros."""
    E0, N0, A0 = rec.en(s)
    j = int(np.searchsorted(rec.s, s, side="right"))
    lo = 0 if largo_atras is None else int(np.searchsorted(rec.s, s - largo_atras, side="left"))
    hi = len(rec.s) if largo_adelante is None else int(np.searchsorted(rec.s, s + largo_adelante, side="right"))
    hecha = (np.r_[rec.E[lo:j], E0], np.r_[rec.N[lo:j], N0], np.r_[rec.alt[lo:j], A0])
    pendiente = (np.r_[E0, rec.E[j:hi]], np.r_[N0, rec.N[j:hi]], np.r_[A0, rec.alt[j:hi]])
    return hecha, pendiente
