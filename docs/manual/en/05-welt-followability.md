# 5. 3D Welt W/S followability

[Manual contents](README.md) · Previous: [4. 2D holding force](04-holding-force.md) · Next: [6. OTR followability](06-otr-followability.md)

**What it answers:** when a Welt weatherstrip is laid along a curved base, does the section keep its shape,
or does the bulb collapse or lean? The main result is the **change in peak height** of the section at every
position along the length.

**How it is modelled:** the XY section is swept along −Z into a 3D solid of the length you set. Rubber uses
C3D8RH bricks, metal C3D8, and triangles become C3D6H. One geometrically nonlinear static step moves the
base along a guide made of an arc and a straight tangent. The base nodes at Y = 0 are held in Y, and the
starting face is held in Z. The rest of the section is free. The outside has frictionless contact with
itself.

**Practice drawing:** [`bulb-seal-section.dxf`](../../../examples/practice/bulb-seal-section.dxf), the bulb
section without a door.

## 5.1 Before you start

| You need | Details |
|---|---|
| Section drawing | One connected seal section, without door or panel |
| Bend radius | The radius of the body flange at the tightest corner, measured at the base of the seal |
| Bend angle | The direction of the straight part after the bend |
| Materials | A card for every region, with the metal carrier if there is one |

Prepare the drawing in CAD:

- Put the **drawing origin on the exposed, straight, horizontal base**, so that the base line is at Y = 0.
  The base line is what follows the guide. The origin may lie between two corners.
- Draw one connected section. Split it at material borders, or use **Partition this seal region** later.

## 5.2 Step by step

The workflow has five steps only. The supports, the contact and the motion belong to this simulation and
need no settings.

<a id="import"></a>
### Step 1: Import the section

1. On the Dashboard choose **3D Welt W/S followability** and click **New model**.
2. In **Import**, click **Import DXF / DWG** and choose the section.
3. Switch the viewport to **3D** to see the swept seal and the blue guide path.

![Imported Welt section](../images/en/w01-imported.jpg)

<a id="components"></a>
### Step 2: Set the role (Components)

Click the section and set **Engineering role** to **Weatherstrip seal**. Leave only one connected section.

<a id="materials"></a>
### Step 3: Assign materials (Materials)

Click each region and choose its card under **Assign from the material library**. Cavities stay empty. Each
material runs along the whole length.

<a id="mesh-path"></a>
### Step 4a: Bend direction and guide (Mesh → Guide shape)

| Field | Meaning and how to choose it | Default and limits |
|---|---|---|
| **Bend direction** | The side to which the free end bends: **Left (−X)**, **Right (+X)**, **Up (+Y)** or **Down (−Y)** | Right |
| **Segment length (mm)** | Length of the seal in the model. It must be longer than the arc: radius × bend angle | 100 mm |
| **Bend radius** | Radius of the guide at the base of the seal | 50 mm |
| **Final tangent angle from …** | α, the direction of the straight part after the bend, measured from the chosen side toward −Z. **90°** = no bend | 40° (0–90) |

The bend angle is **θ = 90° − α**. At 40° the seal turns by 50°. With a radius of 50 mm the arc is
50 × 0.873 = 43.6 mm long, so a 100 mm segment has 56 mm of straight seal after it.

| Direction | What the base does | Section on the inside of the bend |
|---|---|---|
| Left, Right | It stays flat in the plane Y = 0. The line through the origin follows the guide; the rest of the base can slide in that plane | The −X or +X side |
| Up | Its whole width follows a floor that curves up | The top of the seal, which is compressed |
| Down | Its whole width follows a floor that curves down | The base; the top is stretched |

The figure shows the bend at true proportions: from above for left and right, from the side for up and down.
θ is also drawn in the 3D view, between the straight seal and the end of the guide.

1. Click the bend direction, then type the radius and the angle. The figure and the blue path follow at once.
2. For **Up**, use a radius clearly larger than the height of the seal. The top has only the radius minus the
   height to bend around.

![Bend to the right, seen from above](../images/en/w02-path-settings.jpg)

![Bend up, seen from the side](../images/en/w04-bend-up.jpg)

> Models made before the direction could be chosen keep their bend. An angle above 90° then meant a bend
> to −X; it opens as **Left** with the matching angle (140° becomes 40°).

<a id="mesh-mesh"></a>
### Step 4b: Generate the mesh (Mesh → Mesh)

| Field | Meaning and how to choose it | Default and limits |
|---|---|---|
| **Profile mesh size** | Element size in the XY section. Use at least 2 elements through a thin wall | 1 mm (0.01–10000) |
| **Lengthwise mesh control** | A **Maximum spacing (mm)**, or a number of intervals | Maximum spacing |
| **Lengthwise mesh size** | Element length along the seal. In the bend, use no more than 3 times the profile size | 1 mm |
| **Local edge** and **Edge size (mm)** | A smaller size on one edge. Switch the viewport to **2D** to click the edge | Profile size |

1. Set the mesh sizes and click **Generate mesh**.
2. Turn the model in **3D** and look at the thin walls. The mesh is straight; the bend is made by the analysis.

![Mesh settings](../images/en/w05-mesh-settings.jpg)

![Swept 3D mesh](../images/en/w03-mesh-3d.jpg)

> A 3D run takes much longer than a 2D run. Start with a profile size of 1.5 mm and a lengthwise size of
> 3 mm to check the setup, then refine.

<a id="results"></a>
### Step 5: Prepare and run (Results)

1. Click **Prepare input deck** and wait for **Input ready**.
2. Enter a **Run name** and the **Solver CPUs**. More CPUs help in 3D.
3. Click **Submit Abaqus analysis**, or **Save model and run…** for a model without a file.

While Abaqus runs, open the run page and click **Refresh result now** to see the latest saved frame. Tick
**Refresh automatically** and enter minutes to repeat it. The picture shows both halves of the seal; see
[5.4](#read).

## 5.3 Check before you run

- [ ] The base line of the section is at Y = 0 and is straight.
- [ ] The guide in the viewport bends to the correct side, and θ is the angle you want.
- [ ] The segment is longer than the arc, with some straight seal after it.
- [ ] Every region has a material, and the cavities are empty.
- [ ] The mesh is fine enough in the bend.

<a id="read"></a>
## 5.4 Read the results

- **Peak height change (mm)**: for every position along the length, the highest point of the
  deformed section minus its original highest point. A crest that drops from 20 mm to 18 mm shows −2 mm, even
  if another point is now the highest. For a bend up or down the height is measured at right angles to the
  bent base, so the bend itself does not count as a change.
- The page repeats the direction, θ, the radius and the angle, and draws θ on the deformed seal.
- **von Mises** stress in MPa on the deformed solid.
- **Mirrored half** (above the picture, on by default): the simulation solves half of the seal, and its start
  section lies in the symmetry plane (XY plane, Z = 0). The picture shows both halves as one unit. The second
  half is a mirror image for the display only: it has the same colours, and a point picked on it gives the
  value of the simulated half. Curves, CSV and exports do not change. Results of early versions without this
  symmetry condition start with it off, because their halves may not join.
- Mesh edges that would hide the colours are left out until you zoom in.
- **Labels**, the eye button in the picture, hides the guide line, the angle and the texts over the parts. The parts, the colours and
  the colour legend stay ([1.5](01-getting-started.md#labels)). It works in the setup too.

![A bend up, shown as one whole unit (manufactured test data)](../images/en/w06-result-mirrored.jpg)

| What you see | What it means |
|---|---|
| Near zero along the whole length | The section keeps its height |
| Negative in the bend, zero elsewhere | The bulb sinks in the bend. Compare the largest value with your limit |
| Positive in a bend up | The top of the seal is squeezed lengthwise and swells. In a bend down it is stretched and drops |
| Negative after the bend as well | The seal twists or leans. Look at the 3D shape from the end |
| A jump between neighbouring stations | The bulb has buckled, or the lengthwise mesh is too coarse |

1. Move the frame slider from the start to the end and watch the crest in the bend.
2. Read the largest height change and its position.
3. **Download station measurements (CSV)** gives the peak height, the section height and the guide position
   for every frame.
4. **Export deformed geometry** gives the deformed XY section at Z = 0 (DXF) at true scale, or the whole
   solid (STL). For the STL of the whole unit, tick **Include mirrored half across XY (Z = 0)**.

Report the value with the radius, the angle, the segment length and the mesh sizes.

## 5.5 Messages and what to do

| Message or symptom | What to do |
|---|---|
| *Use one connected seal profile for Welt followability* | Delete or disable the other parts, or connect the section in CAD |
| *Check the profile origin and path dimensions* | Move the drawing so that the straight base is at Y = 0 |
| *This bend needs at least … mm of extrusion* | Increase the segment length, or use a smaller turn |
| The seal bends to the wrong side | Choose another **Bend direction** under **Mesh → Guide shape**. The drawing does not need to be turned |
| The run stops in the bend | Open the partial result. Refine the lengthwise mesh in small steps, or check the material in compression |

## 5.6 Limits of this model

- The base follows the guide exactly. The model does not show whether the seal lifts off the flange.
- The guide has one bend, in one plane: XZ for left and right, YZ for up and down. A corner that turns both ways
  needs two models.
- In a bend up or down the base cannot lift or tilt across its width.
- The metal carrier is solid. Slots or a lanced carrier are not modelled.
- The motion is prescribed. Judge the shape and the height, not a force.
