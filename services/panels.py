"""Imported rigid panel surfaces for clip followability.

Each upload is stored once under ``<data>/panels/<sha256>/``: the original
file, its triangulation (``triangles.npy``, panel file coordinates in mm) and
``source.json``. A setup refers to a panel only by digest, so saved revisions,
meshes and decks stay reproducible from the immutable stored triangulation.
"""

import functools
import hashlib
import json
import re
import shutil
import tempfile
from pathlib import Path

from packages.engineering import clip

from . import store

MAX_PANEL = 96 * 1024 * 1024
KINDS = {".stl": "stl", ".step": "step", ".stp": "step"}


def directory(digest):
    if not re.fullmatch(r"[0-9a-f]{64}", digest or ""):
        raise ValueError("Unknown panel surface.")
    return store.root() / "panels" / digest


def summary(digest):
    path = directory(digest) / "source.json"
    if not path.exists():
        raise KeyError("Panel surface not found. Import the panel file again.")
    return json.loads(path.read_text(encoding="utf-8"))


def triangles(digest):
    return _triangles(digest)


@functools.lru_cache(maxsize=4)
def _triangles(digest):
    path = directory(digest) / "triangles.npy"
    if not path.exists():
        raise KeyError("Panel surface not found. Import the panel file again.")
    return clip.load_triangles(path)


def save_upload(filename, stream):
    """Store an uploaded STL/STEP file and return its panel summary."""
    original = filename or ""
    if not original or len(original) > 200 or re.search(r'[\\/:*?"<>|\x00-\x1f]', original):
        raise ValueError("Choose a panel file with a simple filename.")
    kind = KINDS.get(Path(original).suffix.lower())
    if kind is None:
        raise ValueError("Select an STL or STEP panel surface.")
    root = store.root() / "panels"
    root.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="upload-", dir=root))
    try:
        source = work / ("panel" + Path(original).suffix.lower())
        digest = hashlib.sha256()
        with source.open("wb") as output:
            while chunk := stream.read(1024 * 1024):
                if output.tell() + len(chunk) > MAX_PANEL:
                    raise ValueError("Maximum panel file size is 96 MiB.")
                digest.update(chunk)
                output.write(chunk)
        key = digest.hexdigest()
        target = root / key
        if (target / "source.json").exists():
            return {**summary(key), "filename": original}
        data = clip.read_panel(source, kind)
        clip.save_triangles(work / "triangles.npy", data)
        holes = clip.panel_holes(source, kind, data)
        (work / "holes.json").write_text(json.dumps(holes), encoding="utf-8")
        info = {
            "kind": kind,
            "filename": original,
            "digest": key,
            "triangles": int(len(data)),
            "bounds": clip.bounds(data),
            "holes": len(holes),
        }
        (work / "source.json").write_text(json.dumps(info), encoding="utf-8")
        if target.exists():
            shutil.rmtree(target)
        work.rename(target)
        work = None
        return info
    finally:
        if work is not None:
            shutil.rmtree(work, ignore_errors=True)


@functools.lru_cache(maxsize=8)
def holes(digest):
    """Hole features of a stored panel; computed once for panels imported earlier."""
    folder = directory(digest)
    path = folder / "holes.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    info = summary(digest)
    source = next(folder.glob("panel.*"), None)
    if source is None:
        raise KeyError("Panel surface not found. Import the panel file again.")
    found = clip.panel_holes(source, info["kind"], triangles(digest))
    path.write_text(json.dumps(found), encoding="utf-8")
    return found


@functools.lru_cache(maxsize=8)
def preview(digest, size):
    """A coarse whole-panel triangulation for the 3D view (file coordinates)."""
    data = triangles(digest)
    step = max(size, 0.5)
    while True:
        points, faces = clip.simplify(data, step)
        if len(faces) <= 20000 or step > 1e4:
            return points, faces
        step *= 1.6
