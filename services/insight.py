"""Compact figures of a published result: what an engineer reads off the result page.

Everything here is read from the immutable result files. Nothing is interpolated,
extrapolated or averaged into the stored evidence.
"""

import json
import math
from collections import defaultdict

from . import store
from .progress_reached import reached

VECTOR = {"U1": 0, "U2": 1, "U3": 2}


def index(jid, generation=None):
    """The result index of a run, its folder and its generation number."""
    job = store.job(jid)
    if job["mode"] in ("IMPORT", "MESH", "DECK"):
        raise store.Conflict("This job is not a simulation run, so it has no results.")
    if not job["result"]["available"]:
        raise store.Conflict(
            f"No result is available yet: solver {job['solver']}, extraction {job['extraction']}."
        )
    base, pinned = store.result_generation_dir(jid, generation)
    root = base or store.job_dir(jid)
    return job, json.loads((root / "results.json").read_text(encoding="utf-8")), root, pinned


def frame(data, root, number):
    """One stored frame. Negative numbers count from the end."""
    frames = data.get("frames") or []
    if not frames:
        raise ValueError("This result has no field frames, only history.")
    number = len(frames) + number if number < 0 else number
    if not 0 <= number < len(frames):
        raise ValueError(f"Choose a frame from 0 to {len(frames) - 1}.")
    entry = frames[number]
    return number, entry, json.loads((root / entry["file"]).read_text(encoding="utf-8"))


def _field(stored, key):
    """A stored field by its Abaqus name; contact fields carry a surface suffix."""
    return [value for name, value in (stored.get("fields") or {}).items()
            if name.split()[0].upper() == key.upper()]


def field_names(stored):
    names = []
    if stored.get("displacements"):
        wide = max((len(row) for rows in stored["displacements"].values() for row in rows[:1]), default=0)
        names += ["Umag", "U1", "U2"] + (["U3"] if wide > 3 else [])
    for name, value in (stored.get("fields") or {}).items():
        key = name.split()[0]
        labels = [str(c) for c in value.get("components") or []]
        names += [key] if len(labels) < 2 else labels
    return list(dict.fromkeys(names))


def samples(stored, name):
    """``(instance, label, value, nodal)`` of every stored sample of one field."""
    wanted = name.strip().upper()
    if wanted in ("UMAG", "U") or wanted in VECTOR:
        for instance, rows in (stored.get("displacements") or {}).items():
            for label, *u in rows:
                if wanted in VECTOR:
                    if VECTOR[wanted] < len(u):
                        yield instance, label, u[VECTOR[wanted]], True
                else:
                    yield instance, label, math.hypot(*u), True
        return
    sources = _field(stored, wanted)
    component = None
    if not sources:
        for value in (stored.get("fields") or {}).values():
            labels = [str(c).upper() for c in value.get("components") or []]
            if wanted in labels and len(labels) > 1:
                sources, component = [*sources, value], labels.index(wanted)
    for source in sources:
        for row in source.get("values") or []:
            data = row.get("data") or []
            if component is None:
                value = data[0] if len(data) == 1 else math.hypot(*data) if data else None
            else:
                value = data[component] if component < len(data) else None
            nodal = row.get("position") == "NODAL"
            label = row.get("node") if nodal else row.get("element")
            if value is not None and label is not None:
                yield row["instance"], label, float(value), nodal


def unit(name):
    name = name.upper()
    if name.startswith("U"):
        return "mm"
    if name.startswith(("LE", "E", "PE")):
        return ""
    if name.startswith(("RF", "CNORMF", "CFORCE", "CSHEARF")):
        return "N"
    return "MPa"


def values(stored, name):
    """One number per node, or the mean of the integration points per element, for a picture."""
    groups, nodal = defaultdict(list), True
    for instance, label, value, at_node in samples(stored, name):
        groups[(instance, label)].append(value)
        nodal = at_node
    if not groups:
        raise ValueError(f"{name} is not stored in this frame. Available: {', '.join(field_names(stored))}.")
    return {"nodal": nodal, "values": {key: sum(v) / len(v) for key, v in groups.items()}}


def places(data):
    """Undeformed position of every node and of every element's middle."""
    nodes, elements = {}, {}
    for instance in data["instances"]:
        here = {n: xyz for n, *xyz in instance["nodes"]}
        for n, xyz in here.items():
            nodes[(instance["name"], n)] = xyz
        for element in instance["elements"]:
            corners = [here[n] for n in element["connectivity"] if n in here]
            if corners:
                elements[(instance["name"], element["label"])] = [sum(c) / len(corners) for c in zip(*corners)]
    return nodes, elements


def peaks(jid, name, number=-1, count=5, part=""):
    """Where one field is largest in one frame. ``part`` limits it to one instance, such as WS-1."""
    job, data, root, generation = index(jid)
    number, entry, stored = frame(data, root, number)
    best = {}
    total = 0
    for instance, label, value, nodal in samples(stored, name):
        if part and instance.upper() != part.upper():
            continue
        total += 1
        key = (instance, label, nodal)
        if key not in best or abs(value) > abs(best[key]):
            best[key] = value
    if not best and part and part.upper() not in {i["name"].upper() for i in data["instances"]}:
        raise ValueError("Choose a part: " + ", ".join(i["name"] for i in data["instances"]) + ".")
    if not best:
        raise ValueError(f"{name} is not stored in this frame. Available: {', '.join(field_names(stored))}.")
    nodes, elements = places(data)
    ranked = sorted(best.items(), key=lambda item: -abs(item[1]))[:count]
    return {
        "run": str(jid), "generation": generation, "execution": data.get("mode"), "field": name, "unit": unit(name),
        "parts": [i["name"] for i in data["instances"]], "frame": number, "step": entry.get("step"), "time_s": entry.get("total_time", entry.get("time")),
        "samples": total, "minimum": min(best.values()), "maximum": max(best.values()),
        "largest": [{
            "instance": instance, "node" if nodal else "element": label, "value": value,
            "undeformed_xyz_mm": [round(v, 4) for v in (nodes if nodal else elements).get((instance, label), [])],
        } for (instance, label, nodal), value in ranked],
        "note": "Stored sample values without averaging. A single peak at a corner or contact edge depends on the mesh.",
        "available_fields": field_names(stored),
    }


def thin(rows, limit, keep=()):
    """At most ``limit`` rows, always with the first and the last, plus the rows in ``keep``."""
    if len(rows) <= limit:
        return rows
    chosen = {round(i * (len(rows) - 1) / (limit - 1)) for i in range(limit)}
    chosen.update(i for i, row in enumerate(rows) if any(row is other for other in keep))
    return [rows[i] for i in sorted(chosen)]


def figures(jid, points=40):
    """Force, displacement and stress figures of a run, with its solver and extraction states."""
    job, data, root, generation = index(jid)
    history = data.get("history") or []
    steps = {}
    for row in history:
        force = row.get("force")
        if force is None or not math.isfinite(force):
            continue
        steps.setdefault(row.get("step") or "", []).append(row)
    table, peaks = [], []
    for name, rows in steps.items():
        peak = max(rows, key=lambda r: abs(r["force"]))
        peaks.append(peak)
        table.append({
            "step": name, "role": rows[0].get("role"),
            "peak_force": peak["force"], "at_displacement_mm": peak.get("displacement"), "at_time_s": peak.get("time"),
            "final_force": rows[-1]["force"], "final_displacement_mm": rows[-1].get("displacement"),
            "final_time_s": rows[-1].get("time"),
        })
    recorded = data.get("display") or {}
    ranges = recorded.get("ranges") or {}
    names = {"magnitude": "largest_displacement_mm", "mises": "largest_mises_MPa", "pressure": "largest_door_pressure_kPa",
             "CNormf": "largest_contact_normal_force_N"}
    frames = data.get("frames") or []
    result = {
        "run": str(jid), "name": job["name"], "model": job["project_name"], "generation": generation,
        "execution": data.get("mode"), "notice": data.get("notice"), "analysis": data.get("analysis_mode"),
        "solver": job["solver"], "extraction": job["extraction"], "availability": data.get("availability", "complete"),
        "failure_reason": data.get("failure_reason") or "",
        "force_unit": data.get("force_unit"), "force_basis": data.get("force_basis"),
        "thickness_mm": data.get("thickness_mm", data.get("thickness")), "reporting_width_mm": data.get("reporting_width_mm"),
        "forces": table,
        "run_wide_maxima": {names[k]: v for k, v in ranges.items() if k in names},
        "frames": len(frames),
        "last_time_s": (frames[-1].get("total_time", frames[-1].get("time")) if frames else None),
        "unavailable": data.get("unavailable") or [],
        "skipped_frames": len(data.get("skipped_frames") or []),
        # Per planned step: finished, stopped (with the share and stroke reached) or not started.
        "progress": reached(data),
        "force_curve": {
            "columns": ["time_s", "step", "displacement_mm", "force"],
            "rows": [[r.get("time"), r.get("step"), r.get("displacement"), r["force"]]
                     for r in thin([r for rows in steps.values() for r in rows], points, peaks)],
        },
        "note": "A completed run shows that Abaqus solved the model. It does not show mesh convergence or agreement with a test.",
    }
    for kind in ("welt", "otr"):
        block = data.get(kind)
        if block and block.get("measurements"):
            last = block["measurements"][-1]
            result[kind] = {**{k: v for k, v in block.items() if k != "measurements"},
                            "last_time_s": last.get("time"), "stations": len(last.get("rows") or []),
                            "last_rows": thin(last.get("rows") or [], 15)}
    if data.get("clip"):
        result["clip"] = {k: v for k, v in data["clip"].items() if not isinstance(v, (list, dict)) or k == "clips"}
    return result


def mesh_report(jid):
    """Element counts, size and shape of a completed mesh."""
    job = store.job(jid)
    if job["mode"] != "MESH" or job["status"] != "Completed":
        raise store.Conflict(f"This mesh is not ready: {job['status']}. {job['diagnostic']}")
    data = json.loads((store.job_dir(jid) / "mesh.json").read_text(encoding="utf-8"))
    parts = defaultdict(lambda: defaultdict(int))
    for element in data["elements"]:
        parts[element.get("component") or ""][element["type"]] += 1
    quality = (data.get("meshing") or {}).get("quality") or {}
    return {
        "mesh_job": str(jid), "nodes": len(data["nodes"]), "elements": len(data["elements"]),
        "types": data.get("counts") or {}, "by_part": {k: dict(v) for k, v in parts.items()},
        "quality": {**{k: v for k, v in quality.items() if k != "review_elements"},
                    "review_elements": (quality.get("review_elements") or [])[:10]} if quality else None,
        "fixed_nodes": (job["fixture"] or {}).get("count", 0), "fixture_hash": (job["fixture"] or {}).get("hash", ""),
    }
