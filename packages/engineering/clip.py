"""Clip-mounted seal followability.

A straight extrusion of the XY section is placed in the panel's (vehicle)
coordinate system. Steel clip plates sit on a straight exterior "clip face" of
the section and are tied to it. Each clip's outer centre node is driven to a
hole point picked on an imported rigid panel surface (STL or STEP), so the seal
is pulled onto the panel and its followability can be inspected.

Coordinates: the section lies in local XY and is extruded along local +Z from
the start face (Z = 0). ``Placement`` maps local to global: rotate about the
local origin about X, then Y, then Z, then translate. The panel keeps its file
coordinates and has its own placement; hole points are stored in panel
coordinates so they move with the panel.
"""

import math
import struct
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from . import welt

NODE_BUDGET = 250000
PANEL_BUDGET = 60000
IMPORT_BUDGET = 3_000_000


# --------------------------------------------------------------------------
# Placement


def rotation_matrix(rotate):
    """Rotation about global X, then Y, then Z, angles in degrees."""
    ax, ay, az = (math.radians(a) for a in rotate)
    cx, sx, cy, sy, cz, sz = (
        math.cos(ax),
        math.sin(ax),
        math.cos(ay),
        math.sin(ay),
        math.cos(az),
        math.sin(az),
    )
    rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return rz @ ry @ rx


def place(placement, points):
    """Map local points (n, 3) to global coordinates."""
    pts = np.asarray(points, dtype=float).reshape(-1, 3)
    return pts @ rotation_matrix(placement.rotate).T + np.asarray(placement.translate, float)


def place_point(placement, point):
    return [float(v) for v in place(placement, [point])[0]]


def unplace_point(placement, point):
    """Map a global point back to the part's local coordinates."""
    r = rotation_matrix(placement.rotate)
    return [float(v) for v in (np.asarray(point, float) - np.asarray(placement.translate, float)) @ r]


# --------------------------------------------------------------------------
# Section and clip face


def stations(spec):
    if spec.length <= 0:
        raise ValueError("The seal length must be positive.")
    spacing = spec.axial_size or spec.length / spec.subdivisions
    count = max(1, math.ceil(spec.length / spacing - 1e-9))
    if count > 20000:
        raise ValueError("The requested lengthwise size exceeds the mesh budget.")
    return [spec.length * i / count for i in range(count + 1)]


def _exterior_lines(project):
    use = Counter(e.lstrip("-") for f in project.material_regions for loop in f.loops for e in loop)
    exterior = {
        e.lstrip("-")
        for f in project.material_regions
        for e in f.loops[0]
        if use[e.lstrip("-")] == 1
    }
    return [e for e in project.edges if e.id in exterior and e.kind == "line"]


def mount_edges(project, required=True):
    """The straight exterior edges that carry the clips.

    The chosen edges must be collinear. With no choice, the horizontal exterior
    line crossing the drawing's X = 0 nearest to the origin is used, as for the
    OTR mounting land.
    """
    spec = project.extrusion.clip
    xy = {v.id: v.xyz for v in project.vertices}
    candidates = _exterior_lines(project)
    chosen = set(spec.mount_edges) if spec else set()
    if chosen:
        if chosen.issubset(e.id for e in candidates):
            lines = [e for e in candidates if e.id in chosen]
            a = xy[lines[0].start]
            b = xy[lines[0].end]
            d = (b[0] - a[0], b[1] - a[1])
            length = math.hypot(*d)
            for e in lines[1:]:
                for p in (xy[e.start], xy[e.end]):
                    cross = (d[0] * (p[1] - a[1]) - d[1] * (p[0] - a[0])) / length
                    if abs(cross) > 1e-6:
                        if required:
                            raise ValueError("The clip face edges must lie on one straight line.")
                        return set()
            return chosen
    else:
        lands = []
        for e in candidates:
            a, b = xy[e.start], xy[e.end]
            if abs(a[1] - b[1]) < 1e-7 and min(a[0], b[0]) <= 0 <= max(a[0], b[0]):
                lands.append((abs(a[1]), e.id))
        if lands:
            return {min(lands)[1]}
    if required:
        raise ValueError("Select a straight exterior section edge for the clip face.")
    return set()


def face_frame(project, edges):
    """Origin, direction, outward normal and half-length of the clip face (local XY)."""
    from shapely.geometry import Point
    from shapely.ops import unary_union

    from .geometry import face_polygon, sample_edges

    xy = {v.id: v.xyz for v in project.vertices}
    lines = [e for e in project.edges if e.id in edges]
    pts = [xy[p][:2] for e in lines for p in (e.start, e.end)]
    a, b = xy[lines[0].start][:2], xy[lines[0].end][:2]
    length = math.dist(a, b)
    d = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
    proj = [(p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1] for p in pts]
    lo, hi = min(proj), max(proj)
    mid = (lo + hi) / 2
    origin = (a[0] + d[0] * mid, a[1] + d[1] * mid)
    n = (d[1], -d[0])
    samples = sample_edges(project)
    material = unary_union([face_polygon(f, samples) for f in project.material_regions])
    probe = max(1e-3, 1e-3 * (hi - lo))
    if material.buffer(1e-9).contains(Point(origin[0] + n[0] * probe, origin[1] + n[1] * probe)):
        n = (-n[0], -n[1])
    return {
        "origin": [origin[0], origin[1]],
        "direction": [d[0], d[1]],
        "normal": [n[0], n[1]],
        "half_width": (hi - lo) / 2,
    }


# --------------------------------------------------------------------------
# Clip plates


def _hex_volume(xyz):
    """Signed volume of a hexahedron from its eight corners (Abaqus order)."""
    p = np.asarray(xyz, float)
    tets = [(0, 1, 3, 4), (1, 2, 3, 6), (1, 3, 4, 6), (3, 4, 6, 7), (1, 4, 5, 6)]
    total = 0.0
    for i, j, k, m in tets:
        total += np.dot(p[j] - p[i], np.cross(p[k] - p[i], p[m] - p[i])) / 6
    return total


def clip_plate(spec, frame, clip, levels_end):
    """Local nodes and elements of one clip plate: 3 x 3 x 2 nodes, 4 hexahedra.

    The inner layer lies on the clip face; the outer layer is ``thickness``
    outward. Returns local node coordinates, element connectivity (local
    indices), the inner face label and the outer centre node index.
    """
    ox, oy = frame["origin"]
    dx, dy = frame["direction"]
    nx, ny = frame["normal"]
    cx, cy = ox + dx * clip.offset, oy + dy * clip.offset
    half_w, half_l = spec.clip_width / 2, spec.clip_length / 2
    if clip.station - half_l < -1e-9 or clip.station + half_l > levels_end + 1e-9:
        raise ValueError(f"{clip.name}: the clip lies beyond the end of the seal. Move it along the seal.")
    if abs(clip.offset) + half_w > frame["half_width"] + 1e-9:
        raise ValueError(f"{clip.name}: the clip is wider than the clip face at this offset.")
    nodes = []
    for layer in (0, 1):
        h = spec.clip_thickness * layer
        for k in (-1, 0, 1):
            for i in (-1, 0, 1):
                nodes.append(
                    [
                        cx + dx * half_w * i + nx * h,
                        cy + dy * half_w * i + ny * h,
                        clip.station + half_l * k,
                    ]
                )

    def index(layer, k, i):
        return layer * 9 + (k + 1) * 3 + (i + 1)

    elements = []
    for k in (-1, 0):
        for i in (-1, 0):
            inner = [index(0, k, i), index(0, k, i + 1), index(0, k + 1, i + 1), index(0, k + 1, i)]
            outer = [index(1, k, i), index(1, k, i + 1), index(1, k + 1, i + 1), index(1, k + 1, i)]
            conn = inner + outer
            if _hex_volume([nodes[n] for n in conn]) < 0:
                conn = inner[::-1] + outer[::-1]
            elements.append(conn)
    # Nodes 1-4 (S1) are the inner layer in every element.
    return nodes, elements, "S1", index(1, 0, 0)


# --------------------------------------------------------------------------
# Panel import and preparation


def read_stl(path):
    data = Path(path).read_bytes()
    if len(data) >= 84:
        count = struct.unpack("<I", data[80:84])[0]
        if 84 + 50 * count == len(data):
            if count > IMPORT_BUDGET:
                raise ValueError("The STL has too many triangles to import.")
            dtype = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
            return np.frombuffer(data, dtype=dtype, count=count, offset=84)["v"].astype(float)
    text = data.decode("utf-8", errors="replace")
    if "facet" not in text or "vertex" not in text:
        raise ValueError("This file is not a readable STL surface.")
    values = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 4 and parts[0].lower() == "vertex":
            values.append([float(v) for v in parts[1:]])
    if not values or len(values) % 3:
        raise ValueError("The ASCII STL has an incomplete facet.")
    if len(values) // 3 > IMPORT_BUDGET:
        raise ValueError("The STL has too many triangles to import.")
    return np.asarray(values, float).reshape(-1, 3, 3)


def read_step(path, size=None):
    """Triangulate every face of a STEP file with Gmsh/OpenCASCADE (mm)."""
    import gmsh

    from .mesh import _GMSH

    with _GMSH:
        gmsh.initialize([], readConfigFiles=False, interruptible=False)
        try:
            gmsh.option.setNumber("General.Terminal", 0)
            gmsh.option.setNumber("General.NumThreads", 1)
            gmsh.option.setString("Geometry.OCCTargetUnit", "MM")
            gmsh.model.occ.importShapes(str(path))
            gmsh.model.occ.synchronize()
            if not gmsh.model.getEntities(2):
                raise ValueError("The STEP file has no surfaces.")
            x0, y0, z0, x1, y1, z1 = gmsh.model.getBoundingBox(-1, -1)
            diagonal = math.dist((x0, y0, z0), (x1, y1, z1))
            target = size or max(0.5, diagonal / 600)
            gmsh.option.setNumber("Mesh.MeshSizeMax", target)
            gmsh.option.setNumber("Mesh.MeshSizeMin", target / 4)
            gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 12)
            gmsh.model.mesh.generate(2)
            tags, coords, _ = gmsh.model.mesh.getNodes()
            lookup = {int(t): i for i, t in enumerate(tags)}
            xyz = np.asarray(coords, float).reshape(-1, 3)
            triangles = []
            for kind, _labels, conn in zip(*gmsh.model.mesh.getElements(2)):
                if kind != 2:  # 3-node triangle
                    continue
                for a, b, c in np.asarray(conn, int).reshape(-1, 3):
                    triangles.append([xyz[lookup[a]], xyz[lookup[b]], xyz[lookup[c]]])
            if not triangles:
                raise ValueError("Gmsh produced no triangles for this STEP file.")
            if len(triangles) > IMPORT_BUDGET:
                raise ValueError("The STEP surface has too many triangles to import.")
            return np.asarray(triangles, float)
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError(f"Gmsh could not read this STEP file: {exc}") from exc
        finally:
            gmsh.finalize()


def read_panel(path, kind):
    triangles = read_stl(path) if kind == "stl" else read_step(path)
    triangles = triangles[np.isfinite(triangles).all(axis=(1, 2))]
    area = np.linalg.norm(
        np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]), axis=1
    )
    triangles = triangles[area > 1e-12]
    if not len(triangles):
        raise ValueError("The panel file has no usable triangles.")
    return triangles


# --------------------------------------------------------------------------
# Panel hole features

HOLE_MAX = 150.0  # mm: the largest opening offered as a clip hole


def _loop_feature(segments):
    """Centre, plane normal and in-plane size of one closed boundary loop.

    ``segments`` is an (n, 2, 3) array. Returns None for a degenerate loop.
    """
    a, b = segments[:, 0], segments[:, 1]
    points = np.vstack([a, b])
    lengths = np.linalg.norm(b - a, axis=1)
    if len(segments) < 3 or lengths.sum() <= 1e-9:
        return None
    middle = (((a + b) / 2) * lengths[:, None]).sum(axis=0) / lengths.sum()
    _, _, vt = np.linalg.svd(points - middle, full_matrices=False)
    u, v, normal = vt[0], vt[1], vt[2]
    pu, pv = (points - middle) @ u, (points - middle) @ v
    length, width = float(np.ptp(pu)), float(np.ptp(pv))
    if width <= 1e-6:
        return None
    centre = middle + u * (pu.max() + pu.min()) / 2 + v * (pv.max() + pv.min()) / 2
    return {
        "centre": [float(c) for c in centre],
        "normal": [float(c) for c in normal],
        "axis": [float(c) for c in u],
        "length": length,
        "width": width,
        "shape": "round" if length <= 1.15 * width else "slot",
    }


def _holes(features):
    """Keep openings small enough to be holes; merge the two faces of a sheet."""
    kept = []
    for f in sorted(features, key=lambda f: -f["width"]):
        if f["length"] > HOLE_MAX:
            continue
        centre, normal = np.asarray(f["centre"]), np.asarray(f["normal"])
        for k in kept:
            gap = centre - np.asarray(k["centre"])
            # The same opening on the opposite face of a sheet: parallel planes,
            # centres offset along the normal by less than the hole width.
            if (
                abs(float(normal @ np.asarray(k["normal"]))) > 0.95
                and np.linalg.norm(gap - (gap @ normal) * normal) < 0.25 * k["width"]
                and abs(gap @ normal) < max(k["width"], 1.0)
            ):
                k["faces"].append(centre)
                k["centre"] = [float(c) for c in np.mean(k["faces"], axis=0)]
                break
        else:
            kept.append({**f, "faces": [centre]})
    kept.sort(key=lambda f: tuple(round(c, 3) for c in f["centre"]))
    return [
        {"id": f"H{i}", **{k: v for k, v in f.items() if k != "faces"}, "thickness": float(
            np.ptp([(np.asarray(c) @ np.asarray(f["normal"])) for c in f["faces"]])
        )}
        for i, f in enumerate(kept, 1)
    ]


def holes_from_triangles(triangles):
    """Holes of a sheet surface: closed free-boundary loops other than the outline."""
    if not len(triangles):
        return []
    points, inverse = np.unique(np.round(triangles.reshape(-1, 3), 4), axis=0, return_inverse=True)
    faces = inverse.reshape(-1, 3)
    edges = np.sort(np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]]), axis=1)
    unique, counts = np.unique(edges, axis=0, return_counts=True)
    free = unique[counts == 1]
    if not len(free):
        return []
    neighbours = defaultdict(list)
    for k, (i, j) in enumerate(free):
        neighbours[int(i)].append(k)
        neighbours[int(j)].append(k)
    seen, loops = np.zeros(len(free), bool), []
    for start in range(len(free)):
        if seen[start]:
            continue
        stack, members = [start], []
        seen[start] = True
        while stack:
            k = stack.pop()
            members.append(k)
            for node in free[k]:
                for other in neighbours[int(node)]:
                    if not seen[other]:
                        seen[other] = True
                        stack.append(other)
        loops.append(points[free[members]])
    features = [f for f in (_loop_feature(loop) for loop in loops) if f]
    if not features:
        return []
    # The largest loop is the sheet's outline, not a hole.
    outline = max(features, key=lambda f: f["length"])
    return _holes([f for f in features if f is not outline])


def holes_from_step(path):
    """Holes of a STEP panel: inner wires of its faces, sampled from the exact curves."""
    import gmsh

    from .mesh import _GMSH

    features = []
    with _GMSH:
        gmsh.initialize([], readConfigFiles=False, interruptible=False)
        try:
            gmsh.option.setNumber("General.Terminal", 0)
            gmsh.option.setString("Geometry.OCCTargetUnit", "MM")
            gmsh.model.occ.importShapes(str(path))
            gmsh.model.occ.synchronize()
            for _, surface in gmsh.model.getEntities(2):
                _, curves = gmsh.model.occ.getCurveLoops(surface)
                if len(curves) < 2:
                    continue
                loops = []
                for loop in curves:
                    segments = []
                    for curve in loop:
                        lo, hi = gmsh.model.getParametrizationBounds(1, abs(int(curve)))
                        xyz = np.asarray(
                            gmsh.model.getValue(1, abs(int(curve)), list(np.linspace(lo[0], hi[0], 25))), float
                        ).reshape(-1, 3)
                        segments.extend(zip(xyz[:-1], xyz[1:]))
                    feature = _loop_feature(np.asarray(segments)) if segments else None
                    if feature:
                        loops.append(feature)
                if len(loops) < 2:
                    continue
                outline = max(loops, key=lambda f: f["length"])
                # A cylinder wall has two equal wires: neither is a hole in it.
                features.extend(f for f in loops if f is not outline and f["length"] < 0.5 * outline["length"])
        except Exception as exc:
            raise ValueError(f"Gmsh could not read the STEP hole features: {exc}") from exc
        finally:
            gmsh.finalize()
    return _holes(features)


def panel_holes(path, kind, triangles):
    if kind == "step":
        try:
            return holes_from_step(path)
        except ValueError:
            pass  # fall back to the triangulation's free edges
    return holes_from_triangles(triangles)


def hole_disc(hole, placement, segments=20):
    """A flat fan over the opening in global coordinates, for display and picking."""
    r = rotation_matrix(placement.rotate)
    centre = np.asarray(place_point(placement, hole["centre"]))
    u = r @ np.asarray(hole["axis"])
    v = np.cross(r @ np.asarray(hole["normal"]), u)
    angles = np.linspace(0, 2 * math.pi, segments, endpoint=False)
    rim = [centre + u * hole["length"] / 2 * math.cos(t) + v * hole["width"] / 2 * math.sin(t) for t in angles]
    points = [tuple(float(c) for c in centre)] + [tuple(float(c) for c in p) for p in rim]
    faces = [[0, 1 + k, 1 + (k + 1) % segments] for k in range(segments)]
    return points, faces


def save_triangles(path, triangles):
    np.save(path, np.asarray(triangles, dtype=np.float32), allow_pickle=False)


def load_triangles(path):
    return np.load(path, allow_pickle=False).astype(float)


def bounds(triangles):
    pts = np.asarray(triangles, float).reshape(-1, 3)
    return [[float(v) for v in pts.min(axis=0)], [float(v) for v in pts.max(axis=0)]]


def crop(triangles, lo, hi):
    """Keep triangles that touch the axis-aligned box [lo, hi]."""
    tri = np.asarray(triangles, float)
    tmin, tmax = tri.min(axis=1), tri.max(axis=1)
    keep = ((tmax >= lo) & (tmin <= hi)).all(axis=1)
    return tri[keep]


def simplify(triangles, size):
    """Merge vertices on a ``size`` grid; drop collapsed and duplicate facets.

    Robust to non-manifold and unordered STL soups, where surface remeshing is
    not. Returns (points, faces).
    """
    tri = np.asarray(triangles, float).reshape(-1, 3)
    if not len(tri):
        return np.zeros((0, 3)), np.zeros((0, 3), int)
    key = np.floor(tri / size).astype(np.int64)
    _, inverse = np.unique(key, axis=0, return_inverse=True)
    inverse = inverse.reshape(-1)
    count = np.bincount(inverse)
    points = np.stack([np.bincount(inverse, weights=tri[:, i]) / count for i in range(3)], axis=1)
    faces = inverse.reshape(-1, 3)
    valid = (faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])
    faces = faces[valid]
    _, first = np.unique(np.sort(faces, axis=1), axis=0, return_index=True)
    faces = faces[np.sort(first)]
    used = np.unique(faces)
    remap = np.full(len(points), -1)
    remap[used] = np.arange(len(used))
    return points[used], remap[faces]


def prepare_panel(spec, triangles, region):
    """Place, crop to ``region`` (lo, hi) grown by the margin, and coarsen."""
    placed = place(spec.panel.placement, np.asarray(triangles, float).reshape(-1, 3)).reshape(-1, 3, 3)
    lo = np.asarray(region[0], float) - spec.crop_margin
    hi = np.asarray(region[1], float) + spec.crop_margin
    near = crop(placed, lo, hi)
    if not len(near):
        raise ValueError(
            "The panel does not reach the seal. Move the panel or the seal so they overlap in plan."
        )
    points, faces = simplify(near, spec.facet_size)
    if not len(faces):
        raise ValueError("The panel facet size is too coarse for the cropped panel. Reduce it.")
    if len(faces) > PANEL_BUDGET:
        raise ValueError(
            f"The cropped panel has {len(faces)} facets. Increase the panel facet size or reduce the crop margin."
        )
    return points, faces, len(near)


def clearance(points, panel_points, panel_faces, cell=None):
    """Smallest distance from ``points`` to the panel triangles (approximate).

    Exact point-triangle distances are evaluated for triangles in the
    neighbouring grid cells of each point; a point with no triangle nearby is
    farther than one cell.
    """
    pts = np.asarray(points, float)
    tri = np.asarray(panel_points, float)[np.asarray(panel_faces, int)]
    if not len(pts) or not len(tri):
        return None
    edge = np.linalg.norm(tri - np.roll(tri, 1, axis=1), axis=2).max()
    cell = cell or max(float(edge), 1.0) * 2
    buckets = defaultdict(list)
    tmin = np.floor(tri.min(axis=1) / cell).astype(int)
    tmax = np.floor(tri.max(axis=1) / cell).astype(int)
    for t, (a, b) in enumerate(zip(tmin, tmax)):
        for i in range(a[0], b[0] + 1):
            for j in range(a[1], b[1] + 1):
                for k in range(a[2], b[2] + 1):
                    buckets[(i, j, k)].append(t)
    best = math.inf
    keys = np.floor(pts / cell).astype(int)
    for p, key in zip(pts, keys):
        near = set()
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                for dk in (-1, 0, 1):
                    near.update(buckets.get((key[0] + di, key[1] + dj, key[2] + dk), ()))
        if near:
            d = _point_triangles(p, tri[sorted(near)]).min()
            best = min(best, float(d))
    return best if math.isfinite(best) else None


def _point_triangles(p, tri):
    """Distance from p to each triangle (Ericson, vectorised)."""
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    ab, ac, ap = b - a, c - a, p - a
    d1, d2 = (ab * ap).sum(1), (ac * ap).sum(1)
    bp = p - b
    d3, d4 = (ab * bp).sum(1), (ac * bp).sum(1)
    cp = p - c
    d5, d6 = (ab * cp).sum(1), (ac * cp).sum(1)
    va = d3 * d6 - d5 * d4
    vb = d5 * d2 - d1 * d6
    vc = d1 * d4 - d3 * d2
    denom = va + vb + vc
    denom = np.where(np.abs(denom) < 1e-30, 1e-30, denom)
    v = vb / denom
    w = vc / denom
    closest = a + ab * v[:, None] + ac * w[:, None]
    # Regions outside the face: fall back to the closest point on each edge.
    def segment(s, t):
        st = t - s
        u = np.clip(((p - s) * st).sum(1) / np.maximum((st * st).sum(1), 1e-30), 0, 1)
        return s + st * u[:, None]

    inside = (va >= 0) & (vb >= 0) & (vc >= 0)
    candidates = np.stack([segment(a, b), segment(b, c), segment(c, a)])
    edge_d = np.linalg.norm(candidates - p, axis=2).min(axis=0)
    face_d = np.linalg.norm(closest - p, axis=1)
    return np.where(inside, face_d, edge_d)


def ray_hits(origin, direction, triangles):
    """Signed distances along a ray (both ways) to the triangles it crosses."""
    tri = np.asarray(triangles, float)
    if not len(tri):
        return np.zeros(0)
    o, d = np.asarray(origin, float), np.asarray(direction, float)
    e1, e2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    p = np.cross(d, e2)
    det = (e1 * p).sum(1)
    ok = np.abs(det) > 1e-12
    inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
    s = o - tri[:, 0]
    u = (s * p).sum(1) * inv
    q = np.cross(s, e1)
    v = (q * d).sum(1) * inv
    t = (q * e2).sum(1) * inv
    hit = ok & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9)
    return t[hit]


def project_to_panel(origin, direction, triangles):
    """The panel point straight ahead of ``origin`` (or behind it, if none ahead)."""
    hits = ray_hits(origin, direction, triangles)
    if not len(hits):
        return None
    ahead = hits[hits >= -1e-9]
    t = ahead.min() if len(ahead) else hits.max()
    return [float(a + b * t) for a, b in zip(origin, direction)]


def _box(nodes, conn):
    """Quads of one hexahedron in Abaqus face order."""
    a = conn
    return [
        [a[0], a[1], a[2], a[3]],
        [a[4], a[7], a[6], a[5]],
        [a[0], a[4], a[5], a[1]],
        [a[1], a[5], a[6], a[2]],
        [a[2], a[6], a[7], a[3]],
        [a[3], a[7], a[4], a[0]],
    ]


def display(project, primitives, add, *, panel=None, holes=None, include_panel=True):
    """Place the seal preview and add clips, hole paths and the panel.

    ``panel`` is (points, faces) of a coarse panel triangulation in panel
    coordinates and ``holes`` the panel's hole features (panel coordinates).
    Returns per-clip preview facts: start point, global target, projected hole
    (panel coordinates) and any placement issue, plus the placed holes.
    """
    spec = project.extrusion.clip
    info = {"clips": [], "frame": None, "mount_edges": [], "holes": []}
    if not include_panel:
        # The flat section view stays in drawing coordinates for edge picking.
        edges = mount_edges(project, required=False)
        info["mount_edges"] = sorted(edges)
        return info
    for primitive in primitives:
        if primitive["points"]:
            primitive["points"] = [tuple(float(v) for v in p) for p in place(spec.seal, primitive["points"])]
    cid = project.components[0].id
    edges = mount_edges(project, required=False)
    info["mount_edges"] = sorted(edges)
    placed_panel = None
    if panel is not None and spec.panel is not None:
        points, faces = panel
        if len(faces):
            placed = place(spec.panel.placement, points)
            placed_panel = placed[np.asarray(faces, int)]
            add("clip-panel", cid, "face", [tuple(p) for p in placed.tolist()], np.asarray(faces).tolist())
    if holes and spec.panel is not None:
        r = rotation_matrix(spec.panel.placement.rotate)
        points, faces = [], []
        for hole in holes:
            disc, fan = hole_disc(hole, spec.panel.placement)
            faces.extend([[len(points) + k for k in f] for f in fan])
            points.extend(disc)
            info["holes"].append(
                {
                    **{k: hole[k] for k in ("id", "centre", "length", "width", "shape", "thickness")},
                    "global": place_point(spec.panel.placement, hole["centre"]),
                    "global_normal": [float(v) for v in r @ np.asarray(hole["normal"])],
                }
            )
        add("clip-holes", cid, "face", points, faces)
    if not edges:
        return info
    frame = face_frame(project, edges)
    rotation = rotation_matrix(spec.seal.rotate)
    normal = rotation @ np.array([frame["normal"][0], frame["normal"][1], 0.0])
    info["frame"] = {
        **frame,
        "global_normal": [float(v) for v in normal],
        "global_axis": [float(v) for v in rotation @ np.array([0.0, 0.0, 1.0])],
        "start": place_point(spec.seal, [frame["origin"][0], frame["origin"][1], 0.0]),
    }
    for clip in spec.clips:
        entry = {"id": clip.id, "issue": None}
        try:
            nodes, conn, _inner, drive = clip_plate(spec, frame, clip, project.extrusion.length)
        except ValueError as exc:
            entry["issue"] = str(exc)
            info["clips"].append(entry)
            continue
        xyz = place(spec.seal, nodes)
        quads = [q for c in conn for q in _box(xyz, c)]
        add(f"clip-{clip.id}", cid, "face", [tuple(p) for p in xyz.tolist()], quads)
        start = [float(v) for v in xyz[drive]]
        entry["start"] = start
        if placed_panel is not None:
            hit = project_to_panel(start, normal, placed_panel)
            entry["projected"] = unplace_point(spec.panel.placement, hit) if hit else None
        if clip.target is not None and spec.panel is not None:
            target = place_point(spec.panel.placement, clip.target)
            entry["target"] = target
            entry["displacement"] = [t - s for t, s in zip(target, start)]
            add(f"clip-path-{clip.id}", cid, "edge", [tuple(start), tuple(target)], [[0, 1]])
        info["clips"].append(entry)
    return info


# --------------------------------------------------------------------------
# Mesh


def element_type(project, face_id, linear_type):
    """Continuum element per material: foam is compressible (no hybrid)."""
    face = next(f for f in project.material_regions if f.id == face_id)
    material = next(m for m in project.materials if m.id == face.material)
    foam = material.model == "hyperfoam_test" or material.hyperfoam is not None
    if material.family == "metal":
        return {"CPS3": "C3D6", "CPS4R": "C3D8", "CPS4": "C3D8"}[linear_type]
    if foam:
        return {"CPS3": "C3D6", "CPS4R": "C3D8R", "CPS4": "C3D8R"}[linear_type]
    return {"CPS3": "C3D6H", "CPS4R": "C3D8RH", "CPS4": "C3D8H"}[linear_type]


def extrude(project, section, panel_triangles=None):
    """Swept seal, clip plates and (when available) the prepared panel."""
    spec = project.extrusion.clip
    levels = stations(project.extrusion)
    edges = mount_edges(project)
    frame = face_frame(project, edges)
    coords = {n["id"]: n["xyz"][:2] for n in section["nodes"]}
    if len(levels) * len(coords) > NODE_BUDGET:
        raise ValueError(
            f"The swept mesh exceeds {NODE_BUDGET} nodes. Increase the lengthwise or section mesh size."
        )
    stride = max(coords)
    local = [(i + layer * stride, (x, y, s)) for layer, s in enumerate(levels) for i, (x, y) in coords.items()]
    placed = place(spec.seal, [xyz for _, xyz in local])
    nodes = [{"id": i, "xyz": [float(v) for v in xyz]} for (i, _), xyz in zip(local, placed)]
    section_types = {e["entity"]: e["type"] for e in section["elements"]}
    elements, regions = welt.sweep_elements(section, levels, stride, positive_z=True)
    by_type = {}
    for e in elements:
        key = (e["entity"], e["type"])
        if key not in by_type:
            linear = {"C3D6H": "CPS3", "C3D8RH": "CPS4R", "C3D8": "CPS4"}[e["type"]]
            by_type[key] = element_type(project, e["entity"], linear)
        e["type"] = by_type[key]
    del section_types
    land = [set(section["edge_nodes"][e]) for e in sorted(edges)]
    mount_sides = defaultdict(list)
    for j in range(len(levels) - 1):
        for k, e in enumerate(section["elements"]):
            conn = e["nodes"]
            for side_index, (a, b) in enumerate(zip(conn, conn[1:] + conn[:1]), 3):
                if any(a in face and b in face for face in land):
                    mount_sides[side_index].append(j * len(section["elements"]) + k + 1)
    if not mount_sides:
        raise ValueError("The clip face has no mesh faces. Check the selected section edge.")
    clips = []
    for clip in spec.clips:
        local_nodes, conn, inner, drive = clip_plate(spec, frame, clip, levels[-1])
        xyz = place(spec.seal, local_nodes)
        entry = {
            "id": clip.id,
            "name": clip.name,
            "nodes": [[float(v) for v in p] for p in xyz],
            "elements": conn,
            "inner_face": inner,
            "drive": drive,
            "start": [float(v) for v in xyz[drive]],
        }
        if clip.target is not None and spec.panel is not None:
            target = place_point(spec.panel.placement, clip.target)
            entry["target"] = target
            entry["displacement"] = [t - s for t, s in zip(target, entry["start"])]
        clips.append(entry)
    seal_xyz = np.asarray([n["xyz"] for n in nodes], float)
    lo, hi = seal_xyz.min(axis=0), seal_xyz.max(axis=0)
    for c in clips:
        if "target" in c:
            lo = np.minimum(lo, c["target"])
            hi = np.maximum(hi, c["target"])
    data = {
        "stations": levels,
        "stride": stride,
        "section_nodes": sorted(coords),
        "mount_edges": sorted(edges),
        "frame": frame,
        "mount_sides": {str(k): v for k, v in mount_sides.items()},
        "clips": clips,
        "seal_bounds": [[float(v) for v in lo], [float(v) for v in hi]],
        "panel": None,
    }
    if panel_triangles is not None and spec.panel is not None:
        points, faces, near = prepare_panel(spec, panel_triangles, (lo, hi))
        boundary = sorted({n for e in elements for n in e["nodes"]})
        lookup = {n["id"]: n["xyz"] for n in nodes}
        gap = clearance([lookup[n] for n in boundary[:: max(1, len(boundary) // 20000)]], points, faces)
        data["panel"] = {
            "points": [[float(v) for v in p] for p in points],
            "faces": [[int(v) for v in f] for f in faces],
            "cropped_triangles": near,
            "clearance": gap,
        }
    return {
        **section,
        "nodes": nodes,
        "elements": elements,
        "face_elements": regions,
        "counts": dict(Counter(e["type"] for e in elements)),
        "clip": data,
    }
