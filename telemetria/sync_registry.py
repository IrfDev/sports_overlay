"""Registro de alineaciones verificadas por versión de video y FIT."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3

from . import sync


def resolve(folder, clip, activity, fit_path, revisions):
    # La búsqueda usa el original. Un LRF puede pertenecer a otra grabación.
    identity = [sync.SYNC_VERSION, clip.path, clip.start_utc, clip.fps,
                activity.info.id, fit_path, revisions]
    key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    path = Path(folder) / "studio-sync.sqlite"
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=15)) as db:
        db.execute("CREATE TABLE IF NOT EXISTS alignments (key TEXT PRIMARY KEY, result TEXT NOT NULL)")
        row = db.execute("SELECT result FROM alignments WHERE key=?", (key,)).fetchone()
        if row is not None:
            return json.loads(row[0])
        result = sync.estimate_offset(clip, activity, use_proxy=False)
        if (sync.source_revision(clip.path) != revisions["video"] or
                sync.source_revision(fit_path) != revisions["fit"]):
            raise ValueError("El original o el FIT cambió durante la sincronización")
        result["active_intervals"] = activity.active
        with db:
            db.execute("INSERT OR IGNORE INTO alignments VALUES (?,?)", (key, json.dumps(result)))
        return result
