# 10. Reference

[Manual contents](README.md) · Previous: [9. Troubleshooting](09-troubleshooting.md) · Next: [11. Clip followability](11-clip-followability.md)

## 10.1 Units

| Quantity | Unit |
|---|---|
| Length, displacement, stroke | mm |
| Force | N (reported per reporting width W, or N/mm) |
| Stress, Young's modulus, C10 | MPa (N/mm²) |
| D1 | MPa⁻¹ |
| Contact pressure (display, CSV) | kPa (= 1000 × MPa) |
| Density | tonne/mm³ (for example rubber ≈ 1.2e-9, steel ≈ 7.85e-9) |
| Time | s |
| Strain | dimensionless (–); compression negative |
| Angles | degrees |

## 10.2 Conventions

- **2D angles**: from +X, counter-clockwise positive. 0° = +X, 90° = +Y, −90° = down.
- **2D force basis**: displayed force = (RF · d) × W / t, where RF is the reaction, d the unit motion
  direction, W the reporting width (default 100 mm) and t the solver thickness (1 mm). Per-mm reporting
  divides by t only.
- **Welt tangent angle α**: from the chosen side (+X, −X, +Y or −Y) toward −Z; 90° = straight. Bend angle θ = 90° − α.
- **OTR tangent angle**: from −Y toward +Z; 90° = straight. **OTR wall starting angle**: from −Y toward +X.
- **Peak-height change** (Welt, OTR): deformed section maximum minus original maximum; negative = dropped. For a Welt bend up or down it is measured at right angles to the bent base.
- **Pressure** CPRESS ≥ 0; missing samples stay blank, a measured zero stays zero.

## 10.3 Elements and formulations

| Simulation | Analysis | Elements |
|---|---|---|
| 2D compression | Abaqus/Standard implicit dynamics, NLGEOM, plane stress | CPS4R (polymer), CPS4 (metal), CPS3 (triangles), R2D2 (rigid door/body) |
| 2D insertion force | Same, one step: Insertion | Same, plus up to two fixed rigid walls (optional) |
| 2D holding force | Same, two steps: Insertion, Withdrawal | Same, two rigid walls fixed |
| 3D Welt | Static, NLGEOM, prescribed guide, frictionless self-contact | C3D8RH (rubber), C3D8 (metal), C3D6H (triangle fillers) |
| 3D OTR | Static, NLGEOM, two steps: Seating, Followability | As Welt, plus rigid floor and wall |

Contact is hard in the normal direction with pair-specific Coulomb friction. Bonded material regions share
nodes (no slip). Interior partition seams are excluded from contact.

## 10.4 Defaults for new models

| Setting | Default |
|---|---|
| 2D global mesh size | 0.5 mm |
| Door stroke / angle / duration | 10 mm / −90° / 1.0 s |
| Body stroke | 0 mm (held) |
| Friction coefficients | 0.7 each (range 0–5) |
| Reporting width W / solver thickness t | 100 mm / 1 mm |
| Insertion stroke (insertion and holding force) and withdrawal stroke | 12 mm each, direction 0° (+X), 1 s per step, transverse **Free** |
| Welt segment / radius / tangent | 100 mm / 50 mm / 40°, bend to the right |
| OTR seal / guide / radius / tangent | 100 mm / 80 mm / 30 mm / 40° |
| OTR floor width / tilt | 30 mm / 10° |
| OTR wall toe offset / length / inside angle | 10 mm / 20 mm / 110° |
| Result stroke interval / pressure station interval | 1.0 mm / 1.3 mm |

Settings → **New-model defaults** can change the simulation type and mesh sizes for new models. Settings → **Drawing import** sets how far apart drawing curve ends may be and still be joined (standard 0.02 mm).

## 10.5 Keyboard and mouse

| Action | Keys |
|---|---|
| Generate mesh / Prepare deck / Run Abaqus | Alt+Shift+M / D / R |
| Save model | Ctrl+S |
| Fit and reset view | F |
| Zoom | Mouse wheel |
| Pan | Shift + drag, or middle-button drag |
| Add or remove from a selection | Ctrl + click, Ctrl + drag |
| Cancel an edit or a partition draft | Escape |

## 10.6 Glossary

| Term | Meaning |
|---|---|
| **W/S** | Weatherstrip. |
| **Region** | A closed area of the section that gets one material. |
| **Cavity** | An enclosed outline left empty (air). |
| **Partition** | A cut that splits one region into bonded regions with different materials. |
| **Role** | What a component is: weatherstrip seal, door panel, body panel, insertion panel, retaining wall. |
| **Fixed nodes (mounting)** | Mesh nodes held in place for the whole analysis (during insertion only, for holding force). |
| **Stroke** | Prescribed travel of a rigid panel along its direction. |
| **Reporting width W** | Seal length the displayed force represents; does not change the model. |
| **Input deck (.inp)** | The Abaqus input file written by Prepare. |
| **ODB** | The Abaqus output database. |
| **Extraction** | Reading the ODB into the result files the browser shows. |
| **.aqmodel / .aqresult** | Portable model file / portable result file. |
| **Station** | A position along the length of a 3D seal where the section is measured. |
| **Bonded mounting edge** | OTR: the edge that represents the tape and is driven along the baseline. |
| **Followability** | How well the seal keeps its shape and contact when installed along a curve. |
| **Insertion force** | Peak reaction while the panel is pushed in. |
| **Holding force** | Peak reaction while the panel is withdrawn. |
| **DEMO** | Old synthetic results; never for engineering decisions. |
