# 9. Troubleshooting

[Manual contents](README.md) · Previous: [8. Read and export results](08-results-and-exports.md) · Next: [10. Reference](10-reference.md)

Start with the message itself: every disabled button and every failed job names the cause and the stage
that owns it. Hover a grey quick-action button or an empty circle in the workflow to see it.

## 9.1 Import

| Message or symptom | What to do |
|---|---|
| *LWPOLYLINE … is open. Close the contour or explode panel profiles into LINE/ARC.* | Panel profiles must be `LINE`/`ARC`. Explode the polyline in CAD. Seal outlines must be closed. |
| Two curves cross or overlap; red handles shown | Split the curves at their shared end points in CAD. Use **Problem curves** to zoom to them. |
| *No closed seal* | The drawing has only open curves. Close the seal contour in CAD. Gaps are never bridged automatically (only end points within 0.02 mm are joined; change it in Settings → **Drawing import**). |
| *A section point exceeds the XY tolerance* | Points within ±0.01 mm of Z = 0 are flattened automatically. Flatten the drawing to world XY in a copy and import that. |
| *Unreadable drawing unit code* / coordinates outside ±1e6 mm | Fix `$INSUNITS` in CAD. The importer never guesses the scale. |
| Unsupported entities | Explode blocks; use `LINE`, `ARC`, `CIRCLE`, `SPLINE`, closed `LWPOLYLINE`. |
| This DWG version is not supported | Save as DXF, or re-save in a supported AutoCAD version. |
| A region you expected to be rubber appears empty | Enclosed outlines start as cavities. Assign a material to fill it. |

**Automatic drawing repairs** (small line overruns, restored arcs) are listed in Import and Components
with the CAD handles and distances moved.

## 9.2 Setup and readiness

| Reason shown | Owning stage |
|---|---|
| *N components have no role* | Components: set Weatherstrip seal / Door panel / Body panel / Insertion panel. |
| *Assign the seal role and a material to every section region* | Materials. |
| *No door panel is assigned* | Components (2D compression needs one door panel). |
| *Review the fixed nodes* / zero fixed nodes | Mounting: select nodes again after every new mesh. |
| *The fixed nodes changed* | Another tab or a regeneration changed them; review Mounting and prepare again. |
| A required number was cleared | A blank required field is invalid. Type a value or press Escape to restore the saved one. |
| Door intersects rubber at the start | Move the panel in CAD so it starts clear of the seal. |
| *The path stops short of the seal* | Warning only: increase the stroke if contact is intended. |
| Holding: wall collides with the panel path | Redraw the walls or change the motion. With **Guided** motion this blocks preparation. |
| OTR: starting wall intersects the seal | Increase the wall starting distance or change the starting angle. |

## 9.3 Mesh

| Symptom | What to do |
|---|---|
| Inverted or collapsed element | Change **Global size**, for example 0.4 mm instead of 0.5 mm, and generate again. |
| Both quad attempts fail | Clear **Recombine triangles into quads** for a triangle-only mesh. |
| *Requested mesh exceeds the pilot mesh budget* | Increase the element size or reduce local refinement. |
| Warning triangle on Mesh | Some elements have poor corner angles. Zoom to thin walls and contact zones; refine locally. This is a review prompt, not proof of a failure. |
| Fine nodes cluster at small corners | Turn on **Resample section boundaries**. |
| Regenerate asks for confirmation | A reviewed fixed-node set exists; regenerating clears it. Choose **Regenerate**, then review Mounting. |

Finer is not always better for nonlinear contact: a much finer mesh can converge worse. Compare two or
three sizes.

## 9.4 Solver and extraction

| Symptom | What to do |
|---|---|
| *Abaqus launcher not configured* | Settings → Abaqus solver: **Browse…** to your `abqXXXX.bat`, **Check**. |
| Waiting for a licence | The run waits with its last phase shown. Check the licence server. |
| Convergence failure / excessive distortion | Open diagnostics, look at the last converged frame and the named node or element. Typical fixes: finer mesh at the contact, smaller stroke, check fixed nodes, check material data (compare curves). Prepare a new deck. |
| *Extraction failed* with *Solver: Succeeded* | Click **Retry extraction**; the solver is not rerun. |
| Run failed but a partial result exists | Open **Partial results** to see how far it got. |
| *Unknown / worker disconnected* | Check the Windows processes and the run folder before resubmitting. See [migration and recovery](../../migration-and-recovery.md). |
| The browser and API do not match | Reload the tab, or close Abaqus-Lite and start it again. |

## 9.5 Frequently asked

**Do I need Abaqus to learn the workflow?** No. You can import, mesh and prepare decks without it. Only
**Run** needs a launcher and licence.

**Why is this PC not on the newest version?** The first line of the Dashboard shows the version and the reason. Close
the window before you start Abaqus-Lite again: a double-click while it is open only brings it to the front. If there is no
version line, the installation is older than 16 December 2026. Close Abaqus-Lite, open PowerShell in its folder and run
`git pull` once. A message there names the cause: a sign-in, no connection, or changed files.

**Where are my files?** Models and results are where you saved them. The database and settings are in
`%LOCALAPPDATA%\SimplifyAbaqus` (Settings → **Open data folder**).

**I changed a material card. Do old results change?** No. Each model pins a card version; use
**Adopt vN** to move a model to the new version.

**Why is my force so large?** Check the reporting width W (100 mm by default), the multiplier, the
units of E or C10 (MPa) and whether too many nodes are fixed.

**A new version is shown, but a restart does not install it.** Read the first line of the Dashboard; it
names the reason. A job that is running or waiting for a license comes first: when it has ended, close
Abaqus-Lite and start it again. If the line names files, close the program that has them open.
