"""Insertion force alone: the holding-force insertion without the withdrawal after it."""
import json

import pytest

from integrations.abaqus import deck, results
from integrations.abaqus.interchange import align_histories, result_header
from packages.engineering import fixture
from packages.engineering.holding import WALL_IDS, validate_setup, wall_path_issues
from packages.engineering.identity import mesh_compat
from packages.engineering.mesh import generate_mesh
from packages.engineering.model import Project
from services import progress, store
from test_holding import section


def insertion(walls=False):
    p = section()
    p.analysis.mode = "insertion_force"
    if not walls:
        p.components = [c for c in p.components if c.id not in WALL_IDS]
        p.edges = [e for e in p.edges if e.component not in WALL_IDS]
        p.vertices = [v for v in p.vertices if not v.id.startswith("holding-wall")]
    return Project.model_validate(p.model_dump(mode="json"))


def written(p, mesh=None):
    mesh = mesh or generate_mesh(p)
    fixed = fixture.from_edges(mesh, p.selections[0].entities)
    return mesh, fixed, deck.write_inp(p, mesh, fixed)


def test_the_insertion_step_is_the_holding_insertion_step():
    holding, alone = section(), insertion(walls=True)
    mesh, _, both = written(holding)
    _, _, only = written(alone, mesh)
    model, first, _ = both.split("*Step,")
    parts = only.split("*Step,")
    assert len(parts) == 2 and "Withdrawal" not in only
    assert parts[1] == first
    assert parts[0].splitlines()[2:] == model.splitlines()[2:]
    assert parts[0].splitlines()[1] == "Abaqus QOL insertion force: insertion only"


def test_switching_the_withdrawal_keeps_the_mesh():
    assert mesh_compat(section()) == mesh_compat(insertion(walls=True))
    assert mesh_compat(insertion()) != mesh_compat(insertion(walls=True))


def test_walls_are_not_needed(tmp_path):
    p = insertion()
    validate_setup(p)
    assert wall_path_issues(p) == []
    mesh, fixed, text = written(p)
    assert len(mesh["component_instances"]) == 2
    assert "BODY" not in text and "WSFIX, 1, 2" in text.split("*Step,")[1]
    assert "PANEL_1_RP, 1, 1, 0.5" in text
    results.write_metadata(p, mesh, tmp_path, fixed)
    meta = json.loads((tmp_path / "result-metadata.json").read_text())
    assert [s["id"] for s in meta["steps"]] == ["insertion"]
    assert meta["closing"]["stroke_mm"] == 0.5
    assert result_header(meta, "ABAQUS", [])["analysis_mode"] == "insertion_force"
    series = {"U1": [(0, 0), (1, 0)], "U2": [(0, 0), (1, -0.5)],
              "RF1": [(0, 0), (1, 0)], "RF2": [(0, 0), (1, -2)]}
    rows = align_histories(series, meta, 1, step="Insertion", motion=meta["steps"][0])
    assert rows[-1]["displacement"] == pytest.approx(0.5)
    assert rows[-1]["force"] == pytest.approx(200)


def test_the_force_is_stored_at_every_full_increment():
    """The peak of a sudden release was between two stored points at the field interval."""
    p = insertion()
    mesh = generate_mesh(p)
    for duration, cap, frames in ((0.1, "0.0001", "0.005"), (5.0, "0.005", "0.02"), (40.0, "0.02", "0.02")):
        p.motion.duration = duration
        _, _, text = written(p, mesh)
        assert f"*Output, history, time interval={cap}\n" in text
        assert f"*Output, field, time interval={frames}\n" in text
        # Never shorter than the largest increment, which would shorten the increments.
        assert float(cap) >= min(duration / 1000, 0.02)


def test_setup_rules():
    p = insertion(walls=True)
    p.components.append(p.components[-1].model_copy(update={"id": "third"}))
    with pytest.raises(ValueError, match="at most two fixed walls") as caught:
        validate_setup(p)
    assert caught.value.code == "holding.insertion_invalid"
    q = insertion()
    q.analysis.mode = "holding_force"
    with pytest.raises(ValueError, match="two retaining walls"):
        validate_setup(q)
    # The unused withdrawal stroke no longer decides whether the path is clear.
    r = insertion(walls=True)
    r.analysis.holding.withdrawal_stroke = 9999
    r.analysis.holding.transverse = "guided"
    validate_setup(r)


def test_type_and_plan_follow_the_mode():
    setup = insertion().model_dump(mode="json")
    assert [s["name"] for s in progress.plan_from_setup(setup)] == ["Insertion"]
    assert store.simulation_kind("plane_stress", "insertion_force") == "insertion_force"
    assert store.simulation_kind("plane_stress", "holding_force") == "holding_force"


def test_new_model_and_readiness(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from services.api.main import app
    monkeypatch.setenv("SEAL_DATA", str(tmp_path / "data"))
    with TestClient(app, base_url="http://127.0.0.1") as client:
        made = client.post("/api/projects", json={"name": "Insertion", "simulation": "insertion_force"})
        assert made.status_code == 200, made.text
        assert made.json()["setup"]["analysis"]["mode"] == "insertion_force"
        saved = store.save(insertion().model_dump(mode="json"))
        ready = client.get("/api/revisions/" + saved["id"] + "/readiness").json()
        assert ready["steps"]["mode"] == "insertion_force"
        assert [s["id"] for s in ready["steps"]["steps"]] == ["insertion"]
        assert not [f for f in ready["findings"] if f["code"].startswith("holding.")]
        # The mode switch is an ordinary setup change on the same model.
        setup = section().model_dump(mode="json")
        base = store.save(setup)
        setup["analysis"]["mode"] = "insertion_force"
        changed = client.put("/api/projects/" + base["project"], json={"base": base["id"], "setup": setup})
        assert changed.status_code == 200, changed.text
        assert changed.json()["setup"]["analysis"]["mode"] == "insertion_force"
