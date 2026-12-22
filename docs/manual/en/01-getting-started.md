# 1. Getting started

[Manual contents](README.md) · Next: [2. Materials](02-materials.md)

## 1.1 Start Abaqus-Lite

1. On a new PC, double-click **`install-abaqus-lite.cmd`** in the Abaqus-Lite folder once. It installs
   everything except Abaqus itself, and adds the **Abaqus-Lite** icon to your desktop.
2. Double-click the **Abaqus-Lite** icon. The **Dashboard** opens in its own window. Everything runs on
   your PC: no login, and no model data leaves the machine.
3. Close the window when you are done. A running analysis continues in the background. Open Abaqus-Lite
   again to follow it.

If the start fails, the window shows the reason. If a part is missing, run `install-abaqus-lite.cmd`
again. To use a browser instead of the window, double-click `start-abaqus-qol.cmd`.

## 1.2 The welcome guide

On the first start the **Welcome guide** opens. It has four steps:

1. **Language**: Japanese is the default; choose English if you prefer. You can switch at any time
   from the sidebar.
2. **Abaqus solver**: checks that the Abaqus launcher (for example `abq2024.bat`) was found.
3. **Your usual simulation**: sets the default type for **New model**.
4. **Where files are kept**, with **Create shortcut** to put an Abaqus-Lite icon on your desktop.

![The welcome guide](../images/en/g01-welcome-guide.jpg)

Close it at any step. Reopen it later from **Welcome guide** at the bottom of the sidebar.

## 1.3 Connect Abaqus (Settings)

Open **Settings** in the sidebar.

![Settings page](../images/en/g03-settings.jpg)

| Section | What to set |
|---|---|
| **Abaqus solver** | The detected launcher is shown with how it was found. If nothing is found, click **Browse…** and pick your `abqXXXX.bat`, then **Check**. Set the **default CPU count** for new runs. An environment variable (`SIMPLIFY_ABAQUS_LAUNCHER` or `ABAQUS_QOL_LAUNCHER`) wins over this setting; the page tells you when one is active. |
| **New-model defaults** | Default simulation type and default mesh sizes (2D, 3D profile, 3D lengthwise). Leave blank for the standard values. These apply to new empty models only. |
| **Appearance** | **Light**, **Dark** or **Match system**. Drawings and engineering figures always stay on white. |
| **Data and about** | Desktop shortcut, **Open data folder**, version, and **Check for updates at launch**. |

You can prepare models and input decks without Abaqus. You need a working launcher and a licence
only to **run** an analysis.

## 1.4 The Dashboard

![Dashboard](../images/en/g02-dashboard.jpg)

- **File** card: choose the **simulation type**, then **New model**. **Open model…** opens an
  `.aqmodel` file; **Open result…** opens an `.aqresult` file.
- **File documents**: your models and result files, including unsaved drafts.
- **Simulation runs**: every analysis with its live status and progress.
- **Getting started**: a checklist (connect Abaqus, register materials, create a model, run, review
  results) that ticks itself off as you go. **Hide Getting started** removes it.

## 1.5 The Workspace screen

When you open a model, the Workspace shows the areas below. The setup needs no scrolling: each step fits in the
panel, and explanations are folded away under the fields. Click a folded line to open it.

| Area | What it is for |
|---|---|
| **Sidebar** (left) | Dashboard, Workspace, Materials, [STEP to mesh](12-step-to-mesh.md), Manual and Settings; language, light/dark switch, welcome guide. It collapses to icons on busy screens; **Collapse sidebar** toggles it. |
| **Model header** | Model name with a coloured tag for the simulation type, dimension (2D/3D), unit system, source drawing; save state, **Save**, **Save As…**, **Duplicate setup**. |
| **Quick-action bar** | The next thing to do, with **Open this step**, then **Generate mesh → Prepare deck → Run Abaqus**. The highlighted button is next; a tick means done; hover a grey button to see what is missing. |
| **Workflow** | The steps, in one row over the work area. Work from left to right. A green tick means the stage is complete; an empty circle means something is missing (hover it); a warning triangle means it is usable but needs review (for example mesh-quality warnings). |
| **Setup panel** | The settings of the selected step. At the top, the book button opens the manual at this step, and **Next** opens the following step. The Mesh step of OTR and clip followability has tabs. |
| **Figure** | On Motion (2D) and on the guide, panel and wall settings (3D): a figure that follows your values. Click a field to highlight its dimension. **Enlarge the figure** opens it full size, with a summary and the meaning of each symbol. |
| **Viewport** | The drawing, mesh or result. Wheel zooms, Shift + drag or middle drag pans, **F** or the frame button fits the view. **2D / 3D** switches the view. The eye button **Labels** hides the lines, angles and labels (see below). |
| **Assembly tree** | Every component with its role. The pencil renames a component (the CAD identity is kept) and the eye hides it. In the 2D simulations, the red bin deletes it from the model at once, without asking, and the amber button (**Disable**) leaves it out of the simulation but keeps it in the model. **History** under the tree has **Undo** and **Redo**, in every step. |

<a id="labels"></a>
### A picture without lines, angles and labels

The eye button (**Labels**) at the right of every picture hides what is drawn over the parts, and shows it again:

- **Hidden:** guide and path lines, the bend angle, arrows, contact and clearance marks, hole markers, the axes, the
  scale bar, the name of the view and the text at the pointer.
- **Not hidden:** the parts, the mesh, the colours and the colour legend. **Mesh edges**, **Node markers** and
  **Material outlines** in the results have their own switches.
- **Shown while you need it:** the line of a cut or wall that you draw, the fixed nodes while you select them, and the
  lines and holes while a clip tool is on. The outline of the selected part, edge or node also stays; **Esc** in the
  picture removes it.

The choice applies to the setup, the results and the live picture, and is remembered on this PC. It changes only the
picture, never the model, the results or the exports.

## 1.6 Saving and files

- Every valid change **saves automatically** into the working model. The header shows
  **Saved automatically**. Type a value and press Enter or leave the field to commit it; Escape restores
  the saved value.
- **Save** (Ctrl+S) writes a portable **`.aqmodel`** file. The first save asks for a folder and a name.
  A model must be saved to a file before it can run.
- Each completed analysis writes an **`.aqresult`** file **next to the `.aqmodel`**, named after the
  model, run and time. Open it later from **Open result…**, even on another PC.
- **Duplicate setup** branches into an independent model. A submitted run keeps the exact setup it ran
  (open it from **Setup** on the run row); later edits never change it.

## 1.7 Units and conventions you will see everywhere

- Units are **N-mm-s-tonne**: lengths in mm, forces in N, stress and moduli in MPa (N/mm²), density in
  tonne/mm³, time in s.
- Drawings are read in their own declared units and converted to mm once. A drawing with no unit is read
  as mm.
- Angles in the 2D plane are measured from **+X**, positive counter-clockwise: 0° = +X, 90° = +Y,
  −90° = downward.
- The 2D models are **plane stress** with a **1 mm solver thickness**. Forces are reported for a
  **reporting width W** (100 mm by default), or per mm if you choose.

See [10. Reference](10-reference.md) for the full list.
