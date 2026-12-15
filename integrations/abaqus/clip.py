"""Abaqus/Standard implicit-dynamic installation of a clip-mounted seal.

Follows the supplied hood seal model: the seal is a straight extrusion, each
steel clip plate is tied to the seal's clip face (``*Tie, adjust=yes``), the
outer centre node of each clip is driven by a ramped displacement to its hole
on a fixed rigid panel, and one general contact domain covers all exterior
surfaces with hard pressure and Coulomb friction. A single ``*Dynamic`` step
(nlgeom) lets inertia carry the rotation about the clip line that no boundary
condition restrains.
"""

import json

from .deck import material_cards, scalar, set_lines
from .welt import solid_part

REQUESTED = ["U", "RF", "S", "LE", "CSTRESS"]


def fixture_labels(mesh):
    """The driven clip nodes, instance-qualified (the workflow's mounting set)."""
    labels, offset = [], 0
    for c in mesh["clip"]["clips"]:
        labels.append(f"CLIPS-1:{offset + c['drive'] + 1}")
        offset += len(c["nodes"])
    return labels


def deck_issue(directory):
    try:
        with (directory / "result-metadata.json").open(encoding="utf-8") as stream:
            recorded = json.load(stream)
    except (OSError, ValueError):
        recorded = {}
    if recorded.get("sets", {}).get("mounting") != "CLIP_DRIVE":
        return "deck.clip_drive"
    return None


def _clips_part(spec, data):
    lines = ["*Part, name=CLIPS", "*Node"]
    offset, labels, elements = 0, [], []
    for c in data["clips"]:
        for i, xyz in enumerate(c["nodes"]):
            lines.append(f"{offset + i + 1}, " + ", ".join(f"{v:.12g}" for v in xyz))
        first = len(elements) + 1
        for conn in c["elements"]:
            elements.append([offset + n + 1 for n in conn])
        labels.append((c, offset, list(range(first, len(elements) + 1))))
        offset += len(c["nodes"])
    # Reduced integration, as in the supplied hood seal deck.
    lines.append("*Element, type=C3D8R")
    lines.extend(f"{i}, " + ", ".join(map(str, conn)) for i, conn in enumerate(elements, 1))
    lines.extend(set_lines("*Elset, elset=CLIPS", range(1, len(elements) + 1)))
    for k, (c, node_offset, ids) in enumerate(labels, 1):
        lines.extend(set_lines(f"*Elset, elset=CLIP_{k}", ids))
        lines.extend([f"*Nset, nset=DRIVE_{k}", str(node_offset + c["drive"] + 1)])
    lines.extend(
        [
            "*Surface, type=ELEMENT, name=CLIP_FACE",
            "CLIPS, S1",
            "*Solid Section, elset=CLIPS, material=CLIP_STEEL",
            ",",
            "*End Part",
        ]
    )
    return lines


def _panel_part(panel):
    points, faces = panel["points"], panel["faces"]
    lines = ["*Part, name=PANEL", "*Node"]
    lines.extend(f"{i}, " + ", ".join(f"{v:.12g}" for v in p) for i, p in enumerate(points, 1))
    ref = len(points) + 1
    centre = [sum(p[a] for p in points) / len(points) for a in range(3)]
    lines.extend([f"{ref}, " + ", ".join(f"{v:.12g}" for v in centre), "*Nset, nset=RP", str(ref)])
    lines.append("*Element, type=R3D3, elset=FACETS")
    lines.extend(f"{i}, " + ", ".join(str(n + 1) for n in f) for i, f in enumerate(faces, 1))
    lines.extend(
        [
            "*Surface, type=ELEMENT, name=CONTACT",
            "FACETS, SPOS",
            "*Rigid Body, ref node=RP, elset=FACETS",
            "*End Part",
        ]
    )
    return lines


def write_inp(project, mesh, fixture=None):
    spec = project.extrusion.clip
    data = mesh.get("clip")
    if not data:
        raise ValueError("Generate the clip followability mesh again.")
    if not data["clips"]:
        raise ValueError("Add at least one clip.")
    missing = [c["name"] for c in data["clips"] if "displacement" not in c]
    if missing:
        raise ValueError("Pick a panel hole for every clip: " + ", ".join(missing) + ".")
    if not data.get("panel"):
        raise ValueError("Import the panel surface and generate the mesh again.")
    if fixture is not None and set(fixture) != set(fixture_labels(mesh)):
        raise ValueError("The driven clip nodes must match the clips in this mesh.")
    lines = solid_part(project, mesh, "Clip-mounted seal followability")
    mount = []
    for side, labels in sorted(data["mount_sides"].items()):
        mount.extend(set_lines(f"*Elset, elset=MOUNT_S{side}", labels))
    mount.append("*Surface, type=ELEMENT, name=MOUNT")
    mount.extend(f"MOUNT_S{side}, S{side}" for side in sorted(data["mount_sides"]))
    lines[-1:-1] = mount
    lines.extend(_clips_part(spec, data))
    lines.extend(_panel_part(data["panel"]))
    lines.extend(
        [
            "*Assembly, name=Assembly",
            "*Instance, name=WS-1, part=WS",
            "*End Instance",
            "*Instance, name=CLIPS-1, part=CLIPS",
            "*End Instance",
            "*Instance, name=PANEL-1, part=PANEL",
            "*End Instance",
            *set_lines(
                "*Nset, nset=CLIP_DRIVE, instance=CLIPS-1",
                [int(label.split(":")[1]) for label in fixture_labels(mesh)],
            ),
            "** Each clip plate is tied to the seal's clip face.",
            "*Tie, name=CLIP_TIE, adjust=yes",
            "CLIPS-1.CLIP_FACE, WS-1.MOUNT",
            "*End Assembly",
        ]
    )
    materials = {m.id: (m, f"MAT_{i}") for i, m in enumerate(project.materials, 1)}
    for mat_id in sorted({f.material for f in project.material_regions}):
        lines.extend(material_cards(*materials[mat_id], require_density=True))
    lines.extend(
        [
            "*Material, name=CLIP_STEEL",
            "*Density",
            scalar(spec.clip_density) + ",",
            "*Elastic",
            f"{scalar(spec.clip_young)}, {scalar(spec.clip_poisson)}",
            "*Surface Interaction, name=CONTACT",
            "1.,",
            "*Friction, slip tolerance=0.005",
            scalar(spec.friction) + ",",
            "*Surface Behavior, pressure-overclosure=HARD",
            "*Boundary",
            "PANEL-1.RP, ENCASTRE",
            "*Contact",
            "*Contact Inclusions, ALL EXTERIOR",
            "*Contact Property Assignment",
            " ,  , CONTACT",
            "*Step, name=Installation, nlgeom=YES, amplitude=RAMP, "
            f"inc={spec.max_increments}, unsymm=YES",
            "*Dynamic",
            f"{scalar(spec.initial_increment)}, {scalar(spec.duration)}, "
            f"{scalar(spec.minimum_increment)}",
        ]
    )
    for k, c in enumerate(data["clips"], 1):
        lines.append(f"** {c['name']}: driven to its panel hole")
        lines.append("*Boundary")
        lines.extend(
            f"CLIPS-1.DRIVE_{k}, {axis}, {axis}, {c['displacement'][axis - 1]:.12g}"
            for axis in (1, 2, 3)
        )
    interval = spec.duration / spec.frames
    lines.extend(
        [
            "*Restart, write, frequency=0",
            f"*Output, field, variable=PRESELECT, time interval={interval:.12g}",
            f"*Output, history, variable=PRESELECT, time interval={interval:.12g}",
            "*End Step",
        ]
    )
    return "\n".join([*lines, ""])


def metadata(project, mesh):
    spec = project.extrusion.clip
    data = mesh["clip"]
    panel = data.get("panel") or {"faces": []}
    clip_regions, label = {}, 0
    for c in data["clips"]:
        for _ in c["elements"]:
            label += 1
            clip_regions[str(label)] = f"clip-{c['id']}"
    return {
        "version": 1,
        "dimension": "3D",
        "schema_version": project.schema_version,
        "formulation": project.formulation,
        "units": project.units,
        "thickness": None,
        "force_basis": "solid_3d",
        "force_normalization": "total",
        "placement": {},
        "sets": {"mounting": "CLIP_DRIVE"},
        "requested": REQUESTED,
        "steps": [{"name": "Installation", "id": "installation", "duration_s": spec.duration}],
        "regions": {
            "WS-1": {str(e["id"]): e["entity"] for e in mesh["elements"]},
            "CLIPS-1": clip_regions,
            "PANEL-1": {str(i + 1): "panel" for i in range(len(panel["faces"]))},
        },
        "clip": {
            "seal": spec.seal.model_dump(),
            "panel": spec.panel.model_dump() if spec.panel else None,
            "friction": spec.friction,
            "clip_plate": [spec.clip_length, spec.clip_width, spec.clip_thickness],
            "procedure": "dynamic_implicit",
            "mount_edges": data["mount_edges"],
            "clearance": panel.get("clearance"),
            "clips": [
                {
                    "id": c["id"],
                    "name": c["name"],
                    "start": c["start"],
                    "target": c.get("target"),
                    "displacement": c.get("displacement"),
                }
                for c in data["clips"]
            ],
        },
    }

