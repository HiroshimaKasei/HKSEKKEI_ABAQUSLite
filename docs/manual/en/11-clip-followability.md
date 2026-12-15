# 11. 3D clip-mounted seal followability

[Manual contents](README.md) · Previous: [10. Reference](10-reference.md)

**What it answers:** a straight seal is held by clips that snap into holes in a body panel (for example
a hood front seal). When the clips are pulled into their holes, how does the seal deform, and does it
lie against the panel? The result is the **3D deformed shape** frame by frame, with stress and contact.

**How it is modelled:** the XY section is extruded straight along +Z. Steel clip plates (C3D8R) are
tied to one straight exterior edge of the section, the **clip face**. The panel is a rigid surface
imported from **STL or STEP**. One implicit dynamic step (Abaqus/Standard `*Dynamic`, nlgeom) moves
each clip's outer centre node to its hole.

| Item | What the application writes |
|---|---|
| Panel | Rigid R3D3 facets cropped around the seal, reference point fixed (ENCASTRE) |
| Clips | One C3D8R part, steel E = 206000 MPa, ν = 0.3, ρ = 7.65e-9 t/mm³ by default |
| Clip ↔ seal | `*Tie, adjust=yes` between each clip's inner face and the seal's clip face |
| Contact | General contact over all exterior surfaces, hard normal contact, Coulomb friction μ = 0.7 by default |
| Load | U1–U3 on each clip's outer centre node, ramped from 0 to (hole − start); rotation is free |
| Seal ends | Free |
| Output | U, RF, S, LE, CSTRESS at equal time intervals (50 frames by default) |

## 11.1 Prepare the inputs

- **Section drawing (DXF/DWG):** one connected seal section in the XY plane. The **clip face** must be
  a straight exterior edge. If a horizontal exterior edge crosses X = 0 it is chosen automatically;
  otherwise choose it in the list.
- **Panel (STEP preferred, or STL):** the body panel in millimetres in any coordinate system. STEP is
  triangulated, and its **holes are found from the exact geometry**: every inner boundary of a panel
  face up to 150 mm across. The two faces of a sheet are merged, so the hole centre lies at
  mid-thickness. For STL (binary or ASCII), holes are found only on an open sheet surface, as free-edge
  loops; a closed solid STL gives no holes, and you click points instead. Large panels are cropped
  around the seal and coarsened to the panel facet size before meshing. The original file is kept
  unchanged.
- **Material:** the seal material needs a **density** because the step is dynamic.

## 11.2 Walk-through

1. On the Dashboard choose **3D clip-mounted seal followability** and click **New model**. Import the
   section, set it to **Weatherstrip seal** in **Components** and assign a material with density.
2. Open **Mesh**. Enter the **Segment length** and **Lengthwise mesh size**.
3. **1. Panel surface:** click **Import panel…** and choose the STEP or STL file. The panel appears grey
   in the 3D view, its holes as orange discs, and the panel line reports how many holes were found. Use **Panel translation** and **Panel rotation (X→Y→Z)** only if the file must be
   moved; the panel turns about its bounding-box centre.
4. **2. Seal position:** set the **Initial standoff** (10 mm by default), click **Place on panel**, then
   click the panel where the middle of the seal should sit. The seal turns so its clips face the panel
   from the side you clicked, keeping its length direction as close as possible to before. Use
   **Spin about the clip normal** (±15°, ±90°) to align the seal with the panel edge, then fine-tune
   with **Seal translation** and **Seal rotation**. The seal turns about the middle of its clip face.
5. **3. Clip face and clip plates:** check the clip face and the plate size and steel properties.
6. **4. Clips and holes:** lay the clips out in one of three ways:
   - **By pitch:** enter the **Clip pitch** and **Distance from each end**, then click **Lay out at
     pitch**. As many clips as fit are placed at that pitch, centred on the seal; the count is shown
     before you click.
   - **By count:** enter the **Number of clips** and click **Space evenly**.
   - **By clicking:** click **Add by clicking the seal**, then click on the seal.

   Each clip row shows its pitch from the previous clip; edit **Distance from the start** to adjust
   one clip. Then bind each clip to the panel:
   - **Bind every clip to its nearest hole** pairs each clip with the hole closest to the line
     straight out of it, each hole used once. **Nearest hole** does it for one clip.
   - **Pick hole on panel**, then click a hole in the 3D view. Clicking the orange disc, or the panel
     right beside it, binds the clip to the **hole centre**. The row then reads, for example,
     *Bound to hole H2 (12.00 × 6.00 mm)*. Clicking elsewhere on the panel uses that point. The pick
     ignores the seal, so you can click through it.
   - **Straight ahead** sets the target to the first panel point along the clip's outward normal.
     **Set every hole straight ahead** does this for all clips.

   An orange line runs from each clip to its target and the travel is shown. Targets are stored in the
   panel file's coordinates, so they follow the panel if you move it.
7. **5. Interaction properties:** choose μ (0.3, 0.7 or 0.9, or type a value).
8. **6. Step and boundary conditions:** keep the defaults (time 1, initial increment 1e-4, minimum
   1e-13, 100000 increments, 50 frames) unless the run needs other values.
9. Click **Generate mesh**, then **Prepare deck** and **Run Abaqus** from the quick-action bar.

Readiness stops the mesh step with a clear message when there is no panel, no clip, a clip without a
hole, a clip beyond the seal end or wider than the clip face, or a panel that does not reach the seal.

## 11.3 Read the result

The result opens in 3D. Step through the frames to see the seal pulled onto the panel; switch between
displacement magnitude, U1–U3 and stress. The **Clip travel (CSV)** link gives each clip's start point,
hole and travel. Check that the seal lies on the panel without penetrating it, and that no clip tears
out of the seal (look at stress around the tie).

## 11.4 Limits

- The seal is a straight extrusion. Curved seals and seals that follow the panel before clipping are
  not modelled.
- Clips are rectangular steel plates tied to the seal; clip heads and barbs are not modelled. The
  clip's outer centre is driven to the hole centre (mid-thickness); the hole edge acts only through
  contact with the rigid panel.
- Hole detection lists every inner opening up to 150 mm across, not only clip holes. Openings in a
  closed solid STL are not detected.
- A completed run proves only solver completion. Check mesh, increment and facet-size sensitivity and
  compare with a test before reporting a number.
