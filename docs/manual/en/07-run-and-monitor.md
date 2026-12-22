# 7. Run and monitor an analysis

[Manual contents](README.md) · Previous: [6. OTR followability](06-otr-followability.md) · Next: [8. Read and export results](08-results-and-exports.md)

The run controls are the same for every simulation. They sit at the top of the **Results** stage and in
the quick-action bar.

## 7.1 Prepare the input deck

1. Open **Results** in the workflow.
2. Click **Prepare input deck** (or **Prepare deck** in the quick-action bar, **Alt+Shift+D**).
   This writes an Abaqus `.inp` from the current mesh, fixed nodes, materials, contact and motion. It
   never starts the solver.
3. When **Input ready** appears, you can **Inspect input deck** or **Download INP**.

If the button is disabled, the reason next to it names what is missing and which stage owns it, for
example *Review the fixed nodes in Mounting*. Fix that stage and return.

Any change to motion, friction or a material value makes the deck stale: prepare it again. The mesh and
fixed nodes are reused.

**2D only: contact pressure output.** **Include contact pressure in results** is on by default. Clear it
before preparing the deck if you do not need pressure graphs (the run is slightly lighter). Reaction
forces are always calculated.

## 7.2 Run Abaqus

1. Set **Run name** and **Solver CPUs**. The default CPU count comes from Settings.
2. Click **Run Abaqus** (**Alt+Shift+R**). For a model never saved to a file the button reads
   **Save model and run…**: choose the `.aqmodel` file and the run starts once it is saved.
3. The page switches to **Run diagnostics**.

![Run prepared and ready](../images/en/c10-prepare-and-run.jpg)

The submitted run is frozen: it keeps the exact deck, mesh and setup. Editing the model afterwards
never changes it. Results are written next to the `.aqmodel` as
`<model>-<run>-<time>-<id>.aqresult`, even if you close the window.

### Start the next simulation without waiting

You can go on as soon as a run is submitted:

1. On the run page, click **Change this model** to try another value, or **Choose another model**.
2. Set it up as usual. Import, mesh, fixed nodes and input deck work while Abaqus is running.
3. Click **Submit Abaqus analysis** again. Repeat as often as you like.

- Runs are solved **one after another**, in the order you submitted them, so they use one set of licenses
  at a time. The next one starts by itself, also when the one before it fails or is cancelled.
- A waiting run shows how many runs come before it. **Cancel job** takes it out of the line.
- Every run keeps its own setup. You may save the changed model over the same `.aqmodel` file; each run
  still writes its own result file.
- Without a free license the first run waits for one and the others wait behind it. You can go on
  setting up models meanwhile.
- You may close the window. The line goes on until it is empty. After a restart of the PC, open the
  application again and the waiting runs continue; the one that was interrupted is not repeated.

## 7.3 Follow progress

![Run diagnostics](../images/en/c10-diagnostics.jpg)

- **Progress** is the fraction of the submitted **simulated time** reached by accepted increments (not
  increment count or clock time). For two-step analyses each step is listed with the active one
  highlighted.
- **Queued** is 0 %. **99 %** covers result extraction and saving the `.aqresult`. **100 %** means the
  result is complete and saved.
- **Solver** and **Extraction** have separate states. A solver can succeed while extraction fails.
- **Run artifacts** lists the input deck, ODB, status (`.sta`) and log files for download.
- **Log tail** shows the worker, solver and extraction logs.

The same progress appears on the Dashboard run list and in the workspace. A licence wait keeps the last
known phase.

**3D followability:** click **Refresh result now** to read the latest saved frame while Abaqus runs, or
enable **Refresh automatically** with an interval in minutes.

## 7.4 When a run fails

![An extraction failure (test data)](../images/en/h05-diagnostics.jpg)

1. Read the diagnostic at the top. It distinguishes licence, disk, element distortion,
   constraint/singularity, convergence and external interruption problems, and keeps the original solver
   messages.
2. If **Extraction failed** but the solver succeeded, click **Retry extraction**. It re-reads the ODB
   without running the solver again.
3. If the solver failed but left a readable ODB, the run offers **Partial results**: it opens on the last
   saved frame with a notice naming the step and time, and where the run stopped, for example
   *Stopped in Closing at 7.20 of 10.00 mm (72.0 %)* (3D Welt and OTR show the share of the step). You can
   play and inspect every frame up to that point. A `…-partial.aqresult` file is saved. A planned step
   that never ran is shown as not started.
4. Correct the cause (mesh, stroke, mounting, material), **prepare a new deck** and run again. Do not
   resubmit unchanged inputs expecting a different result.

**Unknown / worker disconnected** means the worker lost contact for 30 s. Check whether Abaqus is still
running before starting anything new; see [migration and recovery](../../migration-and-recovery.md).

## 7.5 Good practice

- Run a coarse mesh first to check setup, then refine.
- Keep the step duration; shortening it to save time makes the implicit dynamic response less
  quasi-static.
- Name runs by what changed (`stroke 6 mm`, `mesh 0.3`), so the run list tells the story.
- Use **Duplicate setup** to compare design variants side by side.
