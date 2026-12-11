# 4. 2D holding force (insertion and withdrawal)

[Manual contents](README.md) · Previous: [3. 2D compression](03-compression.md) · Next: [5. Welt followability](05-welt-followability.md)

**What it answers:** how strongly a seal grips a flange or panel. The panel is pushed into the seal
(**Insertion**), then pulled back out (**Withdrawal**). The **peak measured holding force** is the
largest withdrawal reaction.

**How it is modelled:** 2D plane stress, Abaqus/Standard implicit dynamics with nonlinear geometry,
two steps. Two **retaining walls** (fixed rigid lines) lie across the seal opening, one each side of
the panel's path. During Insertion, the nodes you select are held (**insertion-only restraint**); during
Withdrawal they are released, so only the walls and contact hold the seal back as the panel is pulled out. Metal inserts stay bonded inside the rubber.

**Practice drawing:** [`examples/manual/clip-channel-holding.dxf`](../../../examples/manual/clip-channel-holding.dxf),
a clip channel with two lips and a 1 mm flange above the opening.

## 4.1 Prepare the drawing in CAD

- The seal and any metal insert are closed regions (the insert is an enclosed outline you assign a
  metal card to).
- The insertion panel (flange) is an **open** chain of `LINE`/`ARC` on layer `PANEL`, placed just
  **outside** the seal opening, not touching it.
- Do not draw the retaining walls in CAD: you draw them in the application.

## 4.2 Walk-through

### Step 1: model, import, roles and materials

1. On the Dashboard choose **2D holding force** and **New model**, then import the drawing.
2. In **Components**, set the seal to **Weatherstrip seal** and the flange to **Insertion panel**.
3. In **Materials**, assign the rubber card to the seal region, and a metal card to any insert region.
   In the practice drawing the channel is `Sample solid rubber`.

### Step 2: draw the retaining walls (Components)

The walls represent the surfaces that hold the seal back when the panel is pulled out, for example the
edges of the opening the clip sits behind. Draw them **across the seal opening, one each side of the
panel**, with a gap for the panel, as in the **How to draw: four clicks, then Apply** example in the pane. In the practice
drawing that is just above the channel top: from (−5, 10.3) to (−0.9, 10.3) and from (0.9, 10.3) to (5, 10.3).

1. In **Components → Retaining walls**, click **Draw two walls**.
2. Click the **start** and **end** of wall 1 (clicks 1 and 2), then of wall 2 (clicks 3 and 4). Click;
   do not drag. The prompt says which point comes next; **Undo last point** removes one click.
3. Check the preview: two separate walls with an opening between them for the panel. They must not cross
   the rubber, the panel or each other.
4. Click **Apply retaining walls**. Until you apply, the walls are only a preview.

![Walls drawn (preview)](../images/en/h01-retaining-walls-preview.jpg)

For exact positions, expand **Adjust exact coordinates (optional)** and type the start and end
coordinates in mm (a horizontal wall has the same start and end Y). Apply again after editing.

![Walls applied](../images/en/h02-retaining-walls-applied.jpg)

Applying a wall edit creates a new revision and requires a new mesh.

### Step 3: mesh and insertion-only restraint (Mesh, Mounting)

1. Generate the mesh. Use a fine enough size to resolve the lips (several elements across each lip).
2. In **Mounting** (titled **Insertion-only restraint**), tick **Fixed-node box mode** and drag a box over
   the seal nodes that should be held during insertion, typically the base of the clip.

![Insertion-only restraint](../images/en/h03-insertion-restraint.jpg)

These nodes are released for Withdrawal. If they are not released in the real part either (for example
the base is glued), model that with the walls instead.

### Step 4: contact

Three independent coefficients (0–5, default 0.7): panel ↔ seal (labelled **Door panel ↔ seal coefficient**), **Wall–weatherstrip friction** and **Seal ↔ seal coefficient**.

### Step 5: insertion and withdrawal (Motion)

| Field | Meaning |
|---|---|
| **Insertion stroke** (mm) and **Insertion direction** (°) | How far and in which direction the panel is pushed in. −90° is straight down. |
| **Step duration** (s) | Insertion time, 1 s by default. |
| **Withdrawal stroke** (mm) and **Withdrawal duration** (s) | How far the panel is pulled back, opposite to insertion. The end position is insertion stroke − withdrawal stroke. |
| **Panel transverse motion** | **Free**: the panel cannot rotate but may move sideways (matches a hand-held panel). **Guided**: sideways motion is blocked. |

New models start at 12 mm in each direction and 1 s per step. Change them to suit the drawing: in the
practice model, 6 mm in and 6 mm out.

![Holding motion](../images/en/h04-motion.jpg)

The application checks the whole insertion and withdrawal path against both walls. A collision on a
**guided** path blocks preparation; with **free** transverse motion, a possible collision is a warning
because the real sideways movement depends on contact.

### Step 6: prepare and run

Prepare the deck and run as for compression ([7. Run and monitor](07-run-and-monitor.md)). The step
progress shows **Insertion** and **Withdrawal** separately.

## 4.3 Reading the result

- The result opens on **Withdrawal**. Use the step selector to view the Insertion curve too.
- **Peak measured holding force** is the maximum signed withdrawal reaction among the recorded samples,
  with the withdrawal displacement where it occurred. The fully withdrawn end point is **not** the
  holding force.
- The basis is shown with it: N-mm-s-tonne, 1 mm solver thickness, and the reporting width (100 mm by
  default) or N/mm.
- The **result multiplier** scales the displayed value; **Reverse Y** only flips the plot.

## 4.4 Checks and limits

- [ ] The walls hold the seal where the real part is held, and they do not touch the panel path.
- [ ] The insertion-only nodes are what is held during assembly.
- [ ] The insertion stroke reaches the installed position.
- [ ] Mesh warnings on the lips were reviewed.

The holding force depends on friction and on how many samples are recorded: the peak is the largest
recorded sample, not an interpolated maximum. Recent decks cap the time increment at 1/1000 of the
step duration to help convergence; this does not guarantee a converged or accurate force. Compare
several mesh sizes before reporting a value.
