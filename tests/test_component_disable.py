"""Parts left out of the simulation (無効) without deleting them."""

import json

import pytest

from packages.engineering import Project, active, generate_mesh, two_panel_section
from packages.engineering.components import part_gaps, without_components
from packages.engineering.holding import validate_setup, with_walls
from packages.engineering.identity import mesh_compat, mesh_inputs
from test_holding import section


def disable(project, *ids):
    data = project.model_dump(mode="json")
    for component in data["components"]:
        component["disabled"] = component["id"] in ids
    return Project.model_validate(data)


def body_of(project):
    return next(c.id for c in project.components if c.role == "vehicle_body")


def test_an_enabled_model_is_used_as_it_is_and_keeps_its_mesh_identity():
    p = two_panel_section()
    assert active(p) is p
    old = p.model_dump(mode="json")
    for component in old["components"]:
        del component["disabled"]  # a revision saved before this setting existed
    assert mesh_compat(Project.model_validate(old)) == mesh_compat(p)
    assert "disabled" not in json.dumps(mesh_inputs(p))


def test_a_disabled_part_simulates_like_a_deleted_one_and_returns_unchanged():
    p = two_panel_section()
    body = body_of(p)
    off = disable(p, body)
    assert off.analysis.mode == "door_only" and p.analysis.mode == "body_then_door"
    assert off.edges == p.edges and off.faces == p.faces
    assert active(off) == without_components(p, [body])
    assert mesh_compat(off) == mesh_compat(without_components(p, [body])) != mesh_compat(p)
    mesh = generate_mesh(active(off))
    assert mesh["elements"] and body not in {e["component"] for e in mesh["elements"]}
    back = disable(off)
    assert back == p and mesh_compat(back) == mesh_compat(p)
    assert all(body not in gap["parts"] for gap in part_gaps(off))


def test_a_spare_panel_no_longer_blocks_holding_force():
    p = section()
    data = p.model_dump(mode="json")
    data["components"].append({"id": "spare", "name": "Spare panel", "role": "moving_panel"})
    edge = next(e for e in data["edges"] if e["component"] == "panel")
    data["edges"].append({**edge, "id": "spare-edge", "component": "spare"})
    both = Project.model_validate(data)
    with pytest.raises(ValueError, match="one moving panel"):
        validate_setup(active(both))
    validate_setup(active(disable(both, "spare")))


def test_walls_may_cross_a_disabled_part():
    p = section()
    ends = {v.id: v.xyz[:2] for v in p.vertices}
    panel = next(e for e in p.edges if e.component == "panel")
    a, b = ends[panel.start], ends[panel.end]
    middle = [(a[i] + b[i]) / 2 for i in (0, 1)]
    crossing = ((middle[0] - 0.01, middle[1] - 0.01), (middle[0] + 0.01, middle[1] + 0.011))
    far = ((500, 0), (500, 5))
    with pytest.raises(ValueError, match="moving panel"):
        with_walls(p, [crossing, far])
    assert with_walls(disable(p, "panel"), [crossing, far])


def test_the_last_part_and_followability_parts_stay_enabled():
    from test_welt import seal
    p = section()
    with pytest.raises(ValueError, match="must stay enabled"):
        disable(p, *[c.id for c in p.components])
    welt = seal()
    with pytest.raises(ValueError, match="only in 2D|must stay enabled"):
        disable(welt, welt.components[0].id)


def test_route_worker_and_readiness_leave_the_part_out(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from services import store
    from services.api.main import app
    from services.worker.__main__ import once
    monkeypatch.setenv("SEAL_DATA", str(tmp_path / "data"))
    with TestClient(app, base_url="http://127.0.0.1") as client:
        original = store.save(two_panel_section().model_dump(mode="json"))
        body = body_of(two_panel_section())
        setup = client.get(f"/api/revisions/{original['id']}").json()["setup"]
        next(c for c in setup["components"] if c["id"] == body)["disabled"] = True
        saved = client.put(f"/api/projects/{original['project']}", json={"base": original["id"], "setup": setup})
        assert saved.status_code == 200, saved.text
        rid = saved.json()["id"]
        assert client.get(f"/api/revisions/{rid}/picture.png").status_code == 200
        ready = client.get(f"/api/revisions/{rid}/readiness").json()
        assert ready["counts"]["components"] == len(setup["components"]) - 1
        assert [s["id"] for s in ready["steps"]["steps"]] == ["closing"]
        job = client.post("/api/meshes", json={"revision": rid, "token": store.new_id()}).json()
        assert once("test")
        done = client.get("/api/jobs/" + job["id"]).json()
        assert done["status"] == "Completed", done["diagnostic"]
        folder = store.job_dir(job["id"])
        assert body not in {e["component"] for e in json.loads((folder / "mesh.json").read_text("utf-8"))["elements"]}
        # The record of what was asked keeps the part and its setting.
        kept = json.loads((folder / "setup.json").read_text("utf-8"))["components"]
        assert [c["disabled"] for c in kept if c["id"] == body] == [True]


def test_abaqus_input_matches_a_model_without_the_part(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from services import store
    from services.api.main import app
    from support import prepared
    monkeypatch.setenv("SEAL_DATA", str(tmp_path / "data"))
    full = two_panel_section()
    body = body_of(full)
    decks = {}
    with TestClient(app, base_url="http://127.0.0.1") as client:
        for name, setup in (("full", full), ("disabled", disable(full, body)), ("deleted", without_components(full, [body]))):
            _, deck, _ = prepared(client, store.save(setup.model_dump(mode="json")))
            decks[name] = (store.job_dir(deck["id"]) / "analysis.inp").read_text("utf-8")
    assert "BODY-1" in decks["full"]
    assert decks["disabled"] == decks["deleted"] != decks["full"]
