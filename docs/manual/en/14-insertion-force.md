# 14. 2D insertion force (insertion only)

[Manual contents](README.md) · Previous: [3. 2D compression](03-compression.md) · Next: [4. 2D holding force](04-holding-force.md)

**What it answers:** the force needed to push a panel or a flange into a seal. The simulation pushes the
panel in, stops there and reports the **peak insertion force**. The panel is **not** pulled out again.

**When to use it:** for assembly effort, or to compare lip shapes and coatings. When you also need the force
that keeps the panel in the seal, use [4. 2D holding force](04-holding-force.md). Both are the same model:
one button in **Motion** changes one into the other.

**How it is modelled:** a 2D plane-stress section, 1 mm solver thickness, Abaqus/Standard implicit dynamics
with nonlinear geometry and **one step, Insertion**. The nodes you select hold the seal for the whole run.
The panel is a rigid profile that moves in a straight line. Metal inserts stay bonded inside the rubber.

**Practice drawing:** [`clip-channel-insertion.dxf`](../../../examples/practice/clip-channel-insertion.dxf), a
channel with two lips and a 1 mm flange above the opening. The end of the flange is round (radius 0.5 mm).

| | Insertion force | Holding force |
|---|---|---|
| Steps | Insertion | Insertion → Withdrawal |
| Result | Peak insertion force | Peak insertion force **and** peak holding force |
| What holds the seal | The selected nodes, for the whole run | The selected nodes during insertion, then the two walls |
| Retaining walls | Not needed. You may draw up to two | Two are required |

## 14.1 Before you start

| You need | Details |
|---|---|
| Section drawing | DXF or DWG with the seal and the panel, the panel just **outside** the opening |
| Materials | A card for the rubber, and one for the metal insert if there is one |
| Insertion stroke and direction | Travel from the drawn position to the installed position |
| How the seal is held | The surface that rests on the part while the panel is pushed in |
| Friction | Friction controls this result more than any other input. Use a measured value when you can |

Prepare the drawing in CAD:

- The seal and any metal insert are **closed** contours. The insert is drawn inside the rubber.
- The panel is an **open** chain of `LINE` and `ARC` on layer `PANEL`. Draw its real thickness and its tip
  shape: a chamfer or a radius at the tip changes the force.
- Leave a small gap between the panel tip and the lips. They must not touch at the start.

## 14.2 Step by step

<a id="import"></a>
### Step 1: Import the drawing

1. On the Dashboard choose **2D insertion force** and click **New model**.
2. In **Import**, click **Import DXF / DWG** and choose the drawing.
3. Check that the tag beside the model name says **2D insertion force · Insertion only**.

<a id="components"></a>
### Step 2: Give every part a role (Components)

1. Click the seal and set **Engineering role** to **Weatherstrip seal**.
2. Click the flange and set it to **Insertion panel**.
3. Delete or disable everything else. The simulation needs exactly one seal and one insertion panel.

![Roles for an insertion model](../images/en/i01-components.jpg)

**Fixed walls (optional).** You do not need walls. Open **Fixed walls (optional)** only when the real part
has faces beside the opening that support the seal while it is pushed. Click **Draw two walls**, click the
start and end of each wall, and click **Apply retaining walls**. The walls never move.

<a id="materials"></a>
### Step 3: Assign materials (Materials)

1. Click the rubber region and choose its card under **Assign from the material library**.
2. Click the insert region, if there is one, and choose a metal card. An insert without a material is an
   empty hole, and the channel will open too easily.

In the practice drawing the channel is `Sample solid rubber`.

<a id="mesh"></a>
### Step 4: Generate the mesh (Mesh)

| Field | Meaning and how to choose it | Default and limits |
|---|---|---|
| **Global size (mm)** | Element edge length. The lips decide: use at least 3 elements across the thinnest lip | 0.5 mm (0.01–10000) |
| **Door panel segment size** | Length of the rigid pieces along the panel. Keep it small enough to follow the tip | Global size |
| **Local edge** and **Edge size (mm)** | A smaller size on the lip edges that touch the panel | Global size |
| **Recombine triangles into quads** | Leave it on | On |

Click **Generate mesh** and zoom in on the lips. This is where the force comes from.

For the practice drawing use a **Global size** of **0.3 mm** and a **Door panel segment size** of **0.05 mm**.
Then choose the lip edges in **Local edge** (`Edge 4`, `5`, `6`, `10`, `11` and `12`) and set **Edge size** to
**0.1 mm** for each.

<a id="mounting"></a>
### Step 5: Hold the seal (Mounting)

The panel is titled **Seal nodes held during insertion**.

1. Drag a rectangle over the seal nodes that rest on the part while the panel is pushed in. For a channel
   this is usually the outside of the base.
2. Check the number of saved nodes in the panel.

![Nodes held during insertion](../images/en/i02-mounting.jpg)

These nodes stay fixed for the whole run. Do not include the lips or the side walls that must bend open:
holding them raises the force. When you generate a new mesh, select the nodes again.

<a id="contact"></a>
### Step 6: Set friction (Contact)

| Field | Where it acts | Default and limits |
|---|---|---|
| **Door panel ↔ seal coefficient** | Between the insertion panel and the lips. It has the largest effect on the force | 0.7 (0–5) |
| **Wall–weatherstrip friction** | Shown only when walls are drawn | 0.7 (0–5) |
| **Seal ↔ seal coefficient** | Where the lips touch each other or the channel | 0.7 (0–5) |

A coated or wet lip can be far below 0.7. Run two values, for example 0.3 and 0.7, to see how much of the
force is friction.

<a id="motion"></a>
### Step 7: Set the insertion (Motion)

The switch at the top chooses what is simulated:

- **Insertion only**: this simulation.
- **Insertion → withdrawal**: the holding-force simulation. The mesh, the fixed nodes and the materials are
  kept, and the withdrawal fields appear. Two retaining walls are then required.

| Field | Meaning and how to choose it | Default and limits |
|---|---|---|
| **Insertion stroke** | Travel from the drawn position to the installed position. It includes the free gap | 12 mm (more than 0) |
| **Insertion direction** | 0° = +X (right), 90° = +Y (up), −90° = down | 0° (−360–360) |
| **Insertion duration** | Time for the whole stroke. Do not shorten it to save time | 1 s |
| **Panel transverse motion** | **Free**: the panel may move sideways, as when it is held by hand. **Guided**: it stays on its line, as in a machine | Free |
| **Reporting width W (mm)** | Seal length that the displayed force stands for | 100 mm |
| **Force reporting** | **Total reaction (N)** for the width W, or **N/mm** | Total |

1. Type the values and click **Preview insertion**.
2. The panel must end at its installed position without passing through the base of the channel.

For the practice drawing use a stroke of **6 mm** and a direction of **−90°**.

![Insertion settings](../images/en/i03-motion.jpg)

<a id="results"></a>
### Step 8: Prepare and run (Results)

1. Click **Prepare input deck** and wait for **Input ready**.
2. Enter a **Run name**, for example `insertion 6 mm, mu 0.7`, and the **Solver CPUs**.
3. Click **Submit Abaqus analysis**, or **Save model and run…** for a model without a file.

The progress page shows one step, **Insertion**, and how far the panel has travelled.

> **What to expect with the practice drawing.** Abaqus 2026 completed the 6 mm in two minutes on one CPU
> (22 December 2026). There is no force up to 1.5 mm. It then rises to about 49 N per 100 mm at 2.14 mm, drops
> suddenly when the lips let go of the tip, and stays at about 2.5 N while the panel slides. The rubber is
> invented, so these numbers only show the form of the curve.

## 14.3 Check before you run

- [ ] The tag beside the model name says **2D insertion force**.
- [ ] There is exactly one seal and one insertion panel.
- [ ] The metal insert has a metal material.
- [ ] The lips have at least 3 elements across.
- [ ] The fixed nodes are only where the seal rests on the part.
- [ ] The preview ends at the installed position, and the direction is right.
- [ ] The friction value is measured, or written in the report as an assumption.

<a id="read"></a>
## 14.4 Read the results

- **Peak insertion force** is above the curve, with the insertion depth where it happened. It is the largest
  recorded resistance against the push. Resistance is positive.
- **Force–displacement** shows the force against the insertion depth. Read it together with the shape:

| Part of the curve | What happens |
|---|---|
| Flat at zero | The panel moves through the free gap |
| Rising | The tip pushes the lips open |
| Peak | The lips are bent the most, usually as the tip passes the narrowest point |
| Level after the peak | The panel slides between the lips. This part is mainly friction |
| A second rise near the end | The tip touches the base of the channel. Reduce the stroke if that is not intended |

**When the force drops suddenly after the peak**, the lips have let go of the tip. The force is stored at every
0.1% of the stroke, so the peak is not lost. The pictures are stored less often, 51 for a duration of 1 s: the
nearest frame can lie just before or after the peak. Runs prepared before 22 December 2026 stored the force only
at the frames. Their peak can be too low; prepare the deck again and run again when it matters.

1. Step through the frames and find the frame of the peak. Check which lip or corner causes it.
2. Look at the stress at the root of the lips.
3. Export the curve with **Export load CSV**. Choose **Original ordered samples** for a sharp peak: an even
   spacing of 1.0 mm can step over it.

Report for example *peak insertion force 38 N per 100 mm at 4.1 mm, μ = 0.7, free transverse motion*. These
numbers only show the form; they are not results.

When the run stopped early, the shown peak is only the maximum **up to that depth**. It is not the peak of a
completed insertion.

## 14.5 Messages and what to do

| Message or symptom | What to do |
|---|---|
| *Insertion force needs one weatherstrip and one insertion panel…* | Check the roles in Components, disable extra parts, and use a stroke above 0 |
| A panel or wall initially penetrates the material | Move the panel out of the seal in CAD |
| The panel moves in the wrong direction | Change **Insertion direction**. −90° is down and 0° is to the right |
| The whole seal moves with the panel | No nodes, or too few, are held in Mounting |
| The run stops when the tip meets the lips | Refine the lips, add the real tip radius to the panel, or check the material at large strain. The practice flange with a square end and a coarser mesh stopped at 2.15 mm |
| The force rises steeply at the end | The tip has reached the base. Reduce the stroke |

## 14.6 Limits of this model

- One section is analysed. A panel that goes in at an angle along its length needs less force at one time
  than this model shows.
- The panel is rigid and does not rotate.
- The peak is the largest recorded sample, not an interpolated maximum. Compare two mesh sizes.
- Three Abaqus runs of this simulation type are recorded, and two of them reached the full stroke. No comparison
  of mesh sizes or with a test is recorded. Check your first results against a test.
