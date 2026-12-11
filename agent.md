# Current agent handoff

Updated 11 December 2026 for the client UI delivery (see below). Earlier documentation baseline: commit 193b653. At entry the only untracked path was .codex/; preserve this local configuration and do not commit it by default.

## Start here

1. Read [AGENTS.md](AGENTS.md), then inspect git status and recent commits. The user's current request determines scope.
2. Use the [documentation index](docs/README.md) to find the relevant operating guide, implementation entry and engineering evidence.
3. Treat [historical handoffs](agent-history.md) and dated report entries as history. Do not rerun their old next steps without checking current code and authorization.

## Implemented state

| Workflow | Current behavior | Main implementation |
|---|---|---|
| 2D compression | Single/multiple seals, shared panel motions, Closing or Body seating then Closing; plane-stress implicit dynamics | [deck.py](integrations/abaqus/deck.py), [multiple.py](integrations/abaqus/multiple.py) |
| 2D holding force | Insertion then Withdrawal, two fixed retaining walls, insertion-only fixture, free/guided transverse panel motion | [holding geometry](packages/engineering/holding.py), [holding deck](integrations/abaqus/holding.py) |
| 3D Welt followability | Partitioned solid sweep, prescribed base guide, nonlinear static step | [Welt geometry](packages/engineering/welt.py), [Welt deck](integrations/abaqus/welt.py) |
| 3D OTR followability | Bonded footprint, fixed floor, wall seating then followability, free overhang | [OTR geometry](packages/engineering/otr.py), [OTR deck](integrations/abaqus/otr.py) |

The Materials → Material region selector is shared by all four workflows. It lists enclosed unfilled faces as well as assigned regions. Assigning a card fills an enclosed insert; clearing it restores a void. Conforming interfaces share nodes, including at each longitudinal station in 3D. Geometry cannot determine actual rubber grades or whether an enclosed outline is metal or a cavity.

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
- **Test environment notes**: headless Edge crashes on this machine (0xC0000005); run Playwright with `SEAL_BROWSER` set to Playwright's `chromium_headless_shell-1187\chrome-win\headless_shell.exe` and `PYTHONIOENCODING=utf-8` (otherwise `serve.py` fails printing `·` to a cp932 pipe). `test_startup.py::test_cmd_propagates_failure_and_keeps_double_click_readable` fails here with and without these changes.

## Simulation manual (11 December 2026)

[docs/manual](docs/manual/README.md) holds a bilingual (en/ja) step-by-step manual for new client engineers: getting started, materials, the four simulation types, run/monitor, results/exports, troubleshooting and reference. Practice DXFs in [examples/manual](examples/manual/README.md) come from [scripts/manual_examples.py](scripts/manual_examples.py). Screens come from the opt-in [manual-screens.spec.ts](apps/web/tests/manual-screens.spec.ts) (`SEAL_MANUAL=en|ja`, skipped otherwise) against the `--test-data` launcher double, which only manufactures compression results, so holding/Welt/OTR result screens are not pictured. Two test ids were added for it: `simulation-type` (FileBar) and `material-library-picker` (Workspace). When a workflow changes, update both language chapters and recapture. Noticed but not fixed: holding runs keep the default run name "Closing analysis"; the holding contact pane labels the insertion panel pair "Door panel ↔ seal coefficient".

## Setup explainers and recent files (11 December 2026)

[SetupExplainer](apps/web/src/features/explainers/SetupExplainer.tsx) is one card for every simulation: summary, a figure whose text keeps 13 px on screen at any pane width (`--u` = viewBox units per CSS px), a legend (symbol, field, live value, meaning), linked highlighting (legend hover, or focus inside an `ExplainField part=…` wrapper), an Enlarge dialog and a persisted collapse (`localStorage abaqus-qol.explainers`). [MotionExplainers](apps/web/src/features/explainers/MotionExplainers.tsx) draws 2D compression (one or two steps) and holding; holding follows the in-app wall example: the channel opens toward the panel and both walls lie across the opening, one each side of the panel path, and the figure turns with the insertion angle. [WeltPathDiagram](apps/web/src/features/workspace/WeltPathDiagram.tsx) and [OtrDimensionGuide](apps/web/src/features/workspace/OtrDimensionGuide.tsx) keep their test ids (`welt-path-diagram`, `welt-plan-guide`, `otr-guide-*`). Recent-file chips show the name, the last two folders and a model/result icon, with the full path as tooltip. Seen but not fixed: an empty holding model shows an un-interpolated `{open_profiles}` message (predates this change).

Six browser tests had failed since `5c1ba06` (10 December), before the UI redesign. Five expected older behaviour and were updated: the stale-assessment and next-action wording; Materials clicks now choose **Region** selection mode first, since Component mode selects every region of the seal; and Components opens with nothing selected, so the roles test picks a component before checking **Role**. The sixth was a real layout shift: the viewport moved between steps when the toolbar or footer wrapped. The viewport hint is now one line (full text in its tooltip), the box-select button shows **Box select** / **矩形選択** (full name as accessible name and tooltip), and the toolbar spacer no longer wraps onto a row by itself. When removing a temporary `git worktree` that links `node_modules` as a junction, delete the junction first: `git worktree remove --force` empties the target.

## Previous documentation delivery

Refreshed the repository guides, integration notes, release/recovery guidance and Japanese internal manual; added a documentation index and archived the chronological handoff without discarding its evidence. No application or solver code changes were intended. This turn passed 234 local Markdown link/anchor checks, strict UTF-8 decoding for all 18 Markdown documents, translation parity (1,370 keys), source encoding (58 files) and git diff --check. The 16-page Word/PDF manual was rendered and visually reviewed; original media and drawing placements were preserved. No Python/browser regression suite or licensed solve was run. Details are in the newest [implementation report](docs/implementation-report.md) entry.

Use an isolated data directory for development. Preserve submitted setups, original artifacts, CAD IDs, instance-qualified FE labels, separate solver/extraction state and existing environment-variable precedence. Standard regression commands are in [AGENTS.md](AGENTS.md); run checks appropriate to the actual change and record their exact scope. Do not infer a running job's state from an old note or relaunch after a lost heartbeat without reconciliation.
