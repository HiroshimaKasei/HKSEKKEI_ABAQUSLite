# 6. 3D OTR W/S followability

[Manual contents](README.md) · Previous: [5. Welt followability](05-welt-followability.md) · Next: [11. Clip followability](11-clip-followability.md)

**What it answers:** an OTR weatherstrip is taped to a floor next to a wall. When it is laid along a curved
baseline, does the bulb stay up and stay against the wall? The main result is the **change in peak height**
at every position along the length. The gap to the wall is measured as well.

**How it is modelled:** the XY section is swept into a 3D solid. A rigid **floor** and a separate rigid
**wall** form an L-shaped channel. A straight outside edge of the section, the **bonded mounting edge**,
stands for the tape: its nodes are moved. Two geometrically nonlinear static steps run one after the other:

1. **Seating**: the floor and the bonded area stay fixed. The wall moves from a retracted position to its
   real position and pushes the seal.
2. **Followability**: the floor and the wall stay fixed. The bonded area is laid along the arc and the
   straight tangent. Seal beyond the supported length hangs free.

The starting face stays at Z = 0 in both steps; its free nodes can move in X and Y.

**Practice drawing:** [`bulb-seal-section.dxf`](../../../examples/practice/bulb-seal-section.dxf). Its flat
base crosses X = 0 at Y = 0, so it is chosen as the bonded edge without a click.

> The OTR.dwg example in the illustrated internal manual is a **2D compression** case, not this 3D model.

## 6.1 Before you start

| You need | Details |
|---|---|
| Section drawing | One connected seal section, without panels |
| Baseline | Bend radius, end direction and the length that is really bonded |
| Panel section | Floor tilt, wall angle, distance from the seal to the wall, wall length and floor width |
| Bonded edge | Which edge of the section carries the tape |
| Materials | A card for every region |

Prepare the drawing in CAD:

- The **drawing origin is the installation datum**. Put it on or near the taped edge.
- The taped edge must be a **straight outside edge**. The automatic choice is the nearest horizontal outside
  edge that crosses X = 0.

## 6.2 Step by step

The workflow has five steps. All settings of this simulation are in **Mesh**, in five tabs. The figure in
each tab marks the dimension of the field you are in, and the 3D view follows while you type. Enter saves
the value and Escape restores the old one.

<a id="import"></a>
### Step 1: Import the section

1. On the Dashboard choose **3D OTR W/S followability** and click **New model**.
2. In **Import**, click **Import DXF / DWG** and choose the section.

![Imported OTR section](../images/en/o01-imported.jpg)

<a id="components"></a>
### Step 2: Set the role (Components)

Click the section and set **Engineering role** to **Weatherstrip seal**. Leave only one connected section.

<a id="materials"></a>
### Step 3: Assign materials (Materials)

Click each region and choose its card under **Assign from the material library**. Cavities stay empty.

<a id="mesh-path"></a>
### Step 4a: Baseline (Mesh → Baseline)

| Field | Meaning and how to choose it | Default |
|---|---|---|
| **Segment length (mm)** | Length of the straight seal before it is laid | 100 mm |
| **Baseline bend radius** | Radius of the curve in the YZ side view, at the datum | 30 mm |
| **Baseline tangent angle from −Y toward +Z** | Direction after the bend. 90° = straight | 40° |
| **Supported baseline length** | Length that is bonded, measured along the curve. The seal beyond it hangs free | 80 mm |

The supported length cannot be longer than the segment. Make it cover the bend and some straight seal.

![Baseline settings](../images/en/o02-path-settings.jpg)

<a id="mesh-wall"></a>
### Step 4b: Floor and wall (Mesh → Floor and wall)

| Field | Meaning and how to choose it | Default |
|---|---|---|
| **Base tilt about +Z** | Tilt of the floor in the XY view. The seal turns with it | 10° |
| **Wall toe offset along the floor** | Distance from the origin to the foot of the wall. Positive is toward +X | 10 mm |
| **Inside wall angle** | Angle inside the channel, between floor and wall. 90° = square | 110° |
| **Wall length** | From the foot to the tip | 20 mm |
| **Floor width** | Usable width of the floor | 30 mm |

A smaller toe offset pushes the wall harder into the seal. Measure these values in the body section at the
seal position.

![Floor and wall](../images/en/o04-wall.jpg)

<a id="mesh-seat"></a>
### Step 4c: Wall motion (Mesh → Wall motion)

The wall must start clear of the seal, because parts may not overlap at the start of a contact analysis.

| Field | Meaning and how to choose it | Default |
|---|---|---|
| **Wall starting distance** | **Find clearance automatically** looks for the shortest clear start. **Enter a distance** lets you set it | Automatic |
| **Wall starting angle from downward** | Direction in which the wall is moved away: 0° = −Y, 90° = +X | 45° |
| **Wall position in preview** | Shows the start or the end of the Seating step in the viewport | Start |

Example: +30° and 2 mm put the wall 1 mm toward +X and 1.732 mm down from its real position.

![Wall motion](../images/en/o05-seat.jpg)

<a id="mesh-bond"></a>
### Step 4d: Bonded edge (Mesh → Bond)

**Bonded mounting edge** is the edge with the tape. Leave **Auto** when the taped edge is horizontal and
crosses X = 0. Choose the edge from the list otherwise; the viewport shows it.

![Bonded edge](../images/en/o06-bond.jpg)

<a id="mesh-mesh"></a>
### Step 4e: Mesh (Mesh → Mesh)

| Field | Meaning and how to choose it | Default |
|---|---|---|
| **Profile mesh size** | Element size in the XY section. Use at least 2 elements through a thin wall | 1 mm |
| **Lengthwise mesh control** and **size** | Element length along the seal. In the bend, use no more than 3 times the profile size | 1 mm |
| **Local edge** and **Edge size (mm)** | A smaller size on one edge. Switch the viewport to **2D** to click the edge | Profile size |

1. Click **Generate mesh**. A message appears when the wall still touches the seal at its start, or when the
   seal goes through the floor.
2. Check in **3D** that the marked bonded nodes are where the tape is.
3. **Download undeformed 3D weatherstrip surface (DXF)** gives the swept surface for a check in CAD.

Changing a dimension in any tab needs a new mesh and a new deck.

![OTR 3D mesh](../images/en/o03-mesh-3d.jpg)

<a id="results"></a>
### Step 5: Prepare and run (Results)

1. Click **Prepare input deck** and wait for **Input ready**.
2. Enter a **Run name** and the **Solver CPUs**.
3. Click **Submit Abaqus analysis**, or **Save model and run…** for a model without a file.

The run page lists **Seating** and **Followability**. **Refresh result now** shows the latest saved frame
while Abaqus runs, with both halves of the seal; see [6.4](#read).

## 6.3 Check before you run

- [ ] The taped edge is correct, and its nodes are marked.
- [ ] The baseline bends to the correct side.
- [ ] The wall at the end of Seating is where it is on the car (**Wall position in preview**).
- [ ] The supported length covers the bend.
- [ ] Every region has a material.
- [ ] The profile mesh has at least 2 elements through thin walls.

<a id="read"></a>
## 6.4 Read the results

- **Peak height change (mm)**: 0 is the original height, and a negative value means that the
  crest dropped. Height is measured at a right angle to the floor. On the free part it is measured from the
  straight extension of the guide.
- The step list switches between **Seating** and **Followability**.
- **Mirrored half** (above the picture, on by default): the simulation solves half of the seal, and its start
  section lies in the symmetry plane (XY plane, Z = 0). The picture shows both halves as one unit. The second
  half is a mirror image for the display only: it has the same colours, and a point picked on it gives the
  value of the simulated half. Curves, CSV and exports do not change. Results of early versions without this
  symmetry condition start with it off, because their halves may not join.
- Mesh edges that would hide the colours are left out until you zoom in.
- **Labels**, the eye button in the picture, hides the guide line and the texts over the parts. The parts, the colours and
  the colour legend stay ([1.5](01-getting-started.md#labels)). It works in the setup too.

| What you see | What it means |
|---|---|
| A change already in Seating | The wall squeezes the bulb. Check the toe offset and the wall angle |
| Negative in the bend during Followability | The bulb sinks in the bend |
| The crest leans away from the wall | The seal does not stay seated. Check the wall gap in the CSV |
| A large change beyond the supported length | The free end. It is not supported there |

1. Look at the last frame of Seating first, then move through Followability.
2. **Download station measurements (CSV)** gives the peak above the floor and the gap to the wall for every frame.
3. **Export deformed geometry** gives the deformed 3D surface (DXF) or the XY section at Z = 0, at true
   scale and in assembly coordinates.

Report the value with the radius, the angle, the supported length, the wall data and the mesh sizes.

## 6.5 Messages and what to do

| Message or symptom | What to do |
|---|---|
| *Assign one connected weatherstrip section for OTR followability* | Delete or disable the other parts |
| *Check the OTR mounting edge and panel geometry* | Choose the bonded edge in the Bond tab, and check the floor width and wall offset |
| The starting wall intersects the seal | Use **Find clearance automatically**, increase the distance, or change the starting angle |
| The seal goes through the floor | Choose the lowest straight edge as the bonded edge, or change the tilt |
| The run stops in Seating | The wall squeezes the seal too much. Check the toe offset; refine the bulb |
| The run stops in Followability | Refine the lengthwise mesh in the bend, or check the material in compression |

## 6.6 Limits of this model

- The bond is continuous. Lift between separate clips or tape pieces, and the force on the tape, are not
  modelled.
- The contact with the floor and the wall has no friction.
- The baseline is one arc and one straight line in one plane.
- Compare with a measured, installed section before you rely on the numbers.
