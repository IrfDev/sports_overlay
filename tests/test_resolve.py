"""El script de Resolve contra un Resolve simulado.

En fry el simulador es estricto: cada método que llama el script tiene que existir en la referencia oficial de la API
de Resolve 21.2.1 (/opt/resolve/Developer/Scripting/DaVinciResolveScript.pyi), y cada clave de SetProperties en su
TimelineItemProperties. Sin Resolve instalado se prueba solo la lógica.

    .venv/bin/python -m unittest tests.test_resolve -v
"""
import ast
import importlib.util
import json
import os
import shutil
import tempfile
import unittest

PYI = "/opt/resolve/Developer/Scripting/DaVinciResolveScript.pyi"
SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "resolve", "Telemetria - importar.py")


def _api():
    if not os.path.exists(PYI):
        return None, None
    tree = ast.parse(open(PYI).read())
    methods, typed = {}, {}
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            names = {f.name for f in node.body if isinstance(f, ast.FunctionDef)}
            names |= {a.target.id for a in node.body if isinstance(a, ast.AnnAssign) and isinstance(a.target, ast.Name)}
            methods[node.name] = names
            typed[node.name] = {a.target.id for a in node.body if isinstance(a, ast.AnnAssign)
                                and isinstance(a.target, ast.Name)}
    return methods, typed


API, TYPED = _api()
CALLS = []


class Strict:
    API_CLASS = ""

    def __getattribute__(self, name):
        if name[:1].isupper() and not name.isupper():
            cls = object.__getattribute__(self, "API_CLASS")
            CALLS.append(f"{cls}.{name}")
            if API is not None and name not in API.get(cls, set()):
                raise AssertionError(f"{cls}.{name} no existe en la API de Resolve 21.2.1")
        return object.__getattribute__(self, name)


class MPI(Strict):
    API_CLASS = "MediaPoolItem"

    def __init__(self, path, fps):
        self.props = {"File Path": path, "FPS": fps}
        self.set_calls = []

    def GetClipProperty(self, key=None):
        return self.props.get(key, "")

    def SetClipProperty(self, key, value):
        self.set_calls.append((key, value))
        self.props[key] = value
        return True

    def GetName(self):
        return os.path.basename(self.props["File Path"])


class TItem(Strict):
    API_CLASS = "TimelineItem"

    def __init__(self, mpi, record, duration, src_start, src_end, frames_inclusive=True):
        self.mpi, self.record, self.duration = mpi, record, duration
        self.src_start, self.src_end = src_start, src_end
        self.props = {}

    def GetMediaPoolItem(self):
        return self.mpi

    def GetName(self):
        return self.mpi.GetName() if self.mpi else "?"

    def GetStart(self, subframePrecision=False):
        return self.record

    def GetDuration(self, subframePrecision=False):
        return self.duration

    def GetSourceStartFrame(self):
        return self.src_start

    def GetSourceEndFrame(self):
        return self.src_end

    def GetSourceStartTime(self):
        return 0.0

    def SetEnd(self, frame):
        self.duration = frame - self.record
        return True

    def SetProperties(self, props):
        if TYPED is not None:
            bad = set(props) - TYPED.get("TimelineItemProperties", set())
            if bad:
                return False
        self.props.update(props)
        return True


class Timeline(Strict):
    API_CLASS = "Timeline"

    def __init__(self, name, w=3840, h=2160, fps=29.97, start=108000):
        self.name, self.w, self.h, self.fps, self.start = name, w, h, fps, start
        self.tracks = [[]]
        self.names = {}

    def GetName(self):
        return self.name

    def GetSettings(self):
        return {"useCustomSettings": "1", "timelineFrameRate": self.fps, "timelineResolutionWidth": str(self.w),
                "timelineResolutionHeight": str(self.h)}

    def GetTrackCount(self, track_type):
        return len(self.tracks) if track_type == "video" else 0

    def GetItemListInTrack(self, track_type, index):
        return self.tracks[index - 1]

    def AddTrack(self, track_type, subTrackType=None):
        self.tracks.append([])
        return True

    def SetTrackName(self, track_type, index, name):
        self.names[index] = name
        return True

    def GetStartFrame(self):
        return self.start


class Folder(Strict):
    API_CLASS = "Folder"

    def __init__(self, name):
        self.name, self.subs = name, []

    def GetName(self):
        return self.name

    def GetSubFolderList(self):
        return self.subs


class MediaPool(Strict):
    API_CLASS = "MediaPool"

    def __init__(self, project, project_fps="25", inclusive_end=True):
        self.project, self.project_fps, self.inclusive = project, project_fps, inclusive_end
        self.root = Folder("Master")
        self.current = self.root
        self.appended = []
        self.imported = []

    def GetRootFolder(self):
        return self.root

    def AddSubFolder(self, parent, name):
        f = Folder(name)
        parent.subs.append(f)
        return f

    def SetCurrentFolder(self, f):
        self.current = f
        return True

    def ImportMedia(self, items):
        out = []
        for it in items:
            if isinstance(it, dict):
                out.append(MPI(it["FilePath"], self.project_fps))
            else:
                out.append(MPI(it, "119.88"))
        self.imported += out
        return out

    def AppendToTimeline(self, infos):
        tl = self.project.timeline
        out = []
        for info in infos:
            n = info["endFrame"] - info["startFrame"] + (1 if self.inclusive else 0)
            ti = TItem(info["mediaPoolItem"], info["recordFrame"], n, info["startFrame"], info["startFrame"] + n)
            tl.tracks[info.get("trackIndex", 1) - 1].append(ti)
            self.appended.append(dict(info, _item=ti))
            out.append(ti)
        return out

    def CreateEmptyTimeline(self, name):
        self.project.timeline = Timeline(name)
        self.project.timelines.append(self.project.timeline)
        return self.project.timeline


class Project(Strict):
    API_CLASS = "Project"

    def __init__(self, timeline=None, **kw):
        self.timeline = timeline
        self.timelines = [timeline] if timeline else []
        self.pool = MediaPool(self, **kw)

    def GetName(self):
        return "Prueba"

    def GetMediaPool(self):
        return self.pool

    def GetCurrentTimeline(self):
        return self.timeline

    def SetCurrentTimeline(self, tl):
        self.timeline = tl
        return True

    def GetSettings(self):
        return {"timelineFrameRate": 25.0, "timelineResolutionWidth": "1920", "timelineResolutionHeight": "1080"}


class PM(Strict):
    API_CLASS = "ProjectManager"

    def __init__(self, project):
        self.project = project

    def GetCurrentProject(self):
        return self.project


class Resolve(Strict):
    API_CLASS = "Resolve"
    SCALE_CROP = 1

    def __init__(self, project):
        self.pm = PM(project)

    def GetProjectManager(self):
        return self.pm

    def GetProductName(self):
        return "DaVinci Resolve"

    def GetVersionString(self):
        return "21.2.1 (simulado)"


CLIP = "DJI_20261121131033_0016_D.MP4"


def write_manifest(root):
    d = os.path.join(root, "bici", "DJI_20261121131033_0016_D")
    os.makedirs(d)
    m = {"version": 3, "proyecto": "bici", "nombre_proyecto": "Bici", "generado": "2026-12-03T05:00:00+00:00",
         "clip": {"nombre": CLIP, "ruta": "Videos/" + CLIP, "duracion_s": 1184.766917, "fps": "120000/1001",
                  "ancho": 3840, "alto": 2880},
         "salida": {"fps": "30000/1001", "cuadros": 35507, "primer_cuadro": 0,
                    "lienzo": {"ancho": 3840, "alto": 2160}, "escala": 1.0},
         "instrumentos": [
             {"id": "velocidad", "etiqueta": "VELOCIDAD", "carpeta": "velocidad",
              "patron": "DJI_20261121131033_0016_D-velocidad_%06d.png", "ancho": 700, "alto": 330, "cuadros": 35507,
              "posicion": {"x": 0.035, "y": 0.76}},
             {"id": "tiempo", "etiqueta": "TIEMPO", "carpeta": "tiempo",
              "patron": "DJI_20261121131033_0016_D-tiempo_%06d.png", "ancho": 520, "alto": 200, "cuadros": 35507,
              "posicion": {"x": 0.035, "y": 0.05}}]}
    with open(os.path.join(d, "manifest.json"), "w") as f:
        json.dump(m, f)
    return m


def load_script(root, raiz):
    os.environ["TELEMETRIA_SIN_MAIN"] = "1"
    os.environ["TELEMETRIA_SALIDA"] = root
    os.environ["TELEMETRIA_RAIZ"] = raiz
    spec = importlib.util.spec_from_file_location("telemetria_resolve", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ResolveScriptTests(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.raiz = tempfile.mkdtemp()
        write_manifest(self.root)
        self.mod = load_script(self.root, self.raiz)
        CALLS.clear()

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)
        shutil.rmtree(self.raiz, ignore_errors=True)

    def edit(self, inclusive=True):
        tl = Timeline("Edición")
        clip = MPI("/mnt/fotos/Videos/" + CLIP, "119.88")
        other = MPI("/mnt/fotos/Videos/OTRO.MP4", "29.97")
        # (registro, duración en cuadros del timeline, inicio en el clip en cuadros a 119.88)
        tl.tracks[0] += [TItem(other, 108000, 300, 0, 300),
                         TItem(clip, 108300, 1199, 23976, 23976 + 4796),       # 200 s del clip, 40 s
                         TItem(clip, 109650, 600, 83916, 83916 + 2400),        # 700 s del clip, 20 s
                         TItem(clip, 110400, 300, 1000, 1000 + 2400)]          # a 2×: se omite
        project = Project(tl, inclusive_end=inclusive)
        self.mod.resolve = Resolve(project)
        return project, tl

    def test_places_each_instrument_on_its_track_aligned_to_each_cut(self):
        project, tl = self.edit()
        report = self.mod.main()
        self.assertEqual(report["errores"], [], report.get("traza"))
        self.assertEqual(tl.GetTrackCount("video"), 3)
        self.assertEqual(sorted(tl.names.values()), ["Telemetría · Tiempo", "Telemetría · Velocidad"])
        vel = [a for a in project.pool.appended if "velocidad" in a["mediaPoolItem"].props["File Path"]]
        self.assertEqual([(a["startFrame"], a["endFrame"], a["recordFrame"]) for a in vel],
                         [(5994, 7192, 108300), (20979, 21578, 109650)])
        self.assertTrue(all(a["mediaType"] == 1 for a in vel))
        self.assertEqual(len({a["trackIndex"] for a in vel}), 1)       # los dos cortes comparten pista
        ti = vel[0]["_item"]
        self.assertEqual(ti.props["Pan"], -1436)      # esquina en (134, 1642): píxel entero
        self.assertEqual(ti.props["Tilt"], -727)
        self.assertEqual(ti.props["ZoomX"], 1.0)
        self.assertEqual(ti.props["Scaling"], 1)
        self.assertEqual(ti.GetDuration(), 1199)
        self.assertTrue(any("2.00×" in o for o in report["omitidos"]))
        # la secuencia PNG entró a 25 (proyecto) y el script la pasa a 29.97
        seq = [m for m in project.pool.imported if "velocidad" in m.props["File Path"]][0]
        self.assertIn(("FPS", "29.97"), seq.set_calls)
        with open(os.path.join(self.root, "resolve-informe.json")) as f:
            saved = json.load(f)
        self.assertEqual(len(saved["colocados"]), 4)
        self.assertEqual(len(saved["cortes"]), 3)

    def test_fixes_length_when_end_frame_is_exclusive(self):
        project, tl = self.edit(inclusive=False)
        report = self.mod.main()
        self.assertEqual(report["errores"], [])
        for a in project.pool.appended:
            self.assertEqual(a["_item"].GetDuration(), {108300: 1199, 109650: 600}[a["recordFrame"]])
        self.assertTrue(all(c.get("ajuste_final") for c in report["colocados"]))

    def test_overlapping_cuts_get_a_second_lane(self):
        tl = Timeline("Encimados")
        clip = MPI("/mnt/fotos/Videos/" + CLIP, "119.88")
        tl.tracks[0].append(TItem(clip, 108000, 600, 0, 2400))
        tl.tracks.append([TItem(clip, 108300, 600, 12000, 14400)])      # V2, encima del primero
        project = Project(tl)
        self.mod.resolve = Resolve(project)
        report = self.mod.main()
        self.assertEqual(report["errores"], [])
        self.assertEqual(tl.GetTrackCount("video"), 2 + 4)
        self.assertIn("Telemetría · Velocidad 2", tl.names.values())

    def test_without_matching_timeline_builds_one_per_clip(self):
        os.makedirs(os.path.join(self.raiz, "Videos"))
        open(os.path.join(self.raiz, "Videos", CLIP), "w").close()
        project = Project(None)
        self.mod.resolve = Resolve(project)
        report = self.mod.main()
        self.assertEqual(report["errores"], [], report.get("traza"))
        self.assertEqual([t["nombre"] for t in report["timelines"]], ["DJI_20261121131033_0016_D · telemetría"])
        tl = project.timeline
        self.assertEqual(len(tl.tracks[0]), 1)                          # el original en V1
        self.assertEqual(tl.GetTrackCount("video"), 3)
        vel = [a for a in project.pool.appended if "velocidad" in a["mediaPoolItem"].props["File Path"]][0]
        self.assertEqual((vel["startFrame"], vel["recordFrame"]), (0, 108000))
        self.assertEqual(vel["_item"].GetDuration(), 35507)

    def test_layout_scales_with_timeline_width(self):
        with open(os.path.join(self.root, "bici", "DJI_20261121131033_0016_D", "manifest.json")) as f:
            m = json.load(f)
        lay = self.mod.layout(m, m["instrumentos"][0], 1920, 1080)
        self.assertEqual(lay["ZoomX"], 0.5)
        self.assertEqual((lay["Pan"], lay["Tilt"]), (-718, -363.5))   # esquina en (67, 821)

    @unittest.skipIf(API is None, "sin la referencia de la API de Resolve")
    def test_only_documented_api_is_used(self):
        self.edit()
        self.mod.main()
        os.makedirs(os.path.join(self.raiz, "Videos"))
        open(os.path.join(self.raiz, "Videos", CLIP), "w").close()
        self.mod.resolve = Resolve(Project(None))
        self.mod.main()
        used = sorted(set(CALLS))
        self.assertTrue(all(c.split(".")[1] in API[c.split(".")[0]] for c in used), used)
        print("\n  API usada:", ", ".join(used))


if __name__ == "__main__":
    unittest.main()
