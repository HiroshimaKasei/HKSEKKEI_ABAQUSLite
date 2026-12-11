# 6. 3D OTR W/S followability

[Manual contents](README.md) · Previous: [5. Welt followability](05-welt-followability.md) · Next: [7. Run and monitor](07-run-and-monitor.md)

**What it answers:** an OTR weatherstrip is bonded (taped or clipped) to a floor next to a wall. When it
is laid along a curved baseline, does the bulb stay up and stay seated against the wall? The result is
the **change in peak height** at each station, plus the wall gap and contact.

**How it is modelled:** the XY section is swept into a 3D solid. A rigid **floor** and a separate rigid
**wall** form an L-shaped panel. A straight exterior edge of the section, the **bonded mounting edge**,
stands in for the tape: its nodes are driven. Two geometrically nonlinear static steps:

1. **Seating**: the floor and bonded footprint stay fixed; the wall moves from its starting position to
   its seated position with frictionless contact.
2. **Followability**: floor and wall stay fixed; the bonded footprint is laid along the arc and tangent.
   Seal beyond the supported length overhangs freely.

The starting XY face stays at Z = 0 in both steps; its unbonded nodes move freely in X and Y.

> The illustrated internal manual's OTR.dwg example is a **2D compression** case, not this 3D model.

**Practice drawing:** [`examples/manual/bulb-seal-section.dxf`](../../../examples/manual/bulb-seal-section.dxf).
Its flat base crosses X = 0 at Y = 0, so it is picked automatically as the bonded edge.

## 6.1 Prepare the drawing in CAD

- One connected seal section in the XY plane; it may contain several material regions.
- The **drawing origin is the installation datum**. Put it on or near the mounting land.
- The mounting land must be a **straight exterior edge**. The automatic choice is the nearest horizontal
  exterior edge crossing X = 0.

## 6.2 Walk-through

### Step 1: model, import, roles and materials

1. On the Dashboard choose **3D OTR W/S followability**, click **New model** and import the section.
2. Set the section to **Weatherstrip seal** in **Components**.
3. Assign materials to every region in **Materials**.

![Imported OTR section](../images/en/o01-imported.jpg)

### Step 2: panel, baseline and mounting (Import or Mesh → OTR panel and baseline)

The diagrams in Properties show each dimension. Typing a value updates the 3D view immediately;
Enter or leaving the field saves it; Escape restores the saved value.

| Field | Meaning | New-model value |
|---|---|---|
| **Segment length** | Length of the straight seal | 100 mm |
| **Supported baseline length** | Length of the bonded part along the curve; seal beyond it overhangs freely | 80 mm |
| **Baseline bend radius** | Radius of the curve in the YZ side view | 30 mm |
| **Baseline tangent angle from −Y toward +Z** | Direction after the arc; 90° = straight | 40° |
| **Base tilt about +Z** | Tilt of the floor in the XY end view | 10° |
| **Floor width** | Usable floor width | 30 mm |
| **Wall toe offset along the floor** | Signed distance from the origin to the wall toe | 10 mm |
| **Inside wall angle** | Angle inside the channel between floor and wall | 110° |
| **Wall length** | Toe to tip | 20 mm |
| **Bonded mounting edge** | Edge that represents the tape; **Auto** picks the nearest horizontal land across the datum | Auto |

![OTR panel and baseline settings](../images/en/o02-path-settings.jpg)

The seal rotates about the origin so the bonded edge lies on the tilted floor, keeping its height above
it.

**Wall starting distance.** Choose **Find clearance automatically** to let the application find a clear
start along your **starting angle**, or **Enter a distance**. The angle is measured from straight down
(−Y) toward +X. Example: +30° and 2 mm put the wall 1 mm toward +X and 1.732 mm down from its seated
position. **Wall position in preview** switches the 3D view between the start and the end of Step 1.

Changing any of these dimensions needs a new mesh and a new deck.

### Step 3: mesh and check

Click **Generate mesh**. The mesh step flags a starting wall that still intersects the seal, or a seal
that penetrates the floor. Inspect the result in **3D**: the bonded footprint nodes are highlighted.

![OTR 3D mesh](../images/en/o03-mesh-3d.jpg)

**Download undeformed 3D weatherstrip surface (DXF)** in Mesh exports the swept surface for a CAD check.

### Step 4: prepare and run

As for Welt: save, **Prepare deck**, **Run Abaqus**. During the run, **Refresh result now** in
diagnostics shows the latest frame and the current height changes.

## 6.3 Reading the result

- **Peak-height change per station (mm)**: zero is the original height; negative means the crest dropped.
  Height is measured normal to the floor at the displayed stage. On the free overhang, the reference
  continues along the guide tangent.
- The step selector shows **Seating** and **Followability** frames.
- **Station CSV**: the absolute peak above the final floor and the projected wall gap on the supported
  length, for every frame.
- **Export deformed geometry**: the 3D weatherstrip surface (DXF), or its XY cross-section at Z = 0, in
  assembly coordinates at true scale.

The continuous bonded footprint approximates discrete clips: it cannot show lift between clips or clip
forces. Refine the section and lengthwise mesh to check sensitivity, and correlate with a measured
installed section before relying on the numbers.
