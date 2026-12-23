"""Run with 'abaqus python extract_odb.py' in the run directory. No application packages."""

from hashlib import sha256
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys

if __package__:
    from . import door_pressure
    from .interchange import (
        STAGING,
        Rows,
        align_histories,
        canonical_step,
        dumps,
        finish,
        frame_display,
        frame_entry,
        frame_text,
        mises_from_components,
        reset_staging,
        result_header,
    )
else:
    import door_pressure
    from interchange import (
        STAGING,
        Rows,
        align_histories,
        canonical_step,
        dumps,
        finish,
        frame_display,
        frame_entry,
        frame_text,
        mises_from_components,
        reset_staging,
        result_header,
    )


def _data(value):
    raw = value.dataDouble if str(value.precision) == "DOUBLE_PRECISION" else value.data
    return [float(x) for x in raw] if hasattr(raw, "__len__") else [float(raw)]


def _coordinates(values, dimension):
    xyz = [float(x) for x in values]
    if dimension == "2D" and len(xyz) == 2:
        xyz.append(0.0)  # Out-of-plane kinematics in this plane-stress template.
    if len(xyz) != 3:
        raise ValueError("Unrecognized nodal coordinate or displacement dimension.")
    return xyz


def _sample_key(value):
    """Identity of one field sample, used to align the Mises invariant with S."""
    section = getattr(value, "sectionPoint", None)
    return (
        value.instance.name if value.instance is not None else None,
        str(value.position),
        getattr(value, "elementLabel", None),
        getattr(value, "nodeLabel", None),
        getattr(value, "integrationPoint", None),
        section.number if section is not None else None,
    )


def _mises_invariant(field):
    """The ODB's own invariant when this Abaqus runtime provides it."""
    try:
        from abaqusConstants import MISES

        scalar = field.getScalarField(invariant=MISES)
    except Exception:
        return {}
    try:
        return {_sample_key(value): _data(value)[0] for value in scalar.values}
    except Exception:
        return {}


def _finite(values):
    """True only when every component is a finite number (measured zero counts)."""
    try:
        return bool(values) and all(math.isfinite(float(value)) for value in values)
    except (TypeError, ValueError):
        return False


def _same_rows(first, second):
    """Whether two blocks describe the same samples in the same order."""
    def labels(block, name):
        found = getattr(block, name, None)
        return None if found is None else [int(x) for x in found]

    def identity(block):
        section = block.sectionPoint
        return (block.instance.name if block.instance is not None else None, str(block.position),
                section.number if section is not None else None,
                *(labels(block, name) for name in ("nodeLabels", "elementLabels", "integrationPoints")))

    return len(first) == len(second) and all(identity(a) == identity(b) for a, b in zip(first, second))


def _mises_agrees(labels, blocks, invariant):
    """Whether Abaqus' own Mises blocks belong to these stress blocks."""
    names = [str(label).upper() for label in labels]
    for stress, mises in zip(blocks, invariant):
        data = stress.data.astype("float64")

        def part(name):
            return data[:, names.index(name)] if name in names else 0.0

        s11, s22, s33 = part("S11"), part("S22"), part("S33")
        shear = part("S12") ** 2 + part("S13") ** 2 + part("S23") ** 2
        own = (0.5 * ((s11 - s22) ** 2 + (s22 - s33) ** 2 + (s33 - s11) ** 2) + 3.0 * shear) ** 0.5
        # Single precision, so a sample is compared with the size of its own stresses.
        limit = 1e-4 * abs(data).max(axis=1) + 1e-30
        if not (abs(own - mises.data[:, 0]) <= limit).all():
            return False
    return True


def _block_rows(blocks):
    """Samples of whole ODB blocks as text, exactly as the value-by-value reader stores them.

    Returns ``None`` for anything out of the ordinary, which is then read value by value:
    double precision, local axes, other positions and numbers that are not finite.
    """
    texts, peaks = [], []
    for block in blocks:
        position = str(block.position)
        data = block.data
        if (str(data.dtype) != "float32" or block.localCoordSystem is not None
                or position not in ("NODAL", "INTEGRATION_POINT", "ELEMENT_NODAL")):
            return None
        if block.instance is None or not len(data):
            continue
        high = abs(data).max(axis=0).tolist()
        if not all(math.isfinite(x) for x in high):
            return None
        if peaks and len(peaks) != len(high):
            return None
        peaks = [max(a, b) for a, b in zip(peaks, high)] if peaks else high
        start = '{"instance":' + dumps(block.instance.name) + ',"position":' + dumps(position) + ',"data":['
        columns = []
        if position != "INTEGRATION_POINT":
            columns.append((',"node":', block.nodeLabels))
        if position != "NODAL":
            columns.append((',"element":', block.elementLabels))
        if position == "INTEGRATION_POINT":
            columns.append((',"integration_point":', block.integrationPoints))
        end = "}" if block.sectionPoint is None else ',"section_point":' + dumps(block.sectionPoint.number) + "}"
        ends = [""] * len(data)
        for name, labels in columns:
            ends = [text + name + str(int(label)) for text, label in zip(ends, labels)]
            if len(labels) != len(data):
                return None
        rows = dumps(data.tolist())[2:-2].split("],[")
        texts.extend([start + row + "]" + tail + end for row, tail in zip(rows, ends)])
    return Rows(texts, peaks)


def _block_displacement(field, dimension):
    """instance -> [[label, x, y, z], ...] of a nodal U field, or None as in ``_block_rows``."""
    found = {}
    for block in field.bulkDataBlocks:
        data = block.data
        if (str(data.dtype) != "float32" or str(block.position) != "NODAL"
                or block.localCoordSystem is not None):
            return None
        if block.instance is None or not len(data):
            continue
        if not all(math.isfinite(x) for x in abs(data).max(axis=0).tolist()):
            return None
        width = len(data[0])
        if width != 3 and not (dimension == "2D" and width == 2):
            return None
        plane = [0.0] if width == 2 else []
        found.setdefault(block.instance.name, []).extend(
            [int(label), *row, *plane] for label, row in zip(block.nodeLabels, data.tolist())
        )
    return found


def _read_blocks(field, key, dimension):
    """(displacement, rows, Mises rows) of one field, or None when it needs the slow reader.

    Abaqus hands over a whole block of values in the time it takes to fetch a few
    single ones, which is where most of the time after a solve used to go.
    """
    try:
        if key == "U":
            shifts = _block_displacement(field, dimension)
            return None if shifts is None else (shifts, None, None)
        blocks = list(field.bulkDataBlocks)
        rows = _block_rows(blocks)
        if rows is None or key != "S":
            return None if rows is None else ({}, rows, None)
        from abaqusConstants import MISES

        # Abaqus frees a computed field, and the memory of its blocks with it, as soon as
        # nothing refers to it: ``scalar`` must live until its values are converted.
        scalar = field.getScalarField(invariant=MISES)
        invariant = list(scalar.bulkDataBlocks)
        mises = None
        if _same_rows(blocks, invariant) and _mises_agrees(list(field.componentLabels), blocks, invariant):
            mises = _block_rows(invariant)
        del scalar
        return None if mises is None else ({}, rows, mises)
    except Exception:  # noqa: BLE001 - the value-by-value reader names what is wrong.
        return None


def _fields(frame, requested, dimension, problems=None):
    displacement, fields, seen = {}, {}, set()
    produced = set()
    problems = problems if problems is not None else {}
    for name in frame.fieldOutputs.keys():
        key = name.split()[0]
        if key not in requested:
            continue
        try:
            field = frame.fieldOutputs[name]
            raw = {
                "components": list(field.componentLabels),
                "type": str(field.type),
                "averaging": "as_stored",
                "values": [],
            }
        except Exception as error:  # noqa: BLE001 - one channel must not hide others
            problems[key] = f"unreadable field: {type(error).__name__}: {error}"
            continue
        blocks = _read_blocks(field, key, dimension)
        if blocks is not None:
            shifts, rows, mises = blocks
            for instance, found in shifts.items():
                displacement.setdefault(instance, []).extend(found)
            if rows:
                fields[name] = {**raw, "values": rows}
            if mises:
                fields["Mises"] = {"components": ["Mises"], "type": "SCALAR", "averaging": "as_stored",
                                   "values": mises}
            if shifts or rows:
                produced.add(key)
            continue
        try:
            invariant = _mises_invariant(field) if key == "S" else {}
            values = list(field.values)
        except Exception as error:  # noqa: BLE001 - optional channel is independent
            problems[key] = f"unreadable field values: {type(error).__name__}: {error}"
            continue
        mises_values = []
        for value in values:
            try:
                instance = value.instance
                if instance is None:
                    continue
                position = str(value.position)
                data = _data(value)
                if not _finite(data):
                    # A non-finite record is not a measurement; leave it out and
                    # let the channel stay unavailable instead of plotting NaN.
                    problems[key] = "non_finite_sample"
                    continue
                if key == "U" and position == "NODAL":
                    displacement.setdefault(instance.name, []).append(
                        [value.nodeLabel, *_coordinates(data, dimension)]
                    )
                    produced.add(key)
                else:
                    entry = {"instance": instance.name, "position": position, "data": data}
                    if position in ("NODAL", "ELEMENT_NODAL"):
                        entry["node"] = value.nodeLabel
                    if position != "NODAL":
                        entry["element"] = value.elementLabel
                    if position == "INTEGRATION_POINT":
                        entry["integration_point"] = value.integrationPoint
                    section = getattr(value, "sectionPoint", None)
                    if section is not None:
                        entry["section_point"] = section.number
                    orientation = (
                        value.localCoordSystemDouble
                        if str(value.precision) == "DOUBLE_PRECISION"
                        else value.localCoordSystem
                    )
                    if orientation is not None:
                        entry["local_axes"] = [[float(x) for x in axis] for axis in orientation]
                    raw["values"].append(entry)
                    produced.add(key)
                    if key == "S":
                        # Prefer the solver's own invariant; fall back to a
                        # component-label-aware plane/3D calculation. The sample
                        # identity (instance, element, IP, section point) is kept.
                        mises = invariant.get(_sample_key(value))
                        if mises is None:
                            mises = mises_from_components(field.componentLabels, data)
                        if mises is not None and math.isfinite(float(mises)):
                            sample = {
                                "instance": instance.name,
                                "position": position,
                                "data": [float(mises)],
                            }
                            if position in ("NODAL", "ELEMENT_NODAL"):
                                sample["node"] = value.nodeLabel
                            if position != "NODAL":
                                sample["element"] = value.elementLabel
                            if position == "INTEGRATION_POINT":
                                sample["integration_point"] = value.integrationPoint
                            if section is not None:
                                sample["section_point"] = section.number
                            mises_values.append(sample)
            except Exception as error:  # noqa: BLE001 - skip one bad sample only
                problems[key] = f"unreadable sample: {type(error).__name__}: {error}"
                continue
        if raw["values"]:
            fields[name] = raw
        if mises_values:
            fields["Mises"] = {
                "components": ["Mises"],
                "type": "SCALAR",
                "averaging": "as_stored",
                "values": mises_values,
            }
    seen.update(produced)
    return displacement, fields, seen


def _field_keys(fields, variables):
    wanted = {name.upper() for name in variables}
    return [name for name in fields if name.split()[0].upper() in wanted]


def _contact_samples(fields, name, scalar=False, transform=False):
    """instance -> node label -> list of observations, NODAL only.

    ``CPRESS`` is a stored scalar; the ODB exposes it through a one-element data
    array, so it is unwrapped here. ``CNORMF`` keeps its signed components. A
    vector stored in a local coordinate system is rotated into the assembly
    frame before it reaches the arrow direction.
    """
    samples = {}
    for value in fields[name].get("values") or []:
        if value.get("position") != "NODAL":
            continue
        instance = value.get("instance")
        label = value.get("node")
        if instance is None or label is None:
            continue
        data = value.get("data") or []
        axes = value.get("local_axes")
        if transform and axes and data:
            rows = [[float(item) for item in row] for row in axes]
            width = min(len(data), len(rows))
            columns = min(len(data), len(rows[0]) if rows else 0)
            if width and columns:
                data = [
                    sum(float(data[row]) * rows[row][column] for row in range(width))
                    for column in range(columns)
                ]
        observation = data[0] if scalar and data else data
        samples.setdefault(instance, {}).setdefault(label, []).append(observation)
    return samples


def _coverage(samples):
    return {name: sum(len(nodes) for nodes in by_instance.values()) for name, by_instance in samples.items()}


def _select_domain(keys, samples):
    """Pick one contact domain deterministically and report the alternatives.

    A general-contact aggregate (``General_Contact_Faces``) is the total on the
    mapped door and is preferred when it carries samples. Named-pair keys are
    never combined with it: a different contact domain is a different identity.
    """
    if not keys:
        return None
    coverage = _coverage({name: samples[name] for name in keys})
    preferred = next((name for name in keys if "General_Contact_Faces" in name), None)
    if preferred is not None and coverage.get(preferred):
        return preferred
    return max(keys, key=lambda name: (coverage.get(name, 0), name))


def _door_frame(fields, displacement, door):
    if not door or not door.get("enabled"):
        return None
    profiles = door.get("profiles") or []
    pressure_keys = _field_keys(fields, ("CPRESS",))
    force_keys = _field_keys(fields, ("CNORMF", "CFORCE"))
    pressure_samples = {
        name: _contact_samples(fields, name, scalar=True) for name in pressure_keys
    }
    force_samples = {
        name: _contact_samples(fields, name, transform=True) for name in force_keys
    }
    pressure_domain = _select_domain(pressure_keys, pressure_samples)
    force_domain = _select_domain(force_keys, force_samples)
    pressure_coverage = _coverage(pressure_samples)
    force_coverage = _coverage(force_samples)
    frame = {
        "profiles": {},
        "pressure_domain": pressure_domain,
        "force_domain": force_domain,
        "domains": {
            "pressure": sorted(pressure_keys),
            "force": sorted(force_keys),
        },
        "coverage": {
            "pressure": pressure_coverage,
            "force": force_coverage,
        },
        "unavailable": [],
    }
    if not pressure_keys:
        frame["unavailable"].append("pressure_field_missing")
    if not force_keys:
        frame["unavailable"].append("force_field_missing")
    for profile in profiles:
        identifier = profile.get("id")
        if not profile.get("supported"):
            frame["profiles"][identifier] = {
                "supported": False,
                "reason": profile.get("reason"),
            }
            continue
        instance = profile["instance"]
        pressure = (pressure_samples.get(pressure_domain) or {}).get(instance, {})
        force = (force_samples.get(force_domain) or {}).get(instance, {})
        aligned = door_pressure.align_profile(
            profile,
            pressure,
            force,
            bool(displacement.get(instance)),
        )
        aligned["supported"] = True
        if not pressure_keys:
            aligned["availability"]["pressure"] = "pressure_field_missing"
        elif not pressure:
            aligned["availability"]["pressure"] = "pressure_not_reported_for_instance"
        if not force_keys:
            aligned["availability"]["force"] = "force_field_missing"
        elif not force:
            aligned["availability"]["force"] = "force_not_reported_for_instance"
        frame["profiles"][identifier] = aligned
    return frame


def _history(step, metadata, start_time, reference=None):
    """History from the reference point that owns this step.

    Legacy metadata has only ``panel_reference``/``closing``; two-step metadata
    names a body reference in step 1 and the door reference in step 2. Each
    step carries its own projection direction, so the body's upward seating is
    never projected onto the door's downward closing axis.
    """
    steps = metadata.get("steps") or []
    step_id = canonical_step(step.name)
    motion = next(
        (
            entry
            for entry in steps
            if canonical_step(entry.get("name")) == step_id
            or canonical_step(entry.get("id")) == step_id
        ),
        None,
    )
    if steps and motion is None:
        # Never project an unknown step onto the door reference: that would
        # label body seating as a door response.
        return []
    ref = reference or (
        {"instance": motion["instance"], "label": motion["reference_label"]}
        if motion and "reference_label" in motion
        else metadata["panel_reference"]
    )
    motion = motion or metadata.get("closing")
    display = motion.get("name") if motion and motion.get("name") else step.name
    region = "Node {}.{}".format(ref["instance"], ref["label"]).upper()
    for name in step.historyRegions.keys():
        if name.upper() != region:
            continue
        outputs = step.historyRegions[name].historyOutputs
        series = {
            key: outputs[key].data for key in ("U1", "U2", "RF1", "RF2") if key in outputs
        }
        if series:
            return align_histories(
                series,
                metadata,
                start_time,
                step=display,
                step_id=step_id,
                motion=motion,
            )
    return []


def section_y_extrema(labels, coords, shifts):
    if not labels or any(n not in coords or n not in shifts for n in labels):
        return None, None
    ys = [coords[n][1] + shifts[n][1] for n in labels]
    return min(ys), max(ys)


def base_normal(welt, s, time):
    """Unit normal (Y, Z) of the base at station s, or None for a base that stays in Y=0."""
    side = {"up": 1, "down": -1}.get(welt.get("bend_direction"))
    if side is None:
        return None
    arc = math.radians(90 - welt["tangent_angle"]) * welt["radius"]
    turn = min(max(time, 0.0), 1.0) * min(s, arc) / welt["radius"]
    return math.cos(turn), side * math.sin(turn)


def welt_measurements(welt, coords, displacement, time=1.0):
    """Measurements on original material slices; preserve absent ODB samples.

    The last two values are the span and the highest point of the section, at right
    angles to the base. The base stays in Y=0 in a sideways bend, where they are
    global Y. An up or down bend carries the base along, at ``time`` of the 1 s step.
    """
    shifts = {row[0]: row[1:] for row in displacement.get("WS-1", [])}
    rows = []
    for i, (s, guide, target) in enumerate(zip(welt["stations"], welt["guide"], welt["target"])):
        labels = [node + i * welt["stride"] for node in welt["section_nodes"]]
        low_y, peak_y = section_y_extrema(labels, coords, shifts)
        xyz = [coords[guide][k] + shifts[guide][k] for k in range(3)] if guide in shifts and guide in coords else [None] * 3
        normal = base_normal(welt, s, time)
        if normal is not None and peak_y is not None and xyz[0] is not None:
            heights = [(coords[n][1] + shifts[n][1] - xyz[1]) * normal[0]
                       + (coords[n][2] + shifts[n][2] - xyz[2]) * normal[1] for n in labels]
            low_y, peak_y = min(heights), max(heights)
        span = peak_y - low_y if peak_y is not None else None
        error = math.dist(xyz, target) if xyz[0] is not None else None
        rows.append([s, *target, *xyz, error, span, peak_y])
    return rows


def otr_measurements(otr, coords, displacement):
    """Project each deformed material section onto its nominal local panel frame."""
    shifts = {row[0]: row[1:] for row in displacement.get("WS-1", [])}
    tilt = math.radians(otr["base_tilt"])
    side = 1 if otr["wall_offset"] >= 0 else -1
    beta = math.radians(otr["wall_angle"])
    wall_u, wall_v = -side * math.cos(beta), math.sin(beta)
    rows = []
    for i, s in enumerate(otr["stations"]):
        labels = [n + i * otr["stride"] for n in otr["section_nodes"]]
        if i >= len(otr["target"]) or any(n not in shifts or n not in coords for n in labels):
            rows.append([s, None, None])
            continue
        target = otr["target"][i]
        theta = otr["section_angles"][i]
        heights, gaps = [], []
        for n in labels:
            x,y,z = (a+b-c for a,b,c in zip(coords[n], shifts[n], target))
            transverse_y = y*math.cos(theta) + z*math.sin(theta)
            u = x*math.cos(tilt) + transverse_y*math.sin(tilt) - otr["wall_offset"]
            v = -x*math.sin(tilt) + transverse_y*math.cos(tilt)
            heights.append(v)
            if 0 <= u*wall_u + v*wall_v <= otr["wall_height"]:
                gaps.append(side * (wall_u*v - wall_v*u))
        rows.append([s, max(heights), min(gaps) if gaps else None])
    return rows


def instance_topology(odb, metadata):
    instances = []
    for name in odb.rootAssembly.instances.keys():
        inst = odb.rootAssembly.instances[name]
        regions = metadata["regions"].get(name, {})
        instances.append(
            {
                "name": name,
                "nodes": [
                    [n.label, *_coordinates(n.coordinates, metadata["dimension"])]
                    for n in inst.nodes
                ],
                "elements": [
                    {
                        "label": e.label,
                        "type": e.type,
                        "connectivity": list(e.connectivity),
                        "region": regions.get(str(e.label)),
                    }
                    for e in inst.elements
                ],
            }
        )
    return instances


PARTS = "parts"
# Below this many bytes per process, starting another one costs more than it saves.
BYTES_PER_READER = 2e6


def free_memory():
    """Bytes of memory Windows can hand out now, or ``None`` when it cannot be asked."""
    try:
        import ctypes

        class Status(ctypes.Structure):
            _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                (name, ctypes.c_ulonglong)
                for name in ("total", "free", "page_total", "page_free", "virtual", "virtual_free", "extended")
            ]

        status = Status(length=ctypes.sizeof(Status))
        return status.free if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)) else None
    except Exception:  # noqa: BLE001 - without an answer only the other limits apply.
        return None


def readers_for(size, frames):
    """How many processes read the frames: every logical processor this PC has.

    Fewer are used where more would not help or not fit: small files, and memory. A
    process was measured to need 0.1 GB and 25 times the size of a frame in the ODB;
    with a margin on that, all of them together may take half of the free memory.
    """
    count = min(os.cpu_count() or 1, frames, int(size // BYTES_PER_READER))
    free = free_memory()
    if free is not None and frames:
        count = min(count, int(free / 2 // (1.5e8 + 40 * size / frames)))
    if count < 2:
        return 1
    # The busiest process decides when all are done. 22 frames on 16 processors leave
    # somebody two frames, and 11 processes manage that too, with fewer starts.
    most = -(-frames // count)
    return -(-frames // most)


def _step_entry(metadata, name):
    step_id = canonical_step(name)
    return next(
        (
            entry
            for entry in metadata.get("steps") or []
            if canonical_step(entry.get("name")) == step_id
            or canonical_step(entry.get("id")) == step_id
        ),
        None,
    )


def read_frame(task, step, name, frame, ordinal, step_ordinal, step_frame_ordinal, folder):
    """Read one ODB frame, store it as ``<ordinal>.json`` and return its record.

    The record is plain data: everything the index needs from this frame, so that
    frames can be read in any order and by any process.
    """
    metadata, requested, door = task["metadata"], set(task["requested"]), task["door"]
    matched = _step_entry(metadata, name)
    # Display/provenance uses the configured name; the ODB's own label is
    # retained separately where Abaqus has stripped its whitespace.
    display_name = matched.get("name") if matched else name
    increment = getattr(frame, "incrementNumber", None)
    native_id = getattr(frame, "frameId", None)
    place = {
        "step": display_name,
        "step_id": canonical_step(name),
        "step_ordinal": step_ordinal,
        "step_frame_ordinal": step_frame_ordinal,
        "frame_ordinal": ordinal,
        "native_frame_id": native_id,
        "increment": increment,
    }
    problems = {}
    try:
        displacement, fields, available = _fields(frame, requested, metadata["dimension"], problems)
    except Exception as error:  # noqa: BLE001 - reported, never hidden
        return {"skipped": {**place, "reason": f"{type(error).__name__}: {error}"}}
    local_time = float(frame.frameValue)
    total_time = step.totalTime + local_time
    # A frame header alone is not a result. At least one supported,
    # identifiable finite measurement is required before a record becomes
    # a playable frame; a measured all-zero field still counts. The
    # dropped record keeps its native identity for diagnostics, and the
    # previous usable frame remains the last result.
    if not displacement and not fields:
        return {"skipped": {**place, "local_time": local_time, "total_time": total_time,
                            "reason": "no supported finite field measurement"}}
    payload = {
        "time": total_time,
        "step": display_name,
        "step_id": place["step_id"],
        "odb_step": name,
        "step_ordinal": step_ordinal,
        "step_frame_ordinal": step_frame_ordinal,
        "frame_ordinal": ordinal,
        "native_frame_id": native_id,
        "increment": increment,
        "local_time": local_time,
        "total_time": total_time,
        "displacements": displacement,
        "fields": fields,
        # Optional fields absent from this frame stay identifiable
        # instead of being interpolated from a neighbour. The reason is
        # per variable: an unreadable CPRESS must not hide a good U/S.
        "unavailable": sorted(requested - available),
        "unavailable_reasons": {
            key: problems.get(key, "field_not_reported")
            for key in sorted(requested - available)
        },
    }
    record = {"available": sorted(available), "contact": {}, "profile_max": {}}
    if metadata.get("otr") or metadata.get("welt"):
        coords = {n[0]: n[1:] for inst in task["instances"] if inst["name"] == "WS-1" for n in inst["nodes"]}
        if metadata.get("otr"):
            record["otr"] = {"step": display_name, "time": total_time,
                             "rows": otr_measurements(metadata["otr"], coords, displacement)}
        if metadata.get("welt"):
            record["welt"] = {"time": total_time,
                              "rows": welt_measurements(metadata["welt"], coords, displacement, total_time)}
    if door.get("enabled"):
        payload["door_pressure"] = _door_frame(fields, displacement, door)
        for category, variables in (("pressure", ("CPRESS",)), ("force", ("CNORMF", "CFORCE"))):
            record["contact"][category] = _field_keys(fields, variables)
        for identifier, aligned in payload["door_pressure"]["profiles"].items():
            for value in aligned.get("pressure_kpa") or []:
                if value is not None:
                    record["profile_max"][identifier] = max(
                        record["profile_max"].get(identifier, 0.0), abs(float(value))
                    )
    payload.update({"version": 1, "mode": task["mode"], "notice": task["notice"]})
    data = frame_text(payload).encode("utf-8")
    (Path(folder) / f"{ordinal}.json").write_bytes(data)
    record.update(
        entry=frame_entry(payload, ""),
        proof={"bytes": len(data), "sha256": sha256(data).hexdigest(),
               "display": frame_display(task["instances"], payload)},
    )
    return record


def read_frames(odb, task, part, parts, folder):
    """Records of every ``parts``-th frame, starting with ``part``, by frame ordinal."""
    records, ordinal = {}, 0
    for step_ordinal, name in enumerate(odb.steps.keys()):
        step = odb.steps[name]
        # Every visited record keeps its ordinal, even when it cannot be
        # read, so a skipped trailing record never renumbers the readable
        # ones and a duplicate recovery frame keeps its own identity.
        for index in range(len(step.frames)):
            if ordinal % parts == part:
                records[ordinal] = read_frame(
                    task, step, name, step.frames[index], ordinal, step_ordinal, index, folder)
            ordinal += 1
    return records


def helper(part, parts):
    """One helper process: read its share of the frames and write their records."""
    from odbAccess import openOdb

    folder = Path(STAGING) / PARTS
    task = json.loads((folder / "task.json").read_text(encoding="utf-8"))
    odb = openOdb(path="analysis.odb", readOnly=True)
    try:
        records = read_frames(odb, task, part, parts, folder)
    finally:
        odb.close()
    temporary = folder / f"records-{part}.tmp"
    temporary.write_text(json.dumps(records), encoding="utf-8")
    os.replace(temporary, folder / f"records-{part}.json")


def _all_frames(odb, task, folder, parts):
    """Records of all frames. A share whose helper process fails is read here instead."""
    helpers = []
    if parts > 1:
        (folder / "task.json").write_text(json.dumps(task), encoding="utf-8")
        for part in range(1, parts):
            try:
                helpers.append((part, subprocess.Popen(
                    [sys.executable, os.path.abspath(__file__), "--part", str(part), str(parts)])))
            except OSError:
                helpers.append((part, None))
    records = read_frames(odb, task, 0, parts, folder)
    for part, process in helpers:
        found = folder / f"records-{part}.json"
        if process is not None and process.wait() == 0 and found.is_file():
            records.update({int(k): v for k, v in json.loads(found.read_text(encoding="utf-8")).items()})
        else:
            print(f"Helper process {part} failed; its frames are read again by the main process.", flush=True)
            records.update(read_frames(odb, task, part, parts, folder))
    return records


def extract(odb, metadata, directory, readers=1):
    """Write one result generation. ``readers`` processes share the frames."""
    instances = instance_topology(odb, metadata)
    result = result_header(metadata, "ABAQUS", instances)
    welt = metadata.get("welt")
    otr = metadata.get("otr")
    clip = metadata.get("clip")
    if clip:
        # The deformed 3D shape is the result; the clip motion is prescribed.
        result["clip"] = clip
        result.update(history_description="Clip holes are prescribed displacements; inspect the deformed seal.",
                      history_components=[], reporting_width_mm=None)
    if otr:
        result["otr"] = {k:v for k,v in otr.items() if k not in ("section_nodes", "section_angles", "stride")}
        result["otr"]["measurements"] = []
        result.update(history_description="Original material stations projected onto the nominal OTR floor and wall.",
                      history_components=[], reporting_width_mm=None)
    if welt:
        result["welt"] = {k: welt[k] for k in ("length", "radius", "tangent_angle", "reference_height", "target")}
        # Older decks have no direction: they bend sideways, by the angle alone.
        result["welt"]["bend_direction"] = welt.get("bend_direction", "right")
        result["welt"]["measurements"] = []
        coords = {node[0]: node[1:] for inst in instances if inst["name"] == "WS-1" for node in inst["nodes"]}
        result["welt"]["reference_peak_y"] = max(xyz[1] for xyz in coords.values())
        result.update(history_description="Measured guide positions, section spans and peak height above the base by material station.",
                      history_components=[], reporting_width_mm=None)
    reset_staging(directory)
    # The door profile axis is derived once from the ODB's own assembled R2D2
    # connectivity, so translating or rotating the door and changing frames or
    # zoom cannot move a station. No profile is invented for an absent instance.
    door = dict(metadata.get("door_pressure") or {"enabled": False})
    if door.get("enabled"):
        door["profiles"] = door_pressure.profile_definitions(
            instances, door.get("instances") or []
        )
        door["field_location"] = "NODAL"
        door["fields"] = {"pressure": [], "force": []}
    result["door_pressure"] = door
    # Normalize every step identity to the one canonical form used by frames,
    # histories, the plot selector and CSV rows. Older metadata may carry an
    # identifier produced by an earlier canonicalization.
    for entry in result.get("steps") or []:
        entry["id"] = canonical_step(entry.get("name"))
    requested = set(metadata["requested"])
    if "CSTRESS" in requested:
        requested.remove("CSTRESS")
        requested.update(("CPRESS", "CSHEAR1"))
    if door.get("enabled"):
        # The graph and the arrow anchor need exactly these three fields. U is
        # added by the deck writer when the wider U field was deselected.
        requested.update(("CPRESS", "CNORMF", "U"))
    if "U" not in requested:
        result["unavailable"].append("U (not requested)")
    seen = set()
    contact_fields = {"pressure": set(), "force": set()}
    profile_max = {
        profile.get("id"): 0.0
        for profile in (door.get("profiles") or [])
        if profile.get("supported")
    }
    skipped = []
    planned_steps = [
        canonical_step(entry.get("name")) for entry in (metadata.get("steps") or [])
    ]
    present_steps = set()
    folder = Path(directory) / STAGING / PARTS
    folder.mkdir()
    task = {
        "metadata": metadata, "requested": sorted(requested), "door": door, "mode": result["mode"],
        "notice": result["notice"],
        "instances": [{"name": inst["name"], "nodes": inst["nodes"]} for inst in instances],
    }
    records = _all_frames(odb, task, folder, readers)
    proofs = {}
    frame_ordinal = 0
    for step_ordinal, name in enumerate(odb.steps.keys()):
        step = odb.steps[name]
        step_id = canonical_step(name)
        matched = _step_entry(metadata, name)
        display_name = matched.get("name") if matched else name
        for ordinal in range(frame_ordinal, frame_ordinal + len(step.frames)):
            frame_ordinal += 1
            record = records[ordinal]
            if "skipped" in record:
                skipped.append(record["skipped"])
                continue
            for kind in ("otr", "welt"):
                if kind in record:
                    result[kind]["measurements"].append(record[kind])
            present_steps.add(step_id)
            for category, names in record["contact"].items():
                contact_fields[category].update(names)
            for identifier, value in record["profile_max"].items():
                profile_max[identifier] = max(profile_max.get(identifier, 0.0), value)
            entry = {**record["entry"], "file": f"frame-{len(result['frames']):05d}.json"}
            os.replace(folder / f"{ordinal}.json", folder.parent / entry["file"])
            proofs[entry["file"]] = record["proof"]
            result["frames"].append(entry)
            seen.update(record["available"])
        try:
            references = matched.get("references") if matched else None
            if references:
                per_panel = {}
                for ref in references:
                    rows = _history(step, metadata, step.totalTime, ref)
                    result.setdefault("panel_history", {}).setdefault(ref["instance"], []).extend(rows)
                    if not rows:
                        result["unavailable"].append(f"{display_name}: {ref['instance']} reference history")
                    per_panel[ref["instance"]] = {row["time"]: row for row in rows}
                # Only synchronized measured samples contribute to an assembly total.
                common = set.intersection(*(set(rows) for rows in per_panel.values()))
                for time in sorted(common):
                    rows = [series[time] for series in per_panel.values()]
                    total = dict(rows[0])
                    for key in ("force", "total_force_N", "rf1", "rf2"):
                        values = [row[key] for row in rows]
                        total[key] = sum(values) if None not in values else None
                    result["history"].append(total)
            elif not (welt or otr or clip):
                result["history"].extend(_history(step, metadata, step.totalTime))
        except Exception as error:  # noqa: BLE001 - a missing history keeps its reason
            skipped.append(
                {
                    "step": display_name,
                    "step_id": step_id,
                    "step_ordinal": step_ordinal,
                    "reason": f"history: {type(error).__name__}: {error}",
                }
            )
    if door.get("enabled"):
        door["fields"] = {
            "pressure": sorted(contact_fields["pressure"]),
            "force": sorted(contact_fields["force"]),
        }
        for profile in door.get("profiles") or []:
            if profile.get("supported"):
                profile["maximum_pressure_kpa"] = profile_max.get(profile.get("id"), 0.0)
    result["unavailable"].extend(sorted(requested - seen))
    if not (welt or otr or clip) and not result["history"]:
        result["unavailable"].append("Panel U2/RF2 history on a common time interval")
    result["skipped_frames"] = skipped
    result["gaps"] = [
        {
            "kind": "unreadable_frame",
            "frame_ordinal": entry.get("frame_ordinal"),
            "reason": entry.get("reason"),
        }
        for entry in skipped
        if "frame_ordinal" in entry
    ]
    shutil.rmtree(folder, ignore_errors=True)
    # Completeness is only claimed from positive evidence: a successful solver,
    # no unreadable records and every planned step present. A planned step that
    # never ran (for example Closing after a Body seating failure) makes the
    # generation partial; it is never inferred from duration or interval.
    outcome = metadata.get("solver_outcome") or "Succeeded"
    complete = (
        outcome == "Succeeded"
        and not skipped
        and bool(result["frames"])
        and all(step in present_steps for step in planned_steps)
    )
    result["solver_outcome"] = outcome
    result["failure_reason"] = metadata.get("failure_reason") or ""
    finish(
        directory,
        result,
        availability="complete" if complete else "partial",
        # A successful solve can legitimately expose measured history with no
        # usable field frame; that history-only generation is still publishable.
        require_frames=outcome == "Succeeded" and not result["history"],
        proofs=proofs,
    )


def main():
    from odbAccess import openOdb

    with Path("result-metadata.json").open(encoding="utf-8") as f:
        metadata = json.load(f)
    if metadata.get("version") != 1:
        raise ValueError("Unsupported extractor metadata version.")
    # Terminal solver facts are attempt-scoped and never rewrite the submitted
    # metadata artifact.
    context_path = Path("extraction-context.json")
    if context_path.is_file():
        with context_path.open(encoding="utf-8") as f:
            context = json.load(f)
        for key in ("solver_outcome", "failure_reason"):
            if context.get(key):
                metadata[key] = context[key]
    odb = openOdb(path="analysis.odb", readOnly=True)
    try:
        frames = sum(len(odb.steps[name].frames) for name in odb.steps.keys())
        extract(odb, metadata, Path.cwd(), readers_for(os.path.getsize("analysis.odb"), frames))
    finally:
        odb.close()


if __name__ == "__main__":
    if sys.argv[1:2] == ["--part"]:
        helper(int(sys.argv[2]), int(sys.argv[3]))
    else:
        main()
