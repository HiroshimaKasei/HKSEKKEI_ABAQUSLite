"""Conservative repairs backed by existing DWG entity endpoints."""

from collections import Counter, defaultdict
from dataclasses import dataclass
import math

from shapely import STRtree
from shapely.geometry import Point

from .intersections import CrossingCurves
from .model import DrawingRepair
from .section import JOIN_TOLERANCE, chains

# Only line tails this short may be removed; gaps are never bridged here.
MAX_OVERRUN_MM = 0.05
MAX_TRIMS = 16


@dataclass(frozen=True)
class Candidate:
    entity: dict
    repair: DrawingRepair


def _xy(point, factor):
    return point[0] * factor, point[1] * factor


def _entities(inventory):
    counts = Counter(e.get("handle") for e in inventory.get("entities", []))
    return {
        e["handle"]: e for e in inventory["entities"]
        if e.get("handle") and counts[e["handle"]] == 1
        and not e.get("instance") and not e.get("transformError")
    }


def _overrun(error, entities, factor, tolerance=JOIN_TOLERANCE):
    coordinates = {v.id: v.xyz[:2] for v in error.project.vertices}
    degree = Counter(v for edge in error.project.edges for v in (edge.start, edge.end))
    matches = []
    for line, other in (error.pair, error.pair[::-1]):
        raw = entities.get(line.source_handle)
        if line.kind != "line" or not raw or raw["type"] != "LINE":
            continue
        for key, opposite in (("start", "end"), ("end", "start")):
            end = _xy(raw[key], factor)
            base = _xy(raw[opposite], factor)
            vertex = min((line.start, line.end), key=lambda v: math.dist(end, coordinates[v]))
            if degree[vertex] != 1 or math.dist(end, coordinates[vertex]) > tolerance:
                continue
            length = math.dist(base, end)
            if length <= MAX_OVERRUN_MM:
                continue
            direction = tuple((b - a) / length for a, b in zip(base, end))
            for join in (other.start, other.end):
                if degree[join] != 1:
                    continue
                point = coordinates[join]
                along = sum((p - a) * u for p, a, u in zip(point, base, direction))
                projection = tuple(a + along * u for a, u in zip(base, direction))
                shift = math.dist(point, end)
                if (0 < along < length and tolerance < shift <= MAX_OVERRUN_MM
                        and shift < length / 4
                        and math.dist(point, projection) <= tolerance):
                    matches.append(Candidate(
                        {**raw, key: [point[0] / factor, point[1] / factor, raw[key][2]]},
                        DrawingRepair(kind="line_overrun", handle=line.source_handle,
                                      related_handles=[other.source_handle], displacement_mm=shift),
                    ))
    return matches[0] if len(matches) == 1 else None


def _crossed_corner(error, entities, factor, tolerance=JOIN_TOLERANCE):
    """Two lines that both run a little past their common corner: end both at the crossing.

    Each line must end there (a free end, nothing else attached), and each tail must be
    short: at most MAX_OVERRUN_MM and under a quarter of the line.
    """
    first, second = error.pair
    raws = [entities.get(edge.source_handle) for edge in error.pair]
    if any(edge.kind != "line" for edge in error.pair) or any(not raw or raw["type"] != "LINE" for raw in raws):
        return []
    (a0, a1), (b0, b1) = ((_xy(raw["start"], factor), _xy(raw["end"], factor)) for raw in raws)
    da, db = (a1[0] - a0[0], a1[1] - a0[1]), (b1[0] - b0[0], b1[1] - b0[1])
    cross = da[0] * db[1] - da[1] * db[0]
    if abs(cross) < 1e-12 * math.hypot(*da) * math.hypot(*db):
        return []
    s = ((b0[0] - a0[0]) * db[1] - (b0[1] - a0[1]) * db[0]) / cross
    point = (a0[0] + s * da[0], a0[1] + s * da[1])
    coordinates = {v.id: v.xyz[:2] for v in error.project.vertices}
    degree = Counter(v for edge in error.project.edges for v in (edge.start, edge.end))
    found = []
    for edge, raw, (p0, p1) in zip(error.pair, raws, ((a0, a1), (b0, b1))):
        key = min(("start", "end"), key=lambda k: math.dist((p0, p1)[k == "end"], point))
        end = (p0, p1)[key == "end"]
        tail, length = math.dist(end, point), math.dist(p0, p1)
        vertex = min((edge.start, edge.end), key=lambda v: math.dist(end, coordinates[v]))
        if (degree[vertex] != 1 or math.dist(end, coordinates[vertex]) > tolerance
                or not tolerance < tail <= MAX_OVERRUN_MM or tail >= length / 4):
            return []
        other = second if edge is first else first
        found.append(Candidate(
            {**raw, key: [point[0] / factor, point[1] / factor, raw[key][2]]},
            DrawingRepair(kind="line_overrun", handle=edge.source_handle,
                          related_handles=[other.source_handle], displacement_mm=tail),
        ))
    return found


def _arc_placement(project, entities, factor, tolerance=JOIN_TOLERANCE):
    displaced = {
        handle: raw for handle, raw in entities.items()
        if raw["type"] == "ARC" and raw.get("ocs") and raw.get("center")
        and raw.get("normal") == [0, 0, 1] and raw.get("sweep", 0) > 0
        and math.dist(_xy(raw["center"], factor), _xy(raw["ocs"]["center"], factor)) > tolerance
    }
    if not displaced:
        return []
    coordinates = {v.id: v.xyz[:2] for v in project.vertices}
    by_id = {e.id: e for e in project.edges}
    _, groups = chains(project.edges)
    free = []
    isolated = []
    for group_id, group in enumerate(groups):
        edges = [by_id[key] for key in group]
        degree = Counter(v for edge in edges for v in (edge.start, edge.end))
        ends = [v for v, count in degree.items() if count == 1]
        if len(ends) != 2 or max(degree.values()) > 2:
            continue
        handles = {e.source_handle for e in edges}
        if len(handles) == 1:
            raw = displaced.get(next(iter(handles)))
            if raw and all(e.kind == "arc" for e in edges):
                isolated.append((group_id, raw))
        for vertex in ends:
            edge = next(e for e in edges if vertex in (e.start, e.end))
            free.append((coordinates[vertex], group_id, edge))

    tree = STRtree([Point(p) for p, _, _ in free])
    proposals = defaultdict(list)
    for source_group, raw in isolated:
        # OCS XY equals world XY for these standalone arcs with +Z extrusion.
        ocs = raw["ocs"]
        center = ocs["center"]
        start, end = ocs["startAngle"], ocs["endAngle"]

        def point(t):
            return [center[0] + raw["radius"] * math.cos(t),
                    center[1] + raw["radius"] * math.sin(t), center[2]]

        start_pt, end_pt = point(start), point(end)
        matched = [
            tree.query(Point(_xy(p, factor)), predicate="dwithin", distance=tolerance)
            for p in (start_pt, end_pt)
        ]
        if any(len(indices) != 1 for indices in matched) or matched[0][0] == matched[1][0]:
            continue
        _, first_group, first_edge = free[matched[0][0]]
        _, second_group, second_edge = free[matched[1][0]]
        if first_group != second_group or first_group == source_group:
            continue
        shift = max(math.dist(_xy(a, factor), _xy(b, factor))
                    for a, b in zip((start_pt, end_pt), (raw["start"], raw["end"])))
        proposals[first_group].append((source_group, Candidate(
            {**raw, "center": center, "start": start_pt, "end": end_pt,
             "startAngle": start, "endAngle": end},
            DrawingRepair(kind="arc_placement", handle=raw["handle"],
                          related_handles=[first_edge.source_handle, second_edge.source_handle],
                          displacement_mm=shift),
        )))
    # Competing arcs for one opening, or arcs trying to join other candidates,
    # give no unique placement. Keep their original coordinates.
    source_groups = {group for candidates in proposals.values() for group, _ in candidates}
    return [candidates[0][1] for group, candidates in proposals.items()
            if len(candidates) == 1 and group not in source_groups]


def _on_boundaries(project, repairs):
    if not repairs:
        return True
    by_id = {edge.id: edge.source_handle for edge in project.edges}
    closed = {by_id[token.lstrip("-")] for face in project.faces
              for loop in face.loops for token in loop}
    return all(repair.handle in closed for repair in repairs)


def assemble_with_repairs(inventory, factor, assemble, tolerance=JOIN_TOLERANCE):
    """Revalidate every candidate through the ordinary import and keep closed contours only."""
    entities = _entities(inventory)
    replacements = {}
    repairs = []
    first_error = None

    def build(changes):
        return assemble({**inventory, "entities": [
            changes.get(e.get("handle"), e) for e in inventory.get("entities", [])
        ]})

    while True:
        try:
            project, report = build(replacements)
            break
        except CrossingCurves as error:
            if first_error is None:
                first_error = error
            known = {**entities, **replacements}
            candidate = _overrun(error, known, factor, tolerance)
            found = [candidate] if candidate else _crossed_corner(error, known, factor, tolerance)
            if (not found or len(repairs) + len(found) > MAX_TRIMS
                    or any(item.repair.handle in replacements for item in found)):
                raise first_error
            for item in found:
                replacements[item.repair.handle] = item.entity
                repairs.append(item.repair)
        except ValueError:
            if first_error is not None:
                raise first_error from None
            raise

    arcs = _arc_placement(project, entities, factor, tolerance)
    if arcs:
        arc_repairs = [item.repair for item in arcs]
        try:
            repaired, new_report = build({**replacements, **{
                item.repair.handle: item.entity for item in arcs
            }})
        except ValueError:
            pass
        else:
            if _on_boundaries(repaired, arc_repairs):
                project, report = repaired, new_report
                repairs.extend(arc_repairs)
    if first_error is not None and not _on_boundaries(project, repairs):
        raise first_error
    project.source.repairs = repairs
    report["repairs"] = [repair.model_dump() for repair in repairs]
    return project, report
