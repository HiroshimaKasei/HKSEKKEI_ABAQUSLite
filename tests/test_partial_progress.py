"""A run that stops part-way keeps its results up to the stop, for every simulation type.

Each case is a fake ODB in which Abaqus saved the frames before a failure. The
real extractor publishes them as a partial result, and the progress read from
that result names the step where the run stopped and how far it got.
"""

from types import SimpleNamespace
import json

import pytest

from integrations.abaqus.extract_odb import extract
from services.progress_reached import reached


def _instance(name, dimension):
    xyz = (lambda label: (float(label), 0.0)) if dimension == "2D" else (lambda label: (float(label), 0.0, 0.0))
    nodes = [SimpleNamespace(label=label, coordinates=xyz(label)) for label in (1, 2, 3)]
    kind = "CPS3" if dimension == "2D" else "C3D4"
    elements = [SimpleNamespace(label=1, type=kind, connectivity=(1, 2, 3))]
    return SimpleNamespace(name=name, nodes=nodes, elements=elements)


def _u(instance, dimension, shift):
    labels = ("U1", "U2") if dimension == "2D" else ("U1", "U2", "U3")
    data = (0.0, shift) if dimension == "2D" else (0.0, shift, 0.0)
    return SimpleNamespace(componentLabels=labels, type="VECTOR", values=[
        SimpleNamespace(instance=instance, position="NODAL", nodeLabel=label, precision="SINGLE_PRECISION",
                        data=data, elementLabel=None, localCoordSystem=None) for label in (1, 2, 3)])


def _odb(instance_name, dimension, saved):
    """``saved``: (step name, start total time, [local times of saved frames])."""
    instance = _instance(instance_name, dimension)
    steps, frame_id = {}, 0
    for name, start, times in saved:
        frames = []
        for local in times:
            frame_id += 1
            frames.append(SimpleNamespace(frameValue=local, incrementNumber=frame_id, frameId=frame_id,
                                          fieldOutputs={"U": _u(instance, dimension, -local)}))
        steps[name] = SimpleNamespace(name=name, totalTime=start, frames=frames, historyRegions={})
    return SimpleNamespace(rootAssembly=SimpleNamespace(instances={instance_name: instance}), steps=steps)


def _metadata(dimension, steps, instance, **blocks):
    return {
        "units": {"length": "mm", "force": "N", "time": "s"}, "dimension": dimension, "placement": {},
        "sets": {}, "thickness": 1.0, "reporting_width_mm": 1.0, "force_normalization": "total",
        "schema_version": 4, "requested": ["U"], "closing": {"role": "door", "steps": steps},
        "steps": steps, "body": None, "door_pressure": {"enabled": False},
        "assembly": {"door": None, "body": None}, "fixture": {}, "regions": {},
        "panel_reference": {"instance": instance, "label": 1}, "solver_outcome": "Failed", **blocks,
    }


SECTION = dict(stations=[0.0], stride=3, section_nodes=[1, 2, 3], target=[[0.0, 0.0, 0.0]])
CASES = {
    # 2D compression: 10 mm closing, solver stopped at 72 % (7.2 mm).
    "compression": ("2D", "PANEL-1", [{"name": "Closing", "id": "closing", "role": "door", "stroke_mm": 10.0,
                                        "duration_s": 1.0}], {},
                    [("Closing", 0.0, [0.0, 0.5, 0.72])], ("Closing", 0.72, 7.2)),
    # 2D holding force: insertion finished, withdrawal stopped at 30 % of 12 mm.
    "holding_force": ("2D", "PANEL-1", [
        {"name": "Insertion", "id": "insertion", "role": "door", "stroke_mm": 7.0, "duration_s": 1.0},
        {"name": "Withdrawal", "id": "withdrawal", "role": "door", "stroke_mm": 12.0, "duration_s": 1.0}],
        {"analysis_mode": "holding_force"},
        [("Insertion", 0.0, [0.0, 0.5, 1.0]), ("Withdrawal", 1.0, [0.0, 0.3])], ("Withdrawal", 0.3, 3.6)),
    # 3D Welt: the single followability step stopped at 40 %.
    "welt_followability": ("3D", "WS-1", [{"name": "Followability", "id": "followability", "duration_s": 1.0}],
                           {"welt": {**SECTION, "guide": [1], "base": [], "reference_height": 1.0,
                                    "length": 100.0, "radius": 80.0, "tangent_angle": 40.0}},
                           [("Followability", 0.0, [0.0, 0.2, 0.4])], ("Followability", 0.4, None)),
    # 3D OTR: seating finished, followability stopped at 60 %.
    "otr_followability": ("3D", "WS-1", [{"name": "Seating", "id": "seating", "duration_s": 1.0},
                                         {"name": "Followability", "id": "followability", "duration_s": 1.0}],
                          {"otr": {**SECTION, "section_angles": [0.0], "base_tilt": 0.0, "wall_offset": 1.0,
                                   "wall_angle": 100.0, "wall_height": 5.0}},
                          [("Seating", 0.0, [0.0, 1.0]), ("Followability", 1.0, [0.0, 0.6])],
                          ("Followability", 0.6, None)),
    # Clip installation: the 4 mm clip ramp stopped at 25 % (1 mm).
    "clip_followability": ("3D", "WS-1", [{"name": "Installation", "id": "installation", "duration_s": 1.0}],
                           {"clip": {"clips": [{"name": "C1", "start": [0, 0, 0], "target": [0, -4, 0],
                                                "displacement": [0.0, -4.0, 0.0]}]}},
                           [("Installation", 0.0, [0.0, 0.25])], ("Installation", 0.25, 1.0)),
}


@pytest.mark.parametrize("kind", CASES)
def test_a_failed_run_keeps_its_results_up_to_the_stop(kind, tmp_path):
    dimension, instance, steps, blocks, saved, (step, fraction, millimetres) = CASES[kind]
    extract(_odb(instance, dimension, saved), _metadata(dimension, steps, instance, **blocks), tmp_path)
    index = json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))
    assert index["availability"] == "partial"
    assert index["solver_outcome"] == "Failed"
    assert index["last_step"] == step
    assert len(index["frames"]) == sum(len(times) for _name, _start, times in saved)
    progress = reached(index)
    stopped = progress["stopped"]
    assert stopped["step"] == step and stopped["fraction"] == pytest.approx(fraction)
    assert stopped["field_fraction"] == pytest.approx(fraction)
    if millimetres is None:
        assert stopped["reached_mm"] is None
    else:
        assert stopped["reached_mm"] == pytest.approx(millimetres)
    assert not progress["complete"]
    states = [s["state"] for s in progress["steps"]]
    assert states[:-1] == ["complete"] * (len(states) - 1) and states[-1] == "stopped"


def _index(steps, frames, history=()):
    return {"steps": steps, "frames": frames, "history": list(history)}


def test_measured_history_reaches_past_the_last_field_frame():
    # Field frames are saved every 0.2 s; the force history goes on to 0.72 s.
    steps = [{"name": "Closing", "id": "closing", "stroke_mm": 10.0, "duration_s": 1.0}]
    frames = [{"step": "Closing", "step_id": "closing", "local_time": t} for t in (0.0, 0.2, 0.4, 0.6)]
    history = [{"step": "Closing", "step_id": "closing", "time": t, "displacement": -10 * t}
               for t in (0.0, 0.2, 0.4, 0.6, 0.72)]
    stopped = reached(_index(steps, frames, history))["stopped"]
    assert stopped["basis"] == "measured"
    assert stopped["reached_mm"] == pytest.approx(7.2) and stopped["fraction"] == pytest.approx(0.72)
    assert stopped["field_mm"] == pytest.approx(6.0) and stopped["field_fraction"] == pytest.approx(0.6)


def test_a_later_step_is_not_started_and_a_finished_run_is_complete():
    steps = [{"name": "Body seating", "id": "bodyseating", "stroke_mm": 10.0, "duration_s": 1.0},
             {"name": "Closing", "id": "closing", "stroke_mm": 8.0, "duration_s": 2.0}]
    stopped = reached(_index(steps, [{"step_id": "bodyseating", "local_time": 0.95}]))
    assert [s["state"] for s in stopped["steps"]] == ["stopped", "not_started"]
    assert stopped["stopped"]["reached_mm"] == pytest.approx(9.5)
    assert stopped["stopped"]["basis"] == "prescribed"
    finished = reached(_index(steps, [{"step_id": "bodyseating", "local_time": 1.0},
                                      {"step_id": "closing", "local_time": 2.0}]))
    assert finished["complete"] and finished["stopped"] is None
    assert [s["reached_mm"] for s in finished["steps"]] == [10.0, 8.0]


def test_a_run_that_stops_between_steps_stops_at_the_start_of_the_next():
    steps = [{"name": "Insertion", "id": "insertion", "stroke_mm": 7.0, "duration_s": 1.0},
             {"name": "Withdrawal", "id": "withdrawal", "stroke_mm": 12.0, "duration_s": 1.0}]
    index = {**_index(steps, [{"step_id": "insertion", "local_time": 1.0}]), "availability": "partial"}
    progress = reached(index)
    assert [s["state"] for s in progress["steps"]] == ["complete", "stopped"]
    assert progress["stopped"]["step"] == "Withdrawal" and progress["stopped"]["reached_mm"] == 0.0
    # A complete result with the same frames has no stopping point.
    assert reached({**index, "availability": "complete"})["stopped"] is None


def test_a_failed_run_whose_motion_finished_reports_its_last_step():
    steps = [{"name": "Closing", "id": "closing", "stroke_mm": 10.0, "duration_s": 1.0}]
    history = [{"step_id": "closing", "time": t, "displacement": -10 * t} for t in (0.0, 0.5, 1.0)]
    index = {**_index(steps, [{"step_id": "closing", "local_time": 0.5}], history), "availability": "partial"}
    stopped = reached(index)["stopped"]
    assert stopped["step"] == "Closing" and stopped["state"] == "complete"
    assert stopped["field_mm"] == pytest.approx(5.0) and stopped["field_fraction"] == pytest.approx(0.5)


@pytest.mark.parametrize("formulation, mode, kind", [
    ("plane_stress", "compression", "compression"),
    ("plane_stress", None, "compression"),
    ("plane_stress", "holding_force", "holding_force"),
    ("plane_stress", "insertion_force", "insertion_force"),
    ("welt_followability", None, "welt_followability"),
    ("otr_followability", None, "otr_followability"),
    ("clip_followability", None, "clip_followability"),
    ("extrusion_preview", None, "extrusion_preview"),
])
def test_each_run_names_its_simulation_type(formulation, mode, kind):
    from services.store import simulation_kind

    assert simulation_kind(formulation, mode) == kind


def test_a_result_without_planned_steps_reports_nothing():
    assert reached({"frames": [{"local_time": 0.5}]}) == {"steps": [], "stopped": None, "complete": False}
