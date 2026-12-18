# 2. Materials

[Manual contents](README.md) · Previous: [1. Getting started](01-getting-started.md) · Next: [3. 2D compression](03-compression.md)

Every simulation needs a material card for each filled region of the seal. Cards live in one shared,
versioned **material library** (sidebar → **Materials**). A model stores the exact card version it was
given, so editing a card later never changes an old result.

## 2.1 Choose a material model

| Model | Use it for | Inputs (units) |
|---|---|---|
| **Linear elastic (E, ν)** | Metal inserts, hard plastics, rigid carriers, or a quick small-strain estimate | Density (tonne/mm³), Young's modulus **E** (MPa), Poisson's ratio **ν** (–) |
| **Compressible neo-Hookean** | Solid (dense) rubber | Density, **C10** (MPa), **D1** (MPa⁻¹). Initial E ≈ 6·C10; D1 = 0 means incompressible |
| **Hyperfoam · test data** | Sponge (cellular) rubber | Density and a uniaxial test table: nominal stress (MPa), axial nominal strain (–), lateral nominal strain (–) |
| **CAE library law** | Cards imported from an Abaqus/CAE `.lib` | Shown read-only exactly as the source defines them; only a missing density can be added |

A new card starts as **Linear elastic**, the simplest model. The box under **Material model** explains
the selected model, and every field shows its unit.

**Engineering family** decides the element type: **Polymer** uses reduced-integration CPS4R quads,
**Metal** uses full-integration CPS4 quads. Changing the family needs a new mesh; changing a coefficient
does not.

## 2.2 Create a card

1. Open **Materials** in the sidebar and click **New material**.
2. Type a **Material name** that identifies the grade, for example `EPDM sponge 0.5 g/cc – supplier X`.
3. Choose the **Material model** and **Engineering family**.
4. Enter the values with their units. For a hyperfoam card, type the test rows or click
   **Paste table data** to paste three columns from Excel (stress, axial strain, lateral strain). The paste
   is checked before it is applied: a bad row is listed with its line number.
5. Click **Save material**. The card becomes version **v1**. Each later save that changes a value
   creates v2, v3, …; **Version history** shows which saved models use each version.

![A hyperfoam card with its test table](../images/en/m01-material-library.jpg)

> **Sign convention for test data.** Compression is negative. A sponge compressed by 50 % has an
> axial nominal strain of −0.5 and a negative nominal stress.

![A linear elastic card](../images/en/m02-linear-card.jpg)

## 2.3 Compare stress–strain curves

Below the editor, **Stress–strain comparison** draws any number of cards on one chart.

1. Click a material chip to add it, or **Compare all**. **Clear** removes them.
2. Choose the **Strain range**: **Compression**, **Both** or **Tension**, and the **Largest strain |ε|**.
3. Read the curves:
   - **Solid line with markers**: measured test points, exactly as stored, joined in order.
   - **Dashed line ("computed")**: a curve calculated from the card's parameters. Linear: σ = E·ε.
     Neo-Hookean: σ = 2·C10·(λ − λ⁻²) with λ = 1 + ε. Metal (CAE): elastic up to the first yield
     stress, then the hardening table.
   - The right chart shows **lateral strain against axial strain**, useful for checking Poisson
     behaviour of sponge data.
4. The table lists density, E (or the small-strain modulus E₀), ν, C10, D1, yield stress and the
   number of measured points, all with units.

![Stress–strain comparison](../images/en/m03-comparison.jpg)

Use the comparison to catch data-entry mistakes (a sign error, strain entered in % instead of –, or a
modulus 1000 times too large) before you run anything. The computed curves are a visual check of the
card, not a solver result.

## 2.4 Import cards from Abaqus/CAE

1. Under **CAE library import**, click **Choose a .lib file**. The file is read, never executed.
2. Each record shows its law, its family and whether it is **ready for a new 2D run**, **needs a
   density** or has **no structural law**.
3. Tick the records to register, check the family (polymer or metal) of each, and import.
4. A card that **needs a density**: open it, type the density and save. This creates a new version.

**CAE library export** writes the original CAE record bytes back to a folder.

## 2.5 Assign materials in a model

In the Workspace, open the **Materials** stage:

1. Pick a region in **Material region** (or click it in the viewport). Use **Component** to select all
   filled regions of a part, or **Region** for one region.
2. Choose the card in **Assign from the material library**. The assignment saves automatically and
   pins the current version.
3. Repeat for every region. The legend under the viewport shows each material colour.

Rules that matter:

- **Enclosed outlines start empty.** An outline inside the seal is treated as a cavity until you
  assign it a material. Assign a card only if it is a real insert (for example a metal carrier); leave
  air cavities empty.
- **Neighbouring regions are bonded.** Two filled regions that share an edge share mesh nodes. There is
  no slip or debonding at that interface.
- **Updating a pin is explicit.** When a card has a newer version, the model keeps its old version
  until you click **Adopt vN**.

## 2.6 Split one region into two materials (partition)

If the drawing has one closed region that is physically two materials (for example a sponge bulb on a
solid base drawn as one outline):

1. In **Components**, select the region and click **Partition region**.
2. Click two points across the wall where the material changes. For a hollow bulb, draw the guide
   across both walls, or add a second guide.
3. Check the preview: it reports how many regions the cut makes and their areas. **Apply partition**
   is enabled only when the cut really separates the region.
4. **Apply partition**, then assign a material to each new region.
5. Generate a new mesh and select the fixed nodes again: the old mesh no longer matches.

**Undo last guide**, **Redo guide**, **Remove guide** and **Cancel cut** (or Esc) edit the draft. **Precision entry**
lets you type the guide end points in mm instead of clicking.

**Undo a partition.** Under **History** in Components, **Undo** and **Redo** (Ctrl+Z and Ctrl+Y) step
through the saved changes: partitions, deleted or disabled parts, and settings. The list shows every
step; click a line to go straight to it. The history survives closing the model. A new change after an
undo replaces the undone steps in the list. Setting edits made after a partition are a step of their
own, so they are undone before the partition is.
