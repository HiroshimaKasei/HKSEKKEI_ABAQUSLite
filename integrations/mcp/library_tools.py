"""Material library, STEP conversion, settings and the application itself."""

import json
import subprocess
import time
import webbrowser
from typing import Annotated, Any, Literal
from uuid import UUID

import httpx
from pydantic import Field

from bench import READ, REMOVE, ROOT, URL, api, raw, source_file, target_file, tool, upload, write_file

# ------------------------------------------------ materials


@tool(READ)
def list_materials(search: str = "", include_archived: bool = False) -> list[dict]:
    """List library materials with their law, family and current version. A card without density cannot run."""
    return [{"id": m["id"], "name": m["name"], "current_version": m["current_version"], "law": m["card"]["model"],
             "family": m["card"]["family"], "density": m["card"]["density"], "archived": m["archived"], "used_by": m["usage_count"]}
            for m in api("GET", "materials", params={"query": search, "include_archived": include_archived})]


@tool(READ)
def read_material(material_id: UUID, version: int | None = None) -> dict:
    """Read all values of one material version, its notes, its source and where it is used."""
    entry = api("GET", f"materials/{material_id}")
    chosen = next((v for v in entry["versions"] if v["version"] == (version or entry["current_version"])), None)
    if chosen is None:
        raise ValueError(f"Versions: {', '.join(str(v['version']) for v in entry['versions'])}.")
    card = {k: v for k, v in chosen["card"].items() if v not in (None, [])}
    return {"id": entry["id"], "name": entry["name"], "archived": entry["archived"], **{**chosen, "card": card},
            "versions": [{"version": v["version"], "note": v["note"], "created": v["created"]} for v in entry["versions"]],
            "usage": entry["usage"]}


CARD = """`card` needs model, color (#RRGGBB), density (t/mm3, rubber is about 1.2e-9) and family (polymer or metal), and:
    linear_elastic: young (MPa), poisson. neo_hookean: c10 (MPa), d1 (1/MPa).
    hyperfoam_test: test_data, at least 3 rows of [nominal stress MPa, axial nominal strain, lateral nominal strain]."""


@tool(description=f"""Add a material to the library from values the user gave or a test report contains. Never estimate values.
    Write where they come from in `source`. {CARD}""")
def add_material(name: str, card: dict[str, Any], source: Annotated[str, Field(min_length=3, max_length=200)]) -> dict:
    made = api("POST", "materials", json={"name": name, "card": card, "note": source})
    return read_material(UUID(made["id"]))


@tool(description=f"""Add a new version of a library material, or rename it. Earlier versions and models using them stay as they
    are. `card` is the complete new card; read_material shows the current one. {CARD}""")
def update_material(material_id: UUID, source: Annotated[str, Field(min_length=3, max_length=200)],
                    card: dict[str, Any] | None = None, name: str | None = None) -> dict:
    api("PUT", f"materials/{material_id}", json={"name": name, "card": card, "note": source})
    return read_material(material_id)


@tool()
def copy_material(material_id: UUID, name: str) -> dict:
    """Copy a library material under a new name."""
    return read_material(UUID(api("POST", f"materials/{material_id}/duplicate", json={"name": name})["id"]))


@tool()
def archive_material(material_id: UUID, archived: bool = True) -> dict:
    """Hide a material from the library, or bring it back with archived=false. Nothing is deleted."""
    entry = api("POST", f"materials/{material_id}/{'archive' if archived else 'restore'}")
    return {k: entry[k] for k in ("id", "name", "archived", "current_version")}


@tool()
def register_model_materials(revision_id: UUID, material_ids: list[str] | None = None) -> list[dict]:
    """Put materials that exist only inside a model into the library. Default: all of them."""
    return api("POST", "materials/import", json={"revision": str(revision_id), "material_ids": material_ids or []})


@tool(READ)
def preview_cae_library(path: str) -> dict:
    """Read an Abaqus/CAE material library (.lib) without adding anything. Returns a key for every material."""
    found = upload("material-library/cae/preview", source_file(path, {".lib"}))
    keep = ("key", "name", "parent", "category")
    return {**{k: v for k, v in found.items() if k != "cards"}, "cards": [
        {**{k: c.get(k) for k in keep}, "usable": c["assessment"]["available"], "law": c["assessment"].get("law"),
         "missing": c["assessment"].get("reasons") or c["assessment"].get("reason")} for c in found["cards"]]}


@tool()
def import_cae_library(path: str, keys: list[str], family: Literal["polymer", "metal"] = "polymer",
                       families: dict[str, Literal["polymer", "metal"]] | None = None) -> dict:
    """Add chosen materials of an Abaqus/CAE library (.lib, units N-mm-s-tonne) to the library, with all source data.
    `families` sets polymer or metal per key."""
    return upload("material-library/cae/import", source_file(path, {".lib"}), keys=json.dumps(keys), family=family,
                  families=json.dumps(families or {}))


@tool()
def export_cae_library(folder: str, material_ids: list[str] | None = None) -> dict:
    """Save the original Abaqus/CAE library files that library materials came from to a folder."""
    return api("POST", "material-library/cae/export", json={"folder": folder, "material_ids": material_ids or []})


# ------------------------------------------------ STEP to mesh

Element = Literal["C3D10H", "C3D10", "C3D10M", "C3D10MH", "C3D4H", "C3D4", "S3", "S3R", "R3D3"]


@tool()
def convert_step(path: str | None = None, part: UUID | None = None, size: Annotated[float, Field(gt=0)] | None = None,
                 element: Element | None = None, smallest_edge: Annotated[float, Field(gt=0)] | None = None,
                 save_as: str | None = None, overwrite: bool = False, wait_s: Annotated[int, Field(ge=0, le=240)] = 150) -> dict:
    """Convert a STEP part to an Abaqus mesh and save it as an .inp file for File > Import > Model in Abaqus/CAE.
    Give `path` the first time and `part` afterwards. `size` in mm (default: suggested from the wall thickness).
    Elements: C3D10H rubber (default), C3D10 metal or plastic, C3D10M/MH contact, C3D4(H) quick trial but too stiff, S3(R) shell
    of the outside, R3D3 rigid surface. Halving the size makes about 8 times more elements.
    If it is still running when the time is over, call it again with the same `part` and no size."""
    if (path is None) == (part is None):
        raise ValueError("Give either path or part.")
    target = target_file(save_as, ".inp", overwrite) if save_as else None
    row = upload("stepmesh", source_file(path, {".stp", ".step"})) if path else api("GET", f"stepmesh/{part}")
    route = "stepmesh/" + row["id"]
    geometry, previous = row["geometry"], row["request"]
    new = {"size": size or (previous or {}).get("size") or geometry["suggested_size"],
           "element": element or (previous or {}).get("element") or ("C3D10H" if geometry["solid"] else "S3")}
    new["shortest"] = smallest_edge or (
        previous["shortest"] if previous and size in (None, previous["size"]) else float(f"{new['size'] / 2:.3g}"))
    same = previous and all(previous[k] == v for k, v in new.items())
    state = row["status"]["state"]
    if state == "running" and not same:
        raise ValueError("This part is being meshed with other values. Wait for it, or stop it with cancel_step.")
    if state != "running" and not (same and state == "completed"):
        row = api("POST", route + "/mesh", json=new)
    end = time.monotonic() + wait_s
    while row["status"]["state"] == "running" and time.monotonic() < end:
        time.sleep(1)
        row = api("GET", route)
    result = step_report(row)
    if target and row["status"]["state"] == "completed":
        result["file"] = write_file(target, raw("GET", route + "/part.inp").content)
    return result


def step_report(row):
    result = {"part": row["id"], "filename": row["filename"], "geometry": row["geometry"], "settings": row["request"],
              "state": row["status"]["state"], "phase": row["status"]["phase"], "page": f"{URL}/#step-mesh/{row['id']}"}
    if row["status"]["state"] == "failed":
        result["error"] = {k: row["status"].get(k) for k in ("code", "detail")}
    if row["result"]:
        result["mesh"] = row["result"]["parts"]
        result["note"] = ("quality_min: 1 is perfect, below 0.1 is bad. quality_low counts bad elements. The file has the set "
                          "ALL_ELEMENTS and the surface OUTER_SKIN, but no material or section.")
    return result


@tool(READ)
def step_parts(part: UUID | None = None) -> dict:
    """List the imported STEP parts, or read one: its CAD size, wall thickness, mesh settings, state and mesh quality."""
    return step_report(api("GET", f"stepmesh/{part}")) if part else {"parts": api("GET", "stepmesh")}


@tool(REMOVE)
def cancel_step(part: UUID) -> dict:
    """Stop the meshing of a STEP part. The imported part stays."""
    return step_report(api("POST", f"stepmesh/{part}/cancel", json={}))


@tool(REMOVE)
def delete_step_part(part: UUID) -> dict:
    """Delete an imported STEP part and its mesh from Abaqus-Lite. The original file and saved .inp files stay."""
    name = api("GET", f"stepmesh/{part}")["filename"]
    api("POST", f"stepmesh/{part}/delete", json={})
    return {"deleted": name}


# ------------------------------------------------ application


@tool(READ)
def workbench_status() -> dict:
    """Start here: is Abaqus-Lite running, its GitHub version and whether a newer one exists, is Abaqus found, can DWG files be
    read, and what is running now."""
    try:
        health = api("GET", "health")
    except ValueError as exc:
        return {"running": False, "detail": str(exc), "next": "start_workbench"}
    from run_tools import list_activity

    able = api("GET", "capabilities")
    return {"running": True, "url": URL, "version": api("GET", "version"),
            "abaqus": {"found": able["abaqus"] == "Configured", "detail": able["abaqusDetail"], "path": able["abaqusPath"]},
            "dwg_reader": able["dwg"], "active_jobs": list_activity()}


@tool()
def start_workbench() -> dict:
    """Open the Abaqus-Lite window if it is not running, and wait until it is ready."""
    status = workbench_status()
    if status["running"]:
        return status
    python, script = ROOT / ".venv" / "Scripts" / "pythonw.exe", ROOT / "scripts" / "desktop.py"
    if not python.is_file():
        raise ValueError("Abaqus-Lite is not installed here. Ask the user to run install-abaqus-lite.cmd.")
    # Its own process group and no shared pipes: the window must outlive this server.
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen([str(python), str(script), "--port", str(httpx.URL(URL).port)], cwd=ROOT, creationflags=flags, close_fds=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    end = time.monotonic() + 90
    while time.monotonic() < end:
        time.sleep(1)
        status = workbench_status()
        if status["running"]:
            return status
    raise ValueError("Abaqus-Lite did not start within 90 seconds. Ask the user to open it from the desktop icon.")


@tool()
def show_in_app(page: Literal["dashboard", "workspace", "results", "materials", "step-mesh", "diagnostics", "settings"],
                id: UUID | None = None) -> dict:
    """Open a page for the user in the browser. `id`: project for workspace, run for results, part for step-mesh.
    A model page that is already open follows your edits by itself."""
    url = f"{URL}/#{page}" + (f"/{id}" if id else "")
    return {"url": url, "opened": webbrowser.open_new_tab(url)}


@tool(READ)
def check_for_updates() -> dict:
    """Ask GitHub whether a newer Abaqus-Lite exists. Updates are applied when the user closes the window and starts it again.
    `update.state` says why this PC could not update, for example busy (`update.jobs` are not finished),
    sign_in, offline, no_git or local_changes. `update.detail` and `update.files` give the reason of a failed install."""
    return api("POST", "version/check", json={})


@tool(READ)
def read_settings() -> dict:
    """Read the app settings (Abaqus launcher, default CPUs, default mesh sizes, updates) and the data folder."""
    return api("GET", "settings")


@tool()
def change_app_settings(cpus: Annotated[int, Field(ge=1, le=32)] | None = None, abaqus_launcher: str | None = None,
                        mesh_size_2d: float | None = None, mesh_size_3d: float | None = None, lengthwise_size_3d: float | None = None,
                        default_simulation: str | None = None, check_updates: bool | None = None,
                        drawing_join_mm: Annotated[float, Field(ge=0.000001, le=0.1)] | None = None) -> dict:
    """Change the app's default settings, only as the user asked. An Abaqus launcher path is checked first; an empty one means
    automatic. drawing_join_mm: drawing curve ends closer than this are joined in later imports (standard 0.02). Values not
    given stay."""
    body = api("GET", "settings")["settings"]
    if abaqus_launcher:
        checked = api("POST", "settings/launcher/check", json={"path": abaqus_launcher})
        if not checked["ok"]:
            raise ValueError(checked["message"])
    for group, key, value in (("solver", "cpus", cpus), ("solver", "launcher", abaqus_launcher), ("defaults", "mesh_size_2d", mesh_size_2d),
                              ("defaults", "mesh_size_3d", mesh_size_3d), ("defaults", "axial_size_3d", lengthwise_size_3d),
                              ("defaults", "simulation", default_simulation), ("updates", "check_on_launch", check_updates),
                              ("imports", "join_tolerance", drawing_join_mm)):
        if value is not None:
            body[group][key] = value
    return api("PUT", "settings", json=body)


@tool()
def open_data_folder() -> dict:
    """Show the folder with all Abaqus-Lite data in Windows Explorer."""
    return api("POST", "settings/open-data-folder", json={})


@tool()
def create_desktop_shortcut() -> dict:
    """Place the Abaqus-Lite icon on the user's desktop, if it is not there."""
    status = api("GET", "settings/desktop-shortcut")
    return status if status["exists"] or not status["available"] else api("POST", "settings/desktop-shortcut", json={})


# ------------------------------------------------ guidance

COMMON_END = [
    "check_readiness: fix every blocker. Show the user the gaps and warnings.",
    "prepare_analysis with a .aqmodel path the user agrees to. Show view_picture of the mesh.",
    "Tell the user the main settings, the element count and license_status. Start submit_run only if they asked for the run.",
    "wait_for_job, then run_figures, field_peaks and view_picture of the result. If it fails: diagnose_run.",
    "Suggest a second run with a finer mesh before the number is used.",
]
GUIDES = {
    "compression": {
        "answers": "How much force closes the door against the seal, and how does the seal deform?",
        "ask_the_user": ["section drawing (DXF or DWG): closed seal outlines, door and body as open lines on layer PANEL", "material of each region", "which edges are fixed to the body",
                         "closing stroke and direction", "friction, if not 0.7"],
        "steps": ["import_drawing, then view_picture of the model.",
                  "assign_roles: seal, moving_panel (door), vehicle_body (body panel, optional). delete_parts removes drawing leftovers; disable_parts only leaves them out of the simulation.",
                  "If the parts overlap or are too far apart: move_parts, and read the part_gaps it returns.",
                  "Two materials in one region: partition_region. Then assign_material_by_name.",
                  "change_settings: strokes, directions, friction, thickness, reporting width, mesh size.",
                  "seal_edges and select_mounting_edges for the fixed edges.", *COMMON_END]},
    "insertion_force": {
        "answers": "How much force pushes the panel into the clip-shaped seal? The panel stays in; it is not pulled out.",
        "ask_the_user": ["section drawing with the panel in its start position", "material of each region", "which edges are held during insertion",
                         "insertion stroke and direction", "friction, if not 0.7"],
        "steps": ["import_drawing with simulation=insertion_force, then view_picture.", "assign_roles: seal and moving_panel (the inserted panel).",
                  "assign_material_by_name, change_settings (insertion stroke and direction).",
                  "select_mounting_edges: these nodes stay fixed for the whole run.", *COMMON_END]},
    "holding_force": {
        "answers": "How much force inserts the panel into the clip-shaped seal, and how much pulls it out?",
        "ask_the_user": ["section drawing with the panel in its start position", "material of each region", "retaining wall positions",
                         "insertion and withdrawal strokes"],
        "steps": ["import_drawing with simulation=holding_force, then view_picture.", "assign_roles: seal and moving_panel (the inserted panel).",
                  "set_holding_walls: two fixed lines that hold the seal, unless the drawing has them.",
                  "assign_material_by_name, change_settings (insertion and withdrawal).",
                  "select_mounting_edges: these nodes are fixed during insertion only.", *COMMON_END]},
    "welt_followability": {
        "answers": "Does a welt seal follow a curved flange without collapsing?",
        "ask_the_user": ["section drawing with its base at the origin", "material of each region", "bend direction (right, left, up, down), bend radius, end angle, seal length"],
        "steps": ["import_drawing with simulation=welt_followability.", "assign_roles: the one part is the seal. assign_material_by_name.",
                  "change_settings: seal_length, bend_direction, bend_radius, end_angle, mesh sizes.", *COMMON_END]},
    "otr_followability": {
        "answers": "Does a bonded seal stay seated on the floor and wall around a curve?",
        "ask_the_user": ["section drawing", "material of each region", "bonded edges", "floor and wall dimensions, radius, end angle"],
        "steps": ["import_drawing with simulation=otr_followability.", "assign_roles: the one part is the seal. assign_material_by_name.",
                  "seal_edges and select_mounting_edges for the bonded footprint.",
                  "change_settings: radius, lengths, tilt, wall and floor.", *COMMON_END]},
    "clip_followability": {
        "answers": "How does a straight seal deform when its clips are pulled into the holes of a body panel?",
        "ask_the_user": ["section drawing", "material of each region", "panel STEP or STL file", "clip pitch or positions",
                         "where the seal starts relative to the panel"],
        "steps": ["import_drawing with simulation=clip_followability.", "assign_roles and assign_material_by_name.",
                  "select_mounting_edges for the straight clip face.", "import_panel, then list_panel_holes.",
                  "place_part for the seal and the panel. Check view_picture from iso, front and top.",
                  "set_clips by pitch or by position. Check each travel.", *COMMON_END]},
    "step_to_mesh": {
        "answers": "How do I get a STEP part that Abaqus cannot mesh into Abaqus?",
        "ask_the_user": ["STEP file", "rubber, metal, shell or rigid", "where to save the .inp file"],
        "steps": ["convert_step with path. The default size gives one to two elements through an average wall.",
                  "view_picture of step_cad and step_mesh. Check quality_low is 0 and the volume matches the CAD.",
                  "convert_step with part and save_as to write the .inp file.",
                  "In Abaqus/CAE: File > Import > Model, then assign section and material."]},
}


@tool(READ)
def simulation_guide(kind: Literal["compression", "insertion_force", "holding_force", "welt_followability", "otr_followability", "clip_followability",
                                   "step_to_mesh"] | None = None) -> dict:
    """The steps for one simulation type, with the tools to use and what to ask the user. Without `kind`: what each type answers."""
    return GUIDES[kind] if kind else {name: guide["answers"] for name, guide in GUIDES.items()}
