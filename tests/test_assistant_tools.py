"""App functions added for the MCP assistant: move, undo, pictures, figures and licenses."""

import os
import struct
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import fake_abaqus
import support
from integrations.abaqus import launcher
from packages.engineering import mesh_compat, two_panel_section
from packages.engineering.components import moved_components
from packages.engineering.geometry import sample_edges
from packages.engineering.model import Project
from services import pictures, store
from test_holding import section

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setenv("SEAL_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("SIMPLIFY_ABAQUS_LAUNCHER", str(fake_abaqus.install(tmp_path)))
    from services.api.main import app

    store.initialize()
    return TestClient(app, base_url="http://127.0.0.1")


def box(project, component):
    curves = sample_edges(project)
    points = [p for e in project.edges if e.component == component for p in curves[e.id]]
    return [min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points)]


def test_a_part_moves_alone_and_turns_about_its_middle():
    p = two_panel_section()
    before = p.model_dump()
    x0, y0, x1, y1 = box(p, "panel")
    out = moved_components(p, ["panel"], 3, 2)
    assert p.model_dump() == before
    assert box(out, "panel") == pytest.approx([x0 + 3, y0 + 2, x1 + 3, y1 + 2])
    assert box(out, "seal") == box(p, "seal") and mesh_compat(out) != mesh_compat(p)
    assert (out.motion, out.faces, out.selections) == (p.motion, p.faces, p.selections)
    upright = moved_components(p, ["panel"], rotate=90)
    xs = {v.xyz[0] for v in upright.vertices} - {v.xyz[0] for v in p.vertices}
    assert box(upright, "panel")[0] == box(upright, "panel")[2] and len(xs) <= 1


def test_arcs_turn_with_their_centre_and_a_full_turn_changes_nothing():
    p = two_panel_section()
    out = moved_components(p, ["seal"], rotate=37, about=(0, 0))
    back = moved_components(out, ["seal"], rotate=-37, about=(0, 0))
    for a, b in zip(p.vertices, back.vertices):
        assert a.xyz == pytest.approx(b.xyz, abs=1e-9)
    assert Project.model_validate(out.model_dump()) == out


def test_gaps_between_parts_need_no_mesh():
    from packages.engineering.components import part_gaps

    p = two_panel_section()
    gaps = {tuple(g["parts"]): g for g in part_gaps(p)}
    before = gaps["seal", "panel"]
    assert before["state"] == "apart" and before["gap_mm"] > 0
    closer = moved_components(p, ["panel"], dy=-before["gap_mm"])
    assert {tuple(g["parts"]): g["state"] for g in part_gaps(closer)}["seal", "panel"] == "touching"
    inside = moved_components(p, ["panel"], dy=-before["gap_mm"] - 0.5)
    assert {tuple(g["parts"]): g["state"] for g in part_gaps(inside)}["seal", "panel"] == "overlapping"


def test_bonded_unknown_and_3d_parts_are_refused():
    from packages.engineering.model import Component
    from packages.engineering.partition import commit
    from test_welt import seal

    p, _ = commit(section(), "rubber", [((2, -1), (2, 4))], seed="split")
    p.components.append(Component(id="insert", name="Insert", role="seal"))
    p.faces[1].component = "insert"
    with pytest.raises(ValueError, match="Insert"):
        moved_components(p, ["ws"], 1, 0)
    assert moved_components(p, ["ws", "insert"], 1, 0)
    for ids in ([], ["nothing"]):
        with pytest.raises(ValueError, match="in the model"):
            moved_components(p, ids, 1, 0)
    with pytest.raises(ValueError, match="2D"):
        moved_components(seal(), [seal().components[0].id], 1, 0)


def test_move_and_undo_are_new_revisions(api):
    first = support.create_model(api, "Moved")
    route = f"/api/projects/{first['project']}"
    moved = support.post(api, route + "/components/move", {"base": first["id"], "components": ["panel"], "translate": [0, 1]})
    assert api.get(f"/api/workspace/{first['project']}/head").json() == {"revision": moved["id"]}
    stale = api.post(route + "/components/move", json={"base": first["id"], "components": ["panel"], "translate": [0, 1]})
    assert stale.status_code == 409
    undone = support.post(api, route + "/restore-revision", {"base": moved["id"], "revision": first["id"]})
    assert undone["setup"] == first["setup"] and undone["number"] == 3
    other = support.create_model(api, "Other")
    refused = api.post(route + "/restore-revision", json={"base": undone["id"], "revision": other["id"]})
    assert refused.status_code == 409


def size(response):
    assert response.status_code == 200, response.text
    assert response.content[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", response.content[16:24])


def test_pictures_and_figures_from_model_to_result(api):
    row = support.create_model(api, "Drawn")
    revision, deck, mesh = support.prepared(api, row)
    assert size(api.get(f"/api/revisions/{revision['id']}/picture.png")) == (pictures.WIDTH, pictures.HEIGHT)
    assert api.get(f"/api/revisions/{revision['id']}/picture.png?region=0,0,5,5").content != api.get(
        f"/api/revisions/{revision['id']}/picture.png").content
    for bad in ("region=1,2,3", "region=5,5,0,0", "region=a,b,c,d", "region=0,0,nan,1"):
        assert api.get(f"/api/revisions/{revision['id']}/picture.png?{bad}").status_code == 422
    size(api.get(f"/api/meshes/{mesh['id']}/picture.png"))
    report = api.get(f"/api/meshes/{mesh['id']}/report").json()
    assert report["elements"] == sum(report["types"].values()) and report["fixed_nodes"] > 0
    assert api.get(f"/api/jobs/{deck['id']}/figures").status_code == 409

    run = support.start_run(api, revision, deck)
    while store.job(run["id"])["status"] != "Completed":
        support.run_worker()
    figures = api.get(f"/api/jobs/{run['id']}/figures?points=7").json()
    step = figures["forces"][0]
    assert figures["force_unit"] == "N" and len(figures["force_curve"]["rows"]) == 7
    assert figures["force_curve"]["rows"][-1][3] == step["final_force"]
    assert "MANUFACTURED" in figures["notice"]
    size(api.get(f"/api/jobs/{run['id']}/picture.png?field=Umag&frame=0"))
    peaks = api.get(f"/api/jobs/{run['id']}/peaks?field=U2&part=WS-1&count=3").json()
    assert len(peaks["largest"]) == 3 and abs(peaks["largest"][0]["value"]) == max(abs(peaks["minimum"]), abs(peaks["maximum"]))
    assert api.get(f"/api/jobs/{run['id']}/picture.png?field=Mises").status_code == 422
    assert api.get(f"/api/jobs/{run['id']}/peaks?field=U2&part=NOPE").status_code == 422
    assert api.get(f"/api/jobs/{run['id']}/peaks?field=U2&frame=999").status_code == 422


def test_element_stress_peak_is_the_stored_maximum_and_the_picture_uses_the_mean():
    from services import insight

    stored = {"displacements": {}, "fields": {"S": {"components": ["S11", "S22"], "values": [
        {"instance": "WS-1", "position": "INTEGRATION_POINT", "element": 1, "data": [1.0, -4.0]},
        {"instance": "WS-1", "position": "INTEGRATION_POINT", "element": 1, "data": [3.0, 2.0]}]}}}
    assert [v for *_, v, _ in insight.samples(stored, "s22")] == [-4.0, 2.0]
    assert insight.values(stored, "S11") == {"nodal": False, "values": {("WS-1", 1): 2.0}}
    assert insight.field_names(stored) == ["S11", "S22"] and insight.unit("S11") == "MPa"


def test_a_shortened_curve_still_shows_the_peak_of_a_sudden_release():
    from services import insight

    rows = [{"force": float(i)} for i in range(1001)]
    rows[356]["force"] = 5000.0
    short = insight.thin(rows, 40, [rows[356]])
    assert 40 <= len(short) <= 41 and rows[356] in short
    assert (short[0], short[-1]) == (rows[0], rows[-1])
    assert [r["force"] for r in short if r is not rows[356]] == sorted(r["force"] for r in short if r is not rows[356])
    assert insight.thin(rows[:5], 40) == rows[:5]


LMSTAT = """\
Users of abaqus:  (Total of 12 licenses issued;  Total of 8 licenses in use)
    somebody PC-1 PC-1 (v62.2) (server/27000 1234), start Wed 12/16 9:37, 8 licenses
Users of cae:  (Total of 1 license issued;  Total of 0 licenses in use)
"""


def test_license_counts_without_names(api, tmp_path, monkeypatch):
    answer = tmp_path / "lmstat.txt"
    answer.write_text(LMSTAT, encoding="utf-8")
    command = tmp_path / ("ask.cmd" if os.name == "nt" else "ask")
    command.write_text(f'@"{sys.executable}" -c "print(open(r\'{answer}\').read())"\r\n', encoding="ascii")
    monkeypatch.setenv("SIMPLIFY_ABAQUS_LAUNCHER", str(command))
    body = api.get("/api/licenses?cpus=1")
    data = body.json()
    assert data["features"]["abaqus"] == {"issued": 12, "used": 8, "free": 4}
    assert (data["tokens_needed"], data["enough_free"]) == (5, False)
    assert "somebody" not in body.text
    answer.write_text("No such feature exists.", encoding="utf-8")
    unknown = api.get("/api/licenses?cpus=1").json()
    assert unknown["known"] is False and unknown["enough_free"] is None
    assert [launcher.tokens(n) for n in (1, 2, 4, 8, 16)] == [5, 6, 8, 12, 16]


@pytest.mark.skipif(not (ROOT / ".local" / "mcp-venv" / "Scripts" / "python.exe").is_file(),
                    reason="the optional MCP environment is not installed")
@pytest.mark.parametrize("script", ["check_compression_tools.py", "check_tools.py"])
def test_mcp_server_checks(script):
    done = subprocess.run([str(ROOT / ".local" / "mcp-venv" / "Scripts" / "python.exe"), str(ROOT / "integrations" / "mcp" / script)],
                          cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600,
                          env={**{k: v for k, v in os.environ.items() if k != "SEAL_DATA"}, "SEAL_TEST_PYTHON": sys.executable})
    assert done.returncode == 0, done.stderr[-5000:]
