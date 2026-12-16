"""Mesh a STEP part outside Abaqus and write it as an orphan-mesh input file.

Run as ``python -m packages.engineering.stepmesh <folder>``. The folder holds
``source.step`` (or ``.stp``) and ``request.json``; ``status.json`` follows the
work and the results are ``result.json``, ``skin.npz`` and ``part.inp``. A
separate process keeps a crash in the CAD kernel away from the application.
"""

import json
import math
import re
import sys
import traceback
from pathlib import Path

import numpy as np

from . import skin

SOLID = ("C3D10H", "C3D10", "C3D10M", "C3D10MH", "C3D4H", "C3D4")
SURFACE = ("S3", "S3R", "R3D3")
SECOND_ORDER = {"C3D10H", "C3D10", "C3D10M", "C3D10MH"}
MAX_ELEMENTS = 3_000_000
# Corner nodes of each face of an Abaqus tetrahedron, S1 to S4.
TET_FACES = ((0, 1, 2), (0, 3, 1), (1, 3, 2), (2, 3, 0))


class StepError(ValueError):
    """A stated reason; ``code`` is translated by the browser."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _open(path, heal):
    import gmsh

    option = gmsh.option.setNumber
    option("General.Terminal", 0)
    # Several threads race in Gmsh: the same file gave different meshes.
    option("General.NumThreads", 1)
    gmsh.option.setString("Geometry.OCCTargetUnit", "MM")
    option("Geometry.OCCSewFaces", int(heal))
    option("Geometry.OCCFixSmallEdges", int(heal))
    option("Geometry.OCCFixSmallFaces", int(heal))
    gmsh.model.occ.importShapes(str(path))
    gmsh.model.occ.synchronize()


def _session(work):
    import gmsh

    from .mesh import _GMSH

    with _GMSH:
        gmsh.initialize([], readConfigFiles=False, interruptible=False)
        try:
            return work(gmsh)
        finally:
            gmsh.finalize()


def _mesh_faces(gmsh, widest=None):
    """Triangulate all CAD faces and return the ones that had to be left out.

    Gmsh stops at the first face it cannot mesh, usually a sliver a few micrometres
    wide whose two sides fall together. Such a face is meshed another way, then left
    out. With ``widest`` a wider face is an error: leaving it out would change the part.
    """
    mesh, out, tried = gmsh.model.mesh, [], set()
    gmsh.option.setNumber("Mesh.MeshOnlyVisible", 1)
    mesh.generate(1)
    while True:
        gmsh.logger.start()
        try:
            mesh.generate(2)
            return out
        except Exception as exc:
            names = [re.search(r"Meshing surface (\d+)", line) for line in gmsh.logger.get()]
            names = [int(found.group(1)) for found in names if found]
            if not names or names[-1] in out:
                raise
            face = names[-1]
            if face not in tried:
                tried.add(face)
                mesh.setAlgorithm(2, face, 1)
                continue
            around = sum(gmsh.model.occ.getMass(1, abs(e)) for _, e in gmsh.model.getBoundary([(2, face)], oriented=False))
            if widest is not None and 2 * abs(gmsh.model.occ.getMass(2, face)) > widest * around:
                x, y, z = gmsh.model.occ.getCenterOfMass(2, face)
                raise ValueError(f"CAD face {face} near X {x:.1f}, Y {y:.1f}, Z {z:.1f} could not be meshed: {exc}") from exc
            out.append(face)
            gmsh.model.setVisibility([(2, face)], 0)
        finally:
            gmsh.logger.stop()


def part_name(text, used):
    """A short ASCII Abaqus part name that is unique in the file."""
    base = re.sub(r"[^A-Za-z0-9_-]+", "_", text.split("/")[-1]).strip("_-")[:60] or "PART"
    if not base[0].isalpha():
        base = "P_" + base
    name, number = base.upper(), 2
    while name in used:
        name, number = f"{base.upper()}-{number}", number + 1
    used.add(name)
    return name


def _bodies(gmsh):
    """Each solid with its faces, or one sheet body made of all loose faces."""
    solids = gmsh.model.getEntities(3)
    if solids:
        return [
            (tag, [abs(t) for _, t in gmsh.model.getBoundary([(3, tag)], oriented=False)])
            for _, tag in solids
        ]
    faces = [tag for _, tag in gmsh.model.getEntities(2)]
    return [(None, faces)] if faces else []


def inspect(path, folder=None):
    """Size, faces and a suggested element size, before anything is meshed.

    With ``folder`` a coarse picture of the CAD shape is saved as ``cad.npz``.
    """

    def work(gmsh):
        try:
            _open(path, False)
        except Exception as exc:
            raise StepError("stepmesh.unreadable", "This STEP file could not be read: " + str(exc)) from exc
        bodies = _bodies(gmsh)
        if not bodies:
            raise StepError("stepmesh.no_geometry", "This STEP file contains no solid or surface.")
        occ = gmsh.model.occ
        box = gmsh.model.getBoundingBox(-1, -1)
        edges = [occ.getMass(1, t) for _, t in gmsh.model.getEntities(1)]
        areas = {t: occ.getMass(2, t) for _, t in gmsh.model.getEntities(2)}
        area = sum(areas.values())
        volume = sum(abs(occ.getMass(3, tag)) for tag, _ in bodies if tag)
        span = math.dist(box[:3], box[3:])
        # Twice the volume over the area is the mean wall thickness of a thin part.
        wall = 2 * volume / area if area and volume else None
        size = max(0.6 * wall if wall else span / 60, span / 250)
        digits = 1 - math.floor(math.log10(size)) if size > 0 else 1
        if folder is not None:
            _picture(gmsh, span, Path(folder) / "cad.npz")
        return {
            "bodies": len(bodies), "solid": bodies[0][0] is not None,
            "faces": len(areas), "edges": len(edges),
            "bounds": [list(box[:3]), list(box[3:])],
            "volume": volume or None, "area": area, "wall": wall,
            "tiny_edges": sum(1 for x in edges if x < 0.05 * size),
            "tiny_faces": sum(1 for x in areas.values() if x < (0.1 * size) ** 2),
            "suggested_size": round(size, min(max(digits, 1), 4)),
        }

    return _session(work)


def _picture(gmsh, span, target):
    """Best effort: a face that cannot be drawn is simply missing."""
    gmsh.option.setNumber("Mesh.MeshSizeMax", span / 40)
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 16)
    gmsh.option.setNumber("Mesh.MeshSizeMin", span / 400)
    try:
        _mesh_faces(gmsh)
    except Exception:
        pass
    tags, coords, _ = gmsh.model.mesh.getNodes()
    nodes = gmsh.model.mesh.getElementsByType(2)[1].astype(np.int64)
    if not len(nodes):
        return
    lookup = np.zeros(int(tags.max()) + 1, np.int64)
    lookup[tags.astype(np.int64)] = np.arange(len(tags))
    points, faces = skin.compact(coords.reshape(-1, 3), lookup[nodes].reshape(-1, 3))
    np.savez(target, p1=points.astype(np.float32), t1=faces.astype(np.int32))


def _triangulate(path, size, shortest, title):
    """CAD triangulation of every body. Falls back to other methods and healing."""
    problem, solid = "", None
    for algorithm, heal in ((6, False), (5, False), (1, False), (6, True), (1, True)):

        def work(gmsh):
            _open(path, heal)
            option = gmsh.option.setNumber
            option("Mesh.MeshSizeMax", size)
            option("Mesh.MeshSizeMin", shortest)
            option("Mesh.MeshSizeFromCurvature", 8)
            option("Mesh.Algorithm", algorithm)
            bodies = _bodies(gmsh)
            nonlocal solid
            if solid is None:
                solid = bool(bodies and bodies[0][0])
            elif solid and not bodies[0][0]:
                raise ValueError("repairing the CAD file breaks its solid apart")
            slivers = set(_mesh_faces(gmsh, 0.2 * shortest))
            tags, coords, _ = gmsh.model.mesh.getNodes()
            lookup = np.zeros(int(tags.max()) + 1, np.int64)
            lookup[tags.astype(np.int64)] = np.arange(len(tags))
            coords = coords.reshape(-1, 3)
            found, used = [], set()
            for tag, faces in bodies:
                parts = []
                for face in (f for f in faces if f not in slivers):
                    nodes = gmsh.model.mesh.getElementsByType(2, face)[1]
                    if not len(nodes):
                        raise ValueError(f"CAD face {face} has no triangles")
                    parts.append(lookup[nodes.astype(np.int64)].reshape(-1, 3))
                # One body is named after the file; several keep their CAD names.
                label = gmsh.model.getEntityName(3, tag) if tag and len(bodies) > 1 else ""
                if "CASCADE" in label.upper():
                    label = ""
                found.append({
                    "name": part_name(label or title, used),
                    "volume": abs(gmsh.model.occ.getMass(3, tag)) if tag else None,
                    "mesh": skin.compact(coords, np.concatenate(parts)),
                    "slivers": len(slivers.intersection(faces)),
                })
            return found

        try:
            return _session(work), heal
        except Exception as exc:
            problem = problem or str(exc)  # The first reason describes the untouched CAD.
    raise StepError("stepmesh.surface_failed", "The CAD surface could not be meshed: " + problem)


def _drop_specks(points, faces, shortest):
    """Remove closed pieces far thinner than an element; CAD leftovers, not voids."""
    label = skin.components(faces, len(points))
    volumes = [abs(skin.volume(points, faces[label == k])) for k in range(label.max() + 1)]
    v = points[faces]
    area = np.linalg.norm(np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]), axis=1) / 2
    keep, dropped = [], 0
    for k, volume in enumerate(volumes):
        if volume < max(volumes) and 2 * volume < 0.1 * shortest * area[label == k].sum():
            dropped += 1
        else:
            keep.append(k)
    if dropped:
        points, faces = skin.compact(points, faces[np.isin(label, keep)])
    return points, faces, dropped


def _close(points, faces, size, slit=0.0):
    """Join CAD faces that only touch within a small gap."""
    points, faces = skin.weld(points, faces, 0)
    if slit:
        faces = skin.fill_slits(points, faces, slit)
    for share in (0.001, 0.01, 0.05):
        if (skin.edge_use(faces)[1] != 1).all():
            break
        points, faces = skin.weld(points, faces, share * size)
    return skin.split_pinches(points, faces)


def _fill(points, faces, label):
    """Tetrahedra inside a closed skin: node coordinates and corner indices."""
    problem = ""
    volumes = [abs(skin.volume(points, faces[label == k])) for k in range(label.max() + 1)]
    for algorithm in (10, 1):

        def work(gmsh):
            option = gmsh.option.setNumber
            option("General.Terminal", 0)
            option("General.NumThreads", 1)
            model, loops = gmsh.model, []
            # The largest closed piece is the outside; the others are voids in it.
            for surface, k in enumerate(np.argsort(volumes)[::-1], 1):
                mine = faces[label == k]
                used = np.unique(mine)
                model.addDiscreteEntity(2, surface)
                model.mesh.addNodes(2, surface, used + 1, points[used].ravel())
                model.mesh.addElementsByType(surface, 2, [], (mine + 1).ravel())
                loops.append(model.geo.addSurfaceLoop([surface]))
            model.geo.addVolume(loops)
            model.geo.synchronize()
            option("Mesh.Algorithm3D", algorithm)
            option("Mesh.Optimize", 1)
            model.mesh.generate(3)
            model.mesh.optimize("Netgen")
            tags, coords, _ = model.mesh.getNodes()
            nodes = model.mesh.getElementsByType(4)[1].astype(np.int64).reshape(-1, 4)
            if not len(nodes):
                raise ValueError("no elements were created")
            lookup = np.zeros(int(tags.max()) + 1, np.int64)
            lookup[tags.astype(np.int64)] = np.arange(len(tags))
            used, inverse = np.unique(lookup[nodes], return_inverse=True)
            return coords.reshape(-1, 3)[used], inverse.reshape(-1, 4)

        try:
            return _session(work)
        except Exception as exc:
            problem = str(exc)
    raise StepError("stepmesh.solid_failed", "The solid could not be filled with elements: " + problem)


def tet_quality(points, tets):
    """Gmsh-style shape measure: 1 is a regular tetrahedron, 0 is flat."""
    v = points[tets]
    det = np.einsum("ij,ij->i", np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]), v[:, 3] - v[:, 0])
    pairs = ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3))
    total = sum(((v[:, a] - v[:, b]) ** 2).sum(axis=1) for a, b in pairs)
    return np.sign(det) * 12 * (np.abs(det) / 2) ** (2 / 3) / total, det / 6


def second_order(points, tets):
    """Add edge midpoints in Abaqus C3D10 order. Edges stay straight."""
    pairs = np.array([(0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3)])
    edges = np.sort(tets[:, pairs].reshape(-1, 2), axis=1)
    unique, inverse = np.unique(edges, axis=0, return_inverse=True)
    middle = points[unique].mean(axis=1)
    return np.concatenate([points, middle]), np.hstack([tets, len(points) + inverse.reshape(-1, 6)])


def outer_faces(tets):
    """Element numbers and face numbers (0–3) on the free surface."""
    corners = np.concatenate([tets[:, list(face)] for face in TET_FACES])
    _, index, count = np.unique(np.sort(corners, axis=1), axis=0, return_index=True, return_counts=True)
    free = np.sort(index[count == 1])
    return free % len(tets), free // len(tets), corners[free]


def _rows(values, per_line=16):
    values = [str(v) for v in values]
    return "".join(", ".join(values[i:i + per_line]) + ",\n" for i in range(0, len(values), per_line))


def write_part(out, name, points, elements, kind, skin_faces=None):
    """One ``*Part`` with its nodes, elements, sets and contact surface."""
    out.write(f"*Part, name={name}\n*Node\n")
    for i, (x, y, z) in enumerate(points.tolist(), 1):
        out.write(f"{i}, {x:.6f}, {y:.6f}, {z:.6f}\n")
    out.write(f"*Element, type={kind}, elset=ALL_ELEMENTS\n")
    for i, row in enumerate((elements + 1).tolist(), 1):
        out.write(f"{i}, " + ", ".join(map(str, row)) + "\n")
    out.write(f"*Nset, nset=ALL_NODES, generate\n1, {len(points)}, 1\n")
    if skin_faces is None:
        out.write("*Surface, type=ELEMENT, name=OUTER_SKIN\nALL_ELEMENTS, SPOS\n")
    else:
        owner, side, nodes = skin_faces
        used = []
        for k in range(4):
            mine = np.sort(owner[side == k]) + 1
            if len(mine):
                out.write(f"*Elset, elset=_OUTER_SKIN_S{k + 1}, internal\n" + _rows(mine))
                used.append(f"_OUTER_SKIN_S{k + 1}, S{k + 1}\n")
        out.write("*Nset, nset=SKIN_NODES\n" + _rows(np.unique(nodes) + 1))
        out.write("*Surface, type=ELEMENT, name=OUTER_SKIN\n" + "".join(used))
    out.write("*End Part\n")


def build(source, options, folder, progress=lambda phase: None):
    """Mesh every body of ``source``; write ``part.inp`` and ``skin.npz``."""
    size, shortest = float(options["size"]), float(options["shortest"])
    element, solid = options["element"], options["element"] in SOLID
    if element not in SOLID + SURFACE:
        raise StepError("stepmesh.element", "Choose a supported element type.")
    progress("surface")
    bodies, healed = _triangulate(source, size, shortest, options.get("title") or "PART")
    folder = Path(folder)
    parts, preview, total = [], {}, 0
    with (folder / "part.inp.tmp").open("w", encoding="ascii", newline="\r\n") as out:
        out.write(
            "*Heading\n Orphan mesh made by Abaqus-Lite from a STEP file. Units: mm\n"
            "** File > Import > Model in Abaqus/CAE adds each *Part as an orphan mesh.\n"
            "** Assign sections and materials after the import.\n"
            "*Preprint, echo=NO, model=NO, history=NO, contact=NO\n"
        )
        for number, body in enumerate(bodies, 1):
            progress(f"clean {number}/{len(bodies)}")
            points, faces = _close(*body["mesh"], size, 0.2 * shortest if body["slivers"] else 0)
            faces = skin.orient(faces)
            specks = 0
            closed = bool((skin.edge_use(faces)[1] == 2).all())
            if closed:
                points, faces, specks = _drop_specks(points, faces, shortest)
            elif solid:
                raise StepError("stepmesh.open", "The CAD surface is not closed, so it cannot be filled. Choose a surface mesh.")
            before = int((skin.triangle_quality(points, faces) < 0.15).sum())
            points, faces = skin.clean(points, faces, size, shortest)
            progress(f"check {number}/{len(bodies)}")
            moved, left = skin.separate(points, faces, size)
            shift = float(np.linalg.norm(moved - points, axis=1).max())
            points = moved
            label = skin.components(faces, len(points))
            if closed:
                # Outside pieces point outwards and voids point into the void.
                volumes = [skin.volume(points, faces[label == k]) for k in range(label.max() + 1)]
                largest = int(np.argmax(np.abs(volumes)))
                for k, value in enumerate(volumes):
                    if (value > 0) != (k == largest):
                        faces[label == k] = faces[label == k][:, ::-1]
            quality = skin.triangle_quality(points, faces)
            info = {
                "name": body["name"], "closed": closed, "specks": specks, "slivers": body["slivers"], "crossings": left,
                "repaired": before, "moved": shift, "cad_volume": body["volume"],
                "triangles": len(faces),
            }
            if solid:
                if left:
                    raise StepError("stepmesh.crossing", "Walls of the part still cross each other. Use a smaller element size.")
                progress(f"fill {number}/{len(bodies)}")
                nodes, tets = _fill(points, faces, label)
                quality, volume = tet_quality(nodes, tets)
                flip = volume < 0
                tets[flip] = tets[flip][:, [0, 2, 1, 3]]
                quality, volume = tet_quality(nodes, tets)
                total += len(tets)
                if total > MAX_ELEMENTS:
                    raise StepError("stepmesh.too_many", "More than 3,000,000 elements. Use a larger element size.")
                surface = outer_faces(tets)
                corner = len(nodes)
                full = second_order(nodes, tets) if element in SECOND_ORDER else (nodes, tets)
                progress(f"write {number}/{len(bodies)}")
                write_part(out, body["name"], *full, element, surface)
                info.update(nodes=len(full[0]), elements=len(tets), corner_nodes=corner, volume=float(volume.sum()))
            else:
                total += len(faces)
                progress(f"write {number}/{len(bodies)}")
                write_part(out, body["name"], points, faces, element)
                info.update(nodes=len(points), elements=len(faces), volume=abs(skin.volume(points, faces)) if closed else None)
            info.update(quality_min=float(quality.min()), quality_low=int((quality < 0.1).sum()))
            parts.append(info)
            preview[f"p{number}"], preview[f"t{number}"] = points.astype(np.float32), faces.astype(np.int32)
        out.write("*Assembly, name=Assembly\n")
        for part in parts:
            out.write(f"*Instance, name={part['name']}-1, part={part['name']}\n*End Instance\n")
        out.write("*End Assembly\n")
    (folder / "part.inp.tmp").replace(folder / "part.inp")
    np.savez(folder / "skin.npz", **preview)
    return {"parts": parts, "healed": healed, "element": element, "size": size, "shortest": shortest}


def _write(path, data):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data), encoding="utf-8")
    temporary.replace(path)


def main(folder, task="mesh"):
    folder = Path(folder)
    status = folder / "status.json"
    try:
        source = next(folder.glob("source.st*"))
        if task == "inspect":
            _write(folder / "geometry.json", inspect(source, folder))
            _write(status, {"state": "ready", "phase": ""})
            return
        options = json.loads((folder / "request.json").read_text(encoding="utf-8"))
        result = build(source, options, folder, lambda phase: _write(status, {"state": "running", "phase": phase}))
        _write(folder / "result.json", result)
        _write(status, {"state": "completed", "phase": ""})
    except StepError as exc:
        _write(status, {"state": "failed", "phase": "", "code": exc.code, "detail": str(exc)})
    except Exception as exc:
        (folder / "error.log").write_text(traceback.format_exc(), encoding="utf-8")
        _write(status, {"state": "failed", "phase": "", "code": "stepmesh.failed", "detail": str(exc)})


if __name__ == "__main__":
    main(*sys.argv[1:3])
