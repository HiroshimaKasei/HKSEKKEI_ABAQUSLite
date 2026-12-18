"""Results: figures, peaks, comparison, files and the result page."""

import math
import webbrowser
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field

from bench import READ, URL, api, raw, source_file, target_file, tool, write_file

Multiplier = Annotated[float, Field(ge=0, allow_inf_nan=False)]
Points = Annotated[int, Field(ge=2, le=500)]


@tool(READ)
def run_figures(run_job: UUID, points: Points = 25) -> dict:
    """The main figures of a run with results, also a failed one: peak and final force per step, largest displacement,
    stress and contact pressure, the force-displacement curve with `points` rows, and Welt, OTR or clip measurements.
    `progress.stopped` says where a failed run stopped (step, share and stroke in mm). Quote units, thickness, reporting
    width and availability with the numbers."""
    return api("GET", f"jobs/{run_job}/figures", params={"points": points})


@tool(READ)
def field_peaks(run_job: UUID, field: str = "Mises", frame: int = -1, count: Annotated[int, Field(ge=1, le=50)] = 5,
                part: str = "") -> dict:
    """Where a field is largest in one frame (-1 is the last), with the position in the undeformed drawing.
    Fields: Mises, S11, S22, S12, LE11, Umag, U1, U2, CPRESS ... `part` limits it to one part, such as WS-1 (the seal)."""
    return api("GET", f"jobs/{run_job}/peaks", params={"field": field, "frame": frame, "count": count, "part": part})


@tool(READ)
def compare_runs(run_jobs: Annotated[list[UUID], Field(min_length=2, max_length=12)]) -> dict:
    """Put the main figures of several runs side by side, with the settings that differ between their models."""
    from model_tools import revision, settings, simulation

    rows, used = [], []
    for job in run_jobs:
        figures = api("GET", f"jobs/{job}/figures", params={"points": 2})
        setup = revision(api("GET", f"jobs/{job}")["revision"])["setup"]
        used.append({"simulation": simulation(setup), **{k: v["value"] for k, v in settings(setup).items()},
                     "materials": sorted({m["name"] for m in setup["materials"] if m["id"] in {f["material"] for f in setup["faces"]}})})
        rows.append({k: figures[k] for k in ("run", "name", "model", "execution", "notice", "solver", "extraction", "availability",
                                             "force_unit", "force_basis", "thickness_mm", "reporting_width_mm", "forces", "run_wide_maxima")})
    names = list(dict.fromkeys(k for u in used for k in u))
    differ = {k: [u.get(k) for u in used] for k in names if any(u.get(k) != used[0].get(k) for u in used)}
    comparable = len({(r["force_unit"], r["force_basis"], r["thickness_mm"], r["reporting_width_mm"]) for r in rows}) == 1
    return {"runs": rows, "different_settings": differ, "forces_comparable": comparable,
            "note": "" if comparable else "Force units, thickness or reporting width differ: do not compare the forces directly."}


@tool(READ)
def result_index(run_job: UUID) -> dict:
    """Read the raw result index: steps, frames, history and measurement definitions, without nodes and elements.
    run_figures is shorter and usually enough."""
    index = api("GET", f"jobs/{run_job}/artifacts/results.json")
    index["instances"] = [{"name": i["name"], "nodes": len(i["nodes"]), "elements": len(i["elements"])}
                          for i in index.get("instances", [])]
    return index


@tool()
def open_results(run_job: UUID | None = None, display_multiplier: Multiplier = 1,
                 result_path: str | None = None) -> dict:
    """Show a run, or a local .aqresult file, to the user in the browser at the given display multiplier."""
    if (run_job is None) == (result_path is None):
        raise ValueError("Supply exactly one run_job or result_path.")
    if result_path is not None:
        job = api("POST", "files/result/open", json={"path": str(source_file(result_path, {".aqresult"}))})
        run_job = UUID(job["id"])
    else:
        job = api("GET", f"jobs/{run_job}")
    if not job["result"]["available"]:
        raise ValueError(f"Results unavailable: {job['status']}, extraction {job['extraction']}.")
    url = f"{URL}/#results/{run_job}"
    if display_multiplier != 1:
        url += f"/{display_multiplier}"
    return {"run_job": str(run_job), "browser_launch_requested": webbrowser.open_new_tab(url), "url": url,
            "result_state": job["result_state"], "display_multiplier": display_multiplier}


@tool()
def save_result_file(run_job: UUID, folder: str | None = None) -> dict:
    """Save a finished run as a portable .aqresult file. Default folder: next to its model file. An existing file is kept."""
    job = api("GET", f"jobs/{run_job}")
    if job["output_dir"] and folder is None:
        return api("POST", f"jobs/{run_job}/result-file", json={})
    return api("POST", "files/result/package", json={"job": str(run_job), "folder": folder})


Export = Literal["history_csv", "input_deck", "section_dwg", "parts_zip", "welt_solid_stl", "welt_section_dxf", "welt_base_dxf",
                 "welt_stations_csv", "otr_surface_dxf", "otr_section_dxf", "otr_mesh_dxf"]
SUFFIX = {"input_deck": ".inp"}


@tool()
def export_result(run_job: UUID, kind: Export, path: str, frame: int = -1, scale: Annotated[float, Field(ge=0, le=1000)] = 1,
                  parts: list[str] | None = None, mirror: bool = False, overwrite: bool = False) -> dict:
    """Save a file from a run. history_csv: forces over time. input_deck: the Abaqus .inp that was solved. section_dwg: deformed
    2D outline at `frame`. parts_zip: force, pressure and outline per part (2D). welt_*, otr_*: 3D shape files; `mirror` adds
    the other half of a Welt. otr_mesh_dxf takes a mesh job instead of a run."""
    suffix = SUFFIX.get(kind, "." + kind.rsplit("_", 1)[1])
    target = target_file(path, suffix, overwrite)
    if kind == "otr_mesh_dxf":
        return write_file(target, raw("GET", f"meshes/{run_job}/otr-surface.dxf").content)
    if kind == "input_deck":
        return write_file(target, raw("GET", f"jobs/{run_job}/artifacts/analysis.inp").content)
    job = api("GET", f"jobs/{run_job}")
    if not job["result"]["available"]:
        raise ValueError(f"Results unavailable: {job['status']}, extraction {job['extraction']}.")
    generation = job["result"]["generation"]
    if kind == "history_csv":
        place = f"results/{generation}" if generation else "artifacts"
        return write_file(target, raw("GET", f"jobs/{run_job}/{place}/history.csv").content)
    index = result_index(run_job)
    number = len(index["frames"]) + frame if frame < 0 else frame
    query = {"generation": generation, "frame": number}
    route = {
        "section_dwg": ("profile.dwg", {"scale": scale}),
        "parts_zip": ("component-exports.zip", {"scale": scale, "instances": ",".join(
            parts or [i["name"] for i in index["instances"]])}),
        "welt_solid_stl": ("welt-export/solid.stl", {"mirror": mirror}),
        "welt_section_dxf": ("welt-export/section-xy.dxf", {"mirror": mirror}),
        "welt_base_dxf": ("welt-export/base-xz.dxf", {"mirror": mirror}),
        "welt_stations_csv": ("welt-measurements/stations.csv", {}),
        "otr_surface_dxf": ("otr-export/surface.dxf", {}),
        "otr_section_dxf": ("otr-export/section-xy.dxf", {}),
    }[kind]
    return {**write_file(target, raw("GET", f"jobs/{run_job}/{route[0]}", params={**query, **route[1]}).content), "frame": number}


@tool(READ)
def final_closing_load(run_job: UUID, display_multiplier: Multiplier = 1) -> dict:
    """The door's closing load at the completed end of a 2D compression run with one seal and one door: the recorded force with
    its unit, and a separately labelled value at the display multiplier. Incomplete runs are refused."""
    job = api("GET", f"jobs/{run_job}")
    if (job["solver"] != "Succeeded" or job["extraction"] != "Succeeded"
            or job["result_state"] != "complete" or not job["result"]["available"]):
        raise ValueError(f"Final load unavailable: solver {job['solver']}, extraction {job['extraction']}, "
                         f"results {job['result_state']}.")
    generation = job["result"]["generation"]
    path = f"results/{generation}" if generation else "artifacts"
    index = api("GET", f"jobs/{run_job}/{path}/results.json")
    instances = [item["name"].upper() for item in index.get("instances", [])]
    if (index.get("dimension") != "2D" or index.get("welt") or index.get("otr")
            or sum(name.startswith("WS-") for name in instances) != 1
            or sum(name.startswith("PANEL-") for name in instances) != 1):
        raise ValueError("Final closing load requires a single W/S and one door in a 2D compression result.")
    if index.get("availability", "complete") != "complete":
        raise ValueError("The published result is incomplete.")
    steps = index.get("steps") or []
    closing = index.get("closing") or {}
    door = next((s for s in steps if s.get("role") == "door"), closing)
    frames = [f for f in index.get("frames", []) if (f.get("step_id") or f.get("step") or "").lower() == "closing"]
    # Earlier one-step results can have unnamed rows; require independent evidence of their owning step.
    single_step = (not index.get("body") and len(steps) <= 1 and frames
                   and len(frames) == len(index["frames"]))
    fallback_step = "closing" if single_step else ""
    samples = [r for r in index.get("history", []) if (r.get("step_id") or r.get("step") or fallback_step).lower() == "closing"
               and r.get("role") in (None, "door")]
    if not samples:
        raise ValueError("No measured Closing door history is available.")
    last = max(samples, key=lambda r: r["time"])
    end_times = []
    if steps and all(s.get("duration_s") is not None for s in steps):
        end_times.append(sum(s["duration_s"] for s in steps))
    if frames:
        end_times.append(max(f["total_time"] if f.get("total_time") is not None else f["time"] for f in frames))
    if not end_times or not math.isclose(last["time"], max(end_times), rel_tol=1e-6, abs_tol=1e-9):
        raise ValueError("The door history does not establish a measurement at the end of Closing.")
    force = last.get("force")
    if force is None or not math.isfinite(force) or not index.get("force_unit"):
        raise ValueError("The final projected force or its unit is unavailable.")
    if not door.get("direction"):
        raise ValueError("The archive does not identify the closing projection axis.")
    scaled = force * display_multiplier
    if not math.isfinite(scaled):
        raise ValueError("The display multiplier exceeds the measurable numeric range.")
    return {"run": str(run_job), "generation": generation, "execution": index["mode"],
            "step": last.get("step") or "Closing", "total_time_s": last["time"],
            "panel_instance": door.get("instance"), "reference_node": door.get("reference_label"),
            "closing_direction_xy": door.get("direction"), "projection": "signed RF along closing direction",
            "closing_displacement_mm": last.get("displacement"), "archived_load": force,
            "display_multiplier": display_multiplier, "display_load": scaled,
            "unit": index["force_unit"], "force_normalization": index.get("force_normalization"),
            "force_basis": index.get("force_basis"), "reporting_width_mm": index.get("reporting_width_mm"),
            "thickness_mm": index.get("thickness_mm", index.get("thickness"))}
