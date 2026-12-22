# 3. 2D compression (door closing load)

[Manual contents](README.md) · Previous: [2. Materials](02-materials.md) · Next: [14. 2D insertion force](14-insertion-force.md)

**What it answers:** the force needed to push a door, or another rigid panel, onto a weatherstrip section.
It also gives the deformed shape, the stress in the rubber and the contact pressure on the door.

**How it is modelled:** a 2D plane-stress section, 1 mm solver thickness, Abaqus/Standard implicit
dynamics with nonlinear geometry. The door is a rigid profile (R2D2 elements) that moves along a straight
line. The seal is held at the mesh nodes you select. Contact is hard in the normal direction with Coulomb
friction.

**Practice drawing:** [`bulb-seal-door.dxf`](../../../examples/practice/bulb-seal-door.dxf), a hollow sponge
bulb on a solid base with a door profile 2 mm above it. Download it here and follow the steps with it.

## 3.1 Before you start

| You need | Details |
|---|---|
| Section drawing | DXF or DWG with the seal **and** the door profile in their open position |
| Materials | One card in the material library for each rubber in the section. See [2. Materials](02-materials.md) |
| Closing stroke and direction | How far the door travels from the drawn position to the closed position |
| How the seal is held | Which part of the section is glued, clipped or carried |
| Friction | A measured coefficient, or the default 0.7 as a stated assumption |

Prepare the drawing in CAD:

- Draw the section in the **XY plane** at Z = 0, in mm if possible.
- Every seal region must be a **closed** contour. Split lines at every junction, so that neighbouring
  regions share end points. End points up to 0.02 mm apart are joined at import; you can change this limit
  in Settings → **Drawing import**.
- Draw the door, and the body if there is one, as an **open** chain of `LINE` and `ARC`. Put it on layer
  `PANEL` or `MOVING_PANEL`, so that its role is recognised. Do not use an open polyline: explode it.
- Supported curves are `LINE`, `ARC`, `CIRCLE`, closed `LWPOLYLINE` and `SPLINE`.
- Place the door where it is before it touches the seal. It must **not touch** the seal at the start.

## 3.2 Step by step

The steps are in the row over the work area. Work from left to right. **Next** at the top of the setup
panel opens the following step, and a green tick marks a finished one. The row above it always says what is
still missing.

<a id="import"></a>
### Step 1: Import the drawing

1. On the Dashboard choose **2D compression (single or multiple W/S)** and click **New model**.
2. In **Import**, click **Import DXF / DWG** and choose the drawing. There is no unit question: the unit
   written in the drawing is used and recorded.
3. Check the size of the section in the viewport. The scale bar is at the bottom right.

![Empty model at Import](../images/en/c01-new-model-import.jpg)

![Imported drawing](../images/en/c02-imported.jpg)

If the import is refused, the message names the curve that causes the problem. See
[9. Troubleshooting](09-troubleshooting.md). **Automatic drawing repairs** lists every end point that was
moved, with its distance.

<a id="components"></a>
### Step 2: Give every part a role (Components)

1. Open **Components** and click a part in the viewport or in the **Assembly tree**. Ctrl-click selects
   several parts.
2. Set **Engineering role**:

| Role | Give it to | Number |
|---|---|---|
| **Weatherstrip seal** | Every rubber section, with the metal inside it | 1 or more |
| **Door panel** | The rigid profile that moves | 1 or more |
| **Body panel** | A rigid profile that is seated before the door closes. Optional | 0 or more |

3. Remove what does not belong to the analysis. In the Assembly tree the red bin deletes a part. The amber
   **Disable** button beside it keeps the part in the model but leaves it out of the simulation.
4. To give two materials to one closed region, click **Partition this seal region** and draw the cut line.

![Roles assigned](../images/en/c03-components-roles.jpg)

> **Undo** and **Redo** are under **History** below the Assembly tree, in every step. Ctrl+Z and Ctrl+Y do
> the same. After deleting or disabling a part, generate the mesh again.

<a id="materials"></a>
### Step 3: Assign materials (Materials)

1. Click a region of the section.
2. Choose its card under **Assign from the material library**.
3. Repeat for every filled region. Leave cavities **empty**: an enclosed outline starts as an empty cavity.

In the practice drawing the bulb is `Sample sponge EPDM`, the base is `Sample dense EPDM`, and the enclosed
cavity stays empty.

![Materials assigned](../images/en/c04-materials.jpg)

<a id="mesh"></a>
### Step 4: Generate the mesh (Mesh)

| Field | Meaning and how to choose it | Default and limits |
|---|---|---|
| **Global size (mm)** | Element edge length in the rubber. Aim for 3 to 4 elements through the thinnest wall | 0.5 mm (0.01–10000) |
| **Door panel segment size** | Length of the rigid pieces along the door. Keep it near the global size | Global size |
| **Local edge** and **Edge size (mm)** | A smaller size on one edge, where contact or bending is concentrated | Global size |
| **Recombine triangles into quads** | Quadrilateral elements. Leave it on | On |
| **Resample section boundaries** | Evens out very fine nodes at small corners | Off |

1. Set the sizes and click **Generate mesh**.
2. Look at the mesh in the viewport, especially thin walls and the contact area.
3. Open **Mesh quality** when a warning triangle appears. A warning does not stop the analysis, but refine
   the mesh locally when the elements it names are in a contact or bending zone.

![Mesh settings](../images/en/c05-mesh-settings.jpg)

![Generated mesh](../images/en/c06-mesh-generated.jpg)

> Generating the mesh again clears the fixed nodes of the next step, because the nodes are new.

<a id="mounting"></a>
### Step 5: Hold the seal (Mounting)

The fixed nodes stand for the way the seal is held on the car: a glued base, a clip or a carrier.

1. Open **Mounting**. **Fixed-node box mode** is on.
2. Drag a rectangle over the seal nodes to hold. **Rectangle operation** chooses **Replace**, **Add** or
   **Subtract**. Shift-drag moves the view and the wheel zooms.
3. The selected nodes are marked, and the panel shows how many are saved.

![Fixed nodes on the base](../images/en/c07-mounting.jpg)

Only nodes inside the rectangle are held. Hold only what is really fixed: too many fixed nodes make the
seal stiffer and the force too high. With several seals, use **Add** for the second and later ones.

<a id="contact"></a>
### Step 6: Set friction (Contact)

| Field | Where it acts | Default and limits |
|---|---|---|
| **Door panel ↔ seal coefficient** | Between the door and the outside of the seal | 0.7 (0–5) |
| **Body panel ↔ seal coefficient** | Shown only when there is a body panel | 0.7 (0–5) |
| **Seal ↔ seal coefficient** | Where the bulb folds onto itself, or touches another seal | 0.7 (0–5) |

Friction changes the closing force. When you have no measured value, keep the default and write it in the
report.

![Contact settings](../images/en/c08-contact.jpg)

<a id="motion"></a>
### Step 7: Set the door motion (Motion)

| Field | Meaning and how to choose it | Default and limits |
|---|---|---|
| **Door panel stroke (mm)** | Travel from the drawn position. It includes the free gap before contact. 0 holds the door still | 10 mm (0–10000) |
| **Door panel direction angle (°)** | 0° = +X (right), 90° = +Y (up), −90° = down | −90° (−360–360) |
| **Step duration (s)** | Time for the whole stroke. Do not shorten it to save time: a fast door adds inertia to the force | 1 s |
| **Reporting width W (mm)** | Seal length that the displayed force stands for: F = (RF·d) × W / t | 100 mm |
| **Force reporting** | **Total reaction (N)** for the width W, or **Per mm of thickness (N/mm)** | Total |
| **Door-panel contact pressure output** | Saves the pressure on the door | On |

1. Type the values. The figure marks the dimension of the field you are in.
2. Click **Preview door panel motion** and watch the door move in the viewport.
3. Open **Assembled position check** if it reports something. **The path stops short of the seal** is a
   warning. A door that overlaps rubber at the start is an error: move the door in CAD.

For the practice drawing use a stroke of **5 mm** at **−90°**: 2 mm of free travel and 3 mm of compression.

![Motion settings](../images/en/c09-motion.jpg)

<a id="results"></a>
### Step 8: Prepare and run (Results)

1. Click **Prepare input deck**. **Input ready** appears when the Abaqus input file has been written.
2. Enter a **Run name** that says what is different in this run, for example `stroke 5 mm, mesh 0.3`.
3. Set **Solver CPUs**.
4. Click **Submit Abaqus analysis**. If the model has no file yet, the button is **Save model and run…**.
   Choose where to save the `.aqmodel`; the results go to the same folder.

![Prepare and run](../images/en/c10-prepare-and-run.jpg)

The same three actions are always in the row at the top: **Generate mesh**, **Prepare deck** and **Run
Abaqus** (Alt+Shift+M, D and R). [7. Run and monitor](07-run-and-monitor.md) explains the progress page.

## 3.3 Check before you run

- [ ] Every rubber region has the intended material, and the cavities are empty.
- [ ] The roles are right: seals, the moving door and the optional body.
- [ ] The mesh has 3 to 4 elements through the thinnest wall, and warnings were reviewed.
- [ ] The fixed nodes match the real mounting.
- [ ] The door starts clear of the seal and moves in the right direction in the preview.
- [ ] The stroke ends at the design position.
- [ ] The reporting width is the length you want to report.

<a id="read"></a>
## 3.4 Read the results

![Result screen (manufactured test data)](../images/en/c11-results.jpg)

| Where | What it shows | How to use it |
|---|---|---|
| **Force–displacement** | Reaction of the door along its closing direction against its travel | The force at the design stroke is the closing load. A sudden drop means that the bulb buckled |
| **Door contact pressure** | Pressure on the door in kPa against the distance along the door profile | Compare the peak and the contact width with your sealing target |
| **von Mises** stress | Stress on the deformed section, in MPa | Look for concentration at corners and at material borders |
| **Displacement** | Movement of each node | Check that the bulb folds the way you expect |

1. Move the **frame slider** to the design stroke. The curve marks that point and shows its values.
2. Look at the deformed shape first. A force from a wrong shape has no meaning.
3. Export with **Export load CSV** or **Download graphs and deformation (ZIP)**. See
   [8. Read and export results](08-results-and-exports.md).

Report the force with its basis, for example *42 N per 100 mm at 5 mm stroke, plane stress, t = 1 mm,
μ = 0.7*. Repeat with a finer mesh and with a longer step duration. When the force changes by more than you
can accept, refine again.

If the run stopped early, **Open partial results** on the run page shows everything up to that stroke.

## 3.5 Variations

**Several seals in one section.** Give each strip the role **Weatherstrip seal** and hold every strip in
Mounting. On the results page **Panel reaction** shows one panel at a time.

**A body panel that is seated first.** Give the profile the role **Body panel**. The analysis then has two
steps, **Body seating** and **Closing**, and Motion shows one row of fields for each. The body stays in its
seated position while the door closes. A body stroke of 0 mm keeps it still.

**A change of stroke, friction or material value.** The mesh and the fixed nodes stay valid. Prepare the
deck again and run. A change of geometry, role or mesh size needs a new mesh and new fixed nodes.

**Comparing designs.** Click **Duplicate setup** and change one thing in the copy.

## 3.6 Messages and what to do

| Message or symptom | What to do |
|---|---|
| *Regions have no material* | Assign a material in Materials, or leave the region empty if it is a cavity |
| No door panel is assigned | Give the moving profile the role **Door panel** |
| Fixed nodes are required | Select them in Mounting. They must be selected again after every new mesh |
| The door overlaps the rubber at the start | Move the door away from the seal in CAD and import again |
| The path stops short of the seal | Increase the stroke, or check the direction angle |
| The run stops before the full stroke | Open the partial result. Refine the mesh where elements collapse, check the material curve at large strain, or reduce the stroke |
| The force is zero until late in the stroke | This is the free gap. The travel counts from the drawn position |

## 3.7 Limits of this model

- Plane stress with 1 mm thickness is not the same as a long constrained seal. Compare with a test before
  you use absolute numbers.
- The door is rigid, and the seal does not vary along its length.
- Air trapped in the bulb is not modelled.
- A completed run shows only that the solver finished. It does not prove accuracy.
