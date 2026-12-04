"""Pruebas del motor sin video real: actividad sintética, estados por cuadro, bindings del SVG y un proyecto completo
con un clip de 6 s hecho con ffmpeg. En fry: .venv/bin/python -m unittest discover -s tests -v"""
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from telemetria import config, metrics, muestras, render, sync  # noqa: E402
from telemetria import themes as th  # noqa: E402


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.act = muestras.synthetic_activity()
        self.t0 = self.act.t[0]

    def test_states_follow_timer_and_clock(self):
        times = self.t0 + np.array([-30, 10, 1810, 3700])   # antes, activo, pausa (1800–1920), después
        s = sync.sample(self.act, times, 30.0)
        self.assertEqual(list(s.state), [sync.BEFORE, sync.ACTIVE, sync.PAUSED, sync.AFTER])
        self.assertTrue(np.isnan(s.values["hr"][2]))           # instantáneo en pausa: sin dato
        self.assertAlmostEqual(s.values["timer"][2], 1800, 0)  # el cronómetro se detiene
        self.assertAlmostEqual(s.values["elapsed"][2], 1810, 0)  # el tiempo real no
        self.assertEqual(s.values["distance"][2], s.values["distance"][2])  # acumulado congelado, no nan

    def test_short_pause_does_not_interpolate_between_intervals(self):
        self.act.t = self.t0 + np.array([0., 1., 6., 7.])
        self.act.active = [(self.t0, self.t0 + 2), (self.t0 + 5, self.t0 + 7)]
        self.act.series = {"hr": np.array([90., 91., 150., 151.]), "distance": np.array([0., 1., 2., 3.]),
                           "speed": np.array([2., 2., np.nan, np.nan])}
        sample = sync.sample(self.act, self.t0 + np.array([1., 3., 5.5, 6.]), 30)
        self.assertTrue(np.isnan(sample.values["hr"][2]))
        self.assertEqual(sample.values["hr"][3], 150)
        self.assertEqual(sample.state[3], sync.ACTIVE)
        self.assertEqual(sample.values["distance"][1], 1)
        self.assertEqual(sample.values["elapsed"][1], 3)
        self.assertEqual(sample.values["timer"][1], 2)

    def test_offset_moves_the_data_not_the_frames(self):
        clip = type("C", (), {})()
        clip.start = dt.datetime.fromtimestamp(self.t0 + 100, dt.timezone.utc)
        clip.duration = 10.0
        a = sync.frame_times(clip, 0.0, 30.0)
        b = sync.frame_times(clip, 14.2, 30.0)
        self.assertEqual(len(a), 300)
        self.assertAlmostEqual(b[0] - a[0], 14.2)

    def test_hr_zone_uses_watch_boundaries(self):
        s = sync.sample(self.act, self.t0 + np.array([10.0]), 30.0)
        hr = s.values["hr"][0]
        self.assertEqual(int(s.values["hr_zone"][0]), int(np.searchsorted([118, 140, 154, 167, 181], hr, side="right")))


class ThemeTests(unittest.TestCase):
    def test_bundled_themes_validate(self):
        for t in th.list_themes(config.TEMAS):
            self.assertEqual(th.validate(t), [], t.id)

    def test_validate_accepts_scale_marks_and_rejects_rasters(self):
        tmp = tempfile.mkdtemp()
        try:
            src = th.load("cinema", config.TEMAS)
            dst = os.path.join(tmp, "prueba-validar")
            shutil.copytree(src.path, dst)
            path = os.path.join(dst, "widgets", "velocidad.svg")
            with open(path) as f:
                svg = f.read()
            mark = '<text data-tm="texto:escala_50">50</text>'
            with open(path, "w") as f:
                f.write(svg.replace("</svg>", mark + "</svg>"))
            self.assertEqual(th.validate(th.load("prueba-validar", tmp)), [])
            with open(path, "w") as f:
                f.write(svg.replace("</svg>", '<text data-tm="texto:escala_150">x</text></svg>'))
            self.assertTrue(any("escala_150" in p for p in th.validate(th.load("prueba-validar", tmp))))
            raster = '<image href="data:image/png;base64,iVBORw0KGgo=" width="10" height="10"/>'
            with open(path, "w") as f:
                f.write(svg.replace("</svg>", raster + "</svg>"))
            self.assertTrue(any("<image" in p for p in th.validate(th.load("prueba-validar", tmp))))
            with open(path, "w") as f:
                f.write(svg.replace("</svg>", '<use href="otro.svg#aguja"/></svg>'))
            self.assertTrue(any("otro.svg" in p for p in th.validate(th.load("prueba-validar", tmp))))
        finally:
            shutil.rmtree(tmp)

    def test_opaque_widgets_still_write_rgba(self):
        from PIL import Image
        tmp = tempfile.mkdtemp()
        try:
            path = os.path.join(tmp, "lleno.png")
            svg = b'<svg xmlns="http://www.w3.org/2000/svg" width="40" height="20"><rect width="40" height="20" fill="#e30613"/></svg>'
            render.rasterize(svg, (40, 20), (40, 20), path)
            with Image.open(path) as img:
                self.assertEqual(img.mode, "RGBA")
                self.assertEqual(img.getpixel((5, 5)), (227, 6, 19, 255))
        finally:
            shutil.rmtree(tmp)

    def test_filmcraft_puts_overlay_corners_on_whole_pixels(self):
        from telemetria import filmcraft
        m = {"salida": {"lienzo": {"ancho": 3840, "alto": 2160}, "escala": 1.0}}
        ins = {"ancho": 701, "alto": 331, "posicion": {"x": 0.1719, "y": 0.7083}}   # 660.10, 1529.93
        for W, H in ((3840, 2160), (1920, 1080)):
            (cx, cy), scale = filmcraft.layout(m, ins, W, H)
            k = scale / 100
            left, top = cx - ins["ancho"] * k / 2, cy - ins["alto"] * k / 2
            self.assertAlmostEqual(left, round(left), 6)
            self.assertAlmostEqual(top, round(top), 6)
            self.assertLessEqual(abs(left - 0.1719 * W), 0.5)

    def test_bindings_change_the_svg(self):
        theme = th.load("cinema", config.TEMAS)
        act = muestras.synthetic_activity()
        s = sync.sample(act, act.t[0] + np.array([600.0, 1850.0]), 30.0)
        w = render.Widget(theme, "fc", s)
        svg = w.frame(0).decode()
        self.assertIn(metrics.INSTRUMENTS["fc"].display(s.values["hr"][0]), svg)
        self.assertIsNone(w.frame(1))   # FC en pausa y el widget sin vista de pausa: cuadro vacío
        t = render.Widget(theme, "tiempo", s)
        self.assertIn("PAUSA", t.frame(1).decode())
        self.assertIn("30:00", t.frame(1).decode())   # congelado en el fin del primer tramo

    def test_scale_labels_follow_the_gauge(self):
        theme = th.load("cinema", config.TEMAS)
        act = muestras.synthetic_activity()
        s = sync.sample(act, act.t[0] + np.array([600.0]), 30.0)
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="400" height="200">'
               '<path data-tm="girar:valor" data-min="-20" data-max="20" d="M0,0 L1,1"/>'
               '<text data-tm="texto:escala_min">x</text><text data-tm="texto:escala_50">x</text>'
               '<text data-tm="texto:escala_max">x</text></svg>')
        out = render.Widget(theme, "pendiente", s, svg_text=svg).frame(0).decode()
        self.assertIn(">-20<", out)
        self.assertIn(">0<", out)
        self.assertIn(">+20<", out.replace(">20<", ">+20<"))

    def test_full_circle_arc_is_drawn(self):
        d = render._arc(100, 100, 50, 0, 360)
        self.assertEqual(d.count(" A"), 2)                      # dos medias vueltas
        self.assertNotEqual(render._arc(100, 100, 50, 0, 90).split(" A")[1].split()[-1], "100.0,50.0")

    def test_new_theme_from_another(self):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(os.path.join(config.TEMAS, "cinema"), os.path.join(tmp, "cinema"))
            t = th.create("mi-tema", "cinema", "Mi tema", tmp)
            self.assertEqual((t.name, th.validate(t)), ("Mi tema", []))
            with self.assertRaises(ValueError):
                th.create("Mal Nombre", "cinema", None, tmp)


class RenderTests(unittest.TestCase):
    def test_sequence_dedupes_and_blanks(self):
        theme = th.load("cinema", config.TEMAS)
        act = muestras.synthetic_activity()
        times = act.t[0] + 1790 + np.arange(0, 20, 1 / 5)   # cruza la pausa de las 1800 s
        s = sync.sample(act, times, 5.0)
        with tempfile.TemporaryDirectory() as tmp:
            res = render.render_sequence(theme, "velocidad", s, os.path.join(tmp, "v"), "v_%06d.png", workers=2, chunk=40)
            files = sorted(os.listdir(os.path.join(tmp, "v")))
            self.assertEqual(len(files), len(times))
            self.assertGreater(res["empty"], 0)
            self.assertLess(res["unique"], len(times))
            from PIL import Image
            im = Image.open(os.path.join(tmp, "v", files[0]))
            self.assertEqual((im.mode, im.size), ("RGBA", (700, 330)))


@unittest.skipUnless(shutil.which("ffmpeg"), "sin ffmpeg")
class ProjectTests(unittest.TestCase):
    """Un proyecto de punta a punta con un clip falso de 6 s y la actividad sintética guardada como FIT… no: como
    actividad en memoria, sustituyendo garmin.load y list_activities."""
    def test_project_end_to_end(self):
        from telemetria import garmin, pipeline
        act = muestras.synthetic_activity()
        with tempfile.TemporaryDirectory() as tmp:
            start = dt.datetime.fromtimestamp(act.t[0] + 900, dt.timezone.utc)
            clip = os.path.join(tmp, "videos", "DJI_TEST_0001_D.MP4")
            os.makedirs(os.path.dirname(clip))
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=320x240:rate=30", "-t", "6",
                            "-metadata", f"creation_time={start.isoformat().replace('+00:00', 'Z')}", "-pix_fmt", "yuv420p", clip],
                           check=True)
            old = (config.DATOS, config.SALIDA, config.RAIZ_VIDEOS, garmin.list_activities, garmin.load)
            config.DATOS, config.SALIDA, config.RAIZ_VIDEOS = os.path.join(tmp, "datos"), os.path.join(tmp, "salida"), tmp
            fit = os.path.join(tmp, "source.fit")
            open(fit, "wb").close()
            info = garmin.ActivityInfo(id="muestra", sport="cycling", start_utc=act.info.start_utc, end_utc=act.info.end_utc, fit=fit)
            garmin.list_activities = lambda folder=None: [info]
            garmin.load = lambda path: act
            try:
                slug = pipeline.new_project("Prueba", [clip], "cinema", ["velocidad", "tiempo", "potencia"], offset=0.0)
                self.assertEqual(pipeline.pending_projects(), [slug])
                st = pipeline.process_project(slug, log=lambda m: None)
                self.assertEqual(st["estado"], "listo", st)
                c = st["clips"][0]
                self.assertEqual(c["actividad"], "muestra")
                self.assertEqual(c["instrumentos"], ["velocidad", "tiempo"])   # cinema no dibuja potencia: se omite y lo dice
                self.assertEqual(c["omitidos"], [{"id": "potencia", "motivo": "el tema cinema no tiene ese instrumento"}])
                out = os.path.join(config.SALIDA, slug, "DJI_TEST_0001_D")
                m = json.load(open(os.path.join(out, "manifest.json")))
                self.assertEqual((m["salida"]["cuadros"], m["sincronia"]["desfase_s"]), (179, 0.0))
                self.assertTrue(os.path.exists(os.path.join(out, "vista-previa.mp4")))
                self.assertEqual(pipeline.pending_projects(), [])   # ya está al día
                open(os.path.join(config.DATOS, "proyectos", slug, "borrar"), "w").close()
                pipeline.process_project(slug, log=lambda m: None)
                self.assertFalse(os.path.exists(os.path.join(config.SALIDA, slug)))
                self.assertTrue(os.path.exists(clip))   # el original sigue ahí
            finally:
                config.DATOS, config.SALIDA, config.RAIZ_VIDEOS, garmin.list_activities, garmin.load = old


if __name__ == "__main__":
    unittest.main()
