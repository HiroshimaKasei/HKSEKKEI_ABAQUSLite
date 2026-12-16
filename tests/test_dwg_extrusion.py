"""Extrusion normals and block placement, read from real DWG bytes.

CAD writes normals such as (0, -1.3e-15, -1) after a mirror or 3D rotate. The
reader once turned those entities about the origin, so the shared outline of a
section stayed open and its rubber was not recognised. The drawing is synthetic
and is written here; no binary fixture is stored.
"""

import math
import os
from pathlib import Path
import shutil
import subprocess

import pytest

from integrations import dwg
from packages.engineering.dwg import import_inventory
from packages.engineering.geometry import face_polygon, sample_edges

SOURCE = Path(__file__).parent / "native" / "ExtrusionFixture.cs"
COMPILER = (
    Path(os.environ.get("WINDIR", r"C:\Windows"))
    / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"
)
pytestmark = pytest.mark.skipif(
    not COMPILER.is_file(), reason=".NET Framework compiler is not present"
)


@pytest.fixture(scope="module")
def writer(tmp_path_factory):
    folder = tmp_path_factory.mktemp("extrusion-writer")
    library = shutil.copy(dwg.HELPER.parent / "ACadSharp.dll", folder)
    program = folder / "ExtrusionFixture.exe"
    subprocess.run(
        [str(COMPILER), "/nologo", "/target:exe", "/platform:x64",
         f"/out:{program}", f"/reference:{library}", str(SOURCE)],
        check=True, capture_output=True, timeout=120,
    )
    return program


def assert_section_areas(project, copies=1, scale=1):
    samples = sample_edges(project)
    areas = {
        cavity: sorted(
            face_polygon(face, samples).area for face in project.faces if face.cavity == cavity
        )
        for cavity in (False, True)
    }
    # 0.5 bulge over a 6 mm chord: radius 3.75, included angle 4 atan(0.5).
    sweep = 4 * math.atan(0.5)
    insert = 12 + 3.75**2 / 2 * (sweep - math.sin(sweep))
    dome = math.pi * 25 / 2
    expected = {True: [math.pi, insert], False: [100 - dome - math.pi, 50 + dome - insert]}
    for cavity, values in expected.items():
        placed = [value * scale**2 for value in values for _ in range(copies)]
        assert areas[cavity] == pytest.approx(placed, rel=5e-3)


@pytest.mark.parametrize(
    "noise",
    [(0, 0), (0, -1.2830628982160684e-15), (1e-16, 0), (-1e-12, 1e-12)],
    ids=["exact", "minus-y", "plus-x", "diagonal"],
)
def test_noise_in_an_extrusion_normal_does_not_move_the_curve(writer, tmp_path, noise):
    path = tmp_path / "section.dwg"
    subprocess.run([str(writer), str(path), *map(repr, noise)], check=True, timeout=60)
    native = dwg.read(path)
    arc = next(entity for entity in native["entities"] if entity["type"] == "ARC")
    assert arc["center"][:2] == pytest.approx([15, 5], abs=1e-9)
    assert arc["mid"][:2] == pytest.approx([15, 10], abs=1e-9)
    assert arc["sweep"] == pytest.approx(-math.pi)
    circle = next(entity for entity in native["entities"] if entity["type"] == "CIRCLE")
    assert circle["center"][:2] == pytest.approx([15, 12.5], abs=1e-9)

    project, report = import_inventory(native, "Noisy extrusion")
    assert report["openChains"] == 0
    assert report["repairs"] == []  # the curves are read correctly, not repaired
    assert report["joins"]["maxGap"] <= 1e-8
    assert_section_areas(project)


# Block x, y -> world x, y for an insertion at object (-100, 7) under a -Z extrusion,
# which maps object (x, y) to world (-x, y).
PLACEMENTS = {
    "plain": lambda x, y: (100 - x, y + 7),
    "quarter-turn": lambda x, y: (100 + y, x + 7),
    "negative-scale": lambda x, y: (100 + x, y + 7),
}


@pytest.mark.parametrize("noise", [(0, 0), (0, -1.2830628982160684e-15)], ids=["exact", "noisy"])
@pytest.mark.parametrize("placement", PLACEMENTS)
def test_a_reversed_block_reference_places_its_curves(writer, tmp_path, placement, noise):
    path = tmp_path / "block.dwg"
    subprocess.run([str(writer), str(path), *map(repr, noise), placement], check=True, timeout=60)
    native = dwg.read(path)
    world = PLACEMENTS[placement]
    curves = {entity["type"]: entity for entity in native["entities"]}
    assert curves["INSERT"]["start"][:2] == pytest.approx([100, 7], abs=1e-9)
    assert curves["ARC"]["center"][:2] == pytest.approx(world(15, 5), abs=1e-9)
    assert curves["ARC"]["mid"][:2] == pytest.approx(world(15, 10), abs=1e-9)
    assert curves["CIRCLE"]["center"][:2] == pytest.approx(world(15, 12.5), abs=1e-9)
    lines = {
        frozenset(tuple(round(value, 6) for value in entity[key][:2]) for key in ("start", "end"))
        for entity in native["entities"]
        if entity["type"] == "LINE"
    }
    assert frozenset((world(10, 0), world(20, 0))) in lines

    # Areas also check the arc and bulge directions: a wrong sign moves the dome
    # or the insert's rounded side and changes both regions.
    project, report = import_inventory(native, "Reversed block")
    assert report["openChains"] == 0
    assert report["skipped"] == []
    assert_section_areas(project)


# The base point is subtracted before the scale; array spacing is measured along the
# rotated axes and is not scaled. Every case also has the -Z extrusion above.
COPIES = {
    "base-point": (2, [lambda x, y: (100 + 2 * (y - 5), 7 + 2 * (x - 15))]),
    "nested": (1, [lambda x, y: (100 - (x - 15 + 30 - 3), 7 + (y - 5 - 4))]),
    "array": (2, [
        lambda x, y, c=c, r=r: (100 + 2 * y + 50 * r, 7 + 2 * x + 40 * c)
        for r in range(2) for c in range(3)
    ]),
}


@pytest.mark.parametrize("placement", COPIES)
def test_block_base_points_and_arrays_place_every_copy(writer, tmp_path, placement):
    path = tmp_path / "block.dwg"
    subprocess.run([str(writer), str(path), "0", "0", placement], check=True, timeout=60)
    native = dwg.read(path)
    scale, worlds = COPIES[placement]

    def placed(kind, key):
        return sorted(
            tuple(round(value, 6) for value in entity[key][:2])
            for entity in native["entities"] if entity["type"] == kind
        )

    def expected(x, y):
        return sorted(tuple(round(value, 6) for value in world(x, y)) for world in worlds)

    assert placed("ARC", "center") == expected(15, 5)
    assert placed("ARC", "mid") == expected(15, 10)
    assert placed("CIRCLE", "center") == expected(15, 12.5)
    curves = [entity["instance"] for entity in native["entities"] if entity["type"] != "INSERT"]
    assert len(curves) == 9 * len(worlds)

    project, report = import_inventory(native, "Placed block")
    assert report["openChains"] == 0
    assert len(set(curves)) == len(curves)
    assert report["skipped"] == []
    assert_section_areas(project, len(worlds), scale)


def test_a_tilted_block_is_refused_by_name(writer, tmp_path):
    path = tmp_path / "tilted.dwg"
    subprocess.run([str(writer), str(path), "0", "0", "tilted"], check=True, timeout=60)
    native = dwg.read(path)
    assert [entity["type"] for entity in native["entities"]] == ["INSERT"]
    assert native["entities"][0]["transformError"] == "unsupported-nonplanar"
    with pytest.raises(ValueError, match="no supported planar curve"):
        import_inventory(native, "Tilted block")
