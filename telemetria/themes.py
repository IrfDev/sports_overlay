"""Temas: una carpeta por tema con `tema.json` y un SVG por instrumento en `widgets/`.

El contrato completo (qué atributos `data-tm` entiende el renderer) está en docs/TEMAS.md. Aquí solo se cargan,
se validan y se crean temas nuevos a partir de otro.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

from . import mapa
from .metrics import INSTRUMENTS

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "temas")
SVG_NS = "http://www.w3.org/2000/svg"
ACTIONS = {"texto", "girar", "arco", "barra", "ruta", "perfil", "zona", "estado", "opacidad", "mapa"}
TEXT_FIELDS = {"valor", "entero", "decimal", "unidad", "etiqueta", "zona", "max", "min", "total", "escala_min", "escala_max"}
STATES = {"activo", "pausa", "sindatos", "fin"}
SCALE_MARK = re.compile(r"^escala_(\d{1,3})$")   # texto:escala_25 → el valor al 25 % de la escala del medidor
XLINK = "{http://www.w3.org/1999/xlink}href"


def text_field_ok(arg: str) -> bool:
    m = SCALE_MARK.match(arg)
    return arg in TEXT_FIELDS or bool(m and 0 <= int(m.group(1)) <= 100)
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{1,40}$")

DEFAULTS = {
    "nombre": "", "descripcion": "", "autor": "", "version": 1,
    "lienzo": {"ancho": 3840, "alto": 2160},
    "escala": 1.0,
    "colores_zonas": ["#9aa3ad", "#5ac8fa", "#34c759", "#ffd60a", "#ff9f0a", "#ff375f"],
    "etiquetas": {}, "unidades": {}, "disposicion": {}, "en_pausa": "ocultar",
}


@dataclass
class Theme:
    id: str
    path: str
    config: dict
    widgets: dict[str, str] = field(default_factory=dict)  # instrumento -> ruta del SVG

    @property
    def name(self) -> str:
        return self.config.get("nombre") or self.id

    def label(self, iid: str) -> str:
        return self.config.get("etiquetas", {}).get(iid) or INSTRUMENTS[iid].label

    def unit(self, iid: str) -> str:
        return self.config.get("unidades", {}).get(iid, INSTRUMENTS[iid].unit)

    def placement(self, iid: str) -> dict:
        return self.config.get("disposicion", {}).get(iid) or {}

    def summary(self) -> dict:
        return {"id": self.id, "nombre": self.name, "descripcion": self.config.get("descripcion", ""),
                "autor": self.config.get("autor", ""), "version": self.config.get("version", 1),
                "instrumentos": sorted(self.widgets), "muestra": os.path.exists(os.path.join(self.path, "muestra.png"))}


def load(theme_id: str, root: str = ROOT) -> Theme:
    path = os.path.join(root, theme_id)
    cfg_path = os.path.join(path, "tema.json")
    if not os.path.exists(cfg_path):
        raise FileNotFoundError(f"tema «{theme_id}»: falta {cfg_path}")
    with open(cfg_path) as f:
        cfg = json.load(f)
    merged = json.loads(json.dumps(DEFAULTS))
    for k, v in cfg.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k].update(v)
        else:
            merged[k] = v
    widgets = {}
    wdir = os.path.join(path, "widgets")
    if os.path.isdir(wdir):
        for fn in sorted(os.listdir(wdir)):
            iid, ext = os.path.splitext(fn)
            if ext.lower() == ".svg" and iid in INSTRUMENTS:
                widgets[iid] = os.path.join(wdir, fn)
    return Theme(id=theme_id, path=path, config=merged, widgets=widgets)


def list_themes(root: str = ROOT) -> list[Theme]:
    out = []
    if not os.path.isdir(root):
        return out
    for d in sorted(os.listdir(root)):
        if os.path.exists(os.path.join(root, d, "tema.json")):
            try:
                out.append(load(d, root))
            except (ValueError, OSError):
                continue
    return out


def parse_bindings(value: str) -> list[tuple[str, str]]:
    out = []
    for part in (value or "").split(";"):
        part = part.strip()
        if not part:
            continue
        action, _, arg = part.partition(":")
        out.append((action.strip(), arg.strip()))
    return out


def svg_size(root: ET.Element) -> tuple[float, float]:
    def num(s):
        m = re.match(r"^\s*([\d.]+)\s*(px)?\s*$", s or "")
        return float(m.group(1)) if m else None
    w, h = num(root.get("width")), num(root.get("height"))
    if (w is None or h is None) and root.get("viewBox"):
        parts = [float(x) for x in re.split(r"[\s,]+", root.get("viewBox").strip())]
        w, h = w or parts[2], h or parts[3]
    if not w or not h:
        raise ValueError("el SVG necesita width/height en px o un viewBox")
    return w, h


def validate(theme: Theme) -> list[str]:
    """Problemas que impedirían renderizar. Lista vacía = el tema está bien."""
    problems = []
    if not SLUG.match(theme.id):
        problems.append(f"id «{theme.id}»: usa minúsculas, números y guiones")
    zones = theme.config.get("colores_zonas") or []
    if len(zones) < 6:
        problems.append("colores_zonas necesita 6 colores (Z0–Z5)")
    if not theme.widgets:
        problems.append("no hay widgets/<instrumento>.svg")
    for iid, path in theme.widgets.items():
        try:
            root = ET.parse(path).getroot()
        except ET.ParseError as e:
            problems.append(f"{iid}.svg no es XML válido: {e}")
            continue
        try:
            svg_size(root)
        except ValueError as e:
            problems.append(f"{iid}.svg: {e}")
        problems += [f"{iid}.svg: {p}" for p in mapa.problemas(root.get("data-mapa"))]
        n = 0
        for el in root.iter():
            # los PNG salen del dibujo vectorial: nada de imágenes incrustadas ni archivos de fuera
            tag = el.tag.rsplit("}", 1)[-1]
            href = el.get("href") or el.get(XLINK) or ""
            if tag == "image":
                problems.append(f"{iid}.svg: trae una imagen (<image> id={el.get('id')}); los PNG tienen que salir "
                                "del dibujo vectorial del SVG")
            elif href and not href.startswith("#"):
                problems.append(f"{iid}.svg: <{tag}> apunta a «{href[:60]}»; solo se admiten referencias internas (#id)")
            spec = el.get("data-tm")
            if spec is None:
                continue
            for action, arg in parse_bindings(spec):
                n += 1
                if action not in ACTIONS:
                    problems.append(f"{iid}.svg: acción desconocida «{action}» en id={el.get('id')}")
                elif action == "texto" and not text_field_ok(arg):
                    problems.append(f"{iid}.svg: texto:{arg} no existe (usa {', '.join(sorted(TEXT_FIELDS))} "
                                    "o escala_0…escala_100)")
                elif action == "estado" and not set(a.strip() for a in arg.split(",")) <= STATES:
                    problems.append(f"{iid}.svg: estado:{arg} no existe (usa {', '.join(sorted(STATES))})")
                elif action in ("girar", "arco") and (el.get("data-cx") is None or el.get("data-cy") is None):
                    problems.append(f"{iid}.svg: {action} en id={el.get('id')} necesita data-cx y data-cy")
                elif action == "arco" and el.get("data-r") is None:
                    problems.append(f"{iid}.svg: arco en id={el.get('id')} necesita data-r")
                elif action == "mapa" and arg not in mapa.CAPAS:
                    problems.append(f"{iid}.svg: mapa:{arg} no existe (usa {', '.join(sorted(mapa.CAPAS))})")
                elif action == "mapa" and arg == "norte" and (el.get("data-cx") is None or el.get("data-cy") is None):
                    problems.append(f"{iid}.svg: mapa:norte en id={el.get('id')} necesita data-cx y data-cy")
                elif action in ("ruta", "perfil") and arg not in ("completa", "completo", "hecha", "hecho", "punto"):
                    problems.append(f"{iid}.svg: {action}:{arg} no existe (completa/hecha/punto)")
        if n == 0:
            problems.append(f"{iid}.svg no tiene ningún data-tm: no cambiaría con los datos")
    return problems


def create(new_id: str, base_id: str, name: str | None = None, root: str = ROOT) -> Theme:
    if not SLUG.match(new_id):
        raise ValueError("el id del tema va en minúsculas, números y guiones")
    dst = os.path.join(root, new_id)
    if os.path.exists(dst):
        raise FileExistsError(f"ya existe el tema «{new_id}»")
    src = os.path.join(root, base_id)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("muestra*.png"))
    with open(os.path.join(dst, "tema.json")) as f:
        cfg = json.load(f)
    cfg["nombre"] = name or new_id.replace("-", " ").title()
    cfg["descripcion"] = f"Basado en {base_id}. " + cfg.get("descripcion", "")
    cfg["version"] = 1
    with open(os.path.join(dst, "tema.json"), "w") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return load(new_id, root)
