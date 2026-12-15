"""Deleting imported parts from 2D compression and holding-force models."""

import pytest

from packages.engineering import display, generate_mesh, two_panel_section
from packages.engineering.components import without_components
from packages.engineering.identity import mesh_compat
from test_holding import section


def test_removed_part_leaves_no_trace_and_the_rest_is_unchanged():
    p = section()
    panel_edge = next(e for e in p.edges if e.component == "panel")
    p.mesh.local = {panel_edge.id: 0.3}
    p.selections[0].entities.append(panel_edge.id)
    before = p.model_dump()
    out = without_components(p, ["panel"])
    assert p.model_dump() == before
    assert [c.id for c in out.components] == ["ws", "holding-wall-1", "holding-wall-2"]
    assert out.edges == [e for e in p.edges if e.component != "panel"]
    assert {v.id for v in p.vertices} - {v.id for v in out.vertices} == {panel_edge.start, panel_edge.end}
    assert out.faces == p.faces and out.materials == p.materials
    assert out.mesh.local == {} and panel_edge.id not in out.selections[0].entities
    assert out.is_holding and mesh_compat(out) != mesh_compat(p)
    assert all(item["component"] != "panel" for item in display(out)["primitives"])


def test_deleting_the_body_panel_returns_compression_to_one_step():
    p = two_panel_section()
    assert p.analysis.mode == "body_then_door"
    body = next(c.id for c in p.components if c.role == "vehicle_body")
    out = without_components(p, [body])
    assert out.analysis.mode == "door_only"
    assert generate_mesh(out)["elements"]


def test_shared_boundary_stays_with_the_remaining_region():
    from packages.engineering.model import Component
    from packages.engineering.partition import commit
    p, _ = commit(section(), "rubber", [((2, -1), (2, 4))], seed="split")
    # Make the second region its own part that owns the common edge.
    p.components.append(Component(id="insert", name="Insert", role="seal"))
    first, second = p.faces
    second.component = "insert"
    tokens = [{t.removeprefix("-") for loop in f.loops for t in loop} for f in (first, second)]
    for edge in p.edges:
        if edge.id in tokens[1]:
            edge.component = "insert"
    out = without_components(p, ["insert"])
    assert out.faces == [first]
    common = tokens[0] & tokens[1]
    assert common and {e.component for e in out.edges if e.id in common} == {"ws"}
    assert not {e.id for e in out.edges} & (tokens[1] - tokens[0])


def test_last_unknown_and_followability_parts_are_refused():
    from test_welt import seal
    p = section()
    with pytest.raises(ValueError, match="At least one part"):
        without_components(p, [c.id for c in p.components])
    with pytest.raises(ValueError, match="no longer in the model"):
        without_components(p, ["missing"])
    welt = seal()
    with pytest.raises(ValueError, match="only in 2D"):
        without_components(welt, [welt.components[0].id])


def test_route_saves_a_new_revision_and_keeps_the_old_one(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from services import store
    from services.api.main import app
    monkeypatch.setenv("SEAL_DATA", str(tmp_path / "data"))
    with TestClient(app, base_url="http://127.0.0.1") as client:
        original = store.save(section().model_dump(mode="json"))
        other = store.save(section().model_dump(mode="json"))
        route = f"/api/projects/{original['project']}/components/remove"
        assert client.post(route, json={"base": other["id"], "components": ["panel"]}).status_code == 409
        saved = client.post(route, json={"base": original["id"], "components": ["panel"]})
        assert saved.status_code == 200, saved.text
        assert "panel" not in [c["id"] for c in saved.json()["setup"]["components"]]
        assert client.post(route, json={"base": original["id"], "components": ["panel"]}).status_code == 409
        assert store.revision(original["id"])["setup"] == original["setup"]
