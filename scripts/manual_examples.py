"""Write the fictional practice drawings and the practice panel of the manual.

The sections are invented for teaching; they are not client parts and carry no
measured dimensions. Run from the repository root:

    .venv\\Scripts\\python.exe scripts\\manual_examples.py

Output: ``examples/practice/*.dxf`` (millimetres, XY plane, Z = 0) and
``curved-panel-holes.step`` (millimetres).
"""

from pathlib import Path

import ezdxf
import gmsh

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "examples" / "practice"


def new_drawing():
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4  # millimetres
    doc.header["$MEASUREMENT"] = 1  # metric
    for name, colour in (("SEAL", 7), ("PANEL", 1)):
        doc.layers.add(name, color=colour)
    return doc


def polyline(msp, points, layer):
    for a, b in zip(points, points[1:]):
        msp.add_line(a, b, dxfattribs={"layer": layer})


def bulb(msp, layer="SEAL"):
    """Hollow bulb (sponge) on a solid base. Origin at the middle of the base.

    Base: 14 x 2 mm. Bulb: outer radius 5 mm, wall 1.5 mm, top at Y = 11 mm.
    The base top edge is split at X = +/-5 so the bulb and base share one edge.
    """
    line = lambda a, b: msp.add_line(a, b, dxfattribs={"layer": layer})
    # Base (solid rubber).
    line((-7, 0), (7, 0))
    line((7, 0), (7, 2))
    line((7, 2), (5, 2))
    line((5, 2), (-5, 2))  # shared bulb/base interface
    line((-5, 2), (-7, 2))
    line((-7, 2), (-7, 0))
    # Bulb outer wall.
    line((5, 2), (5, 6))
    msp.add_arc((0, 6), 5, 0, 180, dxfattribs={"layer": layer})
    line((-5, 6), (-5, 2))
    # Bulb cavity (an enclosed outline that stays empty).
    line((3.5, 3.5), (3.5, 6))
    msp.add_arc((0, 6), 3.5, 0, 180, dxfattribs={"layer": layer})
    line((-3.5, 6), (-3.5, 3.5))
    line((-3.5, 3.5), (3.5, 3.5))


def compression():
    doc = new_drawing()
    msp = doc.modelspace()
    bulb(msp)
    # Door panel: an open rigid profile 2 mm above the bulb crest.
    # An open profile must be LINE/ARC entities, not an open polyline.
    polyline(msp, [(-10, 15), (-9, 13), (9, 13), (10, 15)], "PANEL")
    doc.saveas(OUT / "bulb-seal-door.dxf")


def section():
    doc = new_drawing()
    bulb(doc.modelspace())
    doc.saveas(OUT / "bulb-seal-section.dxf")


def channel(msp):
    """Clip channel with two lips, 0.6 mm apart."""
    points = [
        (-4, 0), (4, 0), (4, 10), (1.2, 10), (0.3, 9.2), (0.3, 8.6), (0.8, 8.2), (0.8, 3),
        (-0.8, 3), (-0.8, 8.2), (-0.3, 8.6), (-0.3, 9.2), (-1.2, 10), (-4, 10),
    ]
    msp.add_lwpolyline(points, close=True, dxfattribs={"layer": "SEAL"})


def holding():
    """The channel and a 1 mm flange with a square end above the opening."""
    doc = new_drawing()
    msp = doc.modelspace()
    channel(msp)
    polyline(msp, [(-0.5, 16), (-0.5, 10.6), (0.5, 10.6), (0.5, 16)], "PANEL")
    doc.saveas(OUT / "clip-channel-holding.dxf")


def insertion():
    """The channel and a 1 mm flange with a round end (radius 0.5 mm).

    The square end of the holding drawing catches on the lips: an insertion run
    with it stopped at 2.15 of 6 mm.
    """
    doc = new_drawing()
    msp = doc.modelspace()
    channel(msp)
    polyline(msp, [(-0.5, 16), (-0.5, 11.1)], "PANEL")
    msp.add_arc((0, 11.1), 0.5, 180, 360, dxfattribs={"layer": "PANEL"})
    polyline(msp, [(0.5, 11.1), (0.5, 16)], "PANEL")
    doc.saveas(OUT / "clip-channel-insertion.dxf")


def panel():
    """Gently curved 1 mm sheet with three 12 x 6 mm clip holes.

    It already lies in front of a 150 mm seal: the sheet is 10 mm below the
    origin at Z = 75 and falls away towards both ends (radius 600 mm), with the
    holes at Z = 25, 75 and 125.
    """
    gmsh.initialize([], readConfigFiles=False, interruptible=False)
    try:
        occ = gmsh.model.occ
        gmsh.option.setNumber("General.Terminal", 0)
        radius, middle = 600.0, 75.0
        outer = occ.addCylinder(-20, -10 - radius, middle, 40, 0, 0, radius)
        inner = occ.addCylinder(-20, -10 - radius, middle, 40, 0, 0, radius - 1)
        sheet, _ = occ.cut([(3, outer)], [(3, inner)])
        keep = occ.addBox(-20, -60, middle - 85, 40, 60, 170)
        sheet, _ = occ.intersect(sheet, [(3, keep)])
        holes = [(3, occ.addBox(-3, -40, z - 6, 6, 40, 12)) for z in (25.0, 75.0, 125.0)]
        occ.cut(sheet, holes)
        occ.synchronize()
        gmsh.write(str(OUT / "curved-panel-holes.step"))
    finally:
        gmsh.finalize()


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    compression()
    section()
    holding()
    insertion()
    panel()
    for path in sorted([*OUT.glob("*.dxf"), *OUT.glob("*.step")]):
        print(path.relative_to(ROOT))
