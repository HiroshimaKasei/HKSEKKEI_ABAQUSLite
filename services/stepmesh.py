"""STEP parts meshed for Abaqus as orphan meshes.

Each import lives in ``<data>/stepmesh/<id>/``: the original file, a short
description, the last mesh request and its results. Meshing runs in its own
process, so a crash inside the CAD kernel never stops the application.
"""

import json
import re
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path
from threading import Lock

import psutil

from packages.engineering.stepmesh import MAX_ELEMENTS

from . import store

ROOT = Path(__file__).resolve().parents[1]
MAX_STEP = 96 * 1024 * 1024
INSPECT_TIMEOUT = 600
_start = Lock()
_children = {}  # Meshing processes started by this server, for their exit codes.


def _root():
    return store.root() / "stepmesh"


def _folder(part):
    folder = _root() / str(part)
    if not (folder / "part.json").exists():
        raise KeyError("This STEP part is no longer stored. Import it again.")
    return folder


def _json(path):
    for _ in range(5):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except (PermissionError, json.JSONDecodeError):
            time.sleep(0.02)  # Windows may briefly lock a file that is being replaced.
    return None


def _write(path, data):
    temporary = path.with_suffix(".new")
    temporary.write_text(json.dumps(data), encoding="utf-8")
    temporary.replace(path)


def _launch(folder, task):
    with (folder / "process.log").open("wb") as log:
        return subprocess.Popen(
            [sys.executable, "-m", "packages.engineering.stepmesh", str(folder), task],
            cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )


def _process(folder):
    """The live meshing process of this part, checked against PID reuse."""
    record = _json(folder / "process.json")
    if not record:
        return None
    try:
        process = psutil.Process(record["pid"])
        if abs(process.create_time() - record["created"]) < 2 and process.status() != psutil.STATUS_ZOMBIE:
            return process
    except psutil.Error:
        pass
    return None


def _status(folder):
    status = _json(folder / "status.json") or {"state": "ready", "phase": ""}
    if status["state"] == "running" and _process(folder) is None:
        # The process may have finished between the two reads.
        status = _json(folder / "status.json") or status
        if status["state"] == "running":
            child = _children.get(folder.name)
            code = child.poll() if child else None
            status = {"state": "failed", "phase": "", "code": "stepmesh.stopped",
                      "detail": "" if code is None else f"Exit code {code}"}
    return status


def _meshing(folder):
    """Whether work is going on. A finished process may take a moment to close."""
    process = _process(folder)
    if process is None:
        return False
    if _status(folder)["state"] == "running":
        return True
    try:
        process.wait(timeout=10)
    except psutil.TimeoutExpired:
        return True
    except psutil.Error:
        pass
    return False


def read(part):
    folder = _folder(part)
    status = _status(folder)
    done = status["state"] == "completed"
    return {
        **_json(folder / "part.json"),
        "geometry": _json(folder / "geometry.json"),
        "request": _json(folder / "request.json"),
        "status": status,
        "result": _json(folder / "result.json") if done else None,
        "inp_bytes": (folder / "part.inp").stat().st_size if done and (folder / "part.inp").exists() else None,
    }


def listing():
    rows = []
    for path in _root().glob("*/part.json"):
        info = _json(path)
        if info:
            rows.append({**info, "state": _status(path.parent)["state"]})
    return sorted(rows, key=lambda row: -row["created"])[:50]


def save_upload(filename, stream):
    original = filename or ""
    if not original or len(original) > 200 or re.search(r'[\\/:*?"<>|\x00-\x1f]', original):
        raise ValueError("Choose a STEP file with a simple filename.")
    suffix = Path(original).suffix.lower()
    if suffix not in (".step", ".stp"):
        raise ValueError("Select a STEP file (.stp or .step).")
    part = str(uuid.uuid4())
    folder = _root() / part
    folder.mkdir(parents=True)
    keep = False
    try:
        with (folder / ("source" + suffix)).open("wb") as output:
            while chunk := stream.read(1024 * 1024):
                if output.tell() + len(chunk) > MAX_STEP:
                    raise ValueError("Maximum STEP file size is 96 MiB.")
                output.write(chunk)
        process = _launch(folder, "inspect")
        try:
            process.wait(INSPECT_TIMEOUT)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
            raise ValueError("Reading this STEP file took too long.") from None
        if _json(folder / "geometry.json") is None:
            status = _json(folder / "status.json") or {}
            raise ValueError(status.get("detail") or "This STEP file could not be read.")
        _write(folder / "part.json", {"id": part, "filename": original, "created": time.time()})
        keep = True
        return read(part)
    finally:
        if not keep:
            shutil.rmtree(folder, ignore_errors=True)


def start(part, size, shortest, element):
    folder = _folder(part)
    if shortest > size:
        raise ValueError("The smallest edge must not be longer than the element size.")
    bounds = _json(folder / "geometry.json")["bounds"]
    if size > max(b - a for a, b in zip(*bounds)):
        raise ValueError("The element size is larger than the part.")
    volume = _json(folder / "geometry.json")["volume"]
    if element.startswith("C3D") and volume and 8 * volume / size ** 3 > MAX_ELEMENTS:
        raise ValueError("This size gives more than 3,000,000 elements. Use a larger element size.")
    with _start:
        for other in _root().glob("*/process.json"):
            if _meshing(other.parent):
                raise store.Conflict("Another part is being meshed. Wait for it or cancel it.")
        for name in ("result.json", "part.inp", "part.inp.tmp", "skin.npz", "error.log"):
            (folder / name).unlink(missing_ok=True)
        title = Path(_json(folder / "part.json")["filename"]).stem
        _write(folder / "request.json", {"size": size, "shortest": shortest, "element": element, "title": title})
        _write(folder / "status.json", {"state": "running", "phase": "surface"})
        process = _children[folder.name] = _launch(folder, "mesh")
        try:
            created = psutil.Process(process.pid).create_time()
        except psutil.Error:
            created = 0
        _write(folder / "process.json", {"pid": process.pid, "created": created})
    return read(part)


def cancel(part):
    folder = _folder(part)
    process = _process(folder)
    if process and _status(folder)["state"] == "running":
        # A virtual-environment launcher keeps the real interpreter as its child.
        family = [*process.children(recursive=True), process]
        for item in family:
            try:
                item.kill()
            except psutil.Error:
                pass
        psutil.wait_procs(family, timeout=10)
        _write(folder / "status.json", {"state": "cancelled", "phase": ""})
    return read(part)


def delete(part):
    folder = _folder(part)
    if _meshing(folder):
        raise store.Conflict("This part is being meshed. Cancel it first.")
    shutil.rmtree(folder)
    _children.pop(folder.name, None)
    return {"deleted": str(part)}


def surface(part, cad):
    import numpy as np

    folder = _folder(part)
    path = folder / ("cad.npz" if cad else "skin.npz")
    if not path.exists():
        raise KeyError("There is no picture of this part.")
    names = [item["name"] for item in (_json(folder / "result.json") or {}).get("parts", [])]
    with np.load(path) as data:
        count = sum(1 for key in data if key.startswith("p"))
        return {"bodies": [
            {
                "name": "CAD" if cad else names[i - 1] if i <= len(names) else f"PART-{i}",
                "points": np.round(data[f"p{i}"].astype(float), 4).tolist(),
                "faces": data[f"t{i}"].tolist(),
            }
            for i in range(1, count + 1)
        ]}


def input_file(part):
    folder = _folder(part)
    if _status(folder)["state"] != "completed" or not (folder / "part.inp").exists():
        raise KeyError("This part has no finished mesh.")
    request = _json(folder / "request.json")
    stem = Path(_json(folder / "part.json")["filename"]).stem
    return folder / "part.inp", f"{stem}_{request['element']}_{request['size']:g}mm.inp"
