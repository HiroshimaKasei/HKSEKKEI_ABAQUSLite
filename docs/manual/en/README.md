# Abaqus-Lite simulation manual

[日本語](../ja/README.md) · [Manual home](../README.md) · [Documentation index](../../README.md)

This manual teaches new engineers how to run every simulation in Abaqus-Lite, from a CAD drawing to a
result you can report. Each chapter is a hands-on walk-through using a practice drawing from
[`examples/practice`](../../../examples/practice), followed by what to check and how to read the result.

The whole manual also opens **inside the application**: click **Manual** in the sidebar, or the book button at the
top of the setup panel. The book button opens the chapter of your simulation at the step you are on, beside
your model.

You do not need to know Abaqus/CAE. You do need to know your part: which regions are sponge, solid
rubber or metal, how it is mounted, and how the panel moves.

## Which simulation do I need?

| Question you want answered | Simulation | Chapter |
|---|---|---|
| How much force does it take to close the door onto the seal? What is the contact pressure on the door? | **2D compression** (single or multiple W/S, optional body seating) | [3. 2D compression](03-compression.md) |
| How much force does it take to push a panel or flange into the seal? | **2D insertion force** (insertion only) | [14. Insertion force](14-insertion-force.md) |
| How strongly does the seal grip a flange or panel when it is pulled out? | **2D holding force** (insertion, then withdrawal) | [4. Holding force](04-holding-force.md) |
| Does a Welt seal follow a curved base guide without collapsing? | **3D Welt W/S followability** | [5. Welt followability](05-welt-followability.md) |
| Does an OTR seal bonded to a floor stay seated against the wall as it follows a curved baseline? | **3D OTR W/S followability** | [6. OTR followability](06-otr-followability.md) |
| How does a straight seal deform when its clips are pulled into holes in an STL/STEP body panel? | **3D clip-mounted seal followability** | [11. Clip followability](11-clip-followability.md) |
| How do I get a usable mesh of a STEP part that Abaqus cannot mesh? | **STEP to mesh** (tool) | [12. STEP to Abaqus mesh](12-step-to-mesh.md) |

If you are unsure, start with 2D compression: it is the most common analysis and teaches every step
the other simulations reuse.

## The workflow in one picture

Every simulation follows the same stages in the **Workspace**. The 3D simulations skip Mounting,
Contact and Motion because their supports and motion are built into the formulation.

```mermaid
flowchart LR
  A[Import<br/>DXF / DWG] --> B[Components<br/>roles]
  B --> C[Materials<br/>one card per region]
  C --> D[Mesh]
  D --> E[Mounting<br/>fixed nodes]
  E --> F[Contact<br/>friction]
  F --> G[Motion<br/>stroke, angle, time]
  G --> H[Results<br/>prepare deck, run, read]
```

The **quick-action bar** under the model header always shows the next step:
**Generate mesh → Prepare deck → Run Abaqus** (keyboard **Alt+Shift+M / D / R**).

## Chapters

1. [Getting started](01-getting-started.md): launch, the welcome guide, connecting Abaqus, the screen layout and saving files.
2. [Materials](02-materials.md): building the material library, choosing a model and comparing stress–strain curves.
3. [2D compression](03-compression.md): door closing load, multiple seals and body seating.
4. [2D holding force](04-holding-force.md): insertion and withdrawal of a panel. For the insertion alone, see chapter 14.
5. [3D Welt followability](05-welt-followability.md): a seal swept along a prescribed base guide.
6. [3D OTR followability](06-otr-followability.md): a seal bonded to a floor, seated against a wall and laid along a curve.
7. [Run and monitor an analysis](07-run-and-monitor.md): preparing the input deck, submitting, progress and diagnostics.
8. [Read and export results](08-results-and-exports.md): fields, curves, pressure, exports.
9. [Troubleshooting](09-troubleshooting.md): import, mesh, readiness and solver problems.
10. [Reference](10-reference.md): units, sign conventions, element types, defaults, shortcuts and glossary.
11. [3D clip followability](11-clip-followability.md): a straight seal pulled onto an imported panel by clips tied to its clip face.
12. [STEP to Abaqus mesh](12-step-to-mesh.md): mesh a difficult STEP part and save it as an orphan-mesh INP file.
13. [Work with an AI assistant](13-ai-assistant.md): let Claude set up, run and explain simulations.
14. [2D insertion force](14-insertion-force.md): push a panel into the seal and read the peak force, without withdrawal.

## Before you trust a number

Abaqus-Lite makes setup faster; it does not make an analysis correct. For every result you report:

- Keep **solver completion**, **result extraction**, **numerical sensitivity** (mesh and time step) and
  **physical correlation** (comparison with a test) as separate claims. A completed run proves only the first.
- Record the unit system (N-mm-s-tonne), solver thickness, reporting width or force normalisation,
  step, panel, sign convention and where a field was measured.
- Treat the practice drawings and sample materials in this manual as teaching data. Their numbers are
  not material data for real parts.

Screens in this manual come from the isolated test instance with a launcher double in place of
Abaqus. They show where controls are; result values in them are manufactured and must not be read as
engineering results.
