"""STEP part → cleaned skin → solid or surface orphan mesh → Abaqus input file."""

import time

import numpy as np
import pytest

from packages.engineering import skin, stepmesh


def write_step(path, shape):
    import gmsh
    gmsh.initialize([], readConfigFiles=False, interruptible=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        shape(gmsh.model.occ)
        gmsh.model.occ.synchronize()
        gmsh.write(str(path))
    finally:
        gmsh.finalize()
    return path


def hollow(occ):
    box, ball = occ.addBox(0, 0, 0, 20, 20, 20), occ.addSphere(10, 10, 10, 5)
    occ.cut([(3, box)], [(3, ball)])


def stepped(occ):
    """A block whose end carries a 0.02 mm step, as careless CAD often does."""
    occ.fuse([(3, occ.addBox(0, 0, 0, 20, 10, 5))], [(3, occ.addBox(20, 0, 0, 0.02, 10, 2.5))])


def read_inp(path):
    parts, rows = {}, None
    for line in path.read_text(encoding="ascii").splitlines():
        if line.startswith("**"):
            continue
        if line.startswith("*"):
            key = line.split(",")[0].lower()
            if key == "*part":
                part = parts.setdefault(line.split("name=")[1], {"sets": {}, "surface": []})
            rows = None
            if key == "*node":
                rows = part["nodes"] = []
            elif key == "*element":
                part["type"] = line.split("type=")[1].split(",")[0]
                rows = part["elements"] = []
            elif key == "*elset":
                rows = part["sets"][line.split("elset=")[1].split(",")[0]] = []
            elif key == "*surface":
                rows = part["surface"]
            continue
        if rows is not None:
            rows.append([x.strip() for x in line.split(",") if x.strip()])
    return parts


OPTIONS = {"size": 2, "shortest": 1, "element": "C3D10H", "title": "test part"}


def test_solid_file_is_complete_and_matches_the_cad(tmp_path):
    source = write_step(tmp_path / "a.step", hollow)
    result = stepmesh.build(source, OPTIONS, tmp_path)
    info = result["parts"][0]
    assert info["name"] == "TEST_PART" and info["quality_low"] == 0
    assert info["volume"] == pytest.approx(info["cad_volume"], rel=0.01)
    part = read_inp(tmp_path / "part.inp")["TEST_PART"]
    nodes = np.array([row[1:] for row in part["nodes"]], float)
    elements = np.array([row[1:] for row in part["elements"]], int) - 1
    assert part["type"] == "C3D10H" and elements.shape == (info["elements"], 10)
    assert np.array_equal(np.unique(elements), np.arange(len(nodes)))
    # Abaqus order: node 4 above face 1-2-3, then 12, 23, 31, 14, 24, 34.
    assert (stepmesh.tet_quality(nodes, elements[:, :4])[1] > 0).all()
    for column, (a, b) in zip(range(4, 10), ((0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3))):
        middle = (nodes[elements[:, a]] + nodes[elements[:, b]]) / 2
        assert np.abs(nodes[elements[:, column]] - middle).max() < 2e-6
    # The named surface is the whole outside plus the ball-shaped void.
    area = 0
    for name, side in part["surface"]:
        face = stepmesh.TET_FACES[int(side[1]) - 1]
        mine = elements[[int(x) - 1 for row in part["sets"][name] for x in row]][:, list(face)]
        v = nodes[mine]
        area += np.linalg.norm(np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]), axis=1).sum() / 2
    assert area == pytest.approx(6 * 400 + 4 * np.pi * 25, rel=0.02)


def test_the_same_file_always_gives_the_same_mesh(tmp_path):
    source = write_step(tmp_path / "a.step", stepped)
    texts = []
    for _ in range(2):
        stepmesh.build(source, OPTIONS, tmp_path)
        texts.append((tmp_path / "part.inp").read_bytes())
    assert texts[0] == texts[1]


def test_slivers_do_not_make_flat_elements(tmp_path):
    source = write_step(tmp_path / "a.step", stepped)
    info = stepmesh.build(source, {**OPTIONS, "element": "C3D4"}, tmp_path)["parts"][0]
    assert info["repaired"] > 0
    assert info["quality_low"] == 0 and info["quality_min"] > 0.1
    assert info["volume"] == pytest.approx(1000, rel=0.005)


def test_every_solid_becomes_its_own_part(tmp_path):
    source = write_step(tmp_path / "a.step", lambda o: (o.addBox(0, 0, 0, 10, 10, 5), o.addBox(30, 0, 0, 5, 5, 5)))
    stepmesh.build(source, {**OPTIONS, "element": "C3D4"}, tmp_path)
    parts = read_inp(tmp_path / "part.inp")
    assert len(parts) == 2 and all(p["nodes"] and p["elements"] for p in parts.values())
    text = (tmp_path / "part.inp").read_text()
    assert text.count("*Instance") == 2 and text.count("*End Part") == 2


def test_surface_mesh_of_a_sheet_and_refusal_to_fill_it(tmp_path):
    source = write_step(tmp_path / "a.step", lambda o: o.addRectangle(0, 0, 0, 30, 20))
    geometry = stepmesh.inspect(source)
    assert not geometry["solid"] and geometry["area"] == pytest.approx(600)
    info = stepmesh.build(source, {**OPTIONS, "element": "S3"}, tmp_path)["parts"][0]
    assert not info["closed"] and info["elements"] == info["triangles"]
    assert read_inp(tmp_path / "part.inp")["TEST_PART"]["type"] == "S3"
    with pytest.raises(stepmesh.StepError, match="not closed"):
        stepmesh.build(source, OPTIONS, tmp_path)


def test_a_slit_is_zipped_and_a_real_opening_stays():
    # A closed box with one 0.004 mm wide, 3 mm long slit, and the same box with its lid off.
    def box(slit):
        xs, ys = (0, 1, 2, 3), (0, 1)
        points = [(x, y, z) for z in (0, 1) for y in ys for x in xs]
        n = {p: i for i, p in enumerate(points)}
        quads = []
        for a, b in zip(xs, xs[1:]):
            quads += [[(a, 0, 0), (a, 1, 0), (b, 1, 0), (b, 0, 0)], [(a, 0, 0), (b, 0, 0), (b, 0, 1), (a, 0, 1)],
                      [(a, 1, 0), (a, 1, 1), (b, 1, 1), (b, 1, 0)]]
        for x, flip in ((0, 1), (3, -1)):
            quads.append([(x, 0, 0), (x, 0, 1), (x, 1, 1), (x, 1, 0)][::flip])
        faces = [[n[q[0]], n[q[i]], n[q[i + 1]]] for q in quads for i in (1, 2)]
        points = np.array(points, float)
        points[:, 1] *= slit
        return points, np.array(faces)

    points, faces = box(0.004)
    done = skin.fill_slits(points, faces, 0.02)
    assert (skin.edge_use(done)[1] == 2).all() and len(done) == len(faces) + 6
    points, faces = box(1)
    assert skin.fill_slits(points, faces, 0.02) is faces


def test_a_face_gmsh_cannot_mesh_is_left_out_only_when_it_is_a_sliver(monkeypatch, tmp_path):
    import gmsh

    source = write_step(tmp_path / "a.step", stepped)
    generate = gmsh.model.mesh.generate
    narrow = True

    def refusing(dim=3):
        # Stand-in for a face whose sides fall together: the 0.02 mm step, or the 20 x 10 mm base.
        if dim == 2:
            for _, face in gmsh.model.getEntities(2):
                area = gmsh.model.occ.getMass(2, face)
                if gmsh.model.getVisibility(2, face) and (area < 0.3 if narrow else area > 150):
                    gmsh.logger.write(f"Meshing surface {face} (Plane, Frontal-Delaunay)", "info")
                    raise Exception("The 1D mesh seems not to be forming a closed loop")
        generate(dim)

    monkeypatch.setattr(gmsh.model.mesh, "generate", refusing)
    part = stepmesh.build(source, OPTIONS, tmp_path)["parts"][0]
    assert part["slivers"] >= 1 and part["closed"] and part["quality_low"] == 0
    assert part["volume"] == pytest.approx(part["cad_volume"], rel=2e-3)
    narrow = False
    with pytest.raises(stepmesh.StepError, match="CAD face .* near X") as caught:
        stepmesh.build(source, OPTIONS, tmp_path)
    assert caught.value.code == "stepmesh.surface_failed"


def test_walls_that_touch_are_separated():
    # Two closed boxes of which one corner pokes through the other's wall.
    x, y = np.meshgrid(np.arange(5.0), np.arange(5.0))
    flat = np.column_stack([x.ravel(), y.ravel(), np.zeros(25)])
    quads = [(j * 5 + i, j * 5 + i + 1, (j + 1) * 5 + i + 1, (j + 1) * 5 + i) for j in range(4) for i in range(4)]
    lower = np.array([t for a, b, c, d in quads for t in ((a, b, c), (a, c, d))])
    upper = flat + [0.3, 0.2, 0.05]
    upper[12, 2] = -0.01
    points, faces = np.vstack([flat, upper]), np.vstack([lower, lower[:, ::-1] + 25])
    assert len(skin.crossings(points, faces))
    moved, left = skin.separate(points, faces, 1.0)
    assert left == 0 and np.linalg.norm(moved - points, axis=1).max() < 0.16


def test_walls_sharing_an_edge_are_split_and_opened():
    # Two closed wedges that touch along one common edge, as in a groove closing to nothing.
    def wedge(sign, a, b, start):
        points = [(sign * 2, y, z) for y in (0, 3) for z in (-1, 1)]
        p, q, r, s = range(start, start + 4)
        faces = [(a, p, q), (b, s, r), (a, q, s), (a, s, b), (a, b, r), (a, r, p), (p, r, s), (p, s, q)]
        return points, [f if sign > 0 else f[::-1] for f in faces]
    one, f1 = wedge(1, 0, 1, 2)
    two, f2 = wedge(-1, 0, 1, 6)
    points, faces = np.array([(0, 0, 0), (0, 3, 0), *one, *two], float), np.array(f1 + f2)
    assert sorted(set(skin.edge_use(faces)[1].tolist())) == [2, 4]
    points, faces = skin.split_pinches(points, faces)
    assert set(skin.edge_use(faces)[1].tolist()) == {2} and len(points) == 12
    moved, left = skin.separate(points, faces, 1.0)
    assert left == 0 and np.linalg.norm(moved - points, axis=1).max() < 0.16


def test_route_meshes_in_the_background_and_serves_the_file(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from services.api.main import app
    monkeypatch.setenv("SEAL_DATA", str(tmp_path / "data"))
    source = write_step(tmp_path / "bracket.stp", hollow)
    with TestClient(app, base_url="http://127.0.0.1") as client:
        assert client.post("/api/stepmesh", files={"file": ("a.txt", b"x")}).status_code == 422
        assert client.post("/api/stepmesh", files={"file": ("a.stp", b"not a step file")}).status_code == 422
        part = client.post("/api/stepmesh", files={"file": ("bracket.stp", source.read_bytes())}).json()
        assert part["geometry"]["solid"] and part["geometry"]["suggested_size"] > 0
        route = "/api/stepmesh/" + part["id"]
        assert client.get(route + "/surface?cad=true").json()["bodies"][0]["faces"]
        assert client.get(route + "/part.inp").status_code == 404
        assert client.post(route + "/mesh", json={"size": 2, "shortest": 3, "element": "C3D4"}).status_code == 422
        assert client.post(route + "/mesh", json={"size": 2, "shortest": 1, "element": "C3D4"}).status_code == 202
        for _ in range(240):
            state = client.get(route).json()
            if state["status"]["state"] != "running":
                break
            time.sleep(0.25)
        assert state["status"]["state"] == "completed", state["status"]
        download = client.get(route + "/part.inp")
        assert "bracket_C3D4_2mm.inp" in download.headers["content-disposition"]
        assert "*Part, name=BRACKET" in download.text
        assert len(client.get(route + "/surface").json()["bodies"]) == 1
        assert [row["state"] for row in client.get("/api/stepmesh").json()] == ["completed"]
        # Start again at once, see that a second start and a delete wait, then cancel.
        again = {"size": 0.8, "shortest": 0.4, "element": "C3D10H"}
        assert client.post(route + "/mesh", json=again).status_code == 202
        assert client.post(route + "/mesh", json=again).status_code == 409
        assert client.post(route + "/delete").status_code == 409
        assert client.post(route + "/cancel").json()["status"]["state"] == "cancelled"
        assert client.get(route + "/part.inp").status_code == 404
        assert client.post(route + "/delete").status_code == 200
        assert client.get(route).status_code == 404
