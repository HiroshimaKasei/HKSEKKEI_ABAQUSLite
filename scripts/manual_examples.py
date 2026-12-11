"""Write the fictional practice drawings used by the simulation manual.

The sections are invented for teaching; they are not client parts and carry no
measured dimensions. Run from the repository root:

    .venv\\Scripts\\python.exe scripts\\manual_examples.py

Output: ``examples/manual/*.dxf`` (millimetres, XY plane, Z = 0).
"""

from pathlib import Path

import ezdxf

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "examples" / "manual"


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


def holding():
    """Clip channel with two lips and a 1 mm flange above the opening."""
    doc = new_drawing()
    msp = doc.modelspace()
    channel = [
        (-4, 0), (4, 0), (4, 10), (1.2, 10), (0.3, 9.2), (0.3, 8.6), (0.8, 8.2), (0.8, 3),
        (-0.8, 3), (-0.8, 8.2), (-0.3, 8.6), (-0.3, 9.2), (-1.2, 10), (-4, 10),
    ]
    msp.add_lwpolyline(channel, close=True, dxfattribs={"layer": "SEAL"})
    polyline(msp, [(-0.5, 16), (-0.5, 10.6), (0.5, 10.6), (0.5, 16)], "PANEL")
    doc.saveas(OUT / "clip-channel-holding.dxf")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    compression()
    section()
    holding()
    for path in sorted(OUT.glob("*.dxf")):
        print(path.relative_to(ROOT))
