"""License-free checks for clip-mounted seal followability (implicit dynamic)."""

import json
import math
import struct

import numpy as np
import pytest

from integrations.abaqus import deck
from integrations.abaqus.clip import deck_issue, fixture_labels, metadata
from packages.engineering import clip, generate_mesh, mesh_compat
from packages.engineering.geometry import display
from packages.engineering.model import (
    ClipFollowability,
    ClipPanel,
    ClipSpec,
    Placement,
    Project,
)
from test_welt import seal


def curved_panel(y0=-5.0, radius=200.0):
    """A cylindrical panel below the synthetic seal, bowed along local Z."""
    xs, zs = np.linspace(-30, 30, 31), np.linspace(-20, 80, 51)

    def y(z):
        return y0 - (radius - math.sqrt(radius**2 - (z - 30) ** 2))

    tris = []
    for i in range(len(xs) - 1):
        for j in range(len(zs) - 1):
            a = [xs[i], y(zs[j]), zs[j]]
            b = [xs[i + 1], y(zs[j]), zs[j]]
            c = [xs[i + 1], y(zs[j + 1]), zs[j + 1]]
            d = [xs[i], y(zs[j + 1]), zs[j + 1]]
            tris += [[a, b, c], [a, c, d]]
    return np.asarray(tris, float)


def clip_seal(stations=(5, 30, 55), panel=None):
    data = seal().model_dump()
    data["formulation"] = "clip_followability"
    data["extrusion"] = {"length": 60, "axial_size": 2.0, "clip": {}}
    p = Project.model_validate(data)
    tris = curved_panel() if panel is None else panel
    p.extrusion.clip = ClipFollowability(
        panel=ClipPanel(kind="stl", digest="0" * 64, triangles=len(tris), bounds=clip.bounds(tris)),
        clips=[ClipSpec(id=f"c{i}", name=f"Clip {i}", station=s) for i, s in enumerate(stations, 1)],
    )
    return p, tris


def with_projected_targets(p, tris):
    view = display(p, panel=clip.simplify(tris, 1.0))
    for entry in view["clip"]["clips"]:
        item = next(c for c in p.extrusion.clip.clips if c.id == entry["id"])
        item.target = entry["projected"]
    return view


def test_placement_round_trip_and_rotation_order():
    placement = Placement(translate=(10, -5, 2), rotate=(90, 0, 90))
    point = [1.0, 2.0, 3.0]
    placed = clip.place_point(placement, point)
    # X then Z: (1,2,3) -> X90 (1,-3,2) -> Z90 (3,1,2), then translate.
    assert placed == pytest.approx([13, -4, 4])
    assert clip.unplace_point(placement, placed) == pytest.approx(point)


def test_clip_face_frame_and_plate_orientation():
    p, _ = clip_seal()
    edges = clip.mount_edges(p)
    frame = clip.face_frame(p, edges)
    # The synthetic seal's base runs along X at Y = 0 with material above it.
    assert frame["normal"] == pytest.approx([0, -1])
    assert frame["half_width"] > 2
    spec = p.extrusion.clip
    nodes, conn, inner, drive = clip.clip_plate(spec, frame, spec.clips[1], 60)
    assert inner == "S1" and len(nodes) == 18 and len(conn) == 4
    assert all(clip._hex_volume([nodes[n] for n in c]) > 0 for c in conn)
    assert all(abs(nodes[n][1]) < 1e-12 for c in conn for n in c[:4])  # inner face on the seal
    assert nodes[drive] == pytest.approx([0, -spec.clip_thickness, 30])
    with pytest.raises(ValueError, match="beyond the end"):
        clip.clip_plate(spec, frame, ClipSpec(id="x", name="X", station=59), 60)
    with pytest.raises(ValueError, match="wider"):
        clip.clip_plate(spec, frame, ClipSpec(id="x", name="X", station=30, offset=50), 60)


def test_projected_holes_mesh_and_dynamic_deck():
    p, tris = clip_seal()
    view = with_projected_targets(p, tris)
    assert [c["projected"][1] for c in view["clip"]["clips"]] == pytest.approx(
        [-5 - (200 - math.sqrt(200**2 - 25**2)), -5, -5 - (200 - math.sqrt(200**2 - 25**2))], abs=0.2
    )
    assert any(prim["entity"] == "clip-panel" for prim in view["primitives"])
    view = display(p, panel=clip.simplify(tris, 1.0))
    assert {f"clip-path-c{i}" for i in (1, 2, 3)} <= {prim["entity"] for prim in view["primitives"]}
    assert view["clip"]["clips"][1]["displacement"] == pytest.approx([0, -4.3, 0], abs=1e-6)
    mesh = generate_mesh(p, tris)
    data = mesh["clip"]
    assert set(mesh["counts"]) == {"C3D8R", "C3D8RH"}  # foam stays non-hybrid
    assert data["panel"]["faces"] and data["panel"]["clearance"] == pytest.approx(5, abs=0.05)
    for entry in data["clips"]:
        assert entry["displacement"][0] == pytest.approx(0, abs=1e-9)
        assert entry["displacement"][2] == pytest.approx(0, abs=1e-9)
    labels = fixture_labels(mesh)
    assert labels == ["CLIPS-1:14", "CLIPS-1:32", "CLIPS-1:50"]
    inp = deck.write_inp(p, mesh, labels)
    assert "*Dynamic\n0.0001, 1, 1e-13" in inp
    assert "nlgeom=YES, amplitude=RAMP, inc=100000, unsymm=YES" in inp
    assert "*Tie, name=CLIP_TIE, adjust=yes\nCLIPS-1.CLIP_FACE, WS-1.MOUNT" in inp
    assert "*Part, name=CLIPS" in inp and "*Element, type=C3D8R\n1, " in inp.split("*Part, name=CLIPS")[1]
    assert "*Element, type=R3D3, elset=FACETS" in inp and "PANEL-1.RP, ENCASTRE" in inp
    assert "*Contact Inclusions, ALL EXTERIOR" in inp and "*Friction, slip tolerance=0.005\n0.7," in inp
    assert inp.count("CLIPS-1.DRIVE_") == 9
    assert "*Density" in inp.split("*Material, name=CLIP_STEEL")[0]  # seal cards carry density
    meta = metadata(p, mesh)
    assert meta["sets"]["mounting"] == "CLIP_DRIVE"
    assert meta["steps"] == [{"name": "Installation", "id": "installation", "duration_s": 1.0}]
    assert set(meta["regions"]) == {"WS-1", "CLIPS-1", "PANEL-1"}
    assert len(meta["regions"]["CLIPS-1"]) == 12
    with pytest.raises(ValueError, match="driven clip nodes"):
        deck.write_inp(p, mesh, labels[:1])
    p.extrusion.clip.clips[0].target = None
    missing = generate_mesh(p, tris)
    with pytest.raises(ValueError, match="Pick a panel hole"):
        deck.write_inp(p, missing, fixture_labels(missing))


def test_seal_placement_moves_mesh_clips_and_preview_together():
    p, tris = clip_seal(stations=(30,))
    moved_tris = tris + np.array([100.0, 0, 0])
    p.extrusion.clip.seal = Placement(translate=(100, 0, 0))
    p.extrusion.clip.panel = p.extrusion.clip.panel.model_copy(
        update={"bounds": clip.bounds(moved_tris)}
    )
    view = with_projected_targets(p, moved_tris)
    start = view["clip"]["clips"][0]["start"]
    assert start == pytest.approx([100, -0.7, 30])
    mesh = generate_mesh(p, moved_tris)
    xs = [n["xyz"][0] for n in mesh["nodes"]]
    assert min(xs) > 80 and max(xs) < 120
    assert mesh["clip"]["clips"][0]["displacement"] == pytest.approx([0, -4.3, 0], abs=1e-6)


def test_panel_far_from_seal_is_refused():
    p, tris = clip_seal(stations=(30,))
    far = tris + np.array([0, -500.0, 0])
    p.extrusion.clip.crop_margin = 5
    with pytest.raises(ValueError, match="does not reach the seal"):
        generate_mesh(p, far)


def test_mesh_identity_tracks_geometry_not_contact_or_step():
    p, _ = clip_seal()
    before = mesh_compat(p)
    p.extrusion.clip.friction = 0.3
    p.extrusion.clip.duration = 2
    p.extrusion.clip.clips[0].name = "Front clip"
    assert mesh_compat(p) == before
    p.extrusion.clip.clips[0].station = 6
    assert mesh_compat(p) != before
    after = mesh_compat(p)
    p.extrusion.clip.panel.placement = Placement(translate=(0, -1, 0))
    assert mesh_compat(p) != after


def test_stl_readers_simplify_and_crop(tmp_path):
    tris = curved_panel()
    binary = tmp_path / "panel.stl"
    with binary.open("wb") as f:
        f.write(b"\0" * 80 + struct.pack("<I", len(tris)))
        for t in tris:
            f.write(struct.pack("<12fH", 0, 0, 0, *t.reshape(-1), 0))
    ascii_path = tmp_path / "ascii.stl"
    ascii_path.write_text(
        "solid p\n"
        + "".join(
            "facet normal 0 0 0\nouter loop\n"
            + "".join(f"vertex {x} {y} {z}\n" for x, y, z in t)
            + "endloop\nendfacet\n"
            for t in tris[:10]
        )
        + "endsolid p\n"
    )
    assert clip.read_panel(binary, "stl").shape == tris.shape
    assert clip.read_panel(ascii_path, "stl") == pytest.approx(tris[:10])
    points, faces = clip.simplify(tris, 4.0)
    assert 0 < len(faces) < len(tris) and faces.max() < len(points)
    assert len(clip.crop(tris, np.array([-1, -10, 0]), np.array([1, 0, 1]))) < len(tris)
    with pytest.raises(ValueError, match="not a readable STL"):
        (tmp_path / "bad.stl").write_text("hello")
        clip.read_panel(tmp_path / "bad.stl", "stl")


def test_clip_model_api_panel_import_and_readiness(tmp_path, monkeypatch):
    import ezdxf
    from fastapi.testclient import TestClient

    from services.api.main import app
    from support import prepare_deck, prepare_mesh, run_worker

    monkeypatch.setenv("SEAL_DATA", str(tmp_path / "data"))
    path = tmp_path / "section.dxf"
    drawing = ezdxf.new()
    drawing.units = 4
    corners = [(-3, 0), (3, 0), (3, 4), (-3, 4)]
    for a, b in zip(corners, corners[1:] + corners[:1]):
        drawing.modelspace().add_line(a, b)
    drawing.saveas(path)
    tris = curved_panel(y0=-8)
    stl = tmp_path / "panel.stl"
    with stl.open("wb") as f:
        f.write(b"\0" * 80 + struct.pack("<I", len(tris)))
        for t in tris:
            f.write(struct.pack("<12fH", 0, 0, 0, *t.reshape(-1), 0))

    with TestClient(app, base_url="http://127.0.0.1") as api:
        revision = api.post(
            "/api/projects", json={"name": "Hood", "simulation": "clip_followability"}
        ).raise_for_status().json()
        assert revision["setup"]["analysis"]["template"] == "dynamic_clip_followability"
        assert revision["setup"]["extrusion"]["length"] == 150
        job = api.post(
            f"/api/projects/{revision['project']}/drawing",
            data={"base": revision["id"]},
            files={"file": (path.name, path.read_bytes())},
        ).raise_for_status().json()
        run_worker()
        revision = api.get(f"/api/jobs/{job['id']}/imported").raise_for_status().json()
        setup = revision["setup"]
        assert setup["components"][0]["role"] == "seal"
        material = seal().materials[0].model_dump(mode="json")
        setup["materials"] = [material]
        for face in setup["faces"]:
            face["material"] = material["id"]
        setup["extrusion"].update(length=40, axial_size=4.0)
        revision = api.put(
            f"/api/projects/{revision['project']}", json={"base": revision["id"], "setup": setup}
        ).raise_for_status().json()
        info = api.get(f"/api/revisions/{revision['id']}/readiness").raise_for_status().json()
        codes = {f["code"] for f in info["findings"]}
        assert {"clip.panel_missing", "clip.none"} <= codes and not info["can_prepare"]

        panel = api.post("/api/panels", files={"file": ("panel.stl", stl.read_bytes())})
        panel = panel.raise_for_status().json()
        assert panel["kind"] == "stl" and panel["triangles"] == len(tris)
        again = api.post("/api/panels", files={"file": ("copy.stl", stl.read_bytes())}).json()
        assert again["digest"] == panel["digest"] and again["filename"] == "copy.stl"
        assert api.post("/api/panels", files={"file": ("x.txt", b"abc")}).status_code == 422

        setup = revision["setup"]
        setup["extrusion"]["clip"]["panel"] = {k: panel[k] for k in ("kind", "filename", "digest", "triangles", "bounds")}
        setup["extrusion"]["clip"]["clips"] = [
            {"id": "c1", "name": "Clip 1", "station": 10},
            {"id": "c2", "name": "Clip 2", "station": 30},
        ]
        view = api.post("/api/display", json=setup).raise_for_status().json()
        assert any(p["entity"] == "clip-panel" for p in view["primitives"])
        for item, entry in zip(setup["extrusion"]["clip"]["clips"], view["clip"]["clips"]):
            assert entry["projected"] is not None
        info_setup = dict(setup)
        revision = api.put(
            f"/api/projects/{revision['project']}", json={"base": revision["id"], "setup": info_setup}
        ).raise_for_status().json()
        info = api.get(f"/api/revisions/{revision['id']}/readiness").raise_for_status().json()
        target = [f for f in info["findings"] if f["code"] == "clip.target_missing"]
        assert target and target[0]["params"]["count"] == 2
        for item, entry in zip(setup["extrusion"]["clip"]["clips"], view["clip"]["clips"]):
            item["target"] = entry["projected"]
        revision = api.put(
            f"/api/projects/{revision['project']}", json={"base": revision["id"], "setup": setup}
        ).raise_for_status().json()
        info = api.get(f"/api/revisions/{revision['id']}/readiness").raise_for_status().json()
        assert not [f for f in info["findings"] if f["code"].startswith("clip.")]
        assert info["steps"]["steps"] == [{"id": "installation", "name": "Installation", "role": "seal"}]
        mesh = prepare_mesh(api, revision)
        assert mesh["fixture"]["count"] == 2
        job = prepare_deck(api, revision, mesh["id"])
        from services import store

        directory = store.job_dir(job["id"])
        inp = (directory / "analysis.inp").read_text(encoding="utf-8")
        assert "*Dynamic" in inp and "CLIPS-1.DRIVE_2, 3, 3" in inp
        assert deck_issue(directory) is None
        recorded = json.loads((directory / "result-metadata.json").read_text(encoding="utf-8"))
        assert [c["id"] for c in recorded["clip"]["clips"]] == ["c1", "c2"]


def holed_plate_step(path):
    """A 0.8 mm sheet with two Ø7 round holes and a 12 × 6 slot, written as STEP."""
    import gmsh

    from packages.engineering.mesh import _GMSH

    with _GMSH:
        gmsh.initialize([], readConfigFiles=False, interruptible=False)
        try:
            gmsh.option.setNumber("General.Terminal", 0)
            occ = gmsh.model.occ
            plate = occ.addBox(0, 0, 0, 200, 120, 0.8)
            cuts = [occ.addCylinder(40, 60, -1, 0, 0, 3, 3.5), occ.addCylinder(160, 60, -1, 0, 0, 3, 3.5)]
            cuts.append(occ.addBox(94, 57, -1, 12, 6, 3))
            occ.cut([(3, plate)], [(3, c) for c in cuts])
            occ.synchronize()
            gmsh.write(str(path))
        finally:
            gmsh.finalize()
    return path


def test_step_panel_holes_are_found_at_mid_thickness(tmp_path):
    holes = clip.holes_from_step(holed_plate_step(tmp_path / "plate.step"))
    assert [h["id"] for h in holes] == ["H1", "H2", "H3"]
    for hole, (x, shape, length, width) in zip(holes, [(40, "round", 7, 7), (100, "slot", 12, 6), (160, "round", 7, 7)]):
        assert hole["centre"] == pytest.approx([x, 60, 0.4], abs=1e-6)
        assert hole["shape"] == shape
        assert (hole["length"], hole["width"]) == pytest.approx((length, width), abs=1e-6)
        assert hole["thickness"] == pytest.approx(0.8, abs=1e-6)  # both sheet faces merged
        assert abs(hole["normal"][2]) == pytest.approx(1)


def test_sheet_surface_holes_from_free_edges():
    """An open (sheet) surface: inner free-edge loops are holes, the outline is not."""
    xs, ys = np.arange(0, 41, 2.0), np.arange(0, 21, 2.0)
    tris = []
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            if (i, j) in {(4, 4), (14, 4), (15, 4)}:  # a 2×2 hole and a 4×2 slot
                continue
            a, b, c, d = ([xs[i], ys[j], 0], [xs[i + 1], ys[j], 0], [xs[i + 1], ys[j + 1], 0], [xs[i], ys[j + 1], 0])
            tris += [[a, b, c], [a, c, d]]
    holes = clip.holes_from_triangles(np.asarray(tris, float))
    assert [(h["shape"], round(h["length"], 6), round(h["width"], 6)) for h in holes] == [("round", 2, 2), ("slot", 4, 2)]
    assert holes[0]["centre"] == pytest.approx([9, 9, 0])
    assert holes[1]["centre"] == pytest.approx([30, 9, 0])
    assert clip.holes_from_triangles(curved_panel()) == []  # no openings, only the outline


def test_placed_holes_are_shown_and_pickable():
    p, tris = clip_seal()
    p.extrusion.clip.panel.placement.translate = (1, 2, 3)
    hole = {"id": "H1", "centre": [0, -5, 30], "normal": [0, 1, 0], "axis": [1, 0, 0],
            "length": 8, "width": 4, "shape": "slot", "thickness": 0}
    view = display(p, panel=clip.simplify(tris, 1.0), holes=[hole])
    placed = view["clip"]["holes"]
    assert placed[0]["global"] == pytest.approx([1, -3, 33])
    assert placed[0]["centre"] == [0, -5, 30]  # the target stays in panel coordinates
    disc = [s for s in view["primitives"] if s["entity"] == "clip-holes"]
    assert len(disc) == 1 and len(disc[0]["cells"]) == 20
    xs = [pt[0] for pt in disc[0]["points"]]
    assert max(xs) - min(xs) == pytest.approx(8)


def test_step_panel_upload_reports_holes(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from services.api.main import app

    monkeypatch.setenv("SEAL_DATA", str(tmp_path / "data"))
    step = holed_plate_step(tmp_path / "plate.step")
    with TestClient(app, base_url="http://127.0.0.1") as api:
        panel = api.post("/api/panels", files={"file": ("plate.step", step.read_bytes())}).raise_for_status().json()
        assert panel["kind"] == "step" and panel["holes"] == 3
        holes = api.get(f"/api/panels/{panel['digest']}/holes").raise_for_status().json()
        assert [h["shape"] for h in holes] == ["round", "slot", "round"]
