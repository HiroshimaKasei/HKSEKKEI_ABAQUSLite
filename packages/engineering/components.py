"""Remove or move imported parts of a 2D section model."""

import math

from .model import Project


def without_components(project, ids):
    """The model without these parts; the remaining parts keep their IDs and settings.

    A boundary that a remaining region still uses is kept and handed to that
    region's part, so removing a bonded neighbour never opens a section.
    """
    if project.is_followability:
        raise ValueError("Parts can be deleted only in 2D compression and holding-force models.")
    removed = set(ids)
    if removed - {c.id for c in project.components}:
        raise ValueError("This part is no longer in the model. Reload the page.")
    if len(removed) == len(project.components):
        raise ValueError("At least one part must remain. Import another drawing to replace them all.")
    data = project.model_dump(mode="json")
    data["components"] = [c for c in data["components"] if c["id"] not in removed]
    data["faces"] = [f for f in data["faces"] if f["component"] not in removed]
    owner = {token.removeprefix("-"): f["component"]
             for f in data["faces"] for loop in f["loops"] for token in loop}
    edges = []
    for edge in data["edges"]:
        if edge["component"] in removed:
            if edge["id"] not in owner:
                continue
            edge["component"] = owner[edge["id"]]
        edges.append(edge)
    data["edges"] = edges
    used = {v for e in edges for v in (e["start"], e["end"])}
    data["vertices"] = [v for v in data["vertices"] if v["id"] in used]
    kept = {item["id"] for group in ("vertices", "edges", "faces") for item in data[group]}
    for selection in data["selections"]:
        selection["entities"] = [e for e in selection["entities"] if e in kept]
    data["mesh"]["local"] = {k: v for k, v in data["mesh"]["local"].items() if k in kept}
    return Project.model_validate(data)


def active(project):
    """The model the simulation uses: without its disabled parts. The saved setup keeps them."""
    disabled = [c.id for c in project.components if c.disabled]
    return without_components(project, disabled) if disabled else project


def moved_components(project, ids, dx=0.0, dy=0.0, rotate=0.0, about=None):
    """The model with these parts moved together: turned about ``about``, then shifted (mm, degrees).

    Positive angles turn counterclockwise. ``about`` defaults to the middle of the
    moved parts. IDs and settings stay; motion directions do not turn with a part.
    """
    if project.dimension != "2D":
        raise ValueError("Parts can be moved only in 2D compression and holding-force models. "
                         "In a clip model set the placement of the seal or the panel.")
    chosen = set(ids)
    names = {c.id: c.name for c in project.components}
    if not chosen or chosen - names.keys():
        raise ValueError("Choose parts that are in the model.")
    if not all(math.isfinite(v) for v in (dx, dy, rotate)):
        raise ValueError("Enter finite distances and angles.")
    data = project.model_dump(mode="json")
    loops = {f["component"]: set() for f in data["faces"]}
    for face in data["faces"]:
        loops[face["component"]] |= {token.removeprefix("-") for loop in face["loops"] for token in loop}
    users = {}
    for edge in data["edges"]:
        parts = {edge["component"]} | {c for c, tokens in loops.items() if edge["id"] in tokens}
        for vertex in (edge["start"], edge["end"]):
            users.setdefault(vertex, set()).update(parts)
    joined = sorted({names[c] for parts in users.values() if parts & chosen for c in parts - chosen})
    if joined:
        raise ValueError("These parts share a boundary with the part and must move with it: " + ", ".join(joined) + ".")
    vertices = {v for v, parts in users.items() if parts & chosen}
    if about is None:
        from .geometry import sample_edges

        points = [p for e, curve in sample_edges(project).items()
                  if next(x.component for x in project.edges if x.id == e) in chosen for p in curve]
        about = [(min(p[i] for p in points) + max(p[i] for p in points)) / 2 for i in (0, 1)]
    angle = math.radians(rotate)
    # Exact quarter turns: cos(90 deg) must not leave a 1e-17 slope on a vertical wall.
    c, s = (round(v) if abs(v - round(v)) < 1e-15 else v for v in (math.cos(angle), math.sin(angle)))

    def turn(x, y):
        return c * x - s * y, s * x + c * y

    def move(point):
        x, y = turn(point[0] - about[0], point[1] - about[1]) if rotate else (point[0] - about[0], point[1] - about[1])
        return [x + about[0] + dx, y + about[1] + dy, point[2]]

    for vertex in data["vertices"]:
        if vertex["id"] in vertices:
            vertex["xyz"] = move(vertex["xyz"])
    for edge in data["edges"]:
        if edge["start"] not in vertices:
            continue
        if edge["center"]:
            edge["center"] = move(edge["center"])
        if edge["spline"]:
            for key in ("control_points", "fit_points"):
                edge["spline"][key] = [move(p) for p in edge["spline"][key]]
            edge["spline"]["tangents"] = [[*turn(p[0], p[1]), p[2]] for p in edge["spline"]["tangents"]]
    return Project.model_validate(data)


def part_gaps(project):
    """Shortest distance between every two parts of a 2D section as drawn, before any motion."""
    from itertools import combinations

    from shapely import union_all
    from shapely.geometry import LineString
    from shapely.ops import nearest_points

    from .geometry import face_polygon, sample_edges

    if project.dimension != "2D" or not project.edges:
        return []
    project = active(project)
    curves = sample_edges(project)
    shapes = {}
    for component in project.components:
        # Material regions are areas, so a panel inside the rubber counts as an overlap.
        pieces = [face_polygon(f, curves) for f in project.material_regions if f.component == component.id]
        pieces += [LineString([p[:2] for p in curves[e.id]]) for e in project.edges if e.component == component.id]
        if pieces:
            shapes[component.id] = union_all(pieces)
    result = []
    for a, b in combinations(shapes, 2):
        distance = shapes[a].distance(shapes[b])
        near = nearest_points(shapes[a], shapes[b])
        result.append({
            "parts": [a, b], "gap_mm": round(distance, 6),
            "state": "apart" if distance > 1e-6 else "overlapping" if shapes[a].intersection(shapes[b]).length > 1e-6 else "touching",
            "nearest_points_mm": [[round(v, 4) for v in p.coords[0][:2]] for p in near],
        })
    return result
