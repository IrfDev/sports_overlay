"""Mapas que siguen (`mapa`, `mapa3d`): cámara 2D y 3D, rumbo, recortes y que los temas los pinten.
En fry: .venv/bin/python -m unittest tests.test_mapas -v"""
import datetime as dt
import math
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from telemetria import config, garmin, mapa, muestras, render, sync  # noqa: E402
from telemetria import themes as th  # noqa: E402

OVRLEY = ["cumbre", "lavanda", "glaciar", "lima", "taller"]
SERIE = ["pista", "aurora", "papel", "transmision", "hilo"]   # gen_serie.py, 2026-12-04


def recta_al_este(metros=2000.0, vel=4.0):
    """Una actividad inventada que va en línea recta hacia el este a `vel` m/s."""
    t0 = dt.datetime(2026, 11, 1, 14, 0, tzinfo=dt.timezone.utc).timestamp()
    n = int(metros / vel)
    t = t0 + np.arange(n, dtype=float)
    lat0, lon0 = 20.0, -100.0
    E = np.arange(n) * vel
    lon = lon0 + np.degrees(E / (mapa.R_TIERRA * math.cos(math.radians(lat0))))
    lat = np.full(n, lat0)
    series = {"lat": lat, "lon": lon, "distance": E.copy(), "speed": np.full(n, vel), "altitude": np.full(n, 1500.0)}
    info = garmin.ActivityInfo(id="recta", sport="running", start_utc="", end_utc="", fit="")
    return garmin.Activity(info=info, t=t, series=series, active=[(t[0], t[-1])], laps=[t[0]], sport="running",
                           hr_zones=[], totals={"total_distance": float(E[-1])})


class CamaraTests(unittest.TestCase):
    def test_config_parse_and_problems(self):
        cam = mapa.Camara.desde("vista:3d; metros:150; inclinacion:35; caja:10 20 400 300", 600, 400)
        self.assertEqual((cam.vista, cam.metros, cam.inclinacion, cam.caja), ("3d", 150.0, 35.0, (10, 20, 400, 300)))
        self.assertEqual(cam.ancla, 0.7)                    # en 3D el punto va abajo del centro
        self.assertEqual(mapa.problemas("vista:sigue; metros:300"), [])
        self.assertTrue(mapa.problemas("vista:lado"))
        self.assertTrue(mapa.problemas("metros:-5"))
        self.assertTrue(mapa.problemas("caja:1 2 3"))
        self.assertTrue(mapa.problemas("zoom:3"))

    def _vista(self, spec, k=None):
        act = recta_al_este()
        times = act.t[100:200].copy()
        cam = mapa.Camara.desde(spec, 600, 600)
        rec = mapa.Recorrido(act)
        seg = mapa.Seguimiento(rec, act, times, cam)
        return mapa.Vista(cam, seg, 50 if k is None else k), rec

    def test_heading_up_puts_the_road_ahead_above(self):
        v, _ = self._vista("vista:sigue; metros:300")
        self.assertAlmostEqual(math.degrees(v.rumbo) % 360, 90.0, delta=1.0)   # hacia el este
        x, y, _ = v.proyectar(np.array([v.P[0] + 100]), np.array([v.P[1]]))
        self.assertAlmostEqual(x[0], 300.0, delta=1.0)           # 100 m adelante: misma x…
        self.assertAlmostEqual(y[0], 300.0 - 100, delta=1.0)     # …y arriba (k = 300 px / 300 m)

    def test_north_up_keeps_east_to_the_right(self):
        v, _ = self._vista("vista:norte; metros:300")
        x, y, _ = v.proyectar(np.array([v.P[0] + 100]), np.array([v.P[1]]))
        self.assertAlmostEqual(x[0], 400.0, delta=1.0)
        self.assertAlmostEqual(y[0], 300.0, delta=1.0)

    def test_3d_anchor_perspective_and_culling(self):
        v, _ = self._vista("vista:3d; metros:120; inclinacion:30; ancla:0.75")
        x, y, vis = v.proyectar(np.array([v.P[0], v.P[0] + 100, v.P[0] + 400, v.P[0] - 2000]),
                                np.array([v.P[1]] * 4), np.full(4, v.P[2]))
        self.assertAlmostEqual(x[0], 300.0, delta=0.5)
        self.assertAlmostEqual(y[0], 450.0, delta=0.5)           # el punto queda en el ancla
        self.assertTrue(y[2] < y[1] < y[0])                     # lo de adelante sube hacia el horizonte…
        self.assertTrue((y[1] - y[2]) < (y[0] - y[1]) * 3)      # …y se comprime
        self.assertFalse(vis[3])                                # 2 km atrás: detrás de la cámara
        # una cinta de 6 m se ve más angosta a lo lejos
        d = v.trazo(np.array([v.P[0] + 10, v.P[0] + 11, v.P[0] + 300, v.P[0] + 301]),
                    np.full(4, v.P[1]), np.full(4, v.P[2]), ancho=6)
        self.assertTrue(d.startswith("M") and d.endswith("Z"))

    def test_grid_lines_are_clipped_to_finite_coordinates(self):
        for spec in ("vista:sigue; metros:300", "vista:3d; metros:120; inclinacion:25"):
            v, _ = self._vista(spec)
            d = v.rejilla((0.0, 0.0))
            self.assertTrue(d, spec)
            nums = [float(c) for c in d.replace("M", " ").replace("L", " ").replace(",", " ").split()]
            self.assertTrue(all(math.isfinite(n) and abs(n) < 20 * 600 for n in nums), spec)

    def test_split_meets_at_the_current_point(self):
        v, rec = self._vista("vista:sigue")
        hecha, pend = mapa.partir(rec, v.s)
        self.assertAlmostEqual(hecha[0][-1], pend[0][0])
        self.assertAlmostEqual(hecha[1][-1], pend[1][0])
        self.assertAlmostEqual(hecha[0][-1], v.P[0], delta=1e-6)
        corto, _ = mapa.partir(rec, v.s, largo_atras=50)
        self.assertLessEqual(corto[0][-1] - corto[0][0], 52)

    def test_heading_is_smooth_through_a_u_turn(self):
        act = recta_al_este(800)
        # ida y vuelta: la segunda mitad regresa por el mismo camino
        n = len(act.t)
        half = n // 2
        lon = act.series["lon"].copy()
        lon[half:] = lon[half - 1::-1][: n - half]
        act.series["lon"] = lon
        times = np.arange(act.t[0], act.t[-1], 1 / 30)
        cam = mapa.Camara.desde("vista:sigue; metros:280", 600, 600)
        seg = mapa.Seguimiento(mapa.Recorrido(act), act, times, cam)
        paso = np.degrees(np.abs(np.diff(seg.rumbo)))
        self.assertLess(paso.max(), 4.0)                        # nunca más de 4° de un cuadro al siguiente
        self.assertAlmostEqual(math.degrees(seg.rumbo[-1] - seg.rumbo[0]) % 360, 180.0, delta=5.0)


class TemaMapaTests(unittest.TestCase):
    def test_series_themes_are_complete(self):
        """Los cinco temas de gen_serie traen los 14 instrumentos y validan."""
        from telemetria.metrics import INSTRUMENTS
        for tid in SERIE:
            theme = th.load(tid, config.TEMAS)
            self.assertEqual(th.validate(theme), [], tid)
            self.assertEqual(set(theme.widgets), set(INSTRUMENTS), tid)

    def test_ovrley_themes_draw_both_maps(self):
        from PIL import Image
        act = muestras.synthetic_activity()
        t = act.t[0] + np.arange(0, 60, 1 / 30) + 900
        s = sync.sample(act, t, 30.0)
        with tempfile.TemporaryDirectory() as tmp:
            for tid in OVRLEY + SERIE:
                theme = th.load(tid, config.TEMAS)
                self.assertEqual(th.validate(theme), [], tid)
                for iid in ("mapa", "mapa3d"):
                    self.assertIn(iid, theme.widgets, f"{tid} sin {iid}")
                    w = render.Widget(theme, iid, s)
                    svg = w.frame(len(t) // 2).decode()
                    self.assertIn('data-tm="mapa:pendiente"', svg)
                    self.assertNotIn('data-tm="mapa:pendiente" d=""', svg)
                    p = os.path.join(tmp, f"{tid}-{iid}.png")
                    render.render_still(theme, iid, s, len(t) // 2, p)
                    a = np.asarray(Image.open(p))[..., 3]
                    self.assertGreater((a > 0).mean(), 0.2, f"{tid}/{iid} casi vacío")

    def test_map_freezes_in_pause_and_is_empty_before(self):
        act = muestras.synthetic_activity()
        a, b = act.active[0][1], act.active[1][0]               # la pausa de 2 min
        t = np.array([act.t[0] - 20, a - 5, a + 30, a + 60])
        s = sync.sample(act, t, 30.0)
        theme = th.load("cumbre", config.TEMAS)
        w = render.Widget(theme, "mapa", s)
        self.assertIsNone(w.frame(0))
        f2, f3 = w.frame(2), w.frame(3)
        self.assertEqual(f2, f3)                                # en pausa no se mueve


if __name__ == "__main__":
    unittest.main()
