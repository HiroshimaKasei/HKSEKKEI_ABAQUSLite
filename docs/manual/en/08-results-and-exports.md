# 8. Read and export results

[Manual contents](README.md) · Previous: [7. Run and monitor](07-run-and-monitor.md) · Next: [9. Troubleshooting](09-troubleshooting.md)

Open a result from the Dashboard run list, from **Open result…** (an `.aqresult` file), or from the
workspace **Results** stage. A result is read-only evidence: nothing you do here changes the solver data.

The coloured tag above the run name says which simulation it is: **2D compression**, **2D insertion force**
(**Insertion only**), **2D holding force** (**Insertion → withdrawal**), **3D Welt**, **3D OTR** or
**3D clip installation**. Each type
has its own colour, and the same tag is shown while the run is in progress.

![Result screen (manufactured test data)](../images/en/c11-results.jpg)

## 8.1 The field view (left)

| Control | What it does |
|---|---|
| **Field** | Choose the quantity: von Mises stress, displacement magnitude or a component (\|U1\|, \|U2\|), CNORMF contact normal force when measured. Results open on von Mises when stress exists. |
| **Probe** | **Probe node** or **Probe element**: click the mesh to read the value. Labels are `instance · kind number`. Signed values are shown in the probe even when the contour uses absolute values. |
| **Frame slider and Play** | Step through the saved frames. **Loop** repeats. The camera never moves on its own; press **F** or the frame button to fit. |
| **Colour range** | **Fixed default** (0–5 mm for displacement, 0–0.50 MPa for stress), **Auto** (run-wide maximum) or **Manual** limits. The legend marks clipped values; probes and exports are never clipped. |
| **Mesh edges**, **Node markers**, **Deformed**, deformation scale | Display options. The scale only exaggerates the drawing. On a 3D result, mesh edges that would hide the colours are left out until you zoom in. |
| **Mirrored half** | Only for 3D Welt and 3D OTR, which solve half of the seal: draws the other half as a mirror image. See [5.4](05-welt-followability.md#read) and [6.4](06-otr-followability.md#read). |
| **Labels** (eye button in the picture) | Hides the guide line, the angle, arrows, axes, scale bar and texts over the parts, and shows them again. The colours and the legend stay. See [1.5](01-getting-started.md#labels). |
| **Material outlines** | Draws each material's boundary and the interfaces between materials. |
| **Pressure arrows** | Door contact pressure as arrows. **Automatic (screen size)** or **Manual (model mm)** with a calibration such as *10 kPa = 5 mm*. The arrows are hidden together with **Labels**; ticking this shows both again. |

Missing data is never shown as zero: a quantity that was not requested or could not be extracted is
listed under **Unavailable outputs**.

## 8.2 The response panel (right)

![Response panel with the current-value readout](../images/en/c12-results-curve.jpg)

- **Force–displacement**: the panel's reference-point reaction projected on the step's own motion
  direction, against travel in that step. The caption gives the full name and unit, for example
  *Door panel reaction along closing direction (N)*.
- **Current value on the graph**: the point for the displayed frame is marked, with an *x, y* label and
  a corner box giving both values with their axis names and units. It follows the frame slider and any
  sample you click. Hover to read other points.
- **Step / panel selectors**: in two-step analyses choose **Body seating** or **Closing**
  (or **Insertion** / **Withdrawal** for holding). With several W/S panels, **Panel reaction** shows one
  panel at a time.
- **Peak insertion force** (insertion and holding) and **Peak measured holding force** (holding): the largest
  recorded resistance, with the travel where it happened.
- **Readout under the chart**: the step, panel, reference point, direction d = (dx, dy) and the force
  basis, for example *(RF·d) × W / t, W = 100 mm, t = 1 mm*.
- **Result multiplier ×**: one factor applied to the displayed force, pressure, CNORMF and stress, for
  example ×2 for a symmetric half model. It never changes geometry or stroke and resets to ×1 for every
  newly opened result.
- **Displayed signs**: **Reverse X sign** / **Reverse Y sign** flip the chart for reading. Stored results
  never change.
- **Door contact pressure** (2D): CPRESS in **kPa** against distance along the door profile in **mm**
  for the displayed frame. Choose the door profile when there are several.

## 8.3 Exports

| Export | Contents |
|---|---|
| **Export load CSV (2 rows)** | Row 1 `stroke(mm)`, row 2 `F (N/100mm)` (or the basis used), resampled at the **stroke interval** (default 1.0 mm), last measured point appended. Choose **Original ordered samples** when the curve has a dwell or unload. Ready to paste into Excel. |
| **Export door pressure CSV (2 rows)** | `door station(mm)` and `CPRESS (kPa)` at the displayed frame, every **station interval** (default 1.3 mm), or **Original profile nodes**. |
| **Download history CSV** | Raw signed U1, U2, RF1, RF2 per sample with the projected values; missing values stay empty. |
| **Component exports (ZIP)** | Choose strips and panels: individual and overlaid force graphs (SVG), force CSVs, pressure CSVs/graphs, deformed DXF (mm) and SVG of each component at the displayed frame, with a manifest. |
| **Export displayed profile (DWG)** | The deformed section at the displayed frame and scale, in model XY mm, with seal, cavities and panels. |
| **Welt / OTR** | Station CSV, deformed XY section at Z = 0 (DXF), whole solid (STL) or 3D surface (DXF). |

File names include the panel, step, basis, interval and markers such as `-x2` (multiplier) or
`-partial`, so an exported file can always be traced back.

## 8.4 Reporting a result

State with every number:

- simulation type, model file and run name;
- step and panel, and the frame or stroke at which it was read;
- unit and basis: for example *N per 100 mm, plane stress, t = 1 mm*;
- any multiplier or sign reversal used for display;
- mesh size and whether sensitivity was checked.

A result marked **DEMO** (old synthetic data) or **partial** must not be used for design decisions
without saying so.
