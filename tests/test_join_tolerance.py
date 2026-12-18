"""Closing small gaps between drawing curve ends, with the limit from Settings."""

import json

import pytest

from packages.engineering.dwg import import_inventory
from packages.engineering.section import JOIN_TOLERANCE
from test_dwg import inventory


def line(handle, first, second):
    return {"type": "LINE", "handle": handle, "layer": "WS", "start": [*first, 0], "end": [*second, 0]}


def square(gap):
    """A 6 mm square whose last line stops `gap` mm short of its first point."""
    return [line("A", (0, 0), (6, 0)), line("B", (6, 0), (6, 6)),
            line("C", (6, 6), (0, 6)), line("D", (0, 6), (0, gap))]


def test_the_standard_limit_is_0_02_mm():
    assert JOIN_TOLERANCE == 0.02
    model, report = import_inventory(inventory(square(0.015)), "Gap")
    assert report["regions"] == 1 and report["openChains"] == 0
    assert report["joins"]["tolerance"] == 0.02
    assert report["joins"]["gaps"][0]["gap"] == pytest.approx(0.015)


def test_a_smaller_limit_leaves_the_gap_open_and_reports_it():
    model, report = import_inventory(inventory(square(0.015)), "Gap", join_tolerance=0.001)
    assert report["regions"] == 0 and report["openChains"] == 1
    assert report["joins"]["nearestGap"] == pytest.approx(0.015)


def test_a_curve_shorter_than_the_limit_is_kept():
    # A 0.01 mm step in the outline: its two ends are closer than the limit,
    # but they are one curve and must not become one point.
    entities = [line("A", (0, 0), (6, 0)), line("B", (6, 0), (6, 6)), line("C", (6, 6), (0, 6)),
                line("D", (0, 6), (0, 3)), line("STEP", (0, 3), (0.01, 3)), line("E", (0.01, 3), (0.01, 0.005))]
    model, report = import_inventory(inventory(entities), "Step")
    assert report["regions"] == 1 and report["joins"]["collapsed"] == 0
    assert "STEP" in {edge.source_handle for edge in model.edges}
    # E's end was 0.011 mm from A's start; it joins there and the step stays.
    assert report["joins"]["merged"] == 1


def test_the_upload_keeps_the_limit_set_at_that_time(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from services import settings as settings_store, store
    from services.api.main import app
    from services.worker.__main__ import once

    monkeypatch.setenv("SEAL_DATA", str(tmp_path / "data"))
    tags = [0, "SECTION", 2, "HEADER", 9, "$INSUNITS", 70, 4, 0, "ENDSEC", 0, "SECTION", 2, "ENTITIES"]
    for item in square(0.015):
        tags += [0, "LINE", 8, "SEAL", 10, item["start"][0], 20, item["start"][1], 11, item["end"][0], 21, item["end"][1]]
    drawing = ("\n".join(map(str, tags + [0, "ENDSEC", 0, "EOF"])) + "\n").encode()

    with TestClient(app, base_url="http://127.0.0.1") as api:
        view = api.get("/api/settings").json()
        assert view["settings"]["imports"] == {"join_tolerance": 0.02}
        results = {}
        for limit in (0.001, 0.02):
            saved = api.put("/api/settings", json={**view["settings"], "imports": {"join_tolerance": limit}})
            assert saved.is_success, saved.text
            model = api.post("/api/projects", json={"name": f"Join {limit}"}).json()
            upload = api.post(f"/api/projects/{model['project']}/drawing", data={"base": model["id"]},
                              files={"file": ("square.dxf", drawing)})
            assert upload.is_success, upload.text
            # Changing the setting after the upload does not change this import.
            api.put("/api/settings", json={**view["settings"], "imports": {"join_tolerance": 0.05}})
            assert once("test")
            job = store.job(upload.json()["id"])
            source = json.loads((store.root() / "drawings" / job["id"] / "source.json").read_text("utf-8"))
            assert source["join_tolerance"] == limit
            results[limit] = job
        # A DXF with an open outline is refused; at 0.02 mm the gap is closed.
        assert results[0.001]["status"] == "Failed" and "Close gaps" in results[0.001]["diagnostic"]
        assert results[0.02]["status"] == "Completed", results[0.02]["diagnostic"]
        faces = api.get(f"/api/jobs/{results[0.02]['id']}/imported").json()["setup"]["faces"]
        assert len(faces) == 1
        assert settings_store.load().imports.join_tolerance == 0.05
        assert api.put("/api/settings", json={**view["settings"], "imports": {"join_tolerance": 0.5}}).status_code == 422
