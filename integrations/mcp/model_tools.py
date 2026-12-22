"""Models: import, look at, move, assign, set up."""

from collections import defaultdict
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from bench import (READ, REMOVE, ROOT, URL, api, part_gaps, picture, raw, source_file, target_file, tool, upload,
                   wait, write_file)

Simulation = Literal["compression", "insertion_force", "holding_force", "welt_followability", "otr_followability", "clip_followability"]
Role = Literal["seal", "moving_panel", "vehicle_body", "unassigned"]
Point = tuple[float, float]
Stroke = tuple[Point, Point]
Vector = tuple[float, float, float]
Seconds = Annotated[int, Field(ge=0, le=240)]
View = Literal["iso", "front", "back", "left", "right", "top", "bottom"]

# name -> (place in the setup, unit, meaning)
PLANAR = {
    "mesh_size": ("mesh.size", "mm", "Element size of the seal"),
    "thickness": ("analysis.thickness", "mm", "Thickness the solver uses for the plane-stress section"),
    "reporting_width": ("analysis.reporting_width", "mm", "Seal length the displayed force stands for"),
    "force_normalization": ("analysis.force_normalization", "", "total (N) or per_mm (N/mm)"),
}
SETTINGS = {
    "compression": {
        "door_direction": ("motion.angle", "deg", "Closing direction of the door; -90 is down"),
        "door_stroke": ("motion.stroke", "mm", "Closing travel of the door"),
        "door_time": ("motion.duration", "s", "Duration of the closing step"),
        "body_direction": ("motion.body.angle", "deg", "Seating direction of the body panel; 90 is up"),
        "body_stroke": ("motion.body.stroke", "mm", "Seating travel of the body panel"),
        "body_time": ("motion.body.duration", "s", "Duration of the seating step"),
        "friction_door": ("contact.door_seal", "", "Friction between door and seal"),
        "friction_body": ("contact.body_seal", "", "Friction between body and seal"),
        "friction_self": ("contact.seal_self", "", "Friction of the seal against itself"),
        **PLANAR,
    },
    "holding_force": {
        "insertion_direction": ("motion.angle", "deg", "Insertion direction of the panel; withdrawal is opposite"),
        "insertion_stroke": ("motion.stroke", "mm", "Insertion travel"),
        "insertion_time": ("motion.duration", "s", "Duration of the insertion step"),
        "withdrawal_stroke": ("analysis.holding.withdrawal_stroke", "mm", "Withdrawal travel"),
        "withdrawal_time": ("analysis.holding.withdrawal_duration", "s", "Duration of the withdrawal step"),
        "panel_sideways": ("analysis.holding.transverse", "", "free or guided: may the panel move sideways"),
        "friction_panel": ("contact.door_seal", "", "Friction between panel and seal"),
        "friction_walls": ("contact.body_seal", "", "Friction between retaining walls and seal"),
        "friction_self": ("contact.seal_self", "", "Friction of the seal against itself"),
        **PLANAR,
    },
    "insertion_force": {
        "insertion_direction": ("motion.angle", "deg", "Insertion direction of the panel"),
        "insertion_stroke": ("motion.stroke", "mm", "Insertion travel"),
        "insertion_time": ("motion.duration", "s", "Duration of the insertion step"),
        "panel_sideways": ("analysis.holding.transverse", "", "free or guided: may the panel move sideways"),
        "friction_panel": ("contact.door_seal", "", "Friction between panel and seal"),
        "friction_walls": ("contact.body_seal", "", "Friction between fixed walls and seal, when the model has walls"),
        "friction_self": ("contact.seal_self", "", "Friction of the seal against itself"),
        **PLANAR,
    },
    "welt_followability": {
        "seal_length": ("extrusion.length", "mm", "Length of the straight seal"),
        "bend_radius": ("extrusion.radius", "mm", "Radius of the base guide"),
        "bend_direction": ("extrusion.bend_direction", "", "Side the seal bends to: right (+X), left (-X), up (+Y) or down (-Y)"),
        "end_angle": ("extrusion.tangent_angle", "deg",
                      "Direction of the straight part after the bend, from the axis of bend_direction toward -Z. "
                      "90 is straight; the seal turns by 90 minus this angle"),
        "mesh_size": ("mesh.size", "mm", "Element size in the section"),
        "lengthwise_size": ("extrusion.axial_size", "mm", "Element size along the seal"),
    },
    "otr_followability": {
        "seal_length": ("extrusion.length", "mm", "Length of the straight seal"),
        "bend_radius": ("extrusion.radius", "mm", "Radius of the curved baseline"),
        "end_angle": ("extrusion.tangent_angle", "deg", "Tangent angle at the end of the bend"),
        "guide_length": ("extrusion.otr.guide_length", "mm", "Length of the panel guide"),
        "base_tilt": ("extrusion.otr.base_tilt", "deg", "Tilt of the floor the seal is bonded to"),
        "floor_width": ("extrusion.otr.floor_width", "mm", "Width of the floor"),
        "wall_offset": ("extrusion.otr.wall_offset", "mm", "Distance of the wall toe from the datum"),
        "wall_angle": ("extrusion.otr.wall_angle", "deg", "Angle of the wall"),
        "wall_height": ("extrusion.otr.wall_height", "mm", "Height of the wall"),
        "wall_start_angle": ("extrusion.otr.wall_start_angle", "deg", "Direction of the wall before seating"),
        "wall_start_distance": ("extrusion.otr.wall_start_distance", "mm", "Wall distance before seating; null is automatic"),
        "mesh_size": ("mesh.size", "mm", "Element size in the section"),
        "lengthwise_size": ("extrusion.axial_size", "mm", "Element size along the seal"),
    },
    "clip_followability": {
        "seal_length": ("extrusion.length", "mm", "Length of the straight seal"),
        "mesh_size": ("mesh.size", "mm", "Element size in the section"),
        "lengthwise_size": ("extrusion.axial_size", "mm", "Element size along the seal"),
        "clip_length": ("extrusion.clip.clip_length", "mm", "Clip plate size along the seal"),
        "clip_width": ("extrusion.clip.clip_width", "mm", "Clip plate size across the seal"),
        "clip_thickness": ("extrusion.clip.clip_thickness", "mm", "Clip plate thickness"),
        "clip_young": ("extrusion.clip.clip_young", "MPa", "Young's modulus of the clip"),
        "clip_poisson": ("extrusion.clip.clip_poisson", "", "Poisson's ratio of the clip"),
        "clip_density": ("extrusion.clip.clip_density", "t/mm3", "Density of the clip"),
        "friction": ("extrusion.clip.friction", "", "Friction of all contacts"),
        "panel_facet_size": ("extrusion.clip.facet_size", "mm", "Size of the rigid panel's triangles"),
        "panel_margin": ("extrusion.clip.crop_margin", "mm", "Panel kept around the seal and the holes"),
        "step_time": ("extrusion.clip.duration", "s", "Duration of the installation step"),
        "initial_increment": ("extrusion.clip.initial_increment", "s", "First time increment"),
        "minimum_increment": ("extrusion.clip.minimum_increment", "s", "Smallest time increment"),
        "maximum_increments": ("extrusion.clip.max_increments", "", "Largest number of increments"),
        "frames": ("extrusion.clip.frames", "", "Stored result frames"),
    },
}


def revision(rid):
    return api("GET", f"revisions/{rid}")


def simulation(setup):
    if setup["formulation"] in SETTINGS:
        return setup["formulation"]
    if setup["dimension"] == "3D":
        return "extrusion_preview"
    mode = setup["analysis"]["mode"]
    return mode if mode in ("holding_force", "insertion_force") else "compression"


def read_path(setup, path):
    for key in path.split("."):
        setup = None if setup is None else setup.get(key)
    return setup


def settings(setup):
    return {name: {"value": read_path(setup, path), "unit": unit, "meaning": meaning}
            for name, (path, unit, meaning) in SETTINGS.get(simulation(setup), {}).items()}


def summary(row):
    setup = row["setup"]
    cards = {m["id"]: m for m in setup["materials"]}
    faces = [{**{k: f[k] for k in ("id", "name", "component", "material", "cavity")},
              "material_name": cards.get(f["material"], {}).get("name")} for f in setup["faces"]]
    return {"revision": row["id"], "project": row["project"], "name": setup["name"], "number": row["number"],
            "simulation": simulation(setup), "workspace": f"{URL}/#workspace/{row['project']}", "source": setup["source"],
            "components": [{"number": i, **c} for i, c in enumerate(setup["components"], 1)], "faces": faces}


def save(row):
    return summary(api("PUT", f"projects/{row['project']}", json={"base": row["id"], "setup": row["setup"]}))


def extents(setup):
    """X and Y range of every part, in mm."""
    ranges = defaultdict(lambda: ([], []))
    for item in api("POST", "display", json=setup, params={"section": setup["dimension"] == "3D"})["primitives"]:
        if item["kind"] == "edge":
            for x, y, *_ in item["points"]:
                ranges[item["component"]][0].append(x)
                ranges[item["component"]][1].append(y)
    return {cid: {"x": [round(min(x), 4), round(max(x), 4)], "y": [round(min(y), 4), round(max(y), 4)]}
            for cid, (x, y) in ranges.items()}


def infer_roles(row, box=None):
    setup = row["setup"]
    material = {f["component"] for f in setup["faces"] if not f["cavity"]}
    box = box or extents(setup)
    disabled = {c["id"] for c in setup["components"] if c.get("disabled")}
    material -= disabled
    box = {cid: b for cid, b in box.items() if cid not in disabled}
    proposed = {}
    if setup["dimension"] == "2D" and len(material) == 1 and len(setup["components"]) - len(disabled) == 3:
        seal = next(iter(material))
        low, high = box[seal]["y"]
        above = [cid for cid, b in box.items() if b["y"][0] > high]
        below = [cid for cid, b in box.items() if b["y"][1] < low]
        if len(above) == len(below) == 1:
            proposed = {seal: "seal", above[0]: "moving_panel", below[0]: "vehicle_body"}
    return {"roles": proposed, "y_ranges_mm": {cid: b["y"] for cid, b in box.items()},
            "rule": "One filled seal, one open profile wholly above (door), one wholly below (body)."}


# ------------------------------------------------ find, open, keep


@tool(READ)
def list_models(search: str = "", include_archived: bool = False, limit: Annotated[int, Field(ge=1, le=100)] = 30) -> dict:
    """List the user's models and saved result files, newest first. A model's `revision` is its current state."""
    page = api("GET", "documents", params={"page_size": limit, "search": search, "include_archived": include_archived})
    keys = ("kind", "name", "path", "revision", "project", "job", "archived", "missing", "changed")
    return {"total": page["total"], "items": [{"document": d["id"], **{k: d.get(k) for k in keys}} for d in page["items"]]}


@tool()
def import_drawing(path: str, simulation: Simulation = "compression", name: str | None = None,
                   replace_in: UUID | None = None, detect_partition_guides: bool = True, wait_s: Seconds = 60) -> dict:
    """Start a new model from a local DWG or DXF section drawing (up to 8 MB). Relative paths use the Abaqus-Lite folder.
    Seal outlines must be closed. Door, body and panel lines are open chains of LINE and ARC on the layer PANEL.
    `replace_in`: a revision ID, to replace the drawing of that model instead; its assignments are then reset.
    Detected guides are crossing LINEs that can split a seal into two materials."""
    source = source_file(path, {".dwg", ".dxf"})
    if source.stat().st_size > 8 * 1024 * 1024:
        raise ValueError("Maximum drawing size is 8 MiB.")
    row = revision(replace_in) if replace_in else api(
        "POST", "projects", json={"name": (name or source.stem)[:100], "simulation": simulation})
    try:
        job = upload(f"projects/{row['project']}/drawing", source, base=row["id"],
                     detect_partition_guides=str(detect_partition_guides).lower())
    except ValueError as exc:
        raise ValueError(f"The model {row['project']} exists but has no new drawing yet: {exc}") from exc
    from run_tools import job_status

    wait(job["id"], wait_s)
    return {"project": row["project"], "import_job": job["id"], **job_status(job["id"])}


@tool()
def create_example_model(name: str, two_panels: bool = False) -> dict:
    """Create a fictional practice compression model. Its materials are illustrative. Use it for trials, never as evidence."""
    return summary(api("POST", "projects", json={
        "name": name, "example": True, "template": "two-panel" if two_panels else "hollow"}))


@tool()
def open_model_file(path: str) -> dict:
    """Open a saved .aqmodel file as a model."""
    opened = api("POST", "files/model/open-info", json={"path": str(source_file(path, {".aqmodel"}))})
    _saved[opened["path"].casefold()] = opened["sha256"]
    return {**summary(opened["revision"]), "document": opened["document"], "restored": opened["restore"]}


_saved = {}  # Files this session wrote or opened, with their content hash.


@tool()
def save_model(revision_id: UUID, path: str, base_sha: str | None = None, overwrite: bool = False) -> dict:
    """Save the model as a local .aqmodel file. A run needs a saved model; its result file goes to the same folder.
    A file that this session did not write is kept unless the user agrees to overwrite=true."""
    target = (ROOT / path).resolve()
    if target.suffix.lower() != ".aqmodel":
        raise ValueError("Choose an .aqmodel path.")
    saved = api("POST", "files/model/save", json={
        "revision": str(revision_id), "path": str(target), "overwrite": overwrite,
        "base_sha": base_sha or _saved.get(str(target).casefold())})
    _saved[str(target).casefold()] = saved["sha256"]
    return saved


@tool()
def copy_model(revision_id: UUID, name: str) -> dict:
    """Copy a model's current state into a new independent model, for example to compare two strokes."""
    return summary(api("POST", f"projects/{revision(revision_id)['project']}/duplicate", json={"name": name}))


@tool(READ)
def model_history(project: UUID) -> list[dict]:
    """List all revisions of a model, so an earlier one can be read or restored."""
    return api("GET", f"projects/{project}/revisions")


@tool()
def restore_revision(revision_id: UUID, earlier_revision: UUID) -> dict:
    """Undo: make an earlier revision current again. `revision_id` is the current one. Nothing is lost from the history."""
    row = revision(revision_id)
    return summary(api("POST", f"projects/{row['project']}/restore-revision",
                       json={"base": row["id"], "revision": str(earlier_revision)}))


@tool()
def archive_model(project: UUID, archived: bool = True) -> dict:
    """Hide a model from the list, or bring it back with archived=false. Nothing is deleted."""
    return api("POST", f"projects/{project}/{'archive' if archived else 'restore'}")


@tool()
def recover_model(project: UUID) -> dict:
    """Make an editable copy of a model that can no longer be edited because it belongs to an archived project."""
    return summary(api("POST", f"projects/{project}/recover"))


@tool(REMOVE)
def delete_model(project: UUID, confirm_name: str | None = None) -> dict:
    """Permanently delete an archived model with its revisions, runs and results. This cannot be undone.
    Without confirm_name nothing is deleted: the call shows what would go. Show that to the user, and pass the exact
    name only after they agree."""
    info = api("GET", f"projects/{project}/deletion-info")
    if confirm_name is None or not info["deletable"]:
        return {"deleted": False, "would_delete": info}
    return {"deleted": True, **api("POST", f"projects/{project}/delete", json={
        "confirm": confirm_name, "expected_revisions": info["revisions"], "expected_jobs": info["jobs"]})}


@tool()
def relocate_file(document: str, path: str) -> dict:
    """Tell Abaqus-Lite where a model or result file was moved to. `document` comes from list_models."""
    return api("POST", f"documents/{document}/relocate", json={
        "path": str(source_file(path, {".aqmodel", ".aqresult"}))})


@tool()
def add_files_to_list(paths: list[str]) -> list[dict]:
    """Add existing .aqmodel and .aqresult files to the dashboard list. Unreadable files are skipped."""
    return api("POST", "documents/import", json={
        "paths": [str(source_file(p, {".aqmodel", ".aqresult"})) for p in paths]})


# ------------------------------------------------ look


@tool(READ)
def inspect_model(revision_id: UUID) -> dict:
    """Read a model: parts with numbers, regions, materials, all settings with units, part positions and suggested roles.
    Accepts a revision ID, or a project ID for the current state."""
    try:
        row = revision(revision_id)
    except ValueError:
        row = api("GET", f"workspace/{revision_id}")
    setup = row["setup"]
    box = extents(setup) if setup["edges"] else {}
    result = {**summary(row), "latest_revision": api("GET", f"workspace/{row['project']}/head")["revision"],
              "settings": settings(setup), "part_ranges_mm": box, "part_gaps": part_gaps(row["id"])}
    if box:
        result["proposal"] = infer_roles(row, box)
    if setup["formulation"] == "clip_followability":
        clip = setup["extrusion"]["clip"]
        result["clip_setup"] = {k: clip[k] for k in ("seal", "panel", "mount_edges", "clips")}
    if setup["formulation"] == "otr_followability":
        result["bonded_edges"] = setup["extrusion"]["otr"]["bond_edges"]
    if setup["dimension"] == "2D" and setup["selections"]:
        chosen = next((s for s in setup["selections"] if s["id"] == setup["mounting"]["selection"]), None)
        result["mounting_edges"] = chosen["entities"] if chosen else []
    return result


@tool(READ, structured_output=False)
def view_picture(of: Literal["model", "mesh", "result", "step_cad", "step_mesh"], id: UUID, field: str = "Mises",
                 frame: int = -1, deformation_scale: Annotated[float, Field(ge=0, le=1000)] = 1, view: View = "iso",
                 region: tuple[float, float, float, float] | None = None) -> list:
    """See a picture. `id`: a revision (model), mesh job (mesh), run (result) or STEP part (step_cad, step_mesh).
    2D pictures carry a mm grid; `region` x0,y0,x1,y1 zooms in. 3D pictures use `view`.
    A model shows numbered parts and red motion arrows, a mesh its fixed nodes in red, a result the deformed shape coloured
    by `field` (Mises, S11, Umag, U1, U2, CPRESS ...) at `frame` (-1 is the last)."""
    area = ",".join(str(v) for v in region) if region else ""
    if of == "model":
        row = revision(id)
        names = "; ".join(f"{i} = {c['name']} ({c['role']}{', disabled' if c.get('disabled') else ''}, id {c['id']})" for i, c in enumerate(row["setup"]["components"], 1))
        return picture(f"revisions/{id}/picture.png", f"Parts: {names}. Red arrows: prescribed motion.", view=view, region=area)
    if of == "mesh":
        return picture(f"meshes/{id}/picture.png", "Red dots: fixed nodes.", view=view, region=area)
    if of == "result":
        return picture(f"jobs/{id}/picture.png", f"{field}, frame {frame}, deformation x{deformation_scale:g}. Element "
                       "stresses are the mean of their integration points; use field_peaks for the stored maximum.",
                       field=field, frame=frame, scale=deformation_scale, view=view, region=area)
    cad = of == "step_cad"
    return picture(f"stepmesh/{id}/picture.png", "CAD shape." if cad else "Outside of the mesh.", cad=str(cad).lower(), view=view)


@tool(READ)
def seal_edges(revision_id: UUID) -> list[dict]:
    """List the seal's drawing edges with their end points (mm), for choosing the fixed, bonded or clip edges."""
    setup = revision(revision_id)["setup"]
    seals = {c["id"] for c in setup["components"] if c["role"] == "seal"}
    vertices = {v["id"]: v["xyz"] for v in setup["vertices"]}
    return [{"id": e["id"], "component": e["component"], "kind": e["kind"],
             "handle": e["source_handle"], "start": vertices[e["start"]], "end": vertices[e["end"]]}
            for e in setup["edges"] if e["component"] in seals]


@tool()
def save_original_drawing(revision_id: UUID, path: str, overwrite: bool = False) -> dict:
    """Save the drawing the model was imported from, unchanged, as a .dxf or .dwg file."""
    suffix = "." + revision(revision_id)["setup"]["source"]["kind"]
    target = target_file(path, suffix, overwrite)
    return write_file(target, raw("GET", f"revisions/{revision_id}/drawing").content)


# ------------------------------------------------ parts


@tool()
def assign_roles(revision_id: UUID, roles: dict[str, Role] | None = None) -> dict:
    """Say what each part is: seal, moving_panel (door), vehicle_body (body or retaining wall). Keys are part IDs.
    Without `roles` the rule 'door above, body below one seal' is applied when the drawing is unambiguous."""
    row = revision(revision_id)
    setup = row["setup"]
    if roles is None:
        roles = infer_roles(row)["roles"]
        if not roles:
            raise ValueError("Ambiguous geometry. Supply roles keyed by the inspected component IDs.")
    components = {c["id"]: c for c in setup["components"]}
    if not roles or roles.keys() - components.keys():
        raise ValueError("Supply roles for known component IDs.")
    if all(components[cid]["role"] == role for cid, role in roles.items()):
        return summary(row)
    for cid, role in roles.items():
        components[cid]["role"] = role
    return save(row)


@tool()
def move_parts(revision_id: UUID, components: list[str], dx: float = 0, dy: float = 0, rotate: float = 0,
               about: Point | None = None) -> dict:
    """Move parts of a 2D model: turn them by `rotate` degrees counterclockwise about `about` (default: their middle), then
    shift by dx, dy mm. Returns the new distance between every two parts as drawn (touching, overlapping or apart). The motion direction does not turn with a part; change it with
    change_settings. The mesh must be generated again. For the seal or panel of a clip model use place_part."""
    row = revision(revision_id)
    moved = api("POST", f"projects/{row['project']}/components/move", json={
        "base": row["id"], "components": components, "translate": [dx, dy], "rotate": rotate, "about": about})
    return {"revision": moved["id"], "part_ranges_mm": extents(moved["setup"]), "part_gaps": part_gaps(moved["id"])}


@tool()
def disable_parts(revision_id: UUID, components: list[str], disabled: bool = True) -> dict:
    """Leave parts of a 2D model out of the simulation without deleting them; disabled=false brings them back.
    A disabled part keeps its role, materials and settings. The mesh must match the parts in use, so generate it again
    (enabling the part again makes the earlier mesh valid again)."""
    row = revision(revision_id)
    known = {c["id"]: c for c in row["setup"]["components"]}
    if not components or set(components) - known.keys():
        raise ValueError("Supply known component IDs from inspect_model.")
    if all(known[cid].get("disabled", False) == disabled for cid in components):
        return summary(row)
    for cid in components:
        known[cid]["disabled"] = disabled
    return save(row)


@tool(REMOVE)
def delete_parts(revision_id: UUID, components: list[str]) -> dict:
    """Delete parts from a 2D model. restore_revision brings them back. To only leave them out of the simulation use disable_parts."""
    row = revision(revision_id)
    return {**summary(api("POST", f"projects/{row['project']}/components/remove",
                          json={"base": row["id"], "components": components})), "undo_with_revision": row["id"]}


@tool()
def set_holding_walls(revision_id: UUID, walls: Annotated[list[Stroke], Field(min_length=2, max_length=2)]) -> dict:
    """Draw the two fixed retaining walls of a holding-force model, each from one point to another in drawing mm.

    An insertion-force model does not need walls; draw them only when the real part has them."""
    row = revision(revision_id)
    return summary(api("POST", f"projects/{row['project']}/holding-walls", json={"base": row["id"], "strokes": walls}))


@tool()
def partition_region(revision_id: UUID, face: str, strokes: list[Stroke], apply: bool = False) -> dict:
    """Split one seal region with straight lines (drawing mm), so each side can have its own material.
    The first call only previews the split. Repeat it with apply=true to save the same split."""
    row = revision(revision_id)
    body = {"base": str(revision_id), "face": face, "strokes": strokes}
    plan = api("POST", "partition/preview", json={**body, "setup": row["setup"]})["plan"]
    if not apply or plan["status"] != "valid":
        return {"applied": False, "plan": plan, "revision": row["id"]}
    return {"applied": True, "plan": plan, **summary(api("POST", f"projects/{row['project']}/partition", json=body))}


@tool()
def assign_material(revision_id: UUID, faces: list[str], library_id: UUID, version: int) -> dict:
    """Assign one version of a library material to seal regions."""
    row = revision(revision_id)
    setup = row["setup"]
    seals = {c["id"] for c in setup["components"] if c["role"] == "seal"}
    eligible = {f["id"]: f for f in setup["faces"] if f["component"] in seals}
    if not faces or set(faces) - eligible.keys():
        raise ValueError("Choose region IDs of a part with the role seal. Assign the roles first.")
    entry = api("GET", f"materials/{library_id}")
    selected = next((v for v in entry["versions"] if v["version"] == version), None)
    if not selected or entry["archived"]:
        raise ValueError("Choose an active library entry and an existing version.")
    pinned = next((m for m in setup["materials"] if m.get("library_id") == entry["id"]
                   and m.get("library_version") == version), None)
    if pinned is None:
        pinned = {**selected["card"], "id": "mat" + uuid4().hex, "name": entry["name"],
                  "version": 1, "library_id": entry["id"], "library_version": version}
        setup["materials"].append(pinned)
    for fid in faces:
        eligible[fid]["material"] = pinned["id"]
    return save(row)


@tool()
def assign_material_by_name(revision_id: UUID, faces: list[str], name: str, version: int | None = None) -> dict:
    """Assign a library material by its exact name to seal regions. Default: its current version.
    A cavity region is filled only when the user says it contains an insert."""
    matches = [m for m in api("GET", "materials") if not m["archived"] and m["name"].strip().casefold() == name.strip().casefold()]
    if len(matches) != 1:
        raise ValueError("No unique active material with that name. Use list_materials to select a library ID.")
    entry = matches[0]
    pinned = entry["current_version"] if version is None else version
    result = assign_material(revision_id, faces, UUID(entry["id"]), pinned)
    return {**result, "assigned_material": {"name": entry["name"], "id": entry["id"], "version": pinned}}


# ------------------------------------------------ settings


@tool()
def change_settings(revision_id: UUID, changes: dict[str, Any]) -> dict:
    """Change any settings of a model in one step, for example {"door_stroke": 8, "mesh_size": 0.4}.
    The names, units and meanings for this model are in inspect_model under `settings`. `model_name` renames it."""
    row = revision(revision_id)
    setup = row["setup"]
    known = {**SETTINGS.get(simulation(setup), {}), "model_name": ("name", "", "Name of the model")}
    unknown = sorted(changes.keys() - known.keys())
    if unknown or not changes:
        raise ValueError(f"Unknown settings: {', '.join(unknown) or 'none given'}. This model has: {', '.join(known)}.")
    before = {}
    for name, value in changes.items():
        *parents, last = known[name][0].split(".")
        place = setup
        for key in parents:
            place = place[key]
        before[name], place[last] = place[last], value
    if setup["contact"].get("friction") is not None and any(n.startswith("friction_") for n in changes):
        raise ValueError("This old model has one common friction value and keeps it. Import the drawing again to set them separately.")
    saved = api("PUT", f"projects/{row['project']}", json={"base": row["id"], "setup": setup})
    now = settings(saved["setup"])
    return {"revision": saved["id"], "changed": {
        n: {"before": before[n], "now": now[n]["value"] if n in now else saved["setup"]["name"], "unit": known[n][1]} for n in changes}}


class PanelMotion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    angle: float
    stroke: float
    duration: float


@tool()
def configure_compression(revision_id: UUID, door: PanelMotion, body: PanelMotion,
                          thickness_mm: float, reporting_width_mm: float, mesh_size_mm: float) -> dict:
    """Set all main values of a 2D compression model at once: angles (degrees), strokes (mm), durations (s)."""
    if simulation(revision(revision_id)["setup"]) != "compression":
        raise ValueError("Select a 2D compression revision.")
    changed = change_settings(revision_id, {
        "door_direction": door.angle, "door_stroke": door.stroke, "door_time": door.duration,
        "body_direction": body.angle, "body_stroke": body.stroke, "body_time": body.duration,
        "thickness": thickness_mm, "reporting_width": reporting_width_mm, "mesh_size": mesh_size_mm})
    return {**summary(revision(changed["revision"])), "changed": changed["changed"]}


@tool()
def select_mounting_edges(revision_id: UUID, edges: list[str]) -> dict:
    """Choose the seal's drawing edges that hold it, as the user specified: the fixed edges (2D), the bonded footprint (OTR)
    or the straight clip face (clip model). IDs come from seal_edges. A Welt model finds its base by itself."""
    row = revision(revision_id)
    setup = row["setup"]
    kind = simulation(setup)
    if kind == "welt_followability":
        raise ValueError("A Welt model is held at the section origin. There is nothing to choose.")
    seals = {c["id"] for c in setup["components"] if c["role"] == "seal"}
    if not edges or set(edges) - {e["id"] for e in setup["edges"] if e["component"] in seals}:
        raise ValueError("Select known seal edges.")
    chosen = list(dict.fromkeys(edges))
    if kind == "otr_followability":
        setup["extrusion"]["otr"]["bond_edges"] = chosen
    elif kind == "clip_followability":
        setup["extrusion"]["clip"]["mount_edges"] = chosen
    else:
        next(s for s in setup["selections"] if s["id"] == setup["mounting"]["selection"])["entities"] = chosen
    return {**save(row), "mounting_edges": chosen}


# ------------------------------------------------ clip followability


def clip_setup(row):
    if simulation(row["setup"]) != "clip_followability":
        raise ValueError("This needs a clip followability model.")
    return row["setup"]["extrusion"]["clip"]


def clip_view(setup):
    return api("POST", "display", json=setup).get("clip") or {}


def clip_report(row):
    setup = row["setup"]
    view = clip_view(setup)
    facts = {c["id"]: c for c in view.get("clips", [])}
    return {"revision": row["id"], "seal": setup["extrusion"]["clip"]["seal"],
            "panel": setup["extrusion"]["clip"]["panel"] and setup["extrusion"]["clip"]["panel"]["placement"],
            "clips": [{**c, "start": facts.get(c["id"], {}).get("start"), "hole_position": facts.get(c["id"], {}).get("target"),
                       "travel": facts.get(c["id"], {}).get("displacement"), "issue": facts.get(c["id"], {}).get("issue")}
                      for c in setup["extrusion"]["clip"]["clips"]],
            "holes_found": len(view.get("holes", []))}


def put(row):
    return api("PUT", f"projects/{row['project']}", json={"base": row["id"], "setup": row["setup"]})


@tool()
def import_panel(revision_id: UUID, path: str) -> dict:
    """Import the rigid body panel of a clip model from a STEP or STL file (up to 96 MB). Holes are detected."""
    row = revision(revision_id)
    clip = clip_setup(row)
    info = upload("panels", source_file(path, {".stp", ".step", ".stl"}))
    clip["panel"] = {k: info[k] for k in ("kind", "filename", "digest", "triangles", "bounds")}
    for item in clip["clips"]:
        item["target"] = None
    saved = put(row)
    return {"revision": saved["id"], "panel": saved["setup"]["extrusion"]["clip"]["panel"], "holes": info["holes"],
            "next": "place_part, then set_clips"}


@tool()
def place_part(revision_id: UUID, part: Literal["seal", "panel"], translate: Vector | None = None,
               rotate: Vector | None = None, relative: bool = False) -> dict:
    """Place the seal or the panel of a clip model in 3D: rotate about its own origin around X, then Y, then Z (degrees), then
    translate (mm). relative=true adds to the current placement. Clips keep their holes when the panel moves."""
    row = revision(revision_id)
    clip = clip_setup(row)
    if part == "panel" and not clip["panel"]:
        raise ValueError("Import a panel first.")
    placement = clip["seal"] if part == "seal" else clip["panel"]["placement"]
    for key, value in (("translate", translate), ("rotate", rotate)):
        if value is not None:
            placement[key] = [a + b for a, b in zip(placement[key], value)] if relative else list(value)
    return clip_report(put(row))


@tool(READ)
def list_panel_holes(revision_id: UUID) -> list[dict]:
    """List the holes found in the imported panel: ID, size, shape and position with the current panel placement (mm)."""
    row = revision(revision_id)
    if not clip_setup(row)["panel"]:
        raise ValueError("Import a panel first.")
    return clip_view(row["setup"]).get("holes", [])


class Clip(BaseModel):
    model_config = ConfigDict(extra="forbid")
    station: float = Field(ge=0, description="Distance along the seal from its start, mm")
    offset: float = Field(default=0, description="Distance across the clip face from its middle, mm")
    name: str | None = None
    hole: str | None = Field(default=None, description="Hole ID from list_panel_holes")


@tool()
def set_clips(revision_id: UUID, clips: list[Clip] | None = None, pitch: Annotated[float, Field(gt=0)] | None = None,
              end_margin: Annotated[float, Field(ge=0)] = 10,
              match_holes: Literal["nearest", "straight_ahead", "keep"] = "nearest") -> dict:
    """Replace the clips of a clip model. Give `clips`, or `pitch` (mm) to space them evenly, centred on the seal.
    A clip without a hole ID gets the nearest hole in front of it (nearest), the panel point straight ahead (straight_ahead)
    or none (keep). Returns each clip's start, hole and travel: check these with the user."""
    row = revision(revision_id)
    spec, length = clip_setup(row), row["setup"]["extrusion"]["length"]
    if (clips is None) == (pitch is None):
        raise ValueError("Give either clips or pitch.")
    if clips is None:
        room = length - 2 * max(end_margin, spec["clip_length"] / 2)
        if room < 0:
            raise ValueError("The seal is shorter than its end margins.")
        count = min(64, int(room / pitch + 1e-9) + 1)
        clips = [Clip(station=round((length - (count - 1) * pitch) / 2 + i * pitch, 3)) for i in range(count)]
    spec["clips"] = [{"id": f"clip{i}", "name": c.name or f"Clip {i}", "station": c.station, "offset": c.offset, "target": None}
                     for i, c in enumerate(clips, 1)]
    if spec["panel"]:
        view = clip_view(row["setup"])
        holes = {h["id"]: h for h in view.get("holes", [])}
        facts = {c["id"]: c for c in view.get("clips", [])}
        taken = set()
        for item, wanted in zip(spec["clips"], clips):
            if wanted.hole is not None:
                if wanted.hole not in holes:
                    raise ValueError(f"Unknown hole {wanted.hole}. Use list_panel_holes.")
                item["target"] = holes[wanted.hole]["centre"]
                taken.add(wanted.hole)
        open_items = [item for item, wanted in zip(spec["clips"], clips) if wanted.hole is None]
        if match_holes == "straight_ahead":
            for item in open_items:
                item["target"] = facts[item["id"]].get("projected")
        elif match_holes == "nearest" and view.get("frame"):
            normal, pairs = view["frame"]["global_normal"], []
            for item in open_items:
                start = facts[item["id"]].get("start")
                for hole in holes.values() if start else ():
                    d = [a - b for a, b in zip(hole["global"], start)]
                    along = sum(a * b for a, b in zip(d, normal))
                    if along >= -1:
                        pairs.append((max(0.0, sum(v * v for v in d) - along ** 2) ** 0.5, item["id"], hole["id"]))
            done = {}
            for _, clip_id, hole_id in sorted(pairs):
                if clip_id not in done and hole_id not in taken:
                    done[clip_id] = hole_id
                    taken.add(hole_id)
            for item in open_items:
                if item["id"] in done:
                    item["target"] = holes[done[item["id"]]]["centre"]
    return clip_report(put(row))
