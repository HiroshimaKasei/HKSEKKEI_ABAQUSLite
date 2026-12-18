# 3. 2D compression (door closing load)

[Manual contents](README.md) · Previous: [2. Materials](02-materials.md) · Next: [4. Holding force](04-holding-force.md)

**What it answers:** the force needed to push a door (or other rigid panel) onto a weatherstrip
section, the deformed shape, stress in the rubber and the contact pressure on the door.

**How it is modelled:** a 2D plane-stress section, 1 mm solver thickness, Abaqus/Standard implicit
dynamics with nonlinear geometry. The door is a rigid profile (R2D2 elements) moved along a straight
line you specify. The seal is held at the mesh nodes you select. Contact is hard in the normal direction
with Coulomb friction.

**Practice drawing:** [`examples/manual/bulb-seal-door.dxf`](../../../examples/manual/bulb-seal-door.dxf), a hollow
sponge bulb on a solid base with a door profile 2 mm above it.

## 3.1 Prepare the drawing in CAD

- Draw the section in the **XY plane** at Z = 0, in mm if possible.
- Every seal region must be a **closed** contour. Split lines at every junction so neighbouring
  regions share end points exactly.
- Draw the door (and body, if used) as an **open** chain of `LINE` and `ARC` entities. Put it on layer
  `PANEL` or `MOVING_PANEL` to help role detection. Do not use an open polyline: explode it.
- Supported entities: `LINE`, `ARC`, `CIRCLE`, closed `LWPOLYLINE` and `SPLINE`. Explode blocks.
- Place the door where it is at the start of the closing motion, **not touching** the seal.

## 3.2 Walk-through

### Step 1: create the model and import

1. On the Dashboard choose **2D compression (single or multiple W/S)** and click **New model**.
2. In **Import**, choose the DXF or DWG file. No unit dialog appears: the drawing's own unit header is
   used and recorded.

![Empty model at Import](../images/en/c01-new-model-import.jpg)

The section appears in the viewport. The bottom-right counter shows the number of regions and edges.
If the import is refused, the message names the problem curve; see [9. Troubleshooting](09-troubleshooting.md).

![Imported drawing](../images/en/c02-imported.jpg)

### Step 2: give each component a role (Components)

1. Open **Components**. Click a component in the viewport or the **Assembly tree** (Ctrl-click to
   select several, or drag a box).
2. In Properties, set **Engineering role**:
   - **Weatherstrip seal** for each rubber section;
   - **Door panel** for the moving rigid profile;
   - **Body panel** for an optional rigid profile that is seated before the door closes.
3. Optionally rename components with the pencil icon. Renaming never forces a new mesh.
4. Delete parts you do not need with the red bin beside the eye icon. There is no confirmation;
   **Undo** under **History** brings a part back. Generate the mesh again afterwards.
5. To leave a part out of the simulation but keep it in the model, click the amber **Disable** button
   after the red bin. The part turns grey and is marked **Disabled**. It is not meshed, not checked and
   not written to the Abaqus input; its role and materials are kept. Click the button again to use it.

![Roles assigned](../images/en/c03-components-roles.jpg)

### Step 3: assign materials (Materials)

1. Open **Materials**. Select each filled region and choose its card under **Assign from the material
   library**.
2. In the practice drawing: the bulb is `Sample sponge EPDM`, the base `Sample dense EPDM`, and the
   enclosed cavity stays **empty**.

![Materials assigned](../images/en/c04-materials.jpg)

### Step 4: mesh (Mesh)

1. Open **Mesh**. Set **Global size (mm)**. New models start at 0.5 mm. Use roughly 3–4 elements
   through the thinnest wall.
2. Optional: pick an edge in **Local edge** and give it a smaller **Edge size** where contact or bending
   is concentrated. **Door panel segment size** sets the length of the rigid door segments.
3. Leave **Recombine triangles into quads** on. Turn on **Resample section boundaries** if very fine
   nodes cluster around tight corners.
4. Click **Generate mesh** (in the quick-action bar or the pane).

![Mesh settings](../images/en/c05-mesh-settings.jpg)

When the mesh is ready the stage shows the element counts. A **warning triangle** on Mesh means some
elements have poor corner angles: zoom in, check thin areas and contact zones, and refine locally if
needed. A warning does not block the analysis.

![Generated mesh](../images/en/c06-mesh-generated.jpg)

### Step 5: hold the seal (Mounting)

The fixed nodes represent how the seal is held on the vehicle (glued base, clip, carrier).

1. Open **Mounting** and tick **Fixed-node box mode**.
2. Drag a rectangle over the seal nodes to hold. **Rectangle operation** chooses **Replace**, **Add** or
   **Subtract**. Shift + drag pans; the wheel zooms.
3. The selected nodes are highlighted and the count is saved automatically (`35 saved` in the example).

![Fixed nodes on the base](../images/en/c07-mounting.jpg)

Only the nodes inside the rectangle are held, never a whole CAD edge. Hold only what is really fixed:
holding too much stiffens the seal and raises the force.

### Step 6: friction (Contact)

Contact is hard in the normal direction. Set three independent Coulomb coefficients (0–5, default 0.7):
**Door panel ↔ seal**, **Body panel ↔ seal** (only with a body) and **Seal ↔ seal** (self-contact when
the bulb folds).

![Contact settings](../images/en/c08-contact.jpg)

### Step 7: door motion and reporting (Motion)

1. **Door panel stroke (mm)**: how far the door travels. A stroke of 0 holds the panel.
2. **Door panel direction angle (°)**: 0° = +X, 90° = +Y, −90° = straight down. New models use 10 mm at −90°.
3. **Step duration (s)**: 1 s by default. Because the solver uses implicit dynamics, keep the motion slow
   enough to be quasi-static; do not shorten it to save time.
4. **Preview door panel motion** animates the door along its path (display only).
5. Check the assessment below: initial placement, clearance to the seal, and whether contact is
   predicted along the path. **The path stops short of the seal** is a warning, not an error; a door that
   **intersects** rubber at the start is an error you must fix in CAD.
6. **Analysis settings**: **Reporting width W (mm)** (default 100 mm) scales the displayed force to a
   represented length of seal: F = (RF·d) × W / t. Choose **per mm** if you prefer N/mm. The solver
   thickness t stays 1 mm.

In the practice model, set the stroke to **5 mm** at **−90°**.

![Motion settings and preview arrow](../images/en/c09-motion.jpg)

### Step 8: prepare, save and run (Results)

1. Open **Results**. Click **Prepare input deck** (or **Prepare deck** in the quick-action bar). When
   **Input ready** appears, **Inspect input deck** shows the `.inp` file.
2. Enter a **Run name** and the **Solver CPUs**.
3. Click **Run Abaqus**. If the model has never been saved, **Save model and run…** asks for the
   `.aqmodel` file name first; results are saved in the same folder.

![Prepare and run](../images/en/c10-prepare-and-run.jpg)

Follow the run in [7. Run and monitor](07-run-and-monitor.md), then read it with
[8. Read and export results](08-results-and-exports.md).

## 3.3 What to check before you run

- [ ] Every seal region has the intended material; cavities are empty.
- [ ] Roles are correct: seals, one door, optional body.
- [ ] The mesh has no errors; warnings reviewed.
- [ ] The fixed nodes match the real mounting.
- [ ] The door starts clear of the seal and moves in the right direction (preview it).
- [ ] The stroke compresses the seal to the design position, not further.
- [ ] Reporting width W matches the length you want to report (for example 100 mm).

## 3.4 Variations

### Multiple weatherstrips in one section

Give each separate weatherstrip the **Weatherstrip seal** role and each rigid profile its **Door panel**
or **Body panel** role. In **Mounting**, select the fixed nodes of the first strip, switch
**Rectangle operation** to **Add**, and select the nodes of each other strip. In Results, choose one
panel at a time in **Panel reaction**: each W/S panel has its own curve (no summed curve is offered).

### Body seating, then door closing (two steps)

Add a profile with the **Body panel** role. The step sequence becomes **Body seating → Closing**
automatically. In **Motion** set the body stroke, angle and duration, then the door's. The body stays at
its seated position while the door closes, and the seal state carries over. In Results, the curve
selector shows each step separately. Set the body stroke to 0 mm to keep the body stationary.

### Changing travel, friction or material values

Edit the value; the mesh and fixed nodes are reused. Click **Prepare deck** again and run. Changing the
geometry, roles, region fill or mesh sizes needs a new mesh and a new fixed-node selection; the
application tells you when.

## 3.5 Reading the result

- **Panel response (force–displacement)**: the door's reference-point reaction projected on the
  closing direction, against door travel. The caption states the direction and unit, for example
  *Door panel reaction along closing direction (N)*. The values of the current point are written on the
  chart.
- **Door contact pressure**: CPRESS on the door profile in **kPa** against distance along the profile in mm.
- **Fields**: displacement and von Mises stress on the deformed section.

![Result screen (manufactured test data)](../images/en/c11-results.jpg)

Report the closing force with its basis: for example *42 N per 100 mm at 5 mm stroke, plane stress,
t = 1 mm*. Check sensitivity by repeating with a finer mesh and a longer step duration.
