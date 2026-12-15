"""Remove imported parts from a 2D section model."""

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
