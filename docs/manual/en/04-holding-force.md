# 4. 2D holding force (insertion and withdrawal)

[Manual contents](README.md) · Previous: [14. 2D insertion force](14-insertion-force.md) · Next: [5. Welt followability](05-welt-followability.md)

**What it answers:** how strongly a seal grips a flange or panel. The panel is pushed into the seal
(**Insertion**) and then pulled out again (**Withdrawal**). The **peak measured holding force** is the
largest resistance during the withdrawal. The peak insertion force is reported as well.

**When to use it:** for the retention of a clip channel, a trim edge or a flange seal. When you only need
the force to push the panel in, use [14. 2D insertion force](14-insertion-force.md): it needs no walls and
runs one step instead of two.

**How it is modelled:** 2D plane stress, Abaqus/Standard implicit dynamics with nonlinear geometry, two
steps. Two **retaining walls**, which are fixed rigid lines, lie across the seal opening with a gap for the
panel. The nodes you select hold the seal during Insertion only. They are released for Withdrawal, so that
only the walls and contact hold the seal back. Metal inserts stay bonded inside the rubber.

**Practice drawing:** [`clip-channel-holding.dxf`](../../../examples/practice/clip-channel-holding.dxf), a
channel with two lips and a 1 mm flange above the opening. If the run stops at about 2 mm because the square end
of the flange catches on the lips, use [`clip-channel-insertion.dxf`](../../../examples/practice/clip-channel-insertion.dxf) with the mesh
sizes of [14. Step 4](14-insertion-force.md#mesh). Its insertion was run in Abaqus; its withdrawal was not.

## 4.1 Before you start

| You need | Details |
|---|---|
| Section drawing | DXF or DWG with the seal and the panel, the panel just **outside** the opening |
| Position of the retaining walls | The surfaces that stop the seal when the panel is pulled, for example the edges of the hole the clip sits behind. Draw them in the application, not in CAD |
| Materials | A card for the rubber, and one for the metal insert if there is one |
| Strokes | Insertion depth, and how far the panel is pulled back |
| Friction | A measured coefficient if possible. The holding force depends strongly on it |

Prepare the drawing in CAD:

- The seal and any metal insert are **closed** contours. The insert is drawn inside the rubber.
- The panel is an **open** chain of `LINE` and `ARC` on layer `PANEL`, not touching the seal.
- Do not draw the retaining walls.

## 4.2 Step by step

<a id="import"></a>
### Step 1: Import the drawing

1. On the Dashboard choose **2D holding force** and click **New model**.
2. In **Import**, click **Import DXF / DWG** and choose the drawing.
3. Check that the tag beside the model name says **2D holding force · Insertion → withdrawal**.

<a id="components"></a>
### Step 2: Set roles and draw the walls (Components)

1. Click the seal and set **Engineering role** to **Weatherstrip seal**.
2. Click the flange and set it to **Insertion panel**.
3. Click **Draw two walls**.
4. Click the **start** and the **end** of wall 1, then the start and the end of wall 2. Click, do not drag.
   The green line in the panel says which point comes next. **Undo last point** takes back one click.
5. Check the preview, then click **Apply retaining walls**. Until you apply, nothing is saved.

![Walls drawn (preview)](../images/en/h01-retaining-walls-preview.jpg)

Place the walls **across the opening, one on each side of the panel**. They must not cross the rubber, the
panel or each other. In the practice drawing they lie just above the channel: from (−5, 10.3) to
(−0.9, 10.3), and from (0.9, 10.3) to (5, 10.3).

For exact positions open **Adjust exact coordinates (optional)** and type the values in mm. Click **Apply
retaining walls** again afterwards.

![Walls applied](../images/en/h02-retaining-walls-applied.jpg)

| Wall position | Effect on the result |
|---|---|
| Too close to the panel | The seal cannot bend, and the holding force is too high |
| Too far from the panel | The seal slips out between the walls, and the force is too low |
| Not touching the seal at the start | The seal first moves until it meets the wall. The curve starts with a flat part |

<a id="materials"></a>
### Step 3: Assign materials (Materials)

Click each region and choose its card under **Assign from the material library**. Give every insert a metal
card. In the practice drawing the channel is `Sample solid rubber`.

<a id="mesh"></a>
### Step 4: Generate the mesh (Mesh)

| Field | Meaning and how to choose it | Default and limits |
|---|---|---|
| **Global size (mm)** | Element edge length. Use at least 3 elements across the thinnest lip | 0.5 mm (0.01–10000) |
| **Door panel segment size** | Length of the rigid pieces along the panel | Global size |
| **Local edge** and **Edge size (mm)** | A smaller size on the lip edges that touch the panel | Global size |
| **Recombine triangles into quads** | Leave it on | On |

Click **Generate mesh** and zoom in on the lips.

<a id="mounting"></a>
### Step 5: Hold the seal during insertion (Mounting)

The panel is titled **Insertion-only restraint**. Drag a rectangle over the seal nodes that are held while
the panel is pushed in, usually the base of the channel.

![Insertion-only restraint](../images/en/h03-insertion-restraint.jpg)

These nodes are released when the withdrawal starts. If the real seal is glued and cannot move, put the
walls where the glue holds it.

<a id="contact"></a>
### Step 6: Set friction (Contact)

| Field | Where it acts | Default and limits |
|---|---|---|
| **Door panel ↔ seal coefficient** | Between the insertion panel and the lips | 0.7 (0–5) |
| **Wall–weatherstrip friction** | Between the two walls and the seal | 0.7 (0–5) |
| **Seal ↔ seal coefficient** | Where the lips touch each other or the channel | 0.7 (0–5) |

<a id="motion"></a>
### Step 7: Set insertion and withdrawal (Motion)

The switch at the top must show **Insertion → withdrawal**. **Insertion only** turns the model into the
insertion-force simulation.

| Field | Meaning and how to choose it | Default and limits |
|---|---|---|
| **Insertion stroke** | Travel from the drawn position to the installed position | 12 mm (more than 0) |
| **Insertion direction** | 0° = +X (right), 90° = +Y (up), −90° = down | 0° (−360–360) |
| **Insertion duration** | Time for the insertion | 1 s |
| **Withdrawal stroke** | How far the panel is pulled back, opposite to the insertion | 12 mm (more than 0) |
| **Withdrawal duration** | Time for the withdrawal | 1 s |
| **Panel transverse motion** | **Free**: the panel may move sideways, as when it is held by hand. **Guided**: it stays on its line | Free |
| **Reporting width W (mm)** | Seal length that the displayed force stands for | 100 mm |
| **Force reporting** | **Total reaction (N)** for the width W, or **N/mm** | Total |

1. Type the values and click **Preview insertion**.
2. The end position is the insertion stroke minus the withdrawal stroke. To read the holding force the
   withdrawal must pass the lips; the panel does not have to leave the seal completely.

For the practice drawing use **−90°** with **6 mm** in and **6 mm** out.

![Holding motion](../images/en/h04-motion.jpg)

The application checks the whole path against both walls. On a **guided** path a collision stops the
preparation. With **free** transverse motion it is a warning, because contact decides the real sideways
movement.

<a id="results"></a>
### Step 8: Prepare and run (Results)

1. Click **Prepare input deck** and wait for **Input ready**.
2. Enter a **Run name** and the **Solver CPUs**.
3. Click **Submit Abaqus analysis**, or **Save model and run…** for a model without a file.

The progress page lists **Insertion** and **Withdrawal** separately.

## 4.3 Check before you run

- [ ] The tag says **2D holding force**, and the panel says that both walls are saved.
- [ ] The walls hold the seal where the real part holds it, and the panel path is free.
- [ ] The insertion-only nodes are the ones held during assembly.
- [ ] The insertion stroke reaches the installed position.
- [ ] The withdrawal stroke is long enough to pass the lips.
- [ ] The mesh has at least 3 elements across the lips.

<a id="read"></a>
## 4.4 Read the results

- The result opens on **Withdrawal**. Choose **Insertion** in the step list to see the first step.
- **Peak measured holding force** is the largest resistance during withdrawal, with the travel where it
  happened. The value at the end, when the panel is out, is **not** the holding force.
- **Peak insertion force** is the largest resistance during insertion.

| Part of the withdrawal curve | What happens |
|---|---|
| Steep rise from zero | The lips stick to the panel and bend with it |
| Peak | The lips turn over, or the panel starts to slide. This is the holding force |
| Level after the peak | The panel slides out. This part is mainly friction |
| Zero | The panel has left the lips |

1. Go to the frame of the peak. Check whether the lips turn over or only slide: this shows what to change
   in the design.
2. Check that the seal rests against both walls.
3. Export with **Export load CSV** or **Download graphs and deformation (ZIP)**.

Report the value with the width, the friction, the transverse motion and the wall gap. The **result
multiplier** and **Reverse Y** only change the display.

## 4.5 Messages and what to do

| Message or symptom | What to do |
|---|---|
| *Holding force needs one weatherstrip, one insertion panel and two straight retaining walls…* | Check the roles, draw both walls and apply them |
| A retaining wall crosses the rubber or the panel | Draw it again beside the opening, or type the coordinates |
| The insertion or withdrawal path touches a wall | Widen the gap, or change the direction or stroke |
| The withdrawal force is nearly zero | The insertion stroke is too short to pass the lips, or friction is very low |
| The seal flies out during withdrawal | The walls are too far apart |
| The run stops at the start of Withdrawal | The seal is released there and moves until it meets the walls. Place the walls closer to the seal surface |

## 4.6 Limits of this model

- The holding force is the largest recorded sample, not an interpolated maximum. The time increment is
  limited to 1/1000 of the step, which helps convergence but does not prove accuracy. The force is stored at the
  same spacing. Runs prepared before 22 December 2026 stored it only at the frames (every 2% of a 1 s step), so
  their peaks can be too low.
- The panel is rigid and does not rotate, and the section does not vary along its length.
- Compare several mesh sizes and a test before you report a value.
