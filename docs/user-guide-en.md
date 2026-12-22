# Abaqus QOL user guide

New to the software? Start with the step-by-step [simulation manual](manual/en/README.md). It also opens inside the application: **Manual** in the sidebar, or the **Manual** button on any setup step. This guide is the complete operating reference.

## Choosing a workflow

Updated 22 December 2026. [Documentation index](README.md) · [日本語](user-guide-ja.md)

Choose the model type before importing: **2D compression** for closing load, **2D insertion force** for the force that pushes a panel in, **2D holding force** for insertion and then withdrawal resistance, **3D Welt W/S followability** for a prescribed base guide, **3D OTR W/S followability** for a bonded footprint with floor/wall contact, or **3D clip-mounted seal followability** for a straight seal pulled onto an STL/STEP panel by clips. The illustrated manual's OTR.dwg example is a 2D compression case, not the 3D OTR model.

All simulation types use **Materials → Material region**. Select each sponge, solid-rubber or metal region and assign its actual library card. Enclosed outlines may initially appear as unfilled cavities: assign a card only when the outline represents an insert. Leave real cavities empty. After changing filled regions, regenerate the mesh and review the fixture; do not reuse node labels from the previous mesh.

The latest holding convergence correction caps new step increments; it does not guarantee a successful or accurate force prediction. Mesh-quality warnings need review. Keep solver completion, extraction success and engineering sensitivity/correlation separate. Historical sample grades, wall coordinates and force values are specific to their examples.

New planar meshes record an initial element-angle audit. A Mesh warning identifies how many elements need shape review before solving; it does not prove that these elements caused a failure. Inspect thin regions and contact patches. Global refinement can worsen nonlinear convergence. See the [holding mesh strategy](holding-mesh-strategy.md) for the proposed bounded comparison procedure.

## Checks before a simulation

Prepare and Submit use the same saved-revision checks. Submission rechecks the reviewed deck, mesh and extraction metadata; if a file is missing or changed, prepare a new deck. Repeating an already accepted submission keeps its original job.

For holding force, retaining walls must not intersect each other or the initial insertion panel. The complete insertion and withdrawal path is checked against both walls. A collision on a guided path blocks preparation; free transverse motion produces a conditional warning because the actual sideways movement depends on contact. Correct the wall placement or intended motion, then review the setup again.

If a run fails, open Diagnostics. It now distinguishes reported license, disk, element distortion, constraint/singularity, convergence and external interruption problems, with the original solver evidence retained. Review the last converged frame and named node/element where available. Correct the cause and prepare a new deck when setup changes; do not repeatedly submit unchanged inputs expecting a different result. Extraction-only recovery remains available when native results exist.

These checks prevent identifiable setup and artifact errors. They do not guarantee nonlinear convergence or establish mesh/rate sensitivity or physical accuracy. No automatic change to friction, material, mounting, stroke or solver tolerances is made.


## Work with an AI assistant

An assistant such as Claude can use every function of Abaqus-Lite: import, move or delete parts, assign materials, mesh, run Abaqus, explain results and convert STEP parts. Double-click `install-mcp.cmd` once to connect it. Examples and the points you decide yourself are in [manual chapter 13](manual/en/13-ai-assistant.md); all tools are in the [MCP guide](../integrations/mcp/README.md). An open model page follows the assistant's changes within a few seconds.

What an assistant reads goes to its own service. Use it only for data you may share with that service.

Audience: design and analysis engineers working on weatherstrip sections.

Abaqus QOL is a single-user workbench that runs entirely on the local PC. No project data leaves the
machine, unless you connect an AI assistant. The interface is Japanese by default; use the language selector in the header to switch to
English. The choice is remembered across reloads. Engineering values — numbers, units, material IDs,
node and element numbers — never change with the interface language.

**Install.** On a new PC, double-click `install-abaqus-lite.cmd` in the Abaqus-Lite folder once. It
brings its own Python, adds Node.js if it is missing, installs the packages and the window component, adds the desktop
icon, reports whether Abaqus was found and opens the window once as a test. Run it again to repair an
installation or after moving the folder. See the [README](../README.md#install-on-a-client-pc).

**Start.** Double-click the **Abaqus-Lite** icon on the desktop. The workbench opens in its own window,
which you can move, resize and maximise like any other. No login is required. A second double-click
brings the open window to the front. If the start fails, the window shows the reason.

**Close.** Close the window at any time. A running or waiting analysis continues in the background; the
window names it and asks before closing. Open Abaqus-Lite again to follow it. When no job is active, the
background server stops by itself about 90 seconds later.

**Version and updates.** The first line of the Dashboard shows the version and whether it is the newest. Abaqus-Lite updates itself when you close the window and start it again. If a PC cannot update, this line says why. While a job is running or waiting for a license, the new version is not installed; the line names the job. Restart Abaqus-Lite when it has ended.

**Files.** A download asks where to save the file. **Inspect input deck** opens the INP in a second window.

To work in a browser instead, double-click `start-abaqus-qol.cmd`. Its console window must stay open
while you work.

The illustrated internal manual covers the OTR compression case. Read the [Japanese PDF](manual/internal/simulation-guide-ja.pdf). To revise a figure, open the [Word master](manual/internal/simulation-guide-ja.docx), replace the image using the adjacent `figures` folder, and export the PDF.

## 3D OTR W/S followability

After generating a compatible mesh, select **Download undeformed 3D weatherstrip surface (DXF)** in **Mesh**. In **Results**, choose a frame from Seating or Followability. Under **Export deformed geometry**, download the 3D weatherstrip surface or its XY cross-section at global Z = 0. The 3D DXF contains triangular faces on the rubber surface, including cavity walls. The section DXF traces the cut outlines. Both use assembly coordinates in millimetres and actual displacements (×1).

To coarsen clusters around rounded corners, open **Mesh**, keep the desired **Profile mesh size**, enable **Resample section boundaries**, and click **Generate mesh**. The option spaces nodes along the section curves and limits how far fine corner spacing spreads into the face. Tight radii and local edge sizes can require shorter segments. Review the section in 2D before comparing followability results. The same option is available for Welt and 2D compression.

On the Dashboard, select **3D OTR W/S followability** and click **New model**. Import the XY seal section and assign a material to each region. The drawing origin is the installation datum. A single connected hollow seal can contain multiple material regions.

Open **Import** or **Mesh** and scroll to **OTR panel and baseline**. Edit the **Inside wall angle**, **Wall length**, **Baseline bend radius** and **Baseline tangent angle**. The wall angle is measured inside the channel. Wall length is the distance from toe to tip. The wall toe offset is signed along the floor from the origin. The baseline starts along +Z and bends in YZ. Its final tangent angle runs from −Y toward +Z. Use the 3D view to inspect the floor, wall and guide after editing. Changing the geometry requires a fresh mesh and deck.

The 3D Import and Mesh views open at the start of Step 1. Type a valid dimension to see its effect immediately from the current camera. Enter or leaving the field commits it to autosave. Escape restores its committed value. The property diagrams show the YZ baseline, the XY floor and wall, the wall starting position and an example of the bonded edge. Use **Fit and reset view** when you want to frame the geometry again.

Select the straight exterior edge representing the bonded mounting land or use the automatic lowest-distance horizontal land crossing X = 0. The seal rotates around its drawing origin to align the edge to the floor and preserve its stand-off. The supported length is bonded and the overhang is free. New models start with a 100 mm seal, 80 mm guide, R30 bend and 40° tangent. The floor starts 30 mm wide at 10° tilt. The wall starts 10 mm from the origin, 20 mm long, at a 110° inside angle. A saved model opens with its own dimensions.

Under **Wall starting distance**, choose **Enter a distance** to set the wall's initial offset in mm, or let the application find clearance along your starting angle. The angle is measured from global down (−Y) toward +X. For example, +30° and 2 mm places the wall 1 mm toward +X and 1.732 mm down from its seated position. **Wall position in preview** switches between the start and end of Step 1. Mesh generation flags a starting wall that still intersects the seal or a seal that penetrates the fixed floor.

**Seating** holds the floor and bonded footprint fixed and moves the wall to its final position with frictionless contact active. **Followability** holds both surfaces fixed and lays the bonded footprint onto the arc and tangent. In both steps the starting XY end face stays in its plane (U3 = 0). Its unbonded nodes can move in X and Y. Prepare a new deck and rerun to apply this constraint to an older model.

The results graph shows the change in maximum height at each material station in mm. Zero is the original height, and a negative value means the crest has dropped. Height is measured normal to the floor orientation at the displayed stage of installation. The free overhang uses the extension of the guide tangent. Saved results with nodal displacements also support this graph. The station CSV retains the absolute peak above the final floor and the projected wall gap on the supported length.

The picture shows the seal as one whole unit. The analysis solves half of it; the other half is a mirror image that **Mirrored half** switches on and off (see [4. Reading results](#4-reading-results)).

## 3D clip-mounted seal followability

On the Dashboard, select **3D clip-mounted seal followability** and click **New model**. Import the XY section, set it to **Weatherstrip seal** and assign a material with a density (the step is implicit dynamic). Open **Mesh** and work down **Clip followability setup**:

1. **Panel surface:** **Import panel…** reads binary/ASCII STL or STEP in mm. The original file is stored once by its SHA-256 digest; the analysis uses facets cropped to the seal ± **Panel crop margin** and coarsened to **Panel facet size**. Move or turn the panel only if its file coordinates need it (it turns about its bounding-box centre).
2. **Seal position:** click **Place on panel**, then click the panel. The middle of the clip face goes to that point, held off by **Initial standoff**, and the seal turns so its clips face the panel from the clicked side. Use **Spin about the clip normal** and the translation/rotation fields to fine-tune. Rotations are about global X, then Y, then Z, in degrees.
3. **Clip face and clip plates:** the clip face is a straight exterior section edge (automatic: the horizontal edge crossing X = 0). Plates default to 4 × 4 × 0.7 mm steel.
4. **Clips and holes:** **Lay out at pitch** (clip pitch, centred on the seal), **Space evenly** (by count) or **Add by clicking the seal**. Holes found in the panel are shown as orange discs. **Bind every clip to its nearest hole**, or **Pick hole on panel** and click a hole to bind that clip to the hole centre (the pick passes through the seal); clicking elsewhere on the panel, or **Straight ahead**, uses a panel point. Targets are stored in panel-file coordinates and follow the panel.
5. **Interaction properties** (general contact, hard normal, μ = 0.7 by default) and **Step and boundary conditions** (implicit dynamic, nlgeom; panel ENCASTRE; each clip's outer centre node driven U1–U3 to its hole with a ramp; seal ends free).

Generate the mesh, prepare the deck and run. Results open in 3D; **Clip travel (CSV)** lists each clip's start, hole and travel. See [manual chapter 11](manual/en/11-clip-followability.md).

## STEP to Abaqus mesh

**STEP to mesh** in the sidebar is a separate tool, not a simulation. It meshes a STEP part that Abaqus/CAE cannot mesh well and saves an INP file. Import the file, choose an element type (solid C3D10H by default, or a shell or rigid surface) and an element size, generate the mesh, check the lowest quality, then choose **Save INP file**. In Abaqus/CAE use **File > Import > Model**. Each solid becomes an orphan-mesh part with the set `ALL_ELEMENTS` and the surface `OUTER_SKIN`. Sections and materials are assigned in Abaqus. See [manual chapter 12](manual/en/12-step-to-mesh.md).

## 3D Welt W/S followability

1. On the dashboard, choose **3D Welt W/S followability** beside **New model**, then create the model. Choose **2D compression (single or multiple W/S)** for a closing simulation with door or body panels.
2. Import a DXF or DWG of one connected seal cross-section in the XY plane. Place the drawing origin on its exposed, straight horizontal base at Y = 0. It may lie between two CAD vertices. In **Components**, select a filled region in the flat XY view. Use **Partition region**, draw the guides or enter their coordinates, preview the cut, and apply it. In **Materials**, assign a library material to each resulting region. These regions share nodes across the swept interface. Cavities stay empty.
3. In **Mesh → Guide shape**, choose the **Bend direction** (left, right, up or down) and enter the segment length and bend radius in mm and the final tangent angle in degrees. In **Mesh → Mesh**, set **Profile mesh size** for the XY section and **Lengthwise mesh size** for the maximum spacing along the extrusion, both in mm. Use the **2D** view to pick individual edges for local sizing and **3D** to inspect the swept solid. **Lengthwise mesh control** also supports an interval count. Older saved models reopen with their original count. The initial seal extends along −Z. The angle α is measured from the chosen side toward −Z. At 90° the seal stays straight. At 37.4° it turns θ = 52.6° toward that side. The figure and the 3D view show θ, and the blue line shows the final path. Older models with an angle above 90° open as a bend to the left with the matching angle. Allow enough length for the arc; the remainder becomes a straight tangent.
4. Generate the mesh. For a bend to the left or right the workbench holds Y on the swept base and drives the line through the origin to its prescribed stations. For a bend up or down the whole width of the base follows the curved floor. The other nodes are free to warp. Save the model, then open **Results**, prepare the input deck and submit to Abaqus.
5. During an Abaqus run, open its diagnostics and select **Refresh result now** to see the latest saved displacement frame and the change in peak height at each station. Refresh is manual by default. Enable **Refresh automatically** and enter an interval in whole minutes (for example 2 or 3) to refresh while this view is open. A frame becomes available after Abaqus writes it. If the database is busy, the last readable frame stays on screen. The picture of a 3D Welt or 3D OTR run shows both halves of the seal; untick **Mirrored half** to see only the simulated one. For 2D compression the preview shows the active step’s panel force versus displacement when available.
6. When final extraction finishes, open the saved result and move the frame slider. Each station shows the maximum deformed Y of its section minus the original maximum Y. For example, a peak that drops from 20 to 18 mm plots at −2 mm, even if a different node is now highest. For a bend up or down the height is measured at right angles to the bent base. Use **Download station measurements (CSV)** for the absolute peak (`peak_y_mm`, or `peak_height_mm` for up and down), section span, measured guide coordinates and final target in every frame. Previously saved results containing nodal displacements support the same graph. The picture shows both halves of the seal as one unit; **Mirrored half** beside **Field** switches the half that was not solved off and on.
7. Select **von Mises** to view stress on the deformed solid in MPa. Each element shows its largest measured integration-point value. For an older displacement-only result, prepare a fresh deck and rerun to obtain stress.
8. Under **Geometry to export**, select **Deformed XY section at Z = 0 (DXF)** to download the current frame’s cross-section in global X and Y at actual displacement scale. Closed outlines preserve cavities. Choose **Whole solid (STL)** for the 3D surface. The STL contains the simulated half; tick **Include mirrored half across XY (Z = 0)** for the whole unit.

The prescribed path has the same developed length as the extrusion. Straight element chords approximate the arc. Refine the profile mesh and lengthwise spacing to check sensitivity. Because the guide motion is prescribed, use the free section’s distortion or height change and your engineering acceptance criteria to judge followability.

## 1. Layout

On desktop, the page does not scroll. Every step of every simulation shows its fields and buttons in the setup panel without scrolling, from a window of 1424 × 860 px. Longer explanations are folded under **Help and details** at the end of a step, and the 3D setups are divided into tabs. Only the list of single clips in the clip setup scrolls, inside its own box. On a smaller window the setup panel scrolls on its own. Select **Results** in the workflow to find preparation and submission at the top of its properties.

| Area | Contents |
|---|---|
| Sidebar | Product logo and name with the Hiroshima Kasei · Design tag; **Dashboard → Workspace → Materials → STEP to mesh → Manual**, then **Settings**; at the bottom **Welcome guide**, language selector, session indicator and **Collapse sidebar**. The Workspace and result views, and windows narrower than 1200 px, start with icons only until you choose otherwise; your choice is remembered. On a phone-width window it becomes a compact top bar. |
| Model header | Model name, revision, dimension, unit system, readiness notice; automatic save state and **Duplicate setup** |
| Quick-action bar | Under the model header on every stage: the next-action guidance with **Open this step**, then **Generate mesh → Prepare deck → Run Abaqus** (keyboard **Alt+Shift+M / D / R**). The next step is highlighted, finished steps show a check, and a disabled step names what is missing in its tooltip. They run exactly the same actions and checks as the Mesh and Results panes; regenerating a mesh whose fixed nodes were reviewed still asks first in the Mesh pane. While an analysis runs, the last button opens it; once the model is changed, it submits the next one. |
| Workflow steps | One row under the quick-action bar, each step with its configuration state |
| Assembly tree | Left column: parts, regions and edges, with **Undo**, **Redo** and **History** under them on every step |
| Setup panel | Beside the tree: the fields of the selected step or CAD entity, with **Manual** and **Next** at the top |
| Drawing field | White geometry, mesh and result viewport with zoom / fit tools and the **Labels** switch on the right |
| Analysis actions | At the top of the Results properties. Includes **Prepare input deck**, **Save model and run…** (or **Submit Abaqus analysis** once the model is saved), deck status, inspection and download, run name, CPU count, launcher status and the active-run link |
| Footer | Save state, validation message, worker phase |

The application opens on the **Dashboard**. Its top **File** card provides **New model**, **Open
model…** and **Open result…**; below it are two independent lists: **File documents** (`.aqmodel` and
`.aqresult`, unsaved drafts and historical models) and **Simulation runs**. Each list shows ten rows per
page with its own filter and Previous/Next controls. The visible Projects card, project creation and the
project filter were removed; internal group, model and revision identities and every historical result
URL still work. Workspace opens the document this tab is working on; Materials is a detour that
returns to it.

On a narrow window or at high browser zoom the panes stack in the page flow and a **Workflow &
properties** button collapses them, so the drawing field and the stage actions remain reachable. The
empty drawing field is white and has no import button: the Import stage owns the file picker and its
onboarding text. On the Dashboard each list becomes one compact labelled row per document or run at
narrow widths instead of a wide table.

Each workflow step shows its configuration state:

- **check** — the required configuration is complete.
- **circle** — not configured yet, with the missing input named in its tooltip and the next-action banner.
- **lock** — reserved for a genuine read-only restriction, such as the deferred 3D extrusion. A missing
  role, material, mesh, mounting selection or contact value is correctable and never shows a lock.

Completion is derived from the automatically saved setup, not from whether you opened the step.

Wheel or trackpad scrolling over the document or run list moves the Dashboard vertically. After returning to a selected run, you can scroll away while its status continues to update.

### Colours

The interface uses the Hiroshima Kasei colours: steel blue for structure and actions, red for the brand accent and the **Run Abaqus** action. New material swatches start from the same palette. Errors use a separate deep red with an icon or text, never colour alone.

### Welcome guide, Getting started and Settings

On the first start in a browser at the Dashboard, a four-step **Welcome guide** opens (a shared Workspace or result link opens without it): language, Abaqus solver check, your usual simulation type, and where files are kept, including **Create shortcut** for an Abaqus-Lite icon on the Windows desktop. Close it at any step; reopen it from **Welcome guide** in the sidebar or from **Settings**.

The Dashboard shows a **Getting started** checklist (connect Abaqus, register materials, create a model, run an analysis, review results). Items are checked off from the data that exists, and **Hide Getting started** removes the panel. **Show the welcome guide** in Settings brings it back.

**Settings** has these sections:

| Section | Contents |
|---|---|
| Abaqus solver | Detected launcher and how it was found; an optional launcher path (**Browse…**, **Check**, **Use automatic detection**); default CPU count for new runs. `SIMPLIFY_ABAQUS_LAUNCHER` / `ABAQUS_QOL_LAUNCHER` still take priority, and the page says so when one is set. |
| New-model defaults | Default simulation type for **New model**; 2D, 3D profile and 3D lengthwise mesh sizes. Blank keeps the standard value. Defaults apply to new empty models only, never to existing models or the public examples. |
| Drawing import | **Join curve ends closer than** (standard 0.02 mm, from 0.000001 to 0.1 mm). Gaps up to this size between DXF/DWG curve ends are closed; larger ones are reported and left open. It applies to drawings imported afterwards; each import keeps the value in force when it was uploaded. |
| Appearance | **Light**, **Dark** or **Match system**. Applied at once and saved in this browser only. The sidebar also has a light/dark switch. The drawing field and engineering figures stay on white in both modes. |
| Data and about | Desktop shortcut, data folder (**Open data folder**), settings file, version and interface release, and **Check for updates at launch** for the desktop shortcut. |

Settings are stored in `settings.json` in the data folder. A missing or damaged file falls back to the built-in defaults.

## 2. Basic workflow

The 2D workflow is **Import -> Components -> Materials -> Mesh -> Mounting -> Contact -> Motion -> Results**. Mesh produces elements only; **Mounting** owns the fixed-node selection and **Contact** owns the contact law and friction, and neither blocks the other. **Prepare input deck** and **Submit Abaqus analysis** are not a stage: they live once, at the top of the **Results properties**, and Results opens before a mesh, deck or run exists. **Results** and historical submitted setups remain reachable.

The header shows one language button labelled with the destination language (`English` while the interface is Japanese, `日本語` while it is English). One click switches; the current model, step, camera, selection and unsaved values are kept.


1. **Dashboard → New model**. A new model starts empty and opens at Import with “No drawing
   imported”. It appears in **File documents** as **Unsaved** until you save it or choose **Save
   model and run…**. There is no example checkbox; synthetic example models created earlier or through
   the test API stay readable. A clean installation therefore shows an empty dashboard, not a seeded
   model.
2. **Open an existing document** with **Open model…** or by clicking a row under **File documents**.
   Historical models created before the file workflow appear as **Historical model** entries; they stay
   editable and can be saved with **Save As…**. Archived entries appear when **Show archived** is
   checked. A moved or missing file shows **File missing** and a **Locate…** action that re-binds the
   document without rewriting it.
3. **Import** a DXF/DWG directly — there is no unit checkbox or dialog. The drawing's own header decides
   and the decision is recorded on the revision: millimetres import directly; every other recognised CAD
   length unit (inches, feet, centimetres, metres, US survey units and the rest of the DXF/DWG
   enumeration) is converted to project millimetres **once**, with the original declaration, numeric
   factor and provenance; a unitless header is interpreted as mm and a missing header is recorded
   separately. Unreadable codes, contradictory `$MEASUREMENT` metadata and converted coordinates outside
   ±1e6 mm are reported by name; scale is never guessed or silently clamped. Reopening, saving or
   duplicating never converts twice. DWG files are read
   **natively** — no CAD converter, no ODA configuration, no upload to a third party. The import runs in
   the background and creates a new revision when it finishes. `LINE`, `ARC`, `CIRCLE`, closed
   `LWPOLYLINE` and `SPLINE` entities are supported. A spline is kept as an exact B-spline
   (control polygon, knots and weights) or, for fit-point splines, as the AutoCAD-compatible cubic
   through its fit points, so display and meshing follow the drawn curve rather than a chord.
   A failed import leaves the last good drawing usable; a first failed import leaves the model empty
   with an error you can act on.
   DWG import can shorten a line overrun of up to 0.05 mm when it has a unique existing endpoint
   to meet, and two lines that both run up to 0.05 mm past their common corner. It can also restore an isolated arc from its recorded coordinates when both endpoints
   match the ends of the same open contour. The repaired curves must pass validation and close a
   contour. **Automatic drawing repairs** lists the CAD handles and movement in **Import** and
   **Components**. The revision retains the original DWG for download.
   If two curves cross or overlap, Import shows the rejected linework and highlights the reported
   handles in red. Use **Problem curves** for a close-up or **Whole drawing** for context, then split
   the curves at shared endpoints in CAD and import the corrected file.
   An **open-only drawing** (curves that do not close) is now accepted as a saved, inspectable model:
   the viewport shows every spline or line, both disconnected profiles stay selectable and saveable,
   and the import summary reports zero closed material regions. Simulation stays blocked with the
   specific reason **No closed seal** until the contour is closed in CAD. Compatible evaluated
   endpoints within 0.02 mm (Settings → **Drawing import**) are joined, the closest first, and an arc
   or spline end is moved with its joined end; the import report lists the largest joined gaps. A
   larger gap is reported with its measured size and is never bridged.
   **Reflected DWG geometry.** Arcs, circles and polylines whose native extrusion points to −Z are
   converted from their object coordinate system to world coordinates exactly once. A corrected
   drawing such as the APLR door therefore joins as one upper door and one lower body while both seal
   cavities remain. Existing saved imports keep the coordinates they were imported with: to apply the
   correction, reimport the drawing from the Import stage (or upload the corrected DWG as a new
   revision) and review geometry-bound roles, regions, fixed nodes and motion. Historical submissions
   and their results are never rewritten.
4. **Components** — assign each component a role: weatherstrip seal, door panel, and so on. The same
   stage lists section regions and owns the projected partition: selecting a region highlights it and
   makes it the partition target without leaving Components; **Assign material to this region** is the
   explicit link to the Materials editor.
5. **Materials** — select a registered library material for each filled region. Create or edit materials in the top-level Materials library. The
   library supports linear elastic, hyperfoam test data and a **compressible neo-Hookean** solid
   rubber card (C10 in MPa, D1 in MPa⁻¹).
6. **Motion** — the step sequence is **derived from the assigned roles** and shown as a readable summary:
   door panels share one Closing step. Including body panels adds a shared Body seating step before Closing. There is no manual mode selector. Set a nonnegative **stroke** and an
   in-plane **direction angle** (0° = +X, 90° = +Y, positive counterclockwise); the Δ vector is shown for
   both the door and body. A stroke of **0 mm is a valid hold** and reports the assembled role direction.
   New doors default to 10 mm at −90° (downward) over 1.0 s; a held body is 0 mm. This is a prescribed
   movement, not an automatically calculated gap or a safe compression recommendation: review initial
   clearance and deformation; reaching the gap does not guarantee valid contact. **Preview door** and
   **Preview body** animate the profile along its vector and back to the exact assembled pose before a
   mesh exists; it is a display-only preview, not a solver animation, and writes nothing. New models are
   placed as drawn; a retained legacy offset is shown read-only. **Contact** sets hard normal behaviour
   and three independent dimensionless Coulomb coefficients — door ↔ seal, body ↔ seal and seal ↔ self —
   each 0–5 inclusive and default 0.7 for new models. Old revisions keep their single historical
   coefficient, including zero and explicit non-defaults. Motion edits preserve contact settings. Commit the edit with Enter or by leaving the field and check the autosave status. The same Motion stage owns the small
   **Analysis settings** group: the represented reporting width **W** (default 100 mm), total/per-mm
   force reporting, the **solver thickness t** (1 mm for new setups) as a read-only fact, and
   **Door-panel contact pressure output**. W is a display basis only; it never enters the deck or
   changes the section. The pressure output is on by default: every prepared step requests door-node
   `CFORCE` (`CNORMF`) and `CPRESS` alongside the existing outputs and keeps door `U` for deformed
   anchors. Clear the Motion checkbox to omit the panel-specific request. For a 2D run without
   pressure results, clear **Results → Include contact pressure in results** before preparing
   the deck. This skips global contact stress and panel pressure profiles in every step. Contact
   and the force–displacement history still run. A
   prepared or submitted deck never changes; a changed output plan needs a new Prepare, which keeps
   the compatible mesh and reviewed fixed nodes reusable.
7. **Mesh → Generate mesh** meshes the section. A new model defaults to 0.5 mm. Rubber
   quadrilaterals always use reduced integration (CPS4R); the enforced setting and the CPS4R/CPS3/R2D2
   explanations are shown beside the controls. Mesh owns sizing, generation and regeneration only.
   A weatherstrip whose CAD contour is one long run of very short straight chords (a dense imported
   polyline) is meshed through **mesh-only boundary spans**: adjacent short chords are replaced by one
   straight span while the drawing, its CAD IDs, its selections and any analytic arc or native spline
   stay unchanged. A span is accepted only while it stays within a 0.005 mm deviation budget of the
   source contour, keeps every real corner, and is at least 0.02 mm away from any other wall; a rejected
   locality keeps its original chords. The FE boundary still has to satisfy the 0.02 mm criterion in both
   directions, and the produced mesh reports the span count, the simplified edge count and the measured
   deviation. Selections, local sizes and bonded material seams are never simplified; every source edge
   still owns FE nodes for the node picker.
8. **Mounting** — tick **Fixed-node box mode**, then drag a rectangle over the weatherstrip mesh nodes
   you want to hold. Left drag selects, **Shift + drag** pans and the wheel zooms. Choose
   **Replace / Add / Subtract** for the rectangle, use **Clear selection** to start over, and check
   the saved node count. Selecting or clearing nodes saves the set automatically. Only the nodes you selected are fixed; a rectangle never
   expands to a whole CAD edge. Editable legacy models can use **Resolve N old mounting edges to
   nodes** to select and save the corresponding mesh nodes.
9. **Results → Prepare input deck** appears at the top of the Results properties and
   writes an `.inp` from the reviewed mesh, fixed nodes, materials, contact and motion. It never
   enqueues a mesh job and never submits. The button is enabled only when the engineering inputs of the
   current setup are complete; a missing or stale deck never blocks preparation. When ready,
   **Input ready** appears with **Inspect input deck** and **Download INP**. The deck card names the
   actual state: missing, preparing, failed, cancelled, a newer deck, a superseded mesh or a proven
   changed fixture. A failed preparation keeps the worker diagnostic and the failed stage, points to
   **Open diagnostics**, and offers recovery. **The fixed nodes changed** appears only when the
   recorded fixture hash really differs from the saved one. If disabled, the reason beside the button
   names the issue and its owning stage; a branched, disconnected, self-intersecting or
   contact-side-ambiguous rigid profile is reported there before the worker is asked to prepare it.
10. **Save model and run…** prompts for the first `.aqmodel` file before submission. For a saved model, **Submit Abaqus analysis** runs the exact prepared deck and reviewed fixture. Results are published beside the model file captured at submission. Set the run name and CPU count in the same group. If disabled, follow
    the displayed reason: correct invalid input, generate a compatible mesh, review fixed nodes,
    configure the Abaqus launcher or prepare a current deck. A motion-only or friction edit reuses the
    mesh but needs a new deck.
    You do not have to wait for the result: change this model or open another one, prepare it and submit
    again. Runs are solved one after another in the order of submission. A waiting run shows how many come
    before it, on the run page and on the Dashboard.
11. **Results** — opens on **von Mises** and element probing when the run contains stress (otherwise
    on displacement magnitude and node probing). Switch the **Field**, set the displacement (0–5 mm) or stress (0–0.50 MPa) range
    (fixed default, run-wide auto, or editable limits), toggle mesh edges and
    node markers independently, scale the deformation, and probe cells or nodes. An optional
    **Material outlines** layer draws material perimeters and internal interfaces with a compact
    swatch legend; it is independent of mesh edges, node markers, the field and the deformation scale.
    The canvas is solid
    white. Play frames (Loop is on by default), read the door panel response curve, export the load
    CSV or door pressure CSV at an editable interval, and download the raw history CSV (missing
    measurements stay empty, not zero).

### Automatic saving, branching and history

The workspace edits **one current model**. Every valid committed setting is saved automatically: type a
value and press Enter or leave the field, choose a role or library material, or tick an option, and the compact
**Saved automatically** status confirms the new current revision. There is no Save revision button and
no separate Save contact action. While a write is in flight the status reads **Saving changes…** and
Prepare pauses with that temporary reason; if persistence fails, **Save failed** appears with the cause
and a **Retry** button, and the typed values stay on screen. A conflict from another tab is resolved by
rebasing only your own changed fields: if another window changed the reporting width and you changed
the mesh size, Retry keeps both. If you both changed the same field, the message names it and offers
**Reload revision**; nothing is overwritten.

**Save and Save As (portable model files).** The header shows the current `.aqmodel` filename or
**Not saved to a file**. **Save** writes the current model to that file (Ctrl+S does the same); the
first Save, or **Save As…**, asks for a folder and a file name. A model file carries the drawing source,
every CAD ID, the material snapshots, mesh settings, the compatible mesh and reviewed fixture, contact,
motion and run settings. If the file changed on disk since this session saved it, you are asked before
overwriting, and Save As always leaves the original untouched. Opening a model file creates an
independent head in this installation; it never overwrites the file another engineer has open.

The workspace edits one model at a stable address. Its heading follows the saved filename.
Older workspace bookmarks open the current model. Diagnostics shows the filename used for each
submission, and **Submitted setup** opens the exact inputs for that run.

The Components stage opens with **Box select** (tooltip: Box select components) active in **Crossing** mode. Drag a box to select any component it touches. Choose **Fully enclosed** to select only components entirely inside the box. Both modes work in either drag direction. Ctrl-click a component in the viewport or assembly tree to add or remove it. Ctrl-drag adds the box hits to your current selection. These Ctrl gestures also work for mesh nodes in Mounting.
The assembly tree highlights the selected parts. Set **Engineering
role** once in Properties to apply it to all of them. Shift-drag pans while the tool is active.
For one component, edit **Component name** in Properties and press Enter or leave the field to save.
Escape cancels the name edit. Renaming keeps the compatible mesh and its reviewed fixed nodes.

In **Materials**, use **Component** to select all filled regions of each part, or **Region** to select individual regions within a part. Crossing and Fully enclosed work with both targets. Ctrl-click toggles items and Ctrl-drag adds another box. If you already selected several parts in **Components**, choose **Assign material to selected parts** to carry that selection into Materials. The Properties heading shows the number of selected regions. Choose a library material once to apply it to the selection. Selecting a whole part leaves its empty cavities open.

**A saved model is required before a new run.** With no model file, the ready action reads **Save model
and run…**: choose the `.aqmodel` name and folder once, the save resumes the pending submit exactly
once, and cancelling queues no run. The Results properties then show the derived, read-only **Results
will be saved in** folder. With a saved model, **Submit Abaqus analysis** first writes the exact current
setup to that file. A missing, stale, moved or externally changed file, a failed save or a folder that
is not writable queues zero jobs and explains the required action.

**Fixed nodes with identical mesh bytes.** A saved file is identified by its setup, its embedded mesh and the fixed-node review of that exact mesh job. Two models can share mesh bytes and still be different inputs. Submitting an older file whose fixed nodes differ from the prepared deck is refused and queues no job; wait for the fixture autosave and save the intended model again. **Locate…** accepts only a file whose SHA-256 matches the recorded bytes and leaves the original entry and its references intact for anything else; use **Open model…** or **Open result…** for a different file. Replaying a submission token returns the same job only for the same saved file and destination, and conflicts for a different one.

**Result files.** After a successful extraction the worker writes a unique
`<model-file>-<run>-<timestamp>-<short-id>.aqresult` **beside the submitted `.aqmodel` file**, even if
the browser is closed. Repeated runs produce distinct files, and Save As to another folder affects only
later runs: an earlier run keeps the destination captured at submission. A failed solver with a
validated partial generation writes a distinguishable `…-partial.aqresult` carrying the solver outcome,
failure reason, extraction state and last saved frame. A failed save is reported separately from solver
and extraction state; the Dashboard shows **Retry saving result** at 99% and retries the captured
sibling folder without resubmitting the solver. Open a result from Dashboard → **Open result…** or a
run row; it is read-only evidence with its frames, history, index and provenance, and a partial file
keeps its partial badge and last frame in a fresh installation.

**Duplicate setup** (and Duplicate on a run row) is the explicit way to branch into an independent
model. **New model** still starts a fresh empty model. A submitted setup link
(**Setup** on a run row) always opens exactly the revision that ran, read-only; later edits never change
its setup, mesh, deck or results.


### A path that stops just short

A prescribed stroke can stop slightly short of the undeformed seal. That is a measured geometric
warning, not a position error: **Prepare input deck** stays enabled, the requested stroke and the step
order are preserved, and the Motion stage shows the exact closest approach over the whole path, the
end-of-stroke clearance and, when the gap is inside the mesher's 0.02 mm boundary budget, the same gap
measured on the canonical drawing geometry. The material-facing side of the rigid profile is resolved
from that single closest pair (the whole moving element over its full translation), never from a nearby
neighbourhood, so a curved return cannot flip the emitted SPOS side. Genuinely opposing sides and real
initial penetration still block preparation. A contact at 10.1 mm body stroke is a separate positive
control that changes the analysis, not a way to hide the 10 mm near miss.

### Operator workflows

**Create an empty model and import its drawing.** Dashboard → **New model**. The model opens at Import with no
drawing. Choose the DXF or DWG directly (no unit confirmation); a unitless drawing is interpreted as
mm and the basis is shown in the import summary. The viewport shows
the returned geometry, and that revision's original drawing stays downloadable.

**Archive or delete a model.** Archiving remains an API/legacy operation: **Show archived** reveals
archived documents, which open read-only with their revisions, runs and downloads available. The default
dashboard has no project grid and therefore no per-card archive or delete button; permanent deletion
remains available through the existing model/group API with its typed confirmation and impact checks.
Nothing is deleted by the file-workflow change.

**Reopen another model or an earlier revision.** On Dashboard, use the Open action in the **File documents** row for the intended file or draft. Reload, Back/Forward, the logo and the Workspace button resolve the same way. An
invalid link names the missing revision rather than opening a different model. The Workspace button
restores the last model you explicitly opened.

**Read live run progress.** Open a running entry from the workspace Results stage to see its
percentage update. The same measurement appears in the workspace, Dashboard and Diagnostics.
The plan comes from the immutable submitted step metadata and
the sample comes from the last accepted Abaqus/Standard status row. Progress is the fraction of submitted
simulated time — not increment count or wall-clock time, and no completion time is estimated. For
two-step runs, Body seating and Closing are listed with the active step highlighted. Queued is 0%; a
license wait or stale worker keeps its last trustworthy phase and measurement; 99% covers extraction,
validation and sibling-file publication; 100% appears only when the validated result is openable and its
`.aqresult` is published. A failed or cancelled solver ends explicitly at its last achieved percentage,
a partial result stays below 100%, and a publication failure keeps **Retry saving result** visible.

**Run a two-step body panel seating analysis.** Assign the seals, door panels and body panels in Components. The assigned roles determine the sequence. In
Motion set the body panel stroke and direction angle plus its seating duration, then the door panel
stroke, direction angle and duration. Step 1 moves the body panel and holds the door panel; step 2
holds the body panel at its seated position and closes the door panel, carrying the seal and contact
state forward. The mesh includes both rigid profiles as R2D2 elements. A curved profile — including a
local return in X, vertical portions or equal-X endpoints — is supported: the deck follows the open
chain in CAD topology, keeps every original R2D2 element and node identity, and chooses the physical
SPOS face from the locally measured first-contact neighborhood. A branched, disconnected,
self-intersecting or contact-side-ambiguous profile is refused with a typed reason before Prepare.
Results offer a curve-step selector so the body panel and door panel travel/force curves are read
separately. The [validation record](engineering-validation.md) includes a licensed synthetic two-panel oblique case with measured reaction and displacement. Physical correlation and mesh/time sensitivity remain open.

**Compress multiple weatherstrips in one section.** Give each separate weatherstrip the seal role. Keep bonded material regions and cavities within their physical strip. Assign each rigid profile the door or body role. In Mounting, select fixed nodes on the first strip and use **Add** for each additional strip. Fixed nodes stay at their original coordinates during both steps. Enter one angle, stroke and duration per role. To keep all body panels stationary, set their seating stroke to zero.

**Export several graphs and deformed sections.** In Results, select a step and use **Panel reaction** to view each panel's reaction for that step (one W/S panel at a time; the summed curve is no longer offered). A result written before per-panel histories existed still shows its single stored curve. Choose a displayed frame and open **Component exports**. Check the desired strips and panels and click **Download graphs and deformation (ZIP)**. The ZIP includes individual and overlaid SVG force graphs, synchronized force CSVs, and profile pressure CSVs and graphs where pressure was measured. Each component with complete displacement data has a deformed DXF in millimetres and an SVG image. Each component image fits that component. The assembly image shows the selected components together. All images use the same displacement colour scale. The nodal CSV uses true displacement. DXF and SVG geometry use the displayed deformation scale. Batch forces and pressures use the recorded sign and reporting basis. The manifest identifies the run, step, frame, units, scale and selected components. A single W/S works with one door, with or without a body. Single-set solver results that identify the active panel for each step can use the same ZIP download. Their pressure export covers the recorded door profile. A shared door contacting several strips has one combined reference-point force curve. Each strip has its own deformation export.

**Change travel or friction and rerun with the same mounting.** Open the model → Motion (or Contact) →
change the value. The edit is saved automatically, the mesh stays compatible, Mounting stays visible
and keeps the reviewed fixed nodes, and the analysis action group prepares a new deck with them and
submits Abaqus. The earlier deck, fixture and result stay readable. A material-card value change also
reuses the mesh; changing mesh size/sizing or the roles that decide the mesh requires a new mesh and a
fresh fixed-node review, which the stage explains.

**Intentionally regenerate the mesh and review the fixed nodes again.** Open Mesh and choose Generate
mesh. When a reviewed fixture exists, the app states how many fixed nodes are affected and requires
**Regenerate** or **Cancel**. Cancel changes nothing. A successful regeneration starts with zero
reviewed nodes, so Mounting must be reviewed before a deck can be prepared. Even identical node
labels or mesh bytes require that fresh review.

**Correct an invalid number.** A number you type stays visible even when it is invalid. A **cleared
required field is invalid**, never “unchanged”: it cannot save the previous value. The field explains
the problem, nothing is written, and **Generate mesh**, **Prepare input deck** and submit stay
disabled; leaving the step is refused with the same explanation. Correct the value, or press
**Escape** to restore the saved value deliberately. Nothing is saved behind your back.

**Pan, zoom and rename components.** Drag with the middle mouse button (or Shift + left) to pan the
viewport; the page does not scroll while you pan, and the wheel still zooms. In the assembly tree,
choose the pencil next to a component to give it a display name: Enter saves, Escape cancels, and the
name persists after the automatic save. The original drawing name and all geometry/FE identities
stay unchanged, so a rename does not force a remesh. Component rows in the mesh review show the
display name, role, inclusion, element type and count; an intentionally excluded body panel is marked
“Excluded from analysis”, not “no elements”.

**Delete detected parts (2D compression and holding force).** The red bin beside the eye icon removes a
part from the model, not only from view. It acts at once, with no confirmation. Its edges, regions, local
mesh sizes and selection entries go with it; a boundary shared with a remaining region is kept. The mesh
must be generated again. The last part in use cannot be deleted. **Undo** under **History** brings a part back.
Earlier runs and the original drawing file are not changed.

**Disable a part (2D compression and holding force).** The amber button after the red bin leaves a part
out of the simulation without deleting it. It stays in the model in grey with its role, materials and
settings, but is not meshed, not checked and not written to the Abaqus input. Click again to use it. The
mesh must match the parts in use; when you enable the part again, the earlier mesh fits again.

**Undo, redo and history.** **History**, under the assembly tree, lists the saved changes: partitions, deleted or
disabled parts, and settings. **Undo** and **Redo** (Ctrl+Z, Ctrl+Y) move one step, and a click on a line
goes straight to it. While you draw partition guides the same keys work on the guides. The history is kept
on this PC for the 20 most recent models, up to 60 steps each.

**Paste laboratory data.** In a hyperfoam card, **Paste table data** parses the clipboard into a review.
Three columns are expected (stress, axial nominal strain, lateral nominal strain), values are kept in
source order without rounding or sorting, blank lines are ignored, and one documented header line is
accepted. Any other malformed non-blank row is listed with its line number and blocks **Apply**; the
saved card is untouched by Cancel or by an invalid paste. The preview curve shows the accepted rows
before you commit them.

**When the browser and API do not match.** The header strip appears if this tab loaded a different
browser release than the running API, or if the API generation changed. It gives one action: reload for
a stale tab, or close Abaqus QOL and start it again for an API mismatch. Model creation, import, deck
preparation and submission are disabled until the pair matches. This is intentional: it prevents a
half-matched pair from changing a project or queueing a solver.

**Two tabs and the saved fixture.** Each selection automatically records the fixture version the tab loaded. If
another tab saved a newer selection first, your save is rejected with the current node count instead of
overwriting it; reopen Mounting and review the current selection. Preparing a deck also sends the exact
fixture you reviewed, so a deck cannot silently capture somebody else's newer nodes.

### Mesh reuse and invalidation

If **Mesh** reports an inverted or collapsed element, change **Global size (mm)** and select **Generate mesh** again. For example, try 0.4 mm if 0.5 mm failed. The warning shows the worker diagnostic, including the element number.

If both quad meshing attempts produce an inverted element, **Mesh** offers a triangle-only retry. Clear **Recombine triangles into quads**, select **Generate mesh**, then review the new mesh and its fixture nodes.

The mesh is identified by its geometry, component roles, region fill and mesh controls — not by the
analysis setup. Editing panel travel, step duration, friction or material values keeps the mesh and the
fixed nodes; you only need a new input deck. Changing the geometry, a role, whether a cavity is filled,
or a mesh size/control makes the old mesh incompatible: the mesh stage says so, the fixed nodes need
review on the new mesh, and any previously prepared deck can no longer be submitted. Refreshing or
reopening a model never remeshes; it restores the reviewed mesh and highlighted nodes. A submitted setup
replays the mesh and fixed nodes archived by its own deck, and the app explains when that archived mesh
cannot be verified instead of drawing labels on a newer mesh.

### Initial placement and motion diagnostics

The **Motion** stage shows, separately for the door and the body:

- the **initial placement**: separated from the rubber, touching it without material penetration,
  inside a cavity, within the geometric tolerance, or intersecting rubber material;
- the initial clearance and any retained initial Y offset;
- the stroke magnitude, the motion angle and **both** displacement components ΔX and ΔY;
- the motion status (moving or hold), the geometric motion result (contact predicted, gets closer but
  stops short, moves away, tangential, hold) and the predicted first-contact travel or the minimum
  clearance along the whole path;
- the **assessment basis**. In a body-then-door analysis the door can only be predicted against the
  undeformed reference shape: the actual contact after body seating is determined by Abaqus.

A hold means a stroke of exactly zero, not a zero Y component. A horizontal 10 mm movement is shown as
moving, with ΔX = +10 mm and ΔY = 0 mm. Keep/correct the CAD drawing only when a red blocker says the
assembled panel genuinely intersects rubber material or its seal-facing side cannot be resolved. A
warning (path does not reach the undeformed seal, moves away, tangential, cavity, conditional door
prediction) does not disable **Prepare input deck**. A geometric contact prediction is not a solved
contact pressure or reaction force.

If the measured values belong to the previous saved configuration — because an edit is still being
saved or validated — the panel says so and shows no current numbers. Wait for the new assessment; the
display follows the newest saved revision even if an older response arrives late.

On the 2D viewport in **Motion**, the measured clearance witness is marked, the prescribed movement is
drawn as an arrow from that witness, and a predicted first-contact witness is marked when it exists.
These overlays are display-only: they never change the geometry, motion, contact settings or picking.

## 3. Materials

**Material region** works in compression, holding force, Welt followability and OTR followability. Select each partition separately to assign sponge, solid rubber or an enclosed metal insert. Enclosed outlines remain empty until assigned a material; clearing that assignment restores the cavity and invalidates the previous mesh. For followability, assign on the XY section before sweeping: each material is carried along the full length with shared interface nodes. Genuine unfilled cavities remain empty throughout the sweep.



Open the top-level **Materials** tab to manage the shared, versioned library. The workspace
**Materials** stage only assigns a material to a region and shows the assigned version.

On the **Materials** page you can search, create, duplicate, rename, edit, archive and restore
materials. Every card edit appends a version; the previous versions stay readable and can be loaded
or selected for comparison. **Version history** shows when each version was created and which saved
model revisions pin it.

**Choose a material model.** A new card starts as **Linear elastic (E, ν)**, the simplest model: only
Young's modulus E (MPa) and Poisson's ratio ν (–). Use it for rigid parts, metals or a quick estimate
at small strain. **Compressible neo-Hookean** (C10 in MPa, D1 in MPa⁻¹) suits solid rubber;
**Hyperfoam · test data** fits sponge rubber to measured uniaxial points. The box under the model picker
explains the selected model, every field shows its unit, and each list row shows the key parameters
(for example *E 5 MPa, ν 0.49*).

**Compare stress–strain curves.** In **Stress–strain comparison**, click a material chip (or tick its
list checkbox or a version) to add it, or use **Compare all** / **Clear**. Choose the strain range
(**Compression**, **Both**, **Tension**) and the largest strain |ε|. Measured test points are drawn as
stored, joined in order, with markers. Linear-elastic, neo-Hookean and CAE elastic–plastic cards are
drawn as dashed *computed* curves: σ = E·ε (lateral ε_lat = −ν·ε); neo-Hookean σ = 2·C10·(λ − λ⁻²)
with λ = 1 + ε (incompressible uniaxial estimate, D1 not used); metal elastic up to the first yield
stress, then the hardening table. The table below lists density (t/mm³), E or the small-strain modulus
E₀ (MPa), ν (–), C10 (MPa), D1 (MPa⁻¹), yield stress (MPa) and the number of measured points. Units are
N-mm-s-tonne throughout; compression is negative. Computed curves are a visual comparison of the card
parameters, not a solver result.

**Import a CAE material library.** In the Materials page, **Import a CAE material library** reads an
Abaqus/CAE `.lib` file without executing it and shows every record with its law, its engineering
family and whether it is **ready for a new 2D run**, **needs a density** or has **no structural law**.
Every well-formed record is registered when ticked — registering and running are separate. Declare
the family per card (polymer or metal); the default comes from the card's modulus and can be changed
before importing, so a mixed library never misclassifies a metal card. An identical reimport reuses
the existing entry; two different records with the same name are both registered and distinguished
by a content suffix. **Export a CAE material library** writes the original CAE record bytes to a
folder, verifies the round-trip and publishes the file atomically; it is labelled an *original-file*
export because the untouched source stream is not a rebuilt selection.

**Registered CAE laws.** A registered card shows a read-only property/table view of the source law
(hyperfoam, hyperelastic, viscoelastic, plastic, Mullins, thermal) with its options, columns and rows
exactly as the source defines them. The simplified editor never rewrites that law. If the source
omits a density, the density field is empty and the card says *needs a density*: enter the value and
save to create a new version. Saved revisions keep pinning the earlier version, so a historical run
is unaffected. A direct `*Hyperfoam` row is written packed at most eight values per line in keyword
order; a Hyperfoam test-data card whose source lateral strain flag is OFF is written with two active
columns, never with its zero-filled storage column.

**Engineering family and element type.** Each card declares a family. Polymer quadrilaterals are
reduced-integration **CPS4R**; deformable metal quadrilaterals are full-integration **CPS4**. Triangle
seal elements stay CPS3 and rigid profiles stay R2D2. The INP writes one element block and one
per-region ELSET/section per type. Changing the family requires a new mesh; changing a coefficient
reuses the mesh and the reviewed fixture but stales the deck.

**File documents and Close.** Models created or opened from the File commands live in an internal
*File documents* owner that has no archive or delete control, so they stay editable even when a
project group is archived. **Close model** on the Dashboard ends only this tab's document session and
names the document it will close; recent files, the saved model and any queued analysis are
unaffected. If the file on disk is behind the working head, Close offers **Save and close**,
**Close without saving** or **Cancel**. Save, `Ctrl+S`, Save As and Save and close all commit a valid
field edit first and then write the exact revision the workspace just saved. A model stranded in an
archived group can be recovered with **Recover as an editable copy**, which creates a distinct
editable model and leaves the original archived.

In the workspace, choose a region and use **Assign from the material library**. A new drawing starts with empty assignments. Leave an air cavity unfilled. To define another material, open the library, create or import the material, then return to the region. Each assignment pins a library version in the model. **Adopt vN** updates a pin explicitly. Existing documents and historical results retain their original material values.

### Partition one seal region into materials

The **Components** stage can split one material-bearing seal region into independently selectable
child regions that share bonded, conforming interfaces. The operator draws projected guides on the
viewport; the browser never edits triangles or FE labels. This is a material partition, not a
physical gap.

1. Select a section region in the Components list (or click its face). The target is stated beside
   **Partition region**; the selection is highlighted and does not route away from Components.
   **Assign material to this region** opens the Materials editor explicitly.
2. Click **Partition region**, then click two arbitrary points across the target wall. The guide does
   not need to touch the boundary or be typed as X/Y. The server intersects the guide's supporting
   line with the canonical analytic boundary, selects the material intervals the drawn segment actually
   touches, and extends them to their true boundary hits. A short stroke inside one wall cuts that wall;
   a stroke through both walls of a hollow seal selects both, producing two regions in one commit.
3. The preview reports the authoritative region count and areas. A single radial cut that opens an
   annulus but leaves one connected region is kept as a draft and **Apply partition** stays disabled;
   draw a second cut. A guide outside the target material is a visible no-hit. A mixed draft also
   identifies guides whose seams do not yet separate two children; remove the indicated guide or
   complete the other wall. **Remove guide** removes an individual stroke, **Undo last guide**
   and **Redo guide** step through the draft strokes, **Cancel cut** clears the draft, and **Esc** cancels from the
   viewport. Precision XY entry is an optional accessible alternative; it adds a guide, it is not
   required.
4. **Apply partition** saves one revision atomically. Each child inherits the parent material and a
   stable CAD ID and keeps analytic line/arc/spline edges. The internal seam is excluded from exterior
   contact and is shared by one element on each side. Choose a registered library material for either child. The assignment saves automatically.
5. The topology change produces a new mesh digest. Regenerate the mesh and re-review the fixed nodes;
   a prepared deck and its FE-node fixture are not transferred by coincidence. A child can be
   partitioned again.

A rejected or incomplete arrangement leaves the revision count, setup and source drawing unchanged.
Line, circular-arc and clamped spline boundaries, including fit-point and closed non-periodic
fit-point curves, are supported; genuinely periodic and unclamped spline
variants are rejected by name rather than approximated. Partitioning is disabled on submitted (locked)
snapshots, 3D previews and revisions with unsaved edits; save first.

### Permanent deletion

The default file-workflow Dashboard has no project grid or per-card delete control, so permanent
deletion is not exposed there. The existing model/group API keeps its typed-confirmation dialog
contract, impact counts, active-work refusal, shared-drawing rules and cleanup journal for callers that
still use it. Nothing is deleted by navigating the new lists.

## 4. Reading results

### Current value on the graph

The force and pressure graphs write the current point's values on the figure: a callout at the point
(x, y) and a corner box naming both axes with their units, for example *1 Displacement (mm)* and
*12 Force (N)*. They follow the displayed frame or the sample you pick, and move to the opposite corner
so they never cover the point. Hovering still shows any other point.

### Progress and deformed profile export

The Results banner shows the fraction of the submitted step durations reached by accepted Abaqus increments. An unsuccessful attempt marked U leaves the percentage at the last accepted time. A completed solve reaches 99%. A complete published result reaches 100%.

Select a measured frame, enable **Deformed geometry**, set the deformation scale, then choose **Export displayed profile (DWG)**. The drawing uses model XY coordinates in mm and includes the outer seal, cavity boundaries and rigid panel profiles. The frame and display scale appear in the filename. A profile with missing nodal displacement uses the viewport's reference-position fallback and carries the layer suffix INCOMPLETE-U. Zoom, contour colours and pressure arrows do not change the exported profile.


- **Variable** is U (displacement). **Component** selects the magnitude or |U1| / |U2| / |U3|. Component
  contours use the absolute value; the probe field reports the signed value.
- **Simulation type.** A coloured tag above the run name, on the results and the
  diagnostics page, names the simulation: 2D compression, 2D insertion force, 2D holding force with
  its steps Insertion → Withdrawal, 3D Welt, 3D OTR or 3D clip installation, each
  in its own colour.
- **Partial results after a failed or cancelled analysis.** When the solver
  ends unsuccessfully but left a readable ODB, the run keeps its **Failed** or
  **Cancelled** badge and exposes **Partial results** from the Dashboard and the
  workspace response list. The worker queues one extraction-only attempt
  automatically; **Extract available results** (diagnostics) and **Retry
  extraction** never relaunch the solver. Results opens paused on the last
  readable saved field frame at its actual step and time, with a compact notice
  naming the step, the last saved local and total time and the solver
  diagnostic. The notice leads with where the run stopped, for every simulation
  type: for example **Stopped in Closing at 7.20 of 10.00 mm (72.0 %)** for a
  2D stroke, or the share of the step for 3D Welt and OTR, which have no single
  stroke. Clip installation states its clip travel in mm. The millimetres come
  from the measured history where the result has it; otherwise they follow the
  step's linear ramp and are labelled as such. A tag per planned step shows it
  as finished, stopped or not started. When the force curve reaches further than
  the last saved shape (fields are saved less often than history), the notice
  says how far each goes. Earlier frames remain available and playback only visits
  published frames. A planned step that never ran stays visible in the curve
  selector as unstarted rather than being shown as measured. A frame that
  carries only some fields keeps the missing quantities unavailable. If only
  native history is readable, the result opens as **history only** with field
  visualization unavailable; an initial-state-only ODB is labelled as such.
  The last reported solver increment and status time are shown separately and
  are not a failure time. A partial result can be reopened from its
  `-partial.aqresult` file in a fresh installation.
  During a retry, an open Results view keeps reading the generation it started
  with; it never mixes the old index with new frame bytes. A successful retry
  becomes visible as one complete new generation, and a later cancelled or
  stale attempt cannot replace it. The **Cancelled** and **Failed** badges are
  read from the actual solver outcome, and a legacy package that lacks that fact
  says **Unknown** rather than guessing.
- **History-only and incomplete results.** A result with measured history but no
  usable field frame opens directly on the latest measured step with the CLD
  curve and its exports; playback, scrubbing, field selection and probing are
  not offered, and no `Closing` frame is invented. A single initial-state frame
  is shown as one still image. A header-only frame with no finite measurement is
  recorded as unreadable and never becomes the last result.
- **Door-pressure identity.** Pressure, `CPRESS`, `CNORMF`, the arrow, station
  readout, chart and CSV are joined by the instance-qualified FE node identity,
  not by array position. If a frame's samples are duplicated, belong to another
  instance, or cannot be matched to the selected profile, the spatial values and
  the CSV are suppressed with a reason instead of being attached to the wrong
  node. A missing value stays blank; a measured zero stays zero.
- **Result multiplier.** Above the right-side response charts, one labelled
  **Result multiplier (×)** and **Reset to ×1** apply a single dimensionless
  factor to the displayed engineering response: the closing force curve,
  door pressure, `CNORMF` components and magnitude, and the stress contour.
  It applies exactly once and never changes stroke, station, displacement,
  geometry, material assignment, mesh or the recorded force basis. ×0 displays
  zero for measured responses and leaves missing data missing. Negative,
  non-finite and blank values are rejected with a localized reason while the
  last valid factor stays on screen. The factor resets to ×1 on every newly
  opened result, including a portable file. It is separate from the geometric
  deformation scale and from the reporting width.
- **Colour range** applies independently to displacement and stress. Displacement magnitude and U
  components start at a fixed **0–5 mm**; von Mises and the stress components start at **0–0.50 MPa**.
  `Fixed` is a display default, `Auto` uses the measured run-wide maximum for that quantity, and
  `Manual` accepts an editable minimum and maximum with the displayed unit. **Reset range** restores
  the default. A blank, non-finite or inverted pair is rejected locally and the last valid render
  stays on screen; zero is a valid minimum. The range never rewrites solver values.
- The legend shows both endpoints with units and marks values clipped above the maximum or below a
  positive minimum. Probe readings, the chart and the exported CSV are never clipped.
- The contour palette is one saturated blue–cyan–green–yellow–red scale shared by the viewport,
  actor colours and legend. Material colours and chart axes are separate.
- A rigid panel has no integration-point stress but still moves with its measured nodal U; its
  stress-free surface keeps a neutral stroke and a contour is not invented for it. A node without a
  measured U stays at its base position and the probe says the value is unavailable.
- Probes are labelled `instance · kind number`. Labels are never mixed across instances.
- **Unavailable outputs** lists variables that were not requested or could not be extracted. A missing
  value is never shown as zero.
- The camera, zoom, pan and colour scale stay fixed for the whole run. Playback never refits
  automatically; use **Fit and reset view** (F) to return explicitly. Stepping, scrubbing, playback,
  component changes and the deformed/undeformed toggle keep the camera. Each quantity's colour scale
  and legend come from measured run-wide values and do not change between frames.
- **Mirrored half** stands beside **Field** for 3D Welt and 3D OTR results. Both simulations solve half of
  the seal and hold its start section in the symmetry plane (XY plane, Z = 0). The switch draws the other
  half as a mirror image, so the picture shows one whole unit. It is on by default, also for finished and
  partial results and in the live picture of a running simulation. It only changes the picture: colours,
  labels, curves, CSV and exports stay those of the simulated half, and a probe on the mirrored half names
  the node or element it is a copy of. Results of early versions without the symmetry condition start with
  it off; when you switch it on, a note says that the halves may not join. The view is fitted again when you
  switch, unless you have turned, moved or zoomed it. The STL export has its own option.
- **Labels**, the eye button at the right of every picture, hides what is drawn over the parts: guide and path
  lines, the bend angle, arrows, contact and clearance marks, hole markers, axes, scale bar, the name of the
  view and the text at the pointer. The parts, the mesh, the colours and the colour legend stay. Labels are
  shown by default. The choice applies to the setup, results and the live picture, and is remembered on this
  PC; it never changes a model, a result or an export. What a tool needs stays while you use it: the line of a
  cut or wall, fixed nodes being selected, and the lines and holes of the clip tools. The outline of the
  selected part, edge or node stays until you press **Esc** in the picture.
  Ticking **Pressure arrows** shows hidden labels again.
- **Mesh edges** are on by default in Results and remain an independent toggle. On a 3D result they are
  left out while they would hide the colours; the legend then says **Zoom in to see the mesh edges**.
  **Material outlines**
  is an independent display preference, off by default: it draws each material's perimeter in the
  material colour and every internal interface between two different materials as one thicker neutral
  line, with a compact swatch/name legend and an interface count. It follows the displayed frame's
  displacements, the Deformed toggle and the deformation scale, never changes the field, range, probes
  or exports, and is unavailable (with the reason shown) for a legacy result without regional material
  data. **Play frames** starts
  paused. **Loop** is on by default: after the last displayed frame is held for one playback interval,
  playback wraps to the first frame and repeats. Turn **Loop** off to stop on the final frame. Pause
  and scrub work at any time; a failed frame leaves the last valid scene visible and names the frame.
  The slider keeps its own stable track, while frame count, time, load/error status and Loop occupy a
  fixed status row, so a pending frame cannot reflow the controls. Zero- and one-frame runs show a
  static frame and never start a timer.
- **Panel response** plots the selected step's reference-point reaction projected onto that step's own
  motion direction against the step-relative travel. The full description (step direction, panel and
  unit, for example “Door panel reaction along closing direction (N)”) is shown as a wrapping caption
  immediately above the plot, and the rotated Y axis uses a short unit-bearing title such as
  “Force (N)” so it fits the plot height at every window width and at 200% zoom. The readout under the
  chart names the step, role,
  instance and RP label, the actual direction **d** = (dx, dy) and its angle counterclockwise from
  global +X, and the force basis. Body seating and Closing therefore use different axes; the body's
  upward seating is never projected onto the door's closing direction. A legacy record without step
  metadata is labelled as such instead of borrowing another step's direction.
- **Multi-W/S door pressure.** Choose a door profile to see its pressure graph and arrows or export its nodal pressures. A continuous door shared by several strips has one profile. Results with separately recorded door and body pressures also open on the door side.
- **Door contact pressure** appears below the force–displacement response when the submitted deck
  requested it. The graph plots the displayed frame's door-side nodal `CPRESS` in **kPa** against
  cumulative distance along the selected door profile in **mm**. Profile orientation and stations are
  derived once from the ODB's own R2D2 connectivity (an open chain starts at the
  lexicographically smallest endpoint `(x, y, nodeLabel)`), so translating or rotating the door,
  reversing connectivity, changing frames or zooming does not move the axis. `p_kPa = 1000 ×
  CPRESS_MPa` is the only conversion; reporting width, solver thickness, force normalization and
  Reverse Y never scale it. The station readout also shows the native MPa value. A profile selector
  appears when more than one connected door profile qualifies.
- **Pressure arrows** sit with the other field controls below the white
  viewport, next to **Mesh edges**, **Node markers** and **Deformed**. One
  independent toggle serves every field, including von Mises and `CNORMF`; off
  removes the shafts, heads and arrow-scale key immediately and across
  playback, step and field changes while the pressure graph and station
  selection stay usable. The arrow direction is the same node's measured
  `CNORMF` in the assembly frame, normalized. **Automatic (screen size)** is
  the initial calibration: the run-wide raw maximum maps to
  `clamp(24, 0.10 × min(viewport width, viewport height), 80)` CSS pixels and
  every arrow is `reference × |displayed pressure| / raw maximum`, so zoom
  never changes the screen length and a viewport resize recomputes it.
  **Manual (model mm)** uses the editable calibration **10 kPa = [5] mm**;
  `L_mm = |displayed pressure| × calibration / 10` and the tip is the
  deformed model tail plus the normalized direction times that physical
  length, projected with the current camera. DPR, zoom, pan and deformation
  exaggeration therefore do not change the physical calibration, and a short
  arrow's head stays inside its tail-to-tip span. Arrows are not pick targets,
  never enter Fit bounds and never change the field, probes or artifacts. A
  measured pressure with no `CNORMF` direction stays on the graph without an
  arrow. Hovering or selecting a graph station identifies the same node on the
  door and shows the profile, station, pressure in kPa, native MPa and signed
  `CNORMF` components in N. Measured zeros remain a zero line; missing samples
  break the line; conflicting duplicate observations are withheld and counted.
- **CNORMF (contact normal force)** is selectable in the field list when it was measured. The
  contour is the nodal magnitude in N and the probe keeps the signed Fx/Fy components. The door-side
  contact domain is labelled from the submitted definition (the app's door–seal pair, or a
  general-contact aggregate for an external ODB); the same node label in the seal, body or a rigid
  reference point is a different identity. A missing pressure or force field stays explicitly
  unavailable and is never estimated. Results produced before this feature and DEMO results show
  "Door-panel contact pressure is unavailable" while the force–displacement curve, exports and
  original artifacts stay readable.
- **Displayed signs** reverses the X and/or Y sign for reading. It changes the chart and the exported
  displayed curve only; the stored results are never rewritten. When Reverse Y is on, the panel states
  that the Y axis is inverted for display and that the raw solver force is unchanged.
- **Export load CSV (2 rows)** downloads a spreadsheet-ready CSV with the engineering label in
  column A and numeric samples from column B. Row 1 is `stroke(mm)`, the step-relative measured
  displacement magnitude √((U1−U1₀)²+(U2−U2₀)²) from a valid common reference sample. For insertion and
  holding force it is the travel along the step direction, because the panel may move sideways. Row 2 is
  `F (…)`, the signed projection already normalized by the recorded basis — `F (N/100mm)` for the
  default 100 mm represented width, `F (N/80mm)` for 80 mm, `F (N/mm)` for a per-length result and
  `F (N)` for a legacy result whose represented width is unknown. The values are never rescaled a
  second time. The **stroke interval** is editable (default **1.0 mm**); the grid is built from
  integer indices and the exact last measured stroke is appended once when it is not already on the
  grid. At a measured stroke its value is used; between two adjacent valid samples the value is
  linearly interpolated. A missing stroke or ordinate, an unreadable block or a step boundary
  breaks the bridge: the affected sample stays an empty cell. If the step has
  a dwell with different loads at one stroke or an unload/reload, uniform resampling is ambiguous:
  the action explains why and **Original ordered samples** exports the acquisition-ordered rows
  instead, including a row whose stroke is missing. Reverse X never negates the exported stroke;
  Reverse Y is applied exactly once to the force. The active multiplier is applied exactly once and
  the filename carries `-x2`, `-x0.5` and `-partial` markers when they apply. The filename also names
  the panel, step, basis, interval and sign.
- **Export door pressure CSV (2 rows)** downloads `door station(mm)` and `CPRESS (kPa)` for the
  selected door profile at the **displayed** frame. The **station interval** is editable (default
  **1.3 mm**); interpolation is against arc-length station, not time or global X. The measured end
  station is appended once. Missing samples stay empty and a measured all-zero profile is valid.
  **Original profile nodes** keeps every measured node, including a narrow peak that a coarse uniform
  grid can miss. Switching profile, scrubbing, a delayed frame or a profile whose pressure array does
  not match the frame changes the chart, the exported bytes and the filename together; an unavailable
  or mismatched array disables the action with the reason. A missing or shortened station axis
  disables spatial plotting and export with a specific reason instead of inventing station zero.
  The active multiplier appears once in the ordinate label and the filename marker. The filename also
  names the profile, frame, step and interval.
- **Download history CSV** keeps the raw signed components and original artifacts unchanged; all
  display sign controls and export spacings live only in the browser.
- Results produced before the projected door panel response existed still open: the chart shows their
  original signed U2/RF2 and says so.

## 5. Abaqus only, with identifiable history

New submissions run Abaqus/Standard and require a configured launcher and a solver entitlement. The
execution-mode and synthetic-scenario selectors have been removed. An explicit `DEMO` submission is
rejected with an actionable message and queues nothing, and a queued legacy DEMO job is retired with a
written diagnostic instead of being converted or relaunched.

Historical DEMO rows, result views, exports and their
`DEMO — synthetic results, not an Abaqus analysis.` label remain readable. Never use historical DEMO
output for design decisions or material-model validation.

## 6. Error messages

| Message | Action |
|---|---|
| Abaqus launcher not configured | Set the launcher environment variable and restart the application. |
| DWG reader unavailable | Restore `integrations/dwg/bin` from the repository. No CAD converter is required. |
| This DWG version is not supported by the installed reader | Export the drawing as DXF, or open and re-save it in a supported AutoCAD version. |
| Unreadable drawing unit code | Set a recognised unit in the CAD header; the importer never guesses. |
| A section point exceeds the XY tolerance | Import automatically sets Z to zero for section points from −0.01 to +0.01 mm, inclusive, after unit conversion. For a larger offset, locate the indicated layer and handle in CAD, flatten the section curves to world XY in a copy and import the copy. |
| Converted coordinate is outside the ±1e6 mm range | Check the declared unit instead of rescaling the drawing. |
| Drawing metadata is inconsistent | Correct `$INSUNITS`/`$MEASUREMENT`; the unit header is authoritative and the conflict is recorded. |
| Unsupported DXF entities | Explode blocks and export `LINE`, `ARC`, `CIRCLE`, `SPLINE` or closed `LWPOLYLINE`. |
| Spline knot vector length must equal control points + degree + 1 | Re-export the curve; the file stores an inconsistent B-spline definition. |
| Spline endpoints disagree with its vertices | Re-export the drawing so the spline ends meet the adjoining curves exactly. |
| Every seal edge must belong to a material region | Fix the drawing so every edge belongs to a region. |
| Assign the seal role and a material to every section region | Resolve unassigned regions in Materials. |
| Requested mesh exceeds the pilot mesh budget | Increase the global element size. |
| The active mesh file is missing or unreadable | Generate the mesh again in Mesh, then select the fixed nodes again in Mounting. Completed runs stay readable. |
| Degenerate or inverted element | Change the element size or repair the boundary. |
| A guide does not cross the target material | Draw the stroke across a wall of the selected region; the preview names the unused guide. |
| The cut crosses a cavity | Use separate cuts that stay inside the material. |
| This boundary curve cannot be split safely | Check whether the spline is periodic or unclamped. Lines, circular arcs and supported clamped splines can be split. |
| The deletion impact changed after it was previewed | Refresh the deletion impact using the management API before confirming the archived item. |
| Unknown / worker disconnected | Inspect the run directory logs and processes; see the recovery document. |

## 7. Known limitations

- Compression uses 2D plane stress. The dedicated 3D Welt analysis supports one extruded seal with an arc-and-tangent guide. Historical 3D preview models open as previews.
- Deformable regions use CPS3 / CPS4R. The door and, in two-step analyses, the body use R2D2 rigid elements.
- Contact is hard. Door ↔ seal, body ↔ seal and seal ↔ self coefficients are independent; the interior
  bonded partition seam is not exposed and rigid-to-rigid contact is excluded.
- Partitioning accepts one projected operation with one or more straight guides on one
  material-bearing seal region at a time; it can produce two or more children. Line and
  circular-arc boundaries and clamped control-point or fit-point splines are split analytically,
  including closed non-periodic fit-point curves. Periodic or unclamped splines cannot be split.
  Slivers and mixed arrangements containing missed or unfinished seams leave the revision unchanged.
  A one-region draft stays editable; remove a guide, undo the last draft guide or cancel it.
  After Apply the new revision is immutable: continue from an earlier revision or delete through the
  normal deletion rules.
- Fragments created by a cut have no FE-node fixture transfer: remesh and re-review the fixed nodes.
- The fixed nodes are a mesh-node selection; a mesh-changing edit still requires a new mesh and a
  reviewed fixture, because coincident node numbers are not proof that an old selection is right.
- Splines are imported exactly, but a spline is meshed through its declared chord tolerance when OCC
  cannot take the exact B-spline (closed or periodic curves). The default tolerance is 0.02 mm.
- A DWG is read by the packaged native reader. If the helper is incomplete the import names the missing
  packaged component and asks you to restore `integrations/dwg/bin`; no ODA installation is required.
- Licensed synthetic door-only, oblique two-panel and partition cases have run. Check the model, warnings and measured quantities for each case. Mesh/time sensitivity and physical correlation require separate evidence. [Engineering validation](engineering-validation.md)

## 8. Where data lives

Data is stored in `%LOCALAPPDATA%\SimplifyAbaqus`. The directory keeps its original name on purpose so
existing projects stay visible. See [migration-and-recovery.md](migration-and-recovery.md) for backup
and restore.

## Insertion force

Choose **2D insertion force** to measure only the force that pushes the panel into the seal. The simulation has one step, **Insertion**. It stops at the installed position, and the panel is not pulled out. Import, roles, materials, mesh and contact work as described under Holding force below. The differences are:

- The nodes selected in **Mounting** hold the seal for the whole run.
- Retaining walls are optional. Draw one or two only when the real part has faces that support the seal.
- **Motion** has the insertion stroke, direction, duration and the transverse motion. New models start with 12 mm in 1 s; review them for the actual drawing.
- The result reports the **Peak insertion force** with the insertion travel where it occurred. Resistance to the push is positive. The force is stored at every 0.1% of the stroke, more often than the frames, so that a sudden release does not hide the peak.

**Motion → Motion to simulate** changes the model between **Insertion only** and **Insertion → withdrawal**. The mesh, fixed nodes and materials are kept. The deck must be prepared again. See [manual chapter 14](manual/en/14-insertion-force.md).

## Manual inside the application

Each simulation has its own manual: what it answers, what you need, every step with its fields and limits, a check before the run, how to read the result, and messages with their remedies.

- **Manual** in the setup panel opens the text at the step you are on. It covers only the drawing field, so you can fill in the fields while you read.
- **How to read this**, on the results page, opens the part about reading the results of that simulation.
- **Manual** in the sidebar opens the whole manual as a page, with its list of chapters.

The manual follows the language of the application and works without a network connection.

## Holding force

For a multipartition seal, open **Materials → Material region**. Every detected seal region is listed, including enclosed outlines. Select the top-left region and its sponge card, the remaining rubber region and its solid-rubber card, then the enclosed insert and its metal card. Selecting a region switches to individual-region picking and highlights its boundary. An enclosed region starts unfilled because an outline alone cannot distinguish an insert from a void; assigning a material fills it. Filled neighboring regions share mesh nodes and remain one bonded weatherstrip. Use the assigned material names in the region list to review every region before meshing. This also works on an already imported model; reimport is unnecessary.



Create a **2D holding force** model and import the DWG/DXF section containing the weatherstrip and insertion panel. Keep the internal metal as a bonded material region of the weatherstrip; assign its own material with the existing partition/material tools. Assign the open rigid profile the **Insertion panel** role.

In **Components → Retaining walls**, use **four clicks, then Apply**:

1. Choose **Draw two walls**. Click on the drawing; do not drag.
2. Click the start and end of wall 1 (clicks 1 and 2).
3. Click the start and end of wall 2 (clicks 3 and 4). The prompt tells you which point comes next.
4. Review both lines and choose **Apply retaining walls**. Until you apply, they are only a preview.

The small diagram shows two separate walls with an opening between them for the insertion panel. Use the actual drawing dimensions; do not cross the rubber, the panel or the other wall. **Undo last point** removes one click. **Cancel changes** restores the saved walls. **Redraw both walls** starts a replacement preview.

For precision, expand **Adjust exact coordinates (optional)**. A vertical wall has equal Start X and End X; a horizontal wall has equal Start Y and End Y. Coordinates are in mm. Apply after editing. Walls stay fixed in both simulation steps. Applying a wall edit creates a revision and requires a new mesh.

Generate the mesh, then select the **Insertion-only restraint** nodes in Mounting. Those weatherstrip nodes are held during Insertion and released during Withdrawal; both rigid walls stay fixed. Contact uses separate panel–weatherstrip, wall–weatherstrip and self-contact coefficients (initially 0.7).

Motion sets the insertion direction, insertion stroke/time, withdrawal stroke/time and transverse motion. **Free** matches the supplied reference: panel rotation is held, but movement perpendicular to the insertion axis is free. **Guided** constrains that perpendicular motion. Withdrawal runs in the opposite direction from the inserted state; its target is insertion stroke minus withdrawal stroke. New models start with 12 mm in each direction and 1 s per step; review these for the actual drawing.

Save the model and submit through Results. The result opens on Withdrawal; select either step to inspect its force–displacement curve. **Peak measured holding force** is the maximum signed withdrawal reaction among recorded samples, with its withdrawal displacement. The fully withdrawn endpoint is not the holding force. The force is stored at every 0.1% of each stroke. The force basis is explicit: N–mm–s–tonne, 1 mm solver thickness by default, and either the selected reporting width (initially 100 mm) or N/mm. The display multiplier scales the readout; axis inversion does not change the peak. Partial and missing evidence remain identified.
