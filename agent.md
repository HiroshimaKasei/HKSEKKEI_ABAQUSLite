# Current agent handoff

Updated 22 December 2026 for the switch that hides lines, angles and labels, the mirrored half of the 3D bends, the bend direction, updates that were found but not installed, the insertion-force simulation, the setup layout and the manual inside the application (see below). Earlier documentation baseline: commit 193b653. At entry the only untracked path was .codex/; preserve this local configuration and do not commit it by default.

## Start here

1. Read [AGENTS.md](AGENTS.md), then inspect git status and recent commits. The user's current request determines scope.
2. Use the [documentation index](docs/README.md) to find the relevant operating guide, implementation entry and engineering evidence.
3. Treat [historical handoffs](agent-history.md) and dated report entries as history. Do not rerun their old next steps without checking current code and authorization.

## Implemented state

| Workflow | Current behavior | Main implementation |
|---|---|---|
| 2D compression | Single/multiple seals, shared panel motions, Closing or Body seating then Closing; plane-stress implicit dynamics | [deck.py](integrations/abaqus/deck.py), [multiple.py](integrations/abaqus/multiple.py) |
| 2D insertion force | One Insertion step, `analysis.mode = "insertion_force"`; fixture held for the whole run, 0–2 fixed walls; shares geometry, mesh identity and deck code with holding force | [holding geometry](packages/engineering/holding.py), [holding deck](integrations/abaqus/holding.py) |
| 2D holding force | Insertion then Withdrawal, two fixed retaining walls, insertion-only fixture, free/guided transverse panel motion | [holding geometry](packages/engineering/holding.py), [holding deck](integrations/abaqus/holding.py) |
| 3D Welt followability | Partitioned solid sweep, prescribed base guide bent right, left, up or down, nonlinear static step | [Welt geometry](packages/engineering/welt.py), [Welt deck](integrations/abaqus/welt.py) |
| 3D OTR followability | Bonded footprint, fixed floor, wall seating then followability, free overhang | [OTR geometry](packages/engineering/otr.py), [OTR deck](integrations/abaqus/otr.py) |
| 3D clip followability | Straight extrusion, steel clip plates tied to a clip face, rigid STL/STEP panel, one implicit dynamic step driving each clip to its hole | [clip geometry](packages/engineering/clip.py), [clip deck](integrations/abaqus/clip.py), [panel store](services/panels.py), [setup UI](apps/web/src/features/clip/ClipSetup.tsx) |

The Materials → Material region selector is shared by all workflows. It lists enclosed unfilled faces as well as assigned regions. Assigning a card fills an enclosed insert; clearing it restores a void. Conforming interfaces share nodes, including at each longitudinal station in 3D. Geometry cannot determine actual rubber grades or whether an enclosed outline is metal or a cavity.

Holding decks cap each step's maximum increment at duration/1000. The angle-quality report is diagnostic; the existing bounded geometric meshing recovery is implemented. Thin-feature/contact-aware candidate generation, licensed datacheck orchestration and automatic solver retries remain proposals in [holding-mesh-strategy.md](docs/holding-mesh-strategy.md).

## Evidence and limits

- Latest recorded workflow slice: 54 targeted Python tests, 3 multipartition browser cases and frontend typecheck passed. The preceding holding material-selector slice recorded 60 Python passes / 3 skips, 3 holding browser passes, translation parity (1,370 keys), encoding and build success.
- Last recorded full Python baseline: 617 passed / 32 skipped on 10 December. Later targeted runs overlap; do not add their counts or describe them as a new full-suite run.
- Last recorded built frontend: f008de1a6634. That is historical build evidence, not a live health check. This documentation turn did not restart production.
- Supplied holding recovery run f429676e-e123-4ce0-ab43-eae297e3f5db completed and extracted 102 frames. This does not establish force convergence or physical correlation.
- NONAME_3 preparation used provisional materials/walls/fixture and did not launch a solver. See [engineering validation](docs/engineering-validation.md) for exact run IDs, measurements, units and limitations.

## Next executable engineering slice

For the supplied holding model, obtain the actual sponge and solid-rubber library grades and confirm the physical retaining walls, insertion direction, transverse freedom and temporary fixture. Inspect the intended saved revision and drawing digest before editing; the Downloads drawing and saved import previously differed. Apply the approved setup to a new editable revision, review the mesh and fixture, save and prepare the deck. Run licensed verification only within the current user's authorized scope, then assess force, travel, energy and mesh/time sensitivity separately. Keep proprietary and native artifacts local.

If the task is meshing development, start with the outstanding candidate controller in the holding design. Do not reimplement the November boundary-distance fix or existing six-attempt recovery from the old meshing assessment.

## Updates that were found but not installed (22 December 2026)

[checkout_update.py](scripts/checkout_update.py) `Plan` decides what an update may replace; `close_idle_workbench` in [serve.py](scripts/serve.py) says why a server was kept; [version.py](services/version.py) turns both into the state on the Dashboard (`busy`, `in_use`, `install_failed`, `still_running`). Causes and checks: [implementation report](docs/implementation-report.md).

- **A client always updates with its old updater.** Never add a tracked file at a path that older versions ignored or created: the old updater refuses it. That is why the practice drawings are in `examples/practice`.
- **Open.** The reported PC itself was not seen. If it still does not update, its `.local\update.json` and newest `.local\logs\server-*.log` give the reason.

## Quicker processing after the solve (23 December 2026)

- **Request.** Shorten the time from the end of the solve to the finished result; it used one core.
- **Behaviour.** Block reading, one reader process per logical processor of the PC (`readers_for`, fewer when more would not help), one hash check instead of repeated parsing, packing on several threads. Stored bytes are unchanged; keep it that way and compare with an old reading when touching [extract_odb.py](integrations/abaqus/extract_odb.py).
- **Trap.** Keep the object returned by `getScalarField` alive while its `bulkDataBlocks` are read; Abaqus reuses the memory otherwise. `_mises_agrees` guards it.
- **Next slice, if more speed is wanted.** The frames are still JSON text (1.3 GB for a 195 MB ODB). A binary format would shrink them and speed up opening, but needs a new format version in the viewer, exports and `.aqresult`.

- **Checks.** Python: 869 passed, 33 skipped (new: `tests/test_fast_extraction.py`). Browser: 281 passed, 34 skipped, 4 failed with five groups side by side. The three selection and picking tests pass alone. The queue test then failed once in 2 with a dropped connection (`socket hang up`) and passed 5 of 5 after that; the version before this change drops the connection too, 1 of 5. In the first failure the dashboard showed no runs within 5 s; this was seen once and its cause was not found. Translation, encoding, type check and build passed.
- **Open.** Playwright's requests sometimes meet a connection the server has just closed; an old weakness of the browser suite.

## Next simulation without waiting (23 December 2026)

- **Request.** Set up a simulation, press simulate, set up the next one, press simulate, and so on, without waiting for an earlier result.
- **Cause.** The queue existed, but one worker took all jobs in turn: a mesh or deck waited until every submitted run was solved and read.
- **Behaviour.** The worker has three lanes, `solve`, `results` and `prepare` ([architecture](docs/architecture.md#lanes-of-the-worker)). Still one solver at a time. `Job.ahead` and `RunPage.in_line` feed the run page, the Dashboard and the submit note. Tests: [test_run_queue.py](tests/test_run_queue.py), [run-queue.spec.ts](apps/web/tests/run-queue.spec.ts).
- **Licensed check.** Two short runs in a row, the second started by itself ([validation record](docs/engineering-validation.md)). Two solves at once were not built: 12 tokens are shared with another PC.
- **Outstanding.** The internal Word/PDF pair does not mention it. Update both together on a PC with Word.

Evidence: Python: 860 passed, 35 skipped, 1 failed under load (STEP meshing: Windows refused to replace a status file that was being read); it passes alone, 3 of 3. Browser: 281 passed, 31 skipped, 3 failed under load, all three pass alone. After the last change to the top bar its tests were run again. 1,945 texts in both languages; type check, encoding check and build passed (release `4aa44a31615e`).

## Switch for lines, angles and labels (22 December 2026)

- **Request.** Show and hide the lines, angles and any annotation in the pictures, above all in the bending simulations.
- **Behaviour.** The eye button **Labels** in the tool column of every viewport, shown by default, remembered in the browser profile (`abaqus-qol.annotations`). [Viewport.tsx](apps/web/src/Viewport.tsx) passes overlays to the renderer only while they are shown; scene lines carry `annotation: true` and are made invisible, so camera and bounds stay.
- **Rule for new overlays.** Anything new that is drawn over the parts must follow the switch, unless a tool draws with it. Give a new scene line `annotation: true`; gate a new canvas overlay in `Viewport.tsx`.
- **Outstanding.** The internal Word/PDF pair does not mention the button. Update both together on a PC with Word.

Evidence: Python 858 passed, 33 skipped. Browser 279 passed, 34 skipped, 5 failed under load (the five pass alone). 1,939 texts in both languages, release `94a77a0d7df2`. Tests: [annotations.spec.ts](apps/web/tests/annotations.spec.ts). No solver run.

## Mirrored half of the 3D bends (22 December 2026)

- **Request.** Show a bending result as one whole unit, also for finished simulations, on by default, after checking the mirror plane.
- **Plane.** Global XY, Z = 0: both decks hold the start section with `XY_SYMM, ZSYMM`. Checked in all ten stored Welt and OTR results ([validation record](docs/engineering-validation.md)). Four older ones lack the condition; they start with the mirrored half off and show a note when it is switched on.
- **Behaviour.** **Mirrored half** beside the field choice for Welt and OTR results and in the live picture. It is a second actor with the scale (1, 1, −1) in [viewportRenderer.ts](apps/web/src/viewportRenderer.ts); no node, value or export is added, and a pick on the copy returns the label of the simulated half. Keep it that way: results, CSV and exports describe the simulated half. The setup view is not mirrored, and the STL export has its own option.
- **Mesh edges.** On 3D results they are left out while they would cover more than 55% of the surface (`DENSE`), with a hint in the legend. The setup view always draws them.
- **Outstanding.** The internal Word/PDF pair does not mention the switch. Update both together on a PC with Word.
- **Seen, not changed.** At 390 px width in English the **Open diagnostics** button makes the result page wider than the window. The RF contour of a failed run's last frame can show about 10²² N.

Evidence: Python 856 passed / 33 skipped / 2 failed on a fully loaded PC, browser 274 passed / 34 skipped / 4 failed likewise; all six pass when run alone. 1,934 translation keys, typecheck, build `899825a85da7`. No solver was started: the plane was checked in stored results.

## Bend direction for 3D Welt followability (22 December 2026)

- **Request.** "INR bending test" with a choice of direction: read as the inner W/S, i.e. 3D Welt. OTR still bends one way. Ask before adding the choice there; its wall and floor belong to one side.
- **Model.** `extrusion.bend_direction`; α from the chosen side (0–90°), θ = 90° − α. `right` with α above 90° is an older model bent to −X: do not migrate it, `readBend` in [weltBend.ts](apps/web/src/weltBend.ts) and `position` in [welt.py](packages/engineering/welt.py) read it. Up and down drive the whole base width, sideways only the guide line. Details: [implementation report](docs/implementation-report.md).
- **Licensed runs.** One bend up and one bend down of the practice bulb seal (R 50 mm, θ 50°) solved without a cutback: +0.38 mm and −0.93 mm height change in the bend ([validation record](docs/engineering-validation.md)). Left passed only `syntaxcheck`. Each further run needs a new authorization.
- **Next slice.** With authorization: a real section with its material, left against right (mirror check), a finer mesh, and a tighter bend up, where the top of the seal may buckle.
- **Outstanding.** The internal Word/PDF pair still describes only the bend from +X, which is the default. Update both together on a PC with Word.
- **Made-up results.** `scripts/manufactured_result_fixtures.py --folder <dir> --bend up` writes a bent result with a known height change.

Evidence: full Python suite in five parallel parts 858 passed / 33 skipped; translation parity (1,927 keys), encoding, typecheck and build passed; full browser suite in six parallel parts 268 passed / 34 skipped / 3 failed (playback cadence, a dropped test connection, undo of a partition guide). The three pass when repeated without the parallel load, 10 of 10 runs.

## Insertion force, setup layout and manual in the application (22 December 2026)

- **Insertion force.** The user asked to "add only insertion force"; it was read as: push the panel in, report the peak insertion force, stop, no withdrawal. **Motion → Motion to simulate** switches a model between the two modes and keeps mesh, fixed nodes and materials.
- **Layout rule.** No setup step may need scrolling at 1424 × 860, in Japanese or English. [setup-fits.spec.ts](apps/web/tests/setup-fits.spec.ts) fails when a control of any of the six simulations falls below the panel edge. A new field must fit its step, go into a tab (OTR, clip) or into the folded **Help and details**. The panel is [SetupPanel.tsx](apps/web/src/features/workspace/SetupPanel.tsx) with [setupPanel.css](apps/web/src/features/workspace/setupPanel.css).
- **Manual.** The chapters in [docs/manual](docs/manual/README.md) are the single source: `GET /api/manual/{path}` serves them, and [features/manual](apps/web/src/features/manual) shows them at `#manual/<chapter>` and beside the setup. A chapter of a simulation needs the anchors listed in [docs/manual/README.md](docs/manual/README.md); [test_manual.py](tests/test_manual.py) checks them, the pictures and the equal outline of both languages. Retake the pictures with [manual-screens.spec.ts](apps/web/tests/manual-screens.spec.ts) after a change of the setup screens.
- **Licensed runs (22 December 2026).** Three, each authorized once; a further run needs a new authorization. The first stopped at 2.15 of 6 mm (square panel tip, coarse lips). The second completed 6 mm with `clip-channel-insertion.dxf` (round tip), 0.1 mm on the lips and 0.05 mm on the tip. The third is the same model with the force stored at every increment: peak **48.9 N per 100 mm at 2.136 mm**, then 2.5 N sliding; the second had shown 42.1 N ([validation record](docs/engineering-validation.md)).
- **Force history.** Insertion and holding store it every 1/1000 of the step, which equals their increment limit (`force_interval` in [holding.py](integrations/abaqus/holding.py)). Do not ask for a finer interval than the increment limit, and do not copy this to compression: exact output times shorten the increments. Peaks of insertion and holding runs prepared earlier are lower bounds, including the supplied holding recovery `f429676e`.
- **Next slice.** Compare with the Insertion step of a holding run of the same model, then two mesh sizes and two friction values. The holding chapter still uses the square-tip drawing, whose withdrawal has not been run.
- **Open, small.** The RF contour of the last frame of a failed run can show values of about 1e22 N that Abaqus wrote itself.

Evidence for the force history: full Python suite in five parallel parts 841 passed / 33 skipped; translation parity (1,914 keys), encoding, typecheck and build passed; full browser suite in six parallel parts 264 passed / 2 failed (playback cadence, unfinished wall guide). Both pass when run without the parallel load.

Earlier evidence, before the force history: full Python suite 830 passed / 33 skipped (one finding, the missing reason for the manual route in `check_tools.py`, corrected and its file rerun); translation parity (1,909 keys), encoding, typecheck and build passed; full browser suite in six parallel parts 261 passed / 34 skipped / 3 failed. The three passed when rerun: a dropped test connection, the playback cadence limit under load, and a chart error when the results page is left while Plotly still draws, corrected in [Plot.tsx](apps/web/src/Plot.tsx) (30 of 30 repeats pass afterwards). The suite was not repeated as a whole after that correction; all chart, save and submit specs were. Known flake, older than this work: `pressure-identity.spec.ts` loses the hover in about 1 of 20 runs.

## Where a failed run stopped (18 December 2026)

Partial results of failed or cancelled runs now say where the run stopped, for all five simulation types ([progress_reached.py](services/progress_reached.py), shown in the partial notice of [RunView.tsx](apps/web/src/RunView.tsx), `progress` in display metadata and figures). Welt and OTR report the share of the step; the others also mm. Tests: `tests/test_partial_progress.py`, `tests/test_partial_results.py`, `partial-results.spec.ts`. Not yet checked against a fresh licensed failed run. Field output is still every 10 % for Welt and OTR (`number interval=10`), so shapes between saved frames are not available; the last converged increment was present in the retained failed runs.

## Clip-mounted seal followability (14 December 2026)

Built from the supplied 5R45_HOODFR_1 model (hood front seal, four clips, rigid panel, `*Dynamic` step). The model, ODB and panel files stay in the session scratchpad and on the file server; none are in Git. Formulation `clip_followability` / template `dynamic_clip_followability`; settings `Project.extrusion.clip` (seal and panel placements, clip face edges, clips with station/offset/hole, plate size and steel, μ, step controls). See [engineering notes](docs/engineering.md#3d-clip-mounted-seal-followability) and [manual chapter 11](docs/manual/en/11-clip-followability.md).

- Panels: `POST /api/panels` (STL/STEP ≤ 96 MiB) stores `panels/<sha256>/` under the data root; `GET /api/panels/{digest}`. The mesh crops and coarsens the placed panel; the display uses a ≤ 20000-facet preview.
- UI: Mesh → **Clip followability setup**. Place on panel (click the panel; the seal snaps and turns its clips toward the panel), spin about the clip normal, space clips evenly or add by clicking the seal, pick holes on the panel (picks pass through the seal via `Viewport.pickEntities`), straight-ahead holes. Face picks now carry `point` and a viewer-facing `normal`. Note: `edit()` runs its updater later, so never read a flag set inside it.
- Readiness codes `clip.*` at the mesh stage and `deck.clip_drive`; Results open in 3D with a `clip-result` card and `history.csv` of clip travel.
- 15 December: panel hole features (STEP inner wires, open-STL free-edge loops; `holes.json`, `GET /api/panels/{digest}/holes`), orange hole discs (`clip-holes`) that bind a picked clip to the hole centre, nearest-hole binding, pitch layout, and C3D8R clips.
- Tests: [tests/test_clip_followability.py](tests/test_clip_followability.py) (12) and [clip-followability.spec.ts](apps/web/tests/clip-followability.spec.ts) (2).

Evidence: full Python suite 638 passed / 32 skipped; typecheck, i18n (1,694 keys), encoding, build passed; full browser suite 239 passed / 32 skipped / 1 failed (the new clip spec, since hardened and passing 5/5 alone; the full suite was not rerun). Licensed Abaqus 2026 solve and extraction of the app-built 5R45 deck completed (150 increments, 51 frames); final seal max U 26.66 mm vs 27.34 mm in the supplied ODB, but peak contact pressure 484 vs 21 MPa at the same clip-2 corner. See the [validation record](docs/engineering-validation.md#clip-followability-5r45-hood-front--14-december-2026). Not checked: the browser results view on a real clip result.

15 December evidence: full Python suite 642 passed / 32 skipped; typecheck, i18n (1,710 keys), encoding and build passed; full browser suite 241 passed / 32 skipped / 0 failed. The C3D8R rerun of 5R45 brought peak CPRESS to 10.55 MPa (supplied 21.06 MPa), and final max U to 26.76 mm (supplied 27.34 mm); mid-step U is still 13.5 vs 17.3 mm. The supplied combi.stp is a 50 mm seal extrusion, not a panel, and the supplied panel has no holes, so hole detection was checked on a synthetic STEP plate only.

Next slice: test with a real customer STEP panel that has clip holes; explain the mid-step displacement difference (seal wedges, R3D3 vs R3D4 facets, mesh density), then mesh/increment sensitivity; capture manual screens for chapter 11; consider deformed-surface export. Noticed: choosing a simulation type right after the Dashboard loads can be lost, creating a compression model (cause not investigated; the clip spec retries the selection).

## Undo history and disabled parts (16 December 2026)

Components has Undo, Redo and a list of saved changes ([modelHistory.ts](apps/web/src/features/workspace/modelHistory.ts)); it stores revision IDs in local storage and goes back with `restore-revision`. The amber button after the red bin sets `Component.disabled` (無効): the part stays in the setup, and `components.active` leaves it out of mesh identity, readiness, mesh, deck and gaps. New code that turns a setup into simulation input must start from `engineering.active(setup)`; in the browser use `activeParts(p)`. Details: [implementation report](docs/implementation-report.md#undo-history-and-disabled-parts--16-december-2026).

Evidence: full Python suite 727 passed / 34 skipped (with the DWG block change below); typecheck, i18n (1,827 keys), encoding and build passed; full browser suite 252 passed / 32 skipped / 1 failed, a test selector that met the new button, corrected and passing alone. The Abaqus input with a disabled part is identical to the input with that part deleted; no licensed run was made.

## DWG curves with noisy extrusions (16 December 2026)

A supplied DWG imported with its rubber unfilled because one arc, extrusion (0, −1.28e‑15, −1), was read at (−7, −19.88) instead of (7, 19.88) mm, which opened the outline. The cause was CSMath `GetArbitraryAxis`; the reader now applies the DWG rule itself (`OcsBasis` in [DwgInventory.cs](integrations/dwg/src/DwgInventory.cs), `dwg-inventory.exe` rebuilt). No geometry is repaired or closed. Models imported before this need the drawing imported again. [tests/test_dwg_extrusion.py](tests/test_dwg_extrusion.py) writes a synthetic DWG with the .NET compiler and reads it back.

Evidence (the last commit, `59d3754`, plus only the DWG changes, in a separate copy): full Python suite 720 passed, 34 skipped, 1 failed because the copy had no built frontend; with the build added, that test file passed (10 of 10). With the earlier readers, the three noisy-normal cases and all ten block cases of the new test fail. The supplied drawing went through upload, worker, material regions and a 0.4 mm mesh on an isolated server; no deck or solve. Frontend unchanged, so no frontend checks were run.

Block references now apply their own extrusion too, so a block mirrored in 3D lands where CAD shows it; a tilted block is refused as `unsupported-nonplanar`. They also apply the block's base point and place every copy of a block array (`BlockOrigin`).

Base points and arrays were checked only on synthetic drawings written by ACadSharp: no local drawing has a non-zero base point or an array, and the four local drawings read exactly as before that change. A block inside a block is named by its path (`outer/1/inner/2`), so the import report no longer lists the inner block as skipped. 18 December: UI.dwg failed with "arc endpoints and sweep disagree" because a join moved an arc end without moving the arc; [section.py](packages/engineering/section.py) `_refit_arc` now fits the arc through its new ends (relative to its centre), splines move their end points with the join, and an arc flatter than the move becomes a line. At the user's choice the join limit is now a setting (Settings → Drawing import, standard 0.02 mm, was 1e-6 mm); the upload stores the value in its `source.json`. Two lines that both overshoot their common corner by at most 0.05 mm are trimmed to the crossing (`_crossed_corner` in [dwg_repair.py](packages/engineering/dwg_repair.py)). UI.dwg now stops at a real crossing (370/371). The NONAME_3.dwg saved on 18 December now imports as one closed region (43 joins, largest 0.0198 mm). Full Python suite 741 passed / 33 skipped (after one test gap was widened past 0.02 mm); Settings and drawing-import browser tests 34 passed.

## Version line and updates (16 December 2026)

The Dashboard shows the GitHub version and why a PC did not update. A simulated client updated from `5c6370e` in 11 s; the cause on the reported client PC is not known yet. A PC that cannot update needs one manual `git pull` to receive this.

## Tools for AI assistants (16 December 2026)

81 MCP tools for every app function. Guide: [integrations/mcp](integrations/mcp/README.md), user chapter [13](docs/manual/en/13-ai-assistant.md). A new API route needs a tool or an entry in `NOT_OFFERED` ([check_tools.py](integrations/mcp/check_tools.py)). Tested over stdio with the license-free double for all five simulation types (Welt, OTR and clip up to the prepared deck) and STEP conversion.

A small licensed run started and read entirely through the tools completed ([validation record](docs/engineering-validation.md#licensed-run-started-through-the-mcp-tools--16-december-2026)). `serve.py --test-data` always installs the license-free double; for a real run on isolated data start `serve.py --port 8877 --no-browser` with `SEAL_DATA` set to an empty folder.

Open: buttons in the window for moving parts and for returning to an earlier revision.

Suites: full Python 699 passed / 33 skipped with the MCP checks; i18n (1,788 keys), encoding, typecheck and build passed. Full browser run: 247 passed / 32 skipped / 1 failed (motion-preview.spec.ts asserted "no writes" after its own edit, a race with autosave); the assertion now stands before the edit, and a 34-test rerun of the affected specs passed.

## STEP to Abaqus mesh (16 December 2026)

Sidebar → **STEP to mesh**: import a STEP part, mesh it as a solid or a surface, save an orphan-mesh INP. Code: [skin.py](packages/engineering/skin.py) (clean-up), [stepmesh.py](packages/engineering/stepmesh.py) (mesh and INP), [services/stepmesh.py](services/stepmesh.py) (storage, one process per mesh), [StepMeshPage.tsx](apps/web/src/features/stepmesh/StepMeshPage.tsx). Guide: [manual chapter 12](docs/manual/en/12-step-to-mesh.md). Evidence: [validation record](docs/engineering-validation.md#step-to-mesh-supplied-corner-moulding--16-december-2026).

The supplied corner part was checked in Abaqus/CAE (import), datacheck at 1.5 mm and a short solve at 3 mm. A second customer corner with unmeshable sliver faces works since the sliver fix; CAE import and datacheck of its 1.5 mm INP passed. The clean-up is pure Python, about 0.4 ms per surface triangle, so very fine meshes take minutes. Possible next steps if users ask: named face groups for loads, local sizes, mid-surface shells, tied bodies.

Suites: full Python 687 passed / 33 skipped; i18n (1,786 keys), encoding, typecheck and build passed. Last full browser run: 246 passed / 32 skipped / 1 failed (restoring an archived material card, while the PC was heavily loaded); that spec then passed in a 27-test rerun of the affected specs. Tests: [test_stepmesh.py](tests/test_stepmesh.py), [stepmesh.spec.ts](apps/web/tests/stepmesh.spec.ts).

Open point: one meshing process stopped silently during surface meshing, with no log and no Windows crash record. Cause not found. Gmsh was then multi-threaded and gave differing meshes for the same file; it now runs on one thread, and eight full repeats under load were byte-identical. The page shows the exit code if it happens again.

## Delete detected parts (15 December 2026)

2D compression and holding force: a red bin after the eye icon in the Assembly tree deletes a part at once, with no confirmation and no undo. `POST /api/projects/{pid}/components/remove` → [components.py](packages/engineering/components.py); UI in [AssemblyTree.tsx](apps/web/src/features/workspace/AssemblyTree.tsx) and `deleteComponent` in Workspace. It updates in place (no route change, so hidden parts stay hidden) and calls `autosave.forget()` so the next write uses the new revision. The last part and 3D followability parts cannot be deleted.

Suites: full Python 678 passed / 34 skipped; i18n (1,712 keys), encoding, typecheck and build passed; full browser suite 245 passed / 32 skipped / 0 failed. Tests: [test_component_removal.py](tests/test_component_removal.py), [component-delete.spec.ts](apps/web/tests/component-delete.spec.ts). Not tried on a customer drawing; no solver run (the solver deck code is unchanged).

## Installer and desktop window (15 December 2026, commit 29eca73)

A new client PC runs [install-abaqus-lite.cmd](install-abaqus-lite.cmd) once and then starts Abaqus-Lite from its desktop icon, in its own window.

- **Window**: [scripts/desktop.py](scripts/desktop.py), started by `Abaqus-Lite.exe` ([source](scripts/windows/AbaqusLite.cs)). It follows HKAI_AIKENSA (pywebview 6.2.1 on Edge WebView2, loading page first, server as a separate process), but resizable and not full screen. `Abaqus-Lite.exe --browser` and `start-abaqus-qol.cmd` still open a browser.
- **Closing never ends an analysis**: the hidden `serve.py --window` stops itself only when the window lock is free, no page called the API for 90 s and `/api/jobs` is empty twice. An unreadable job list keeps it running. `serve.py --stop` stops an idle workbench and refuses while the window is open or a job is active.
- **Installer**: [install.ps1](scripts/windows/install.ps1) uses its own Python 3.11.18 in `.local/python` (the build HKAI_AIKENSA uses), Node.js 24.24.0 in `.local/node` when none is installed, and the WebView2 bootstrapper when Windows lacks the runtime. Versions and SHA-256 values are pinned at its top. Abaqus is only looked for. It ends with `desktop.py --check`.
- **Also changed**: a current web build no longer needs Node.js; Python 3.14 is refused, because the pinned numpy and pydantic-core have no wheels for it; `serve.py` no longer fails on a cp932 pipe.
- `adapt_webview` replaces two methods of pywebview 6.2.1. Review it when changing that version.

Checked on this PC, in a separate copy with isolated data and the launcher double: the full install with Python, Node.js and Git hidden from PATH, in a folder with Japanese characters and a space; a second run; repair after moving the folder; refusal while the window is open. In the real window: DXF upload, the viewport and results, INP and CSV downloads (link and blob) through the Save dialog, the INP in a second window, the Tk file dialog, closing during a run (the run completed, then the server ended), and the failure page.

Suites: full Python 673 passed / 33 skipped, then the window and startup tests again after the last edits with the real-window test on (69 passed); i18n (1,710 keys), encoding, typecheck and build passed; full browser suite 241 passed / 32 skipped / 0 failed.

**Not checked**: a PC that never had these tools, Windows 10, a PC without WebView2 (only the download and its Microsoft signature were checked), a proxy, antivirus or AppLocker, the desktop shortcut step itself, a PC without a GPU, and a licensed solve started from the window.

## Client UI delivery (HKSEKKEI_ABAQUSLite, 11 December 2026)

This repository (`origin` = HiroshimaKasei/HKSEKKEI_ABAQUSLite) continues from stefanoKS/Abaqus_QualityOfLife (`personal` remote). The analysis workflow is unchanged; the shell, onboarding and settings were added:

- **Shell**: a collapsible left [sidebar](apps/web/src/shell/Sidebar.tsx) replaced the top bar (styles in [shell.css](apps/web/src/theme/shell.css)); Abaqus-Lite with the "Hiroshima Kasei · Design" tag. It starts icon-only on Workspace/result views and below 1200 px until the user chooses (`localStorage abaqus-qol.sidebar`), and becomes a top bar below 741 px. `.lang-button` is kept for the specs; layout specs (gate-a, file-close, dashboard-clips) now measure from `.app-main`.
- **Icon**: new [Abaqus-Lite.svg](apps/web/assets/Abaqus-Lite.svg) (door panel closing on a bulb seal) and a regenerated [Abaqus-Lite.ico](scripts/windows/Abaqus-Lite.ico). Recreate the desktop shortcut to embed it in `Abaqus-Lite.exe`.
- **Onboarding**: [WelcomeWizard](apps/web/src/features/onboarding/WelcomeWizard.tsx) opens once per browser profile on a Dashboard cold start (`localStorage abaqus-qol.onboarding = v1`); [GettingStarted](apps/web/src/features/onboarding/GettingStarted.tsx) derives its checklist from materials, projects and runs. Browser fixtures mark both as seen; [onboarding-settings.spec.ts](apps/web/tests/onboarding-settings.spec.ts) covers them.
- **Settings**: [services/settings.py](services/settings.py) stores `settings.json` in the data root; `GET/PUT /api/settings`, `POST /api/settings/launcher/check`, `POST /api/settings/open-data-folder`, `GET/POST /api/settings/desktop-shortcut` ([services/desktop.py](services/desktop.py) runs `create-abaqus-lite-shortcut.cmd`). Launcher precedence: environment variable → Settings → discovery. New-model mesh defaults apply to empty models only; the CPU default and the default simulation type prefill the UI. `serve.py --update` skips the fetch when `updates.check_on_launch` is false.
- **Brand colours and modes**: [tokens.css](apps/web/src/theme/tokens.css) is built from the logo (steel blue `#567F96`, red `#C64952`); `:root[data-theme='dark']` overrides every token. [theme.ts](apps/web/src/theme/theme.ts) stores `abaqus-qol.theme` (light/dark, absent = system) in localStorage only; sidebar toggle `theme-toggle`, Settings → Appearance. The drawing field, `.welt-path-diagram`/`.otr-dimension-guide` figures and holding-wall example stay on `--color-paper` (white). Plotly reads `--plot-*` at render time. App icon SVG/ICO recoloured (`node scripts/windows/build-icon.cjs` with `SEAL_BROWSER`).
- **Quick-action bar**: [QuickActions.tsx](apps/web/src/features/workspace/QuickActions.tsx) replaces the next-action banner (still `data-testid="next-action"` inside it) with Generate mesh → Prepare deck → Run Abaqus and Alt+Shift+M/D/R. It calls the Workspace's `runMesh`/`runPrepare`/`runSubmit`, the same handlers as the Mesh and Results panes. Buttons are labelled "Quick action: …" so exact-name selectors for the pane buttons stay unique.
- **Materials comparison**: [StressStrainCompare.tsx](apps/web/src/features/materials/StressStrainCompare.tsx) with [materialCurves.ts](apps/web/src/features/materials/materialCurves.ts): measured points as stored; linear σ = E·ε, neo-Hookean 2·C10·(λ − λ⁻²) (incompressible estimate) and CAE elastic–plastic drawn dashed as *computed*; properties table with units. Linear elastic stays the default model; a hint box explains each model.
- **Results**: multi-W/S panel reaction shows one panel per curve (`panel-curve`, first panel by default); the summed option was removed, and only an index without `panel_history` falls back to its stored total. [Plot.tsx](apps/web/src/Plot.tsx) writes the cursor's x/y as Plotly annotations (callout plus opposite-corner readout) on every cursor move.
- **Test environment notes**: headless Edge crashes on this machine (0xC0000005); run Playwright with `SEAL_BROWSER` set to Playwright's `chromium_headless_shell-1187\chrome-win\headless_shell.exe` and `PYTHONIOENCODING=utf-8` (otherwise `serve.py` fails printing `·` to a cp932 pipe). The launcher tests call `.\start-abaqus-qol.cmd`, because this shell sets `NoDefaultCurrentDirectoryInExePath=1` and cmd.exe then ignores a bare name in the current folder. The full Python suite passes here (630 passed, 32 skipped).

## Simulation manual (11 December 2026)

[docs/manual](docs/manual/README.md) holds a bilingual (en/ja) step-by-step manual for new client engineers: getting started, materials, the four simulation types, run/monitor, results/exports, troubleshooting and reference. Practice DXFs in [examples/practice](examples/practice/README.md) come from [scripts/manual_examples.py](scripts/manual_examples.py). Screens come from the opt-in [manual-screens.spec.ts](apps/web/tests/manual-screens.spec.ts) (`SEAL_MANUAL=en|ja`, skipped otherwise) against the `--test-data` launcher double, which only manufactures compression results, so holding/Welt/OTR result screens are not pictured. Two test ids were added for it: `simulation-type` (FileBar) and `material-library-picker` (Workspace). When a workflow changes, update both language chapters and recapture. Noticed but not fixed: holding runs keep the default run name "Closing analysis"; the holding contact pane labels the insertion panel pair "Door panel ↔ seal coefficient".

## Setup explainers and recent files (11 December 2026)

[SetupExplainer](apps/web/src/features/explainers/SetupExplainer.tsx) is one card for every simulation: summary, a figure whose text keeps 13 px on screen at any pane width (`--u` = viewBox units per CSS px), a legend (symbol, field, live value, meaning), linked highlighting (legend hover, or focus inside an `ExplainField part=…` wrapper), an Enlarge dialog and a persisted collapse (`localStorage abaqus-qol.explainers`). [MotionExplainers](apps/web/src/features/explainers/MotionExplainers.tsx) draws 2D compression (one or two steps) and holding; holding follows the in-app wall example: the channel opens toward the panel and both walls lie across the opening, one each side of the panel path, and the figure turns with the insertion angle. [WeltPathDiagram](apps/web/src/features/workspace/WeltPathDiagram.tsx) and [OtrDimensionGuide](apps/web/src/features/workspace/OtrDimensionGuide.tsx) keep their test ids (`welt-path-diagram`, `welt-plan-guide`, `otr-guide-*`). Recent-file chips show the name, the last two folders and a model/result icon, with the full path as tooltip. Step tooltips now fill message values from the matching readiness finding (`StepStatus.finding`), and the step plan passes its count, so no `{open_profiles}`/`{count}` placeholder is shown; [message-values.spec.ts](apps/web/tests/message-values.spec.ts) covers both.

Six browser tests had failed since `5c1ba06` (10 December), before the UI redesign. Five expected older behaviour and were updated: the stale-assessment and next-action wording; Materials clicks now choose **Region** selection mode first, since Component mode selects every region of the seal; and Components opens with nothing selected, so the roles test picks a component before checking **Role**. The sixth was a real layout shift: the viewport moved between steps when the toolbar or footer wrapped. The viewport hint is now one line (full text in its tooltip), the box-select button shows **Box select** / **矩形選択** (full name as accessible name and tooltip), and the toolbar spacer no longer wraps onto a row by itself. When removing a temporary `git worktree` that links `node_modules` as a junction, delete the junction first: `git worktree remove --force` empties the target.

## Previous documentation delivery

Refreshed the repository guides, integration notes, release/recovery guidance and Japanese internal manual; added a documentation index and archived the chronological handoff without discarding its evidence. No application or solver code changes were intended. This turn passed 234 local Markdown link/anchor checks, strict UTF-8 decoding for all 18 Markdown documents, translation parity (1,370 keys), source encoding (58 files) and git diff --check. The 16-page Word/PDF manual was rendered and visually reviewed; original media and drawing placements were preserved. No Python/browser regression suite or licensed solve was run. Details are in the newest [implementation report](docs/implementation-report.md) entry.

Use an isolated data directory for development. Preserve submitted setups, original artifacts, CAD IDs, instance-qualified FE labels, separate solver/extraction state and existing environment-variable precedence. Standard regression commands are in [AGENTS.md](AGENTS.md); run checks appropriate to the actual change and record their exact scope. Do not infer a running job's state from an old note or relaunch after a lost heartbeat without reconciliation.
