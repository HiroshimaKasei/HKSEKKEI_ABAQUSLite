# 5. 3D Welt W/S followability

[Manual contents](README.md) · Previous: [4. Holding force](04-holding-force.md) · Next: [6. OTR followability](06-otr-followability.md)

**What it answers:** when a Welt weatherstrip is installed along a curved base, does the section keep
its shape, or does the bulb collapse or lean? The result is the **change in peak height** of the section
at each station along the length.

**How it is modelled:** the XY section is swept along −Z into a 3D solid of the length you set (sponge
and solid rubber C3D8RH bricks, metal C3D8, triangle fillers C3D6H). One geometrically nonlinear static
step drives the base along an arc-and-tangent guide path. The base nodes at Y = 0 are held in Y; the
starting face is held in Z; the rest of the section is free to deform. The exterior has frictionless
self-contact.

**Practice drawing:** [`examples/manual/bulb-seal-section.dxf`](../../../examples/manual/bulb-seal-section.dxf),
the bulb section without a door.

## 5.1 Prepare the drawing in CAD

- One connected seal section in the XY plane. No door or panel.
- Put the **drawing origin on the exposed, straight, horizontal base** at Y = 0. The origin can lie
  between two CAD vertices. The base line at Y = 0 is what the guide drives.
- Material splits can be drawn in CAD or made later with **Partition region**.

## 5.2 Walk-through

### Step 1: model, import, roles and materials

1. On the Dashboard choose **3D Welt W/S followability**, click **New model** and import the section.
2. In **Components**, set the section to **Weatherstrip seal**.
3. In **Materials**, assign a card to each region. Cavities stay empty. Each material is carried along
   the full length with shared nodes at the interfaces.

![Imported Welt section](../images/en/w01-imported.jpg)

The workflow has only Import, Components, Materials, Mesh and Results: supports and motion are part
of the formulation.

### Step 2: the guide path and mesh (Mesh)

| Field | Meaning |
|---|---|
| **Segment length (mm)** | Length of the swept seal (default 100 mm). |
| **Lengthwise mesh control** | **Maximum spacing (mm)** along the length, or a number of intervals. |
| **Bend radius (mm)** | Radius of the arc the base follows. |
| **Final tangent angle from +X (°)** | Direction of the straight part after the arc, measured from +X toward −Z. **90°** = no bend. Below 90° the seal bends toward +X (37.4° turns it by 52.6°); above 90° it bends toward −X. |
| **Global size (mm)**, local edge sizes | Mesh size of the XY section, as in 2D. Use the **2D** view to pick edges for local sizing. |

The arc uses length R × turn angle; make the segment long enough for the arc. The rest becomes a
straight tangent. The **Guide path on XZ** diagram and the blue line in the 3D view show the final
path.

![Path and mesh settings](../images/en/w02-path-settings.jpg)

Click **Generate mesh** and inspect the swept solid in **3D**.

![Swept 3D mesh](../images/en/w03-mesh-3d.jpg)

### Step 3: prepare and run

Save the model, open **Results**, **Prepare deck** and **Run Abaqus** (see
[7. Run and monitor](07-run-and-monitor.md)). 3D runs take much longer than 2D runs: start with a coarse
lengthwise spacing.

While Abaqus is running, open the run's diagnostics and click **Refresh result now** to see the latest
saved frame and the current peak-height change per station. Enable **Refresh automatically** and enter
an interval in whole minutes to refresh while the page is open.

## 5.3 Reading the result

- **Peak-height change per station (mm)**: for each station along the length, the highest deformed Y
  of that section minus its original highest Y. A crest that drops from 20 mm to 18 mm plots at −2 mm,
  even if a different node is now the highest. Move the frame slider to follow the installation.
- **von Mises** stress (MPa) on the deformed solid: each element shows its largest integration-point value.
- **Download station measurements (CSV)**: absolute peak `peak_y_mm`, section height, measured guide
  position and target for every frame.
- **Geometry to export**: **Deformed XY section at Z = 0 (DXF)** at true scale, or **Whole solid (STL)**.

Because the guide motion is prescribed, judge followability from the section's distortion and height
change against your acceptance criteria. Refine the profile mesh and the lengthwise spacing to check
that the result does not depend on the mesh.
