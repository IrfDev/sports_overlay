"""Del SVG del tema a una secuencia de PNG transparentes, un cuadro por instante.

Cada cuadro: se cambian los elementos con `data-tm`, se serializa el SVG y librsvg lo pinta con cairo (ARGB).
Si el SVG de un cuadro es idéntico al anterior, el PNG es un enlace duro al anterior (mismo disco ext4).
Los cuadros sin nada que mostrar enlazan a un único PNG vacío.
"""
from __future__ import annotations

import copy
import hashlib
import math
import multiprocessing as mp
import os
import re
import time
import xml.etree.ElementTree as ET

import numpy as np

from . import mapa
from . import themes as th
from .metrics import FOOT_SPORTS, INSTRUMENTS, ZONE_NAMES
from .sync import ACTIVE, AFTER, BEFORE, NODATA, PAUSED, Samples

for prefix, uri in {"": th.SVG_NS, "xlink": "http://www.w3.org/1999/xlink",
                    "inkscape": "http://www.inkscape.org/namespaces/inkscape",
                    "sodipodi": "http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd"}.items():
    ET.register_namespace(prefix, uri)

STATE_KEY = {ACTIVE: "activo", PAUSED: "pausa", NODATA: "sindatos", AFTER: "fin"}


def _style_set(el: ET.Element, prop: str, value: str | None):
    """Cambia una propiedad dentro de style="…" (Inkscape la escribe ahí) o como atributo."""
    style = el.get("style")
    if style is not None and re.search(rf"(^|;)\s*{prop}\s*:", style):
        parts = [p for p in style.split(";") if p.strip() and not re.match(rf"\s*{prop}\s*:", p)]
        if value is not None:
            parts.append(f"{prop}:{value}")
        el.set("style", ";".join(parts))
    elif value is None:
        el.attrib.pop(prop, None)
    else:
        el.set(prop, value)


def _set_text(el: ET.Element, text: str):
    tspans = [c for c in el if c.tag == f"{{{th.SVG_NS}}}tspan"]
    if tspans:
        _set_text(tspans[0], text)
        for extra in tspans[1:]:
            extra.text = ""
    else:
        el.text = text
        for c in list(el):
            el.remove(c)


def _f(el: ET.Element, name: str, default: float | None = None) -> float | None:
    v = el.get(name)
    try:
        return float(v) if v not in (None, "", "auto") else default
    except ValueError:
        return default


def _arc(cx, cy, r, a0, a1) -> str:
    """Arco de a0 a a1 grados (0 = arriba, sentido horario)."""
    def pt(a):
        rad = math.radians(a)
        return cx + r * math.sin(rad), cy - r * math.cos(rad)
    x0, y0 = pt(a0)
    sweep = 1 if a1 >= a0 else 0
    if abs(a1 - a0) >= 359.95:
        # vuelta completa: un arco de 360° tiene inicio y fin iguales y SVG no lo dibuja; van dos medias vueltas
        xm, ym = pt(a0 + (180 if sweep else -180))
        return (f"M{x0:.1f},{y0:.1f} A{r:.1f},{r:.1f} 0 1 {sweep} {xm:.1f},{ym:.1f} "
                f"A{r:.1f},{r:.1f} 0 1 {sweep} {x0:.1f},{y0:.1f}")
    x1, y1 = pt(a1)
    large = 1 if abs(a1 - a0) > 180 else 0
    return f"M{x0:.1f},{y0:.1f} A{r:.1f},{r:.1f} 0 {large} {sweep} {x1:.1f},{y1:.1f}"


class Widget:
    def __init__(self, theme: th.Theme, iid: str, samples: Samples, svg_text: str | None = None):
        self.theme, self.iid, self.s = theme, iid, samples
        self.ins = INSTRUMENTS[iid]
        if svg_text is None:
            with open(theme.widgets[iid], encoding="utf-8") as f:
                svg_text = f.read()
        text = svg_text
        self.root = ET.fromstring(text)
        self.width, self.height = th.svg_size(self.root)
        self.scale = float(theme.config.get("escala") or 1.0)
        self.bound: list[tuple[ET.Element, list[tuple[str, str]], dict]] = []
        self.states_used: set[str] = set()
        for el in self.root.iter():
            spec = el.get("data-tm")
            if spec is None:
                continue
            binds = th.parse_bindings(spec)
            orig = {"transform": el.get("transform") or "", "y": el.get("y"), "height": el.get("height"),
                    "width": el.get("width")}
            self.bound.append((el, binds, orig))
            for a, arg in binds:
                if a == "estado":
                    self.states_used |= {x.strip() for x in arg.split(",")}
        self.values = samples.values.get(self.ins.key)
        self.zones = theme.config.get("colores_zonas") or th.DEFAULTS["colores_zonas"]
        self._geom_cache: dict = {}
        self._prefix_cache: dict = {}
        self._static_done: set = set()
        self._mapa_seg = None                 # (cámara, recorrido, seguimiento) de los widgets con `mapa:`
        self._mapa_vista: tuple = (None, None)

    # --- límites de escala -----------------------------------------------------------------------------------
    def _limits(self, el) -> tuple[float, float]:
        st = self.s.stats
        auto = {
            "fc": ((st.get("hr_min") or 60) // 10 * 10, (st.get("hr_zones") or [0] * 6)[-1] or st.get("hr_max") or 190),
            "velocidad": (0, math.ceil(((st.get("speed_max") or 10) * 3.6) / 10) * 10),
            "ritmo": (8 * 60, 3 * 60),
            "cadencia": (0, max(120, math.ceil((st.get("cadence_max") or 100) / 10) * 10)),
            "potencia": (0, max(300, math.ceil((st.get("power_max") or 300) / 50) * 50)),
            "pendiente": (-15, 15),
            "altitud": (st.get("altitude_min") or 0, st.get("altitude_max") or 100),
            "distancia": (0, (st.get("distance_total") or 1000) / 1000),
            "tiempo": (0, st.get("timer_total") or 3600),
            "ruta": (0, 1), "mapa": (0, 1), "mapa3d": (0, 1), "hora": (0, 86400), "temperatura": (0, 40),
        }.get(self.iid, (0, 1))
        lo, hi = _f(el, "data-min", auto[0]), _f(el, "data-max", auto[1])
        return lo, hi

    def _scale_el(self):
        """De dónde salen `texto:escala_min/max`: la raíz si trae data-min/max; si no, el primer medidor
        (girar, arco, barra) que los traiga, para que la escala numerada coincida con la aguja o el anillo."""
        if "_scale" not in self.__dict__:
            el = self.root
            if self.root.get("data-min") is None and self.root.get("data-max") is None:
                for cand, binds, _orig in self.bound:
                    if any(a in ("girar", "arco", "barra") for a, _ in binds) and \
                            (cand.get("data-min") is not None or cand.get("data-max") is not None):
                        el = cand
                        break
            self._scale = el
        return self._scale

    def _fraction(self, el, raw) -> float | None:
        if raw is None or not math.isfinite(raw):
            return None
        lo, hi = self._limits(el)
        v = raw * self.ins.scale
        if hi == lo:
            return 0.0
        return float(min(1.0, max(0.0, (v - lo) / (hi - lo))))

    # --- ruta y perfil ------------------------------------------------------------------------------------------
    def _window(self, el):
        act = self.s.activity
        if (el.get("data-ventana") or "actividad") == "clip":
            return float(self.s.times[0]), float(self.s.times[-1])
        return float(act.t[0]), float(act.t[-1])

    def _geometry(self, el, kind: str):
        key = (id(el), kind)
        if key in self._geom_cache:
            return self._geom_cache[key]
        act = self.s.activity
        x0, y0 = _f(el, "data-x", 0.0), _f(el, "data-y", 0.0)
        w, h = _f(el, "data-w", self.width), _f(el, "data-h", self.height)
        t0, t1 = self._window(el)
        sel = (act.t >= t0) & (act.t <= t1)
        if kind == "ruta":
            lat, lon = act.series.get("lat"), act.series.get("lon")
            if lat is None:
                self._geom_cache[key] = None
                return None
            ok = sel & np.isfinite(lat) & np.isfinite(lon)
            la, lo_, tt = lat[ok], lon[ok], act.t[ok]
            if len(la) < 2:
                self._geom_cache[key] = None
                return None
            k = math.cos(math.radians(float(np.mean(la))))
            xs, ys = (lo_ - lo_.min()) * k, (la.max() - la)
            span = max(xs.max(), ys.max(), 1e-9)
            sc = min(w / max(xs.max(), 1e-9), h / max(ys.max(), 1e-9)) if xs.max() > 0 and ys.max() > 0 else min(w, h) / span
            px = x0 + (w - xs.max() * sc) / 2 + xs * sc
            py = y0 + (h - ys.max() * sc) / 2 + ys * sc
            geo = {"t": tt, "x": px, "y": py, "kind": "ruta", "proj": (lo_.min(), la.max(), k, sc,
                                                                         x0 + (w - xs.max() * sc) / 2, y0 + (h - ys.max() * sc) / 2)}
        else:
            alt = act.series.get("altitude")
            dist = act.series.get("distance")
            if alt is None:
                self._geom_cache[key] = None
                return None
            base = dist if dist is not None and np.isfinite(dist).sum() > 10 else act.t
            ok = sel & np.isfinite(alt) & np.isfinite(base)
            a, b, tt = alt[ok], base[ok], act.t[ok]
            if len(a) < 2:
                self._geom_cache[key] = None
                return None
            pad = max(5.0, (a.max() - a.min()) * 0.08)
            amin, amax = a.min() - pad, a.max() + pad
            px = x0 + (b - b.min()) / max(b.max() - b.min(), 1e-9) * w
            py = y0 + h - (a - amin) / max(amax - amin, 1e-9) * h
            geo = {"t": tt, "x": px, "y": py, "kind": "perfil", "base": (b.min(), b.max(), amin, amax, x0, y0, w, h),
                   "dist": dist is not None and np.isfinite(dist).sum() > 10, "bottom": y0 + h}
        # máximo ~1500 puntos para que el SVG siga siendo chico
        step = max(1, len(geo["x"]) // 1500)
        idx = np.arange(0, len(geo["x"]), step)
        if idx[-1] != len(geo["x"]) - 1:
            idx = np.append(idx, len(geo["x"]) - 1)
        geo["pts"] = [f"{geo['x'][i]:.1f},{geo['y'][i]:.1f}" for i in idx]
        geo["pt_t"] = geo["t"][idx]
        self._geom_cache[key] = geo
        return geo

    def _path(self, geo, n: int | None, closed: bool) -> str:
        pts = geo["pts"] if n is None else geo["pts"][:max(n, 0)]
        if len(pts) < 2:
            return ""
        d = "M" + " L".join(pts)
        if closed and geo["kind"] == "perfil":
            first_x = pts[0].split(",")[0]
            last_x = pts[-1].split(",")[0]
            d += f" L{last_x},{geo['bottom']:.1f} L{first_x},{geo['bottom']:.1f} Z"
        return d

    def _position(self, geo, i: int) -> tuple[float, float] | None:
        v = self.s.values
        if geo["kind"] == "ruta":
            la, lo = v.get("lat"), v.get("lon")
            if la is None or not math.isfinite(la[i]) or not math.isfinite(lo[i]):
                return None
            lon0, lat0, k, sc, ox, oy = geo["proj"]
            return ox + (lo[i] - lon0) * k * sc, oy + (lat0 - la[i]) * sc
        alt = v.get("altitude")
        if alt is None or not math.isfinite(alt[i]):
            return None
        bmin, bmax, amin, amax, x0, y0, w, h = geo["base"]
        b = v.get("distance")[i] if geo["dist"] else self._eval_time(i)
        if b is None or not math.isfinite(b):
            return None
        x = x0 + (b - bmin) / max(bmax - bmin, 1e-9) * w
        y = y0 + h - (alt[i] - amin) / max(amax - amin, 1e-9) * h
        return min(max(x, x0), x0 + w), y

    def _eval_time(self, i: int) -> float:
        t = float(self.s.times[i])
        act = self.s.activity
        for a, b in act.active:
            if a <= t <= b:
                return t
        last = act.start
        for a, b in act.active:
            if b < t:
                last = b
        return last

    # --- mapa que sigue (mapa:…) -------------------------------------------------------------------------------
    def _mapa(self):
        if self._mapa_seg is None:
            try:
                cam = mapa.Camara.desde(self.root.get("data-mapa"), self.width, self.height)
                rec = mapa.Recorrido(self.s.activity)
                self._mapa_seg = (cam, rec, mapa.Seguimiento(rec, self.s.activity, self.s.times, cam))
            except ValueError:
                self._mapa_seg = False
        return self._mapa_seg or None

    def _vista_mapa(self, i: int):
        m = self._mapa()
        if m is None or not math.isfinite(m[2].s[i]):
            return None
        if self._mapa_vista[0] != i:
            self._mapa_vista = (i, mapa.Vista(m[0], m[2], i))
        return self._mapa_vista[1]

    def _capa_mapa(self, el, arg: str, orig: dict, v) -> bool:
        """Pinta una capa del mapa en el elemento; False si no hay nada que ver en este cuadro."""
        _cam, rec, _seg = self._mapa_seg
        if arg in ("completa", "hecha", "pendiente"):
            if arg == "completa":
                E, N, A = rec.E, rec.N, rec.alt
            else:
                largo = _f(el, "data-largo")
                hecha, pend = mapa.partir(rec, v.s, largo if arg == "hecha" else None,
                                          largo if arg == "pendiente" else None)
                E, N, A = hecha if arg == "hecha" else pend
            d = v.trazo(E, N, A, _f(el, "data-ancho"))
            if not d:
                return False
            el.set("d", d)
            return True
        if arg == "rejilla":
            d = v.rejilla((0.0, 0.0))
            if not d:
                return False
            el.set("d", d)
            return True
        if arg in ("punto", "inicio", "meta"):
            if arg == "punto":
                pos, rot = (v.cx, v.cy), math.degrees(v.rumbo - v.beta)
            else:
                j = 0 if arg == "inicio" else -1
                pos, rot = v.punto(rec.E[j], rec.N[j], rec.alt[j]), None
                if pos is None:
                    return False
            if el.tag.endswith("circle") or el.tag.endswith("ellipse"):
                el.set("cx", f"{pos[0]:.1f}")
                el.set("cy", f"{pos[1]:.1f}")
            else:
                tr = f"translate({pos[0]:.1f} {pos[1]:.1f})" + (f" rotate({rot:.1f})" if rot is not None else "")
                el.set("transform", f"{orig['transform']} {tr}".strip())
            return True
        if arg == "norte":
            ang = -math.degrees(v.beta)
            cx, cy = _f(el, "data-cx", 0.0), _f(el, "data-cy", 0.0)
            r = _f(el, "data-r")
            if r is None:   # gira todo el elemento alrededor del centro (una aguja, un bisel)
                el.set("transform", f"{orig['transform']} rotate({ang:.1f} {cx:g} {cy:g})".strip())
            else:           # orbita a la distancia r sin girar (una «N» que siempre se lee derecha)
                a = math.radians(ang)
                el.set("transform", f"{orig['transform']} translate({cx + r * math.sin(a):.1f} "
                                    f"{cy - r * math.cos(a):.1f})".strip())
            return True
        return False

    # --- un cuadro ------------------------------------------------------------------------------------------------
    def frame(self, i: int) -> bytes | None:
        """El SVG del cuadro i, o None si el cuadro va vacío."""
        state = int(self.s.state[i])
        if state == BEFORE:
            return None
        skey = STATE_KEY.get(state, "activo")
        raw = float(self.values[i]) if self.values is not None and math.isfinite(self.values[i]) else None
        instant = self.ins.kind == "instantaneo"
        if state in (PAUSED, NODATA, AFTER) and skey not in self.states_used:
            if instant or (state == PAUSED and self.theme.config.get("en_pausa") == "ocultar_todo"):
                return None
            skey = "activo"   # acumulado: se ve congelado como si nada
        if instant and raw is None and skey == "activo" and "sindatos" not in self.states_used:
            return None
        display = self.ins.display(raw)
        ent, dec = (display.split(".", 1) + [""])[:2] if "." in display else (display, "")
        zone_i = None
        hz = self.s.values.get("hr_zone")
        if hz is not None and math.isfinite(hz[i]):
            zone_i = int(hz[i])
        st = self.s.stats
        totals = {"distancia": (st.get("distance_total") or 0) * 0.001, "tiempo": st.get("timer_total"),
                  "altitud": st.get("altitude_max"), "fc": st.get("hr_max"), "velocidad": (st.get("speed_max") or 0) * 3.6}
        unit = self.theme.unit(self.iid)
        if self.iid == "cadencia" and self.s.activity.sport in FOOT_SPORTS and unit.lower() == "rpm":
            unit = "PPM" if unit.isupper() else "ppm"   # a pie son pasos por minuto
        lo, hi = self._limits(self._scale_el())
        fields = {
            "valor": display, "entero": ent, "decimal": ("." + dec) if dec else "",
            "unidad": unit, "etiqueta": self.theme.label(self.iid),
            "escala_min": self.ins.fmt(lo), "escala_max": self.ins.fmt(hi),
            "zona": ZONE_NAMES[zone_i] if zone_i is not None else "",
            "max": self.ins.fmt(totals.get(self.iid)) if self.iid in ("fc", "velocidad", "altitud") and totals.get(self.iid) else "",
            "min": self.ins.fmt(st.get("altitude_min")) if self.iid == "altitud" and st.get("altitude_min") else "",
            "total": self.ins.fmt(totals.get(self.iid)) if self.iid in ("distancia", "tiempo") and totals.get(self.iid) else "",
        }
        for el, binds, orig in self.bound:
            visible = True
            for action, arg in binds:
                if action == "estado":
                    visible = visible and skey in {x.strip() for x in arg.split(",")}
                elif action == "texto":
                    if arg not in fields and arg.startswith("escala_") and arg[7:].isdigit():
                        # texto:escala_50 → el valor a la mitad de la escala (sirve con data-min/max = auto)
                        pct = min(100, int(arg[7:])) / 100
                        fields[arg] = self.ins.fmt(lo + (hi - lo) * pct)
                    _set_text(el, fields.get(arg, ""))
                elif action in ("girar", "arco", "barra", "opacidad"):
                    frac = self._fraction(el, raw)
                    if frac is None:
                        visible = False
                        continue
                    if action == "girar":
                        a0, a1 = _f(el, "data-a0", -120.0), _f(el, "data-a1", 120.0)
                        ang = round(a0 + (a1 - a0) * frac, 1)
                        rot = f"rotate({ang} {el.get('data-cx')} {el.get('data-cy')})"
                        el.set("transform", f"{orig['transform']} {rot}".strip())
                    elif action == "arco":
                        a0, a1 = _f(el, "data-a0", -120.0), _f(el, "data-a1", 120.0)
                        frac = round(frac, 3)
                        if frac <= 0.002:
                            visible = False
                        else:
                            el.set("d", _arc(_f(el, "data-cx"), _f(el, "data-cy"), _f(el, "data-r"), a0, a0 + (a1 - a0) * frac))
                    elif action == "barra":
                        frac = round(frac, 3)
                        if (el.get("data-eje") or "x") == "y":
                            full = _f(el, "data-largo", float(orig["height"] or 0))
                            top = float(orig["y"] or 0)
                            hgt = full * frac
                            el.set("height", f"{hgt:.1f}")
                            el.set("y", f"{top + full - hgt:.1f}")
                        else:
                            full = _f(el, "data-largo", float(orig["width"] or 0))
                            el.set("width", f"{full * frac:.1f}")
                    else:
                        _style_set(el, "opacity", f"{frac:.2f}")
                elif action == "zona":
                    color = self.zones[min(zone_i, len(self.zones) - 1)] if zone_i is not None else None
                    if color:
                        _style_set(el, arg or "fill", color)
                elif action == "mapa":
                    vista = self._vista_mapa(i)
                    if vista is None or not self._capa_mapa(el, arg, orig, vista):
                        visible = False
                elif action in ("ruta", "perfil"):
                    geo = self._geometry(el, action)
                    if geo is None:
                        visible = False
                        continue
                    if arg in ("completa", "completo"):
                        if id(el) not in self._static_done:
                            el.set("d", self._path(geo, None, el.get("data-relleno") == "1"))
                            self._static_done.add(id(el))
                    elif arg in ("hecha", "hecho"):
                        n = int(np.searchsorted(geo["pt_t"], self._eval_time(i), side="right"))
                        key = (id(el), n)
                        d = self._prefix_cache.get(key)
                        if d is None:
                            d = self._path(geo, n, el.get("data-relleno") == "1")
                            self._prefix_cache = {key: d}
                        if d:
                            el.set("d", d)
                        else:
                            visible = False
                    elif arg == "punto":
                        pos = self._position(geo, i)
                        if pos is None:
                            visible = False
                        else:
                            if el.tag.endswith("circle") or el.tag.endswith("ellipse"):
                                el.set("cx", f"{pos[0]:.1f}")
                                el.set("cy", f"{pos[1]:.1f}")
                            else:
                                el.set("transform", f"{orig['transform']} translate({pos[0]:.1f} {pos[1]:.1f})".strip())
            _style_set(el, "display", None if visible else "none")
        return ET.tostring(self.root)

    @property
    def size(self) -> tuple[int, int]:
        return int(round(self.width * self.scale)), int(round(self.height * self.scale))


# --- rasterizar ----------------------------------------------------------------------------------------------------

_LIBS = None


def _libs():
    """librsvg y cairo por ctypes: fry los tiene (`librsvg-2.so.2`, `libcairo.so.2`) pero no `python3-gi-cairo`,
    y así no hace falta instalar nada con sudo."""
    global _LIBS
    if _LIBS is None:
        import ctypes as C

        class Rect(C.Structure):
            _fields_ = [("x", C.c_double), ("y", C.c_double), ("width", C.c_double), ("height", C.c_double)]
        rsvg = C.CDLL("librsvg-2.so.2")
        cairo = C.CDLL("libcairo.so.2")
        gobj = C.CDLL("libgobject-2.0.so.0")
        rsvg.rsvg_handle_new_from_data.restype = C.c_void_p
        rsvg.rsvg_handle_new_from_data.argtypes = [C.c_char_p, C.c_size_t, C.POINTER(C.c_void_p)]
        rsvg.rsvg_handle_set_dpi.argtypes = [C.c_void_p, C.c_double]
        rsvg.rsvg_handle_render_document.restype = C.c_int
        rsvg.rsvg_handle_render_document.argtypes = [C.c_void_p, C.c_void_p, C.POINTER(Rect), C.POINTER(C.c_void_p)]
        cairo.cairo_image_surface_create.restype = C.c_void_p
        cairo.cairo_image_surface_create.argtypes = [C.c_int, C.c_int, C.c_int]
        cairo.cairo_create.restype = C.c_void_p
        cairo.cairo_create.argtypes = [C.c_void_p]
        cairo.cairo_surface_write_to_png.restype = C.c_int
        cairo.cairo_surface_write_to_png.argtypes = [C.c_void_p, C.c_char_p]
        cairo.cairo_destroy.argtypes = [C.c_void_p]
        cairo.cairo_surface_destroy.argtypes = [C.c_void_p]
        gobj.g_object_unref.argtypes = [C.c_void_p]
        _LIBS = (C, Rect, rsvg, cairo, gobj)
    return _LIBS


def rasterize(svg: bytes | None, size: tuple[int, int], vb: tuple[float, float], path: str):
    """Pinta el SVG en un PNG ARGB de `size` píxeles (transparente si `svg` es None)."""
    C, Rect, rsvg, cairo, gobj = _libs()
    w, h = size
    surf = cairo.cairo_image_surface_create(0, w, h)   # CAIRO_FORMAT_ARGB32
    try:
        if svg is not None:
            err = C.c_void_p()
            handle = rsvg.rsvg_handle_new_from_data(svg, len(svg), C.byref(err))
            if not handle:
                raise ValueError("librsvg no pudo leer el SVG")
            try:
                rsvg.rsvg_handle_set_dpi(handle, 96.0)
                cr = cairo.cairo_create(surf)
                try:
                    if not rsvg.rsvg_handle_render_document(handle, cr, C.byref(Rect(0, 0, w, h)), C.byref(err)):
                        raise ValueError("librsvg no pudo pintar el SVG")
                finally:
                    cairo.cairo_destroy(cr)
            finally:
                gobj.g_object_unref(handle)
        if cairo.cairo_surface_write_to_png(surf, path.encode()) != 0:
            raise OSError(f"no se pudo escribir {path}")
    finally:
        cairo.cairo_surface_destroy(surf)
    _ensure_rgba(path)


def _ensure_rgba(path: str):
    """cairo escribe RGB (sin alfa) cuando todos los píxeles son opacos, como un widget que es un bloque lleno.
    Una secuencia que mezcla cuadros RGB y RGBA confunde a los editores que miran el primer cuadro para decidir si
    hay transparencia, así que siempre se deja RGBA."""
    with open(path, "rb") as f:
        head = f.read(26)
    if len(head) == 26 and head[12:16] == b"IHDR" and head[25] != 6:
        from PIL import Image
        with Image.open(path) as img:
            rgba = img.convert("RGBA")
        rgba.save(path, compress_level=6)


def _link_or_copy(src: str, dst: str):
    try:
        if os.path.exists(dst):
            os.remove(dst)
        os.link(src, dst)
    except OSError:
        import shutil
        shutil.copyfile(src, dst)


def render_range(args) -> dict:
    theme_root, theme_id, iid, samples, start, end, out_dir, pattern, blank = args
    theme = th.load(theme_id, theme_root)
    w = Widget(theme, iid, samples)
    size = w.size
    prev_hash, prev_path = None, None
    unique = empty = 0
    for i in range(start, end):
        path = os.path.join(out_dir, pattern % i)
        svg = w.frame(i)
        if svg is None:
            _link_or_copy(blank, path)
            empty += 1
            prev_hash = None
            continue
        h = hashlib.blake2b(svg, digest_size=16).digest()
        if h == prev_hash and prev_path:
            _link_or_copy(prev_path, path)
            continue
        tmp = path + ".tmp.png"
        rasterize(svg, size, (w.width, w.height), tmp)
        os.replace(tmp, path)
        prev_hash, prev_path = h, path
        unique += 1
    return {"unique": unique, "empty": empty, "frames": end - start}


def render_sequence(theme: th.Theme, iid: str, samples: Samples, out_dir: str, pattern: str,
                    workers: int | None = None, progress=None, chunk: int = 600) -> dict:
    """Escribe out_dir/pattern % i para cada cuadro. Devuelve conteos y tiempo."""
    os.makedirs(out_dir, exist_ok=True)
    n = len(samples.times)
    w = Widget(theme, iid, samples)
    blank = os.path.join(os.path.dirname(out_dir.rstrip("/")), f".{iid}-vacio-{w.size[0]}x{w.size[1]}.png")
    if not os.path.exists(blank):
        rasterize(None, w.size, (w.width, w.height), blank)
    ranges = [(a, min(n, a + chunk)) for a in range(0, n, chunk)]
    workers = workers or max(1, (os.cpu_count() or 4) - 4)
    t0 = time.time()
    totals = {"unique": 0, "empty": 0, "frames": 0}
    tasks = [(theme_root_of(theme), theme.id, iid, samples, a, b, out_dir, pattern, blank) for a, b in ranges]
    ctx = mp.get_context("spawn")
    with ctx.Pool(workers) as pool:
        for r in pool.imap_unordered(render_range, tasks):
            for k in totals:
                totals[k] += r[k]
            if progress:
                progress(totals["frames"], n)
    totals["seconds"] = round(time.time() - t0, 1)
    totals["size"] = list(w.size)
    return totals


def theme_root_of(theme: th.Theme) -> str:
    return os.path.dirname(theme.path.rstrip("/"))


def render_still(theme: th.Theme, iid: str, samples: Samples, i: int, path: str):
    w = Widget(theme, iid, samples)
    rasterize(w.frame(i), w.size, (w.width, w.height), path)
