# Abaqus QOL

[Documentation index](docs/README.md) · [Current agent handoff](agent.md)

## Available simulation workflows

| Model | Setup and result |
|---|---|
| 2D compression | Single or multiple W/S, shared panel motions, signed closing load and optional door pressure |
| 2D insertion force | Panel pushed into the seal, one Insertion step; maximum recorded insertion reaction |
| 2D holding force | Insertion and Withdrawal between two fixed retaining walls; maximum recorded signed withdrawal reaction |
| 3D Welt W/S followability | Swept partitioned section on a prescribed base guide; deformation and change in peak section height |
| 3D OTR W/S followability | Bonded footprint, fixed floor and moving seating wall; installed shape and change in peak height |
| 3D clip-mounted seal followability | Straight seal pulled onto an STL/STEP panel by its clips; final shape and clip travel |

All reuse the material-region selector. Assign sponge, solid rubber and metal independently; leave genuine cavities unassigned. A filled enclosed insert shares interface nodes with its neighbors. Review actual grades and physical constraints before running. [English workflows](docs/user-guide-en.md) · [日本語の操作手順](docs/user-guide-ja.md) Every simulation has a detailed manual that opens inside the application (**Manual**), also readable [here](docs/manual/README.md).

The illustrated OTR drawing example is 2D compression; it is distinct from 3D OTR followability. Historical extrusion previews remain preview-only. See the dated validation record for the cases actually exercised with Abaqus/Standard 2024 and 2026.

A local engineering workbench for automotive weatherstrip sections. Open a section, select CAD
regions and boundaries, assign materials and mounting, generate a conforming mesh and Abaqus input,
then inspect a run's saved setup, diagnostics and frame-by-frame results.

画面の既定言語は日本語です。英語にも切り替えられます。Abaqus QOL is a local, single-user workbench; the
interface defaults to Japanese and can be switched to English at any time.

Choose the simulation type beside **New model**. **2D compression** supports single and multiple W/S with shared panel motions. **3D Welt W/S followability** extrudes one seal section, bends its base left, right, up or down along an arc and tangent, and reports the deformed shape and section height along its length. Partition the XY profile and assign its materials before sweeping. Set profile and lengthwise mesh sizes independently in mm. In run diagnostics, refresh the latest saved frame manually or enable an interval in minutes. The reference part was inspected with NX 2306 and the 3D runs used Abaqus/Standard 2026. [Welt operating instructions](docs/user-guide-en.md#3d-welt-ws-followability) · [日本語手順](docs/user-guide-ja.md#3d-ウェルト-ws-追従性)

> Abaqus QOL is an independent internal tool. It is not affiliated with, endorsed by or supported by
> Dassault Systèmes. "Abaqus" is a trademark of its owner and is used here only to describe the
> solver format this tool reads and writes.

## Install on a client PC

1. Put the Abaqus-Lite folder somewhere you can write, with a short path such as `C:\Abaqus-Lite` (not Program Files). Cloning the client's private release repository is the preferred way, because only a Git checkout updates itself:

   ~~~powershell
   git clone https://github.com/HiroshimaKasei/HKSEKKEI_ABAQUSLite.git C:\Abaqus-Lite
   ~~~

2. Double-click **`install-abaqus-lite.cmd`** in that folder. No administrator rights are needed. It needs an internet connection and about 1 GB of disk space.
3. Start **Abaqus-Lite** from its desktop icon.

The installer prepares everything the workbench needs, inside the folder where possible:

| Part | What the installer does |
|---|---|
| Windows | Requires 64-bit Windows 10 (1809 or later) or 11 with .NET Framework 4.8, and stops with a message otherwise |
| Python | Puts its own Python 3.11 in `.local\python`. An installed Python is neither needed nor changed |
| Python packages | Creates `.venv` and installs the versions in `requirements.lock.txt` |
| Web UI | Uses an installed Node.js 22 or newer, otherwise puts its own in `.local\node`, then builds the UI |
| Window | Installs the Microsoft Edge WebView2 Runtime when Windows does not have it (Windows 11 does) |
| Shortcut | Builds `Abaqus-Lite.exe` and places **Abaqus-Lite** on the desktop |
| Abaqus | Reports whether a launcher was found. Abaqus is licensed software and is never installed |
| Git | Reports when it is missing. It is needed only for automatic updates |

It ends by opening the window once on temporary data, checking the page and its 3D view, and closing it. Downloads are checked against fixed SHA-256 values, or the Microsoft signature for WebView2. Run the file again at any time to repair an installation or after moving the folder: finished steps are skipped, and models and results are not touched. It refuses to run while the window is open or an analysis is active. The log is `.local\install.log`. Options are described at the top of [install.ps1](scripts/windows/install.ps1), for example `-NoShortcut` and `-Language en`.

## Start on Windows

The **Abaqus-Lite** desktop icon opens the workbench in its own window: a normal, resizable window with a title bar. No browser is involved. A second click brings the open window to the front. Saving a download asks for the folder, and **Inspect input deck** opens the INP in a second window.

**Closing the window does not stop an analysis.** When a job is running or waiting, the window names it and asks before closing. The server continues hidden in the background. It stops by itself about 90 seconds after the window is closed, once no job is active. Open Abaqus-Lite again to see the running job. If a start fails, the window shows the reason and the log file in `.local\logs`.

The icon also checks the current branch's configured GitHub upstream before it opens. It applies fast-forward updates, preserves local edits, and uses the local version when offline. If an analysis is active, that session is kept. Open the icon again after the analysis finishes to apply the update. The check can be turned off in **Settings**. `Abaqus-Lite.exe --no-update` skips it once.

**The Dashboard shows the result.** Its first line gives the running version (a number that grows with every release, the GitHub commit, its date and the repository) and whether it is the newest. If this PC could not update, the line says why: no internet, no GitHub sign-in (with a button to sign in), no Git, a copied folder, changed program files, a job that is not finished (with its name), or a program file that another program has open. While the window stays open it looks for a newer version every 30 minutes and tells you to restart. A second double-click on the icon only brings the open window to the front; close the window first to update.

The shortcut follows the configured upstream; it does not switch branches or repositories. A client tracking `origin/main` only receives commits published to that repository's `main`. If an older version still opens, let jobs finish and read the version line on the Dashboard, or the newest file in `.local\logs`. `git branch -vv` shows the tracked branch and `git remote -v` shows the repository. Missing Git, offline or authentication failures, conflicting local edits, or a diverged branch leave the local version in place; the updater never force-resets client changes. A file that is not part of Abaqus-Lite but stands where a new version adds one is moved to `.local\replaced`. An update that was interrupted is taken back, and the next start tries again.

**A PC that keeps finding the new version without installing it** (updaters before 22 December 2026). First let running analyses finish. Then restart the PC and open the icon: that ends a server which an unresolved job had kept running. If the version still does not change, close the window and run this once in the Abaqus-Lite folder:

~~~powershell
cmd /c "git fetch && git show origin/main:scripts/checkout_update.py > .local\update-once.py && .venv\Scripts\python.exe .local\update-once.py"
~~~

It installs the newest version with the current updater, keeps changed program files, and prints the reason when it cannot.

The first start after updating an installation from before 15 December 2026 still opens the browser once; the next start uses the window. After a manual `git pull`, run `install-abaqus-lite.cmd` again; it refreshes the packages, the UI and the icon.

The icon can be recreated with `create-abaqus-lite-shortcut.cmd`, or with **Create shortcut** in the welcome guide and in **Settings → Data and about**.

### Start in a browser (development)

Double-click **`start-abaqus-qol.cmd`**, or run `Abaqus-Lite.exe --browser`. This shows the server's console and opens the default browser. It uses the same environment and the same data, and joins a server that is already running. To set it up without the installer, use Python 3.11 to 3.13 and Node.js 22 or newer:

~~~powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
npm --prefix apps/web ci
npm --prefix apps/web run build
.\.venv\Scripts\python scripts/serve.py
~~~

Useful `start-abaqus-qol.cmd` flags: `--port 8766` (different port), `--no-browser`, `--rebuild` (force a UI rebuild), `--prepare` (prepare the environment and exit), `--status`, and `--stop` (stop this folder's workbench when its window is closed and no job is active). To run the window from source on another port, use `.\.venv\Scripts\python scripts\desktop.py --port 8766` with its own `SEAL_DATA`. `--check` runs the installer's window test.

### Matched browser and API releases

`npm --prefix apps/web run build` now publishes a content-addressed release into
`apps/web/releases/<id>/` and records `apps/web/dist/release.json`. The API resolves that manifest
once at startup and serves only that directory, so building a newer release never replaces the files a
running instance is using. `/api/health` reports the pinned release, its entry asset, the API
generation (`api`) and the data-directory identity (`data`).

A tab compares the release it actually loaded with `/api/health`. If the pair is incompatible it shows
one recovery message: **Reload** for a stale tab, or close the workbench and start it again
when the API generation differs. Model creation, import, deck preparation and
submission stay disabled until the pair matches. The API also rejects a *write* that identifies itself
from a different release or API generation (HTTP 409), and an unidentified script keeps the older
contract.

One data directory has one owner. A second API/worker pair on another port pointing at the same
`SEAL_DATA` is refused before it can claim a job, with the owning PID and port in the message; use a
separate `SEAL_DATA` for an independent test instance. `--takeover` stops the old instance only when
no job is active **and** the running job list was readable.

With a browser start, open [the local workbench](http://127.0.0.1:8765). The command starts FastAPI, serves the built UI
and starts an independent worker. Close the browser freely. Press **Ctrl+C** in the serving terminal
to stop the API and let the worker finish its current operations. Queued work resumes at the next
start. The database and artifacts stay in `%LOCALAPPDATA%\SimplifyAbaqus` — the directory keeps its
original name so existing installations keep their projects.

## First run

Open **Dashboard → New model** (ダッシュボード → 新規モデル). The model opens at **Import** with an empty drawing. For an import exercise, select the [public example DXF](examples/hollow-section.dxf).

1. **Import** the section DXF or DWG. Geometry uses millimetres. The reader converts other recognised units once, including inches at 25.4 mm/in. A missing or unitless header uses mm and the import records which assumption it made. Review the source, dimensions and closed regions.
2. In **Components**, assign the seal and door roles and the participating body panel if applicable. In **Materials**, assign a registered library material to each filled region. Create or edit definitions on the top-level Materials page. Assignments pin the version used by the model.
3. **Mesh → Generate mesh**, inspect element quality and counts, then select fixed weatherstrip nodes in **Mounting**. Wait for the saved node count. Regenerating the mesh requires a fresh fixture review.
4. Set pair friction in **Contact**. In **Motion**, check each panel's stroke, angle and duration, preview its path and check reporting width and requested outputs. A body participating alongside the door produces Body seating followed by Closing. Valid changes save automatically to the local revision.
5. Open **Results → Prepare input deck**. Inspect the prepared INP, set run name and CPU count, and check the destination. **Save model and run…** requests the first `.aqmodel` name and folder. For an already saved model use the Run button. Submission uses the reviewed deck and the result file is published beside the submitted model.
6. Open the run from **Results** or the Dashboard. Inspect solver, extraction and file-publication status. After extraction, choose a step and frame, read units and field location, probe by instance and label, and inspect the force and pressure curves. Reopen a portable `.aqresult` with **Open result…**. Historical DEMO and partial results carry their own labels.

The Dashboard pages **File documents** and **Simulation runs** independently, ten entries per page. **Open model…** opens a portable file. The run's **Setup** action opens its submitted revision read-only. Use **Duplicate setup** for an independent editable model. **Show archived** includes archived entries. Archive and permanent deletion remain available through the management API.

### Operator workflows

**Change travel and rerun with the same mounting.** Edit the stroke or direction in Motion and wait for autosave. In Results, prepare a new deck from the compatible mesh and reviewed fixed nodes, then submit. The earlier run keeps its own setup and artifacts.

**Intentionally regenerate the mesh and review the fixed nodes again.** Open Mesh and choose
Generate mesh. When a reviewed fixture exists, the app names how many fixed nodes are affected and
requires **Regenerate** or **Cancel**. Cancel leaves everything untouched; a successful regeneration
starts with zero reviewed nodes, so Mounting must be reviewed before a deck is prepared.

**Paste laboratory data safely.** In Materials, open a hyperfoam card's test data and choose **Paste
table data**. The paste is parsed into a review, not applied directly: a documented header row and
blank lines are accepted, every data row must have exactly three finite values (stress, axial strain,
lateral strain), and any malformed non-blank row is listed with its source row number. **Apply** stays
disabled while a rejection exists, **Cancel** leaves the saved card untouched, and the accepted rows
are shown on a preview curve before they are committed.

**Correct an invalid number.** Type the value and leave the field; the invalid text stays visible with
a field-specific message, and Save, Generate mesh, Prepare and Submit stay disabled. A **cleared
required field is invalid** — it is never treated as “unchanged” and never saves the previous value.
Press **Escape** to restore the saved value deliberately, or correct the value. Leaving the step with
an invalid draft is refused so the edit is not silently discarded.

## Abaqus only, with identifiable history

New submissions run Abaqus/Standard. The execution-mode and synthetic-scenario selectors are gone.
An explicit `DEMO` submission returns an actionable validation error and queues nothing; a queued
legacy DEMO job is retired with a written diagnostic instead of being converted or relaunched.
Historical DEMO rows, result views, exports and their `DEMO — synthetic results, not an Abaqus
analysis.` label remain readable. DEMO output must never be used as engineering evidence.

## Configuration

Optional variables are read from the process environment at startup. Submissions are Abaqus-only;
a missing launcher is reported in Diagnostics and in the Results submission controls before anything is queued.

~~~powershell
# Data directory. SEAL_DATA wins when both are set (documented precedence).
$env:SEAL_DATA = 'C:\SealWorkbench\data'          # legacy name, still supported
$env:ABAQUS_QOL_DATA = 'C:\SealWorkbench\data'    # newer alias

# Abaqus launcher. SIMPLIFY_ABAQUS_LAUNCHER wins when both are set.
$env:SIMPLIFY_ABAQUS_LAUNCHER = 'C:\SIMULIA\Commands\abq2024.bat'
$env:ABAQUS_QOL_LAUNCHER = 'C:\SIMULIA\Commands\abq2024.bat'

# Optional ODA converter, needed only for the optional DXF round-trip tooling.
$env:SEAL_ODA = 'C:\path-to-installed-ODA\ODAFileConverter.exe'
$env:ABAQUS_QOL_ODA = 'C:\path-to-installed-ODA\ODAFileConverter.exe'
~~~

The **Settings** page can also choose the launcher, default CPU count, new-model defaults and the launch-time update check; it saves `settings.json` in the data folder. An environment variable above still wins over a launcher chosen in Settings. Set only the options you use. The data path must be on a local disk. Native DXF and DWG import needs
no ODA installation; the DWG reader reports exactly which packaged component is missing if the
helper is incomplete. The Results submission controls request real solver execution. The worker checks the explicit launcher override first, then searches known launcher names on PATH and in local SIMULIA directories. Direct solver runs use the installation's solver license.
[Abaqus adapter and troubleshooting](integrations/abaqus/README.md) ·
[configuration and recovery](docs/migration-and-recovery.md)

For frontend development, use a disposable local `SEAL_DATA` folder in both Python terminals. The example uses port 8765, so check that the operator instance is stopped before using that port. Run the API, worker and Vite in three repository-root terminals. Vite proxies API requests through loopback.

~~~powershell
.\.venv\Scripts\python -m uvicorn services.api.main:app --host 127.0.0.1 --port 8765
.\.venv\Scripts\python -m services.worker
npm --prefix apps/web run dev
~~~

## Verify

~~~powershell
.\.venv\Scripts\python -m pytest -q
npm --prefix apps/web run test:i18n
npm --prefix apps/web run test:encoding
npm --prefix apps/web run typecheck
npm --prefix apps/web run build
npm --prefix apps/web run test:browser
~~~

The Playwright suite starts its own API and worker on port 8876 with disposable local data and a
license-free launcher double at the solver/extractor boundary. It uses installed Edge, an executable
specified with `SEAL_BROWSER`, or Playwright Chromium. If neither browser is installed, run
`npx playwright install chromium` from `apps/web`. Regenerate the checked-in TypeScript API contract
after schema changes with `.\.venv\Scripts\python scripts/schema.py`.

For the optional installed-runtime test, set `SIMPLIFY_ABAQUS_TEST_LAUNCHER` to the Abaqus 2024
launcher and run pytest. It creates and reads a manufactured ODB using `abaqus python` and submits no
solver job.

## Documentation

- [Tools for AI assistants (MCP): set up, run and read simulations](integrations/mcp/README.md)

| Document | Contents |
|---|---|
| [AGENTS.md](AGENTS.md) | Repository conventions, entry points and regression commands for contributors |
| [agent.md](agent.md) | Release verification and open items |
| [社内用・解析操作手順書（PDF）](docs/manual/internal/simulation-guide-ja.pdf) · [編集用 Word 原本](docs/manual/internal/simulation-guide-ja.docx) | OTR の材料分割、固定節点、解析実行と結果確認。付録に APLR の例を収録 |
| [Simulation manual](docs/manual/README.md) · [解析マニュアル](docs/manual/ja/README.md) | Step-by-step tutorials for every simulation, with practice drawings · 全解析の手順付き実習 |
| [docs/user-guide-ja.md](docs/user-guide-ja.md) | 日本語ユーザーガイド |
| [docs/user-guide-en.md](docs/user-guide-en.md) | English user guide |
| [docs/architecture.md](docs/architecture.md) | Components, data flow, state ownership |
| [docs/engineering-validation.md](docs/engineering-validation.md) | Executed cases, numerical measurements, solver provenance and validation limits |
| [docs/migration-and-recovery.md](docs/migration-and-recovery.md) | Data location, backup, restore, unknown-job recovery, rollback |
| [docs/release-checklist.md](docs/release-checklist.md) | Release gates and CI checks |
| [docs/implementation-report.md](docs/implementation-report.md) | Latest 2D delivery report and reported verification results |
| [docs/engineering.md](docs/engineering.md) | Detailed engineering and operations notes |

## Milestone status

Real paths include clean-DXF import, analytic CAD reconstruction, Gmsh/OCC meshing, INP generation,
immutable revisions, durable jobs, project grouping, read-only ODB extraction, a projected
door-response export, and a mesh-first fixture workflow: generate the mesh, box-select the fixed
weatherstrip nodes on the actual mesh, prepare the deck from that mesh, and submit. Mesh identity is
separate from the analysis revision, so a motion or friction edit reuses the mesh while a geometry or
mesh-control change forces fixture review.

The validation record includes licensed Abaqus/Standard 2024 synthetic door-only, oblique two-panel and bonded-partition cases. It records solver/extraction status, warnings, mesh and deck hashes, force basis and saved measurements for each case. The supported 2D workflow includes region partitioning, in-plane panel motion and independent friction coefficients. Physical correlation and mesh/time sensitivity require separate evidence for the setup of interest. [Engineering validation record](docs/engineering-validation.md)

New submissions use Abaqus. The Welt workflow generates and solves a 3D solid mesh. Older extrusion-preview models retain their original behavior. The illustrated manual is for the internal client audience. Earlier Git revisions contain proprietary CAD backups.
