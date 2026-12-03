"""Rutas de fry. Todas se pueden cambiar con variables de entorno (las pruebas usan carpetas temporales)."""
import os

HOME = os.path.expanduser("~")
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Datos compartidos con el tablero (montados en su pod): catálogo, proyectos y su estado. Sin videos.
DATOS = os.environ.get("TELEMETRIA_DATOS", os.path.join(REPO, "datos"))
# Secuencias PNG, manifiestos y vistas previas: donde Resolve y el escritorio de fry las ven.
SALIDA = os.environ.get("TELEMETRIA_SALIDA", os.path.join(HOME, "Videos", "Telemetria"))
# Dónde buscar clips (solo lectura). G: está en ro salvo durante una copia.
VIDEOS = [p for p in os.environ.get("TELEMETRIA_VIDEOS", "/mnt/fotos/Videos Osmo Action 5 pro").split(":") if p]
# Raíz que se quita para guardar rutas relativas en los proyectos (el tablero monta /mnt/fotos como /fotos).
RAIZ_VIDEOS = os.environ.get("TELEMETRIA_RAIZ", "/mnt/fotos")
GARMIN = os.environ.get("TELEMETRIA_GARMIN", os.path.join(HOME, "garmin-data", "joined"))
TEMAS = os.environ.get("TELEMETRIA_TEMAS", os.path.join(REPO, "temas"))
ZONA_HORARIA = os.environ.get("TELEMETRIA_TZ", "America/Mexico_City")
WORKERS = int(os.environ.get("TELEMETRIA_WORKERS", max(1, (os.cpu_count() or 4) - 4)))
ANCHO_VISTA_PREVIA = 960   # igual que el LRF de la Osmo


def rel_video(path: str) -> str:
    root = RAIZ_VIDEOS.rstrip("/") + "/"
    return path[len(root):] if path.startswith(root) else path


def abs_video(rel: str) -> str:
    return rel if rel.startswith("/") else os.path.join(RAIZ_VIDEOS, rel)
