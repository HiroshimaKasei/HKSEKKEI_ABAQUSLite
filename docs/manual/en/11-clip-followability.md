# 11. 3D clip-mounted seal followability

[Manual contents](README.md) · Previous: [6. OTR followability](06-otr-followability.md) · Next: [12. STEP to Abaqus mesh](12-step-to-mesh.md)

**What it answers:** a straight seal is held by clips that go into holes in a body panel, for example a hood
front seal. When the clips are pulled into their holes, how does the seal deform, and does it lie against
the panel? The result is the **3D deformed shape** frame by frame, with stress and contact.

**How it is modelled:** the XY section is extruded straight along +Z. Steel clip plates (C3D8R) are tied to
one straight outside edge of the section, the **clip face**. The panel is a rigid surface from a **STEP or
STL** file. One implicit dynamic step moves the outer centre node of each clip to its hole.

| Item | What the application writes |
|---|---|
| Panel | Rigid R3D3 facets, cut out around the seal, fixed (ENCASTRE) |
| Clips | One C3D8R part, steel E = 206000 MPa, ν = 0.3, ρ = 7.65e-9 t/mm³ by default |
| Clip ↔ seal | `*Tie, adjust=yes` between the inner face of each clip and the clip face of the seal |
| Contact | General contact on all outside surfaces, hard normal contact, friction μ = 0.7 by default |
| Load | U1–U3 on the outer centre node of each clip, from 0 to (hole − start). Rotation is free |
| Seal ends | Free |
| Output | U, RF, S, LE and CSTRESS at equal time intervals, 50 frames by default |

**Practice files:** [`bulb-seal-section.dxf`](../../../examples/practice/bulb-seal-section.dxf) for the seal and
[`curved-panel-holes.step`](../../../examples/practice/curved-panel-holes.step) for the panel: a gently curved
1 mm sheet with three 12 × 6 mm holes, 50 mm apart. It already lies 10 mm in front of the seal, so you can
leave out the positioning.

## 11.1 Before you start

| You need | Details |
|---|---|
| Section drawing | One connected seal section. The **clip face** is a straight outside edge |
| Body panel | STEP (preferred) or STL, in millimetres, in any position |
| Clip layout | Pitch, or number of clips and distance from the ends |
| Material | A card for every region, **with density**, because the step is dynamic |

- **STEP** is better than STL: its **holes are found from the exact geometry**, as every inner boundary of a
  face up to 150 mm across. The two faces of a sheet are merged, so the hole centre is at half the
  thickness.
- **STL** gives holes only for an open sheet surface. For a closed solid no holes are found, and you click
  points instead.
- A horizontal outside edge of the section that crosses X = 0 is chosen as the clip face automatically.

## 11.2 Step by step

The workflow has five steps. All settings of this simulation are in **Mesh**, in five tabs. Work through the
tabs from left to right.

<a id="import"></a>
### Step 1: Import the seal section

1. On the Dashboard choose **3D clip-mounted seal followability** and click **New model**.
2. In **Import**, click **Import DXF / DWG** and choose the section. The panel comes later.

<a id="components"></a>
### Step 2: Set the role (Components)

Click the section and set **Engineering role** to **Weatherstrip seal**. Leave only one connected section.

<a id="materials"></a>
### Step 3: Assign materials (Materials)

Click each region and choose its card. The card needs a **density**. Cavities stay empty. The clips have
their own steel values in the Clips tab.

<a id="mesh-panel"></a>
### Step 4a: Panel (Mesh → Panel)

1. Click **Import panel…** and choose the STEP or STL file. The panel appears grey, and its holes appear as
   orange discs. The line under the button says how many holes were found.
2. Move or turn the panel only when it lies in an unsuitable position:

| Field | Meaning and how to choose it | Default |
|---|---|---|
| **Panel translation** | Moves the panel, in mm | 0, 0, 0 |
| **Panel rotation (X→Y→Z)** | Turns the panel about the centre of its bounding box | 0, 0, 0 |
| **Panel facet size for the analysis** | Element size of the rigid panel. Keep it near the lengthwise mesh size | 2 mm |
| **Panel crop margin around the seal** | How much of the panel around the seal is kept | 20 mm |

Practice panel: choose `curved-panel-holes.step`. Three holes, H1 to H3, are found.

![Panel imported with its holes](../images/en/k01-panel.jpg)

<a id="mesh-seal"></a>
### Step 4b: Seal position (Mesh → Seal)

1. Set the **Segment length (mm)** of the seal.
2. Set the **Initial standoff from the panel** and click **Place on panel**.
3. Click the panel where the middle of the seal belongs. The seal turns so that its clip face looks at the
   panel.
4. Use **Spin about the clip normal** (±15°, ±90°) to turn the seal along the panel edge.
5. Correct the position with **Seal translation** and **Seal rotation**.

| Field | Meaning and how to choose it | Default |
|---|---|---|
| **Segment length (mm)** | Length of the straight seal | 150 mm |
| **Initial standoff from the panel** | Free distance at the start. The seal must not touch the panel | 10 mm |
| **Seal translation**, **Seal rotation (X→Y→Z)** | Exact position. The seal turns about the middle of its clip face | 0, 0, 0 |

Practice panel: leave every value as it is.

![Seal placed on the panel](../images/en/k02-seal.jpg)

<a id="mesh-clips"></a>
### Step 4c: Clips and holes (Mesh → Clips)

First place the clips on the seal, in one of three ways:

- **By pitch**: type the **Clip pitch** and the **Distance from each end**, then click **Lay out at pitch**.
  The clips are centred on the seal. The number that fits is shown beside the button.
- **By number**: type the **Number of clips** and click **Space evenly**.
- **By hand**: click **Add by clicking the seal** and click on the seal, or click **Add clip** and type its
  position.

Then give every clip its hole:

- **Bind every clip to its nearest hole** pairs each clip with the hole nearest to the line straight out of
  it. Every hole is used once.
- **Pick hole on panel** in a clip row, then a click on an orange disc, binds that clip to the hole centre.
  The row then shows, for example, *Bound to hole H2 (12.00 × 6.00 mm)*.
- **Set every hole straight ahead** uses the first panel point in front of each clip. Use it when the panel
  has no holes.

An orange line runs from each clip to its target, and the row shows the travel. **Labels**, the eye button in the
picture, hides the lines and the orange discs; they come back while you pick a hole or add a clip on the seal
([1.5](01-getting-started.md#labels)). **Distance from the start**
and **Offset across the face** move one clip. The list scrolls by itself when there are many clips.

Practice panel: use a pitch of **50 mm**. Three clips fit, at 25, 75 and 125 mm. Then click **Bind every clip to
its nearest hole**. The two outer clips travel about 2 mm farther than the middle one, because the panel curves
away.

![Clips bound to holes](../images/en/k03-clips.jpg)

Open **Clip face and clip plates** to change these values:

| Field | Meaning and how to choose it | Default |
|---|---|---|
| **Section edge the clips are tied to** | The clip face. Choose another edge when the automatic one is wrong | Automatic |
| **Clip length**, **width**, **thickness** | Size of the steel plate. The width must fit on the clip face | 4 × 4 × 0.7 mm |
| **Clip Young's modulus**, **Poisson's ratio**, **density** | Steel values | 206000 MPa, 0.3, 7.65e-9 t/mm³ |

<a id="mesh-step"></a>
### Step 4d: Contact and step (Mesh → Contact, step)

| Field | Meaning and how to choose it | Default |
|---|---|---|
| **Friction coefficient μ** | Between the seal and the panel. Buttons for 0.3, 0.7 and 0.9 | 0.7 |
| **Step time** | Time to pull all clips in | 1 s |
| **Initial increment** | First time increment. Make it smaller when the run stops at once | 1e-4 |
| **Minimum increment** | The run stops when it needs less than this | 1e-13 |
| **Maximum increments** | Upper limit of increments | 100000 |
| **Output frames** | Number of saved shapes. More frames make a larger result file | 50 |

![Contact and step](../images/en/k04-step.jpg)

<a id="mesh-mesh"></a>
### Step 4e: Mesh (Mesh → Mesh)

| Field | Meaning and how to choose it | Default |
|---|---|---|
| **Profile mesh size** | Element size in the section | 1 mm |
| **Lengthwise mesh size** | Element length along the seal. Use at least 2 elements under each clip | 2 mm |

Click **Generate mesh** and check the clips and the panel cut-out in the viewport.

![Mesh with clips and panel](../images/en/k05-mesh.jpg)

<a id="results"></a>
### Step 5: Prepare and run (Results)

1. Click **Prepare input deck** and wait for **Input ready**.
2. Enter a **Run name** and the **Solver CPUs**.
3. Click **Submit Abaqus analysis**, or **Save model and run…** for a model without a file.

**Refresh result now** on the run page shows the latest saved shape while Abaqus runs.

## 11.3 Check before you run

- [ ] The seal does not touch the panel at the start.
- [ ] Every clip has a hole, and no two clips use the same one.
- [ ] The orange lines go to the correct holes and do not cross.
- [ ] The clip face is the side of the seal where the clips are mounted.
- [ ] The seal material has a density.
- [ ] The travel of the clips is similar, unless the panel is curved.

<a id="read"></a>
## 11.4 Read the results

The result opens in 3D. Step through the frames to see the seal pulled onto the panel. Switch between
displacement, U1–U3 and stress.

| What you see | What it means |
|---|---|
| The seal lies on the panel along its length | Good followability |
| The seal lifts between two clips | The pitch is too long, or the seal is too stiff for the curve |
| High stress beside a clip | The seal is pulled hard there. Real clips may come out |
| The bulb is squeezed flat | The panel is too near, or the wrong face looks at it |

**Clip travel (CSV)** gives the start point, the hole and the travel of every clip.

## 11.5 Messages and what to do

| Message or symptom | What to do |
|---|---|
| No panel surface yet | Import the panel in the Panel tab |
| No clip face found | Choose a straight outside edge in **Clip face and clip plates** |
| No holes found | Use the STEP file, or click points on the panel |
| No panel lies straight ahead of a clip | Turn the seal with **Spin about the clip normal**, or move it |
| A clip is wider than the clip face, or beyond the seal end | Reduce the clip width, or its distance from the start |
| The panel does not reach the seal | Increase the crop margin, or move the seal closer |
| The run stops at once | The seal overlaps the panel at the start. Increase the standoff |

## 11.6 Limits of this model

- The seal starts straight. A seal that is curved before clipping is not modelled.
- Clips are flat steel plates tied to the seal. The clip head and its snap force are not modelled. The hole
  edge acts only through contact with the rigid panel.
- Every opening up to 150 mm across is listed as a hole, not only clip holes.
- A completed run proves only that the solver finished. Check the mesh, the increment and the facet size,
  and compare with a test.
