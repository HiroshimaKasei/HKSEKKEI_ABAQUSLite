# 12. STEP to Abaqus mesh

[← Contents](README.md)

Some STEP parts cannot be meshed well in Abaqus/CAE because the CAD contains slivers: faces and edges far
smaller than an element. This tool meshes the part in Abaqus-Lite and saves an INP file. Abaqus/CAE imports
that file as an orphan mesh: a part with nodes and elements but no CAD geometry.

## 12.1 Make the mesh

1. Click **STEP to mesh** in the sidebar.
2. Click **Import STEP file** and choose a `.stp` or `.step` file (up to 96 MiB). The card shows the size of the
   part, its average wall thickness and how many very short edges and very small faces it has.
3. Choose the **Element type**:

   | Type | Use it for |
   |---|---|
   | C3D10H | Rubber. The default. |
   | C3D10 | Metal or plastic |
   | C3D10M, C3D10MH | Contact problems (MH for rubber) |
   | C3D4, C3D4H | Quick trials. First-order elements are stiffer than the real part. |
   | S3, S3R | Shell mesh of the surface |
   | R3D3 | Rigid surface, for example a panel or a tool |

4. Set the **Element size**. The suggested value gives one to two elements through an average wall.
   **Smallest element edge** is set to half of it; small radii use elements down to this length, and smaller CAD
   details are simplified.
5. Click **Generate solid mesh** (or **Generate surface mesh**). You can leave the page while it runs, or cancel it.
6. Check **Mesh result**:
   - **Lowest quality** is 1 for a perfect element and 0 for a flat one. Use a smaller element size if badly shaped
     elements are reported.
   - The volume should differ from the CAD by well under 1%.
   - CAD faces too thin to mesh are left out and their neighbours are joined. The number of such faces is shown.
   - If walls of the part touch, for example in a groove that closes to nothing, they are moved apart very
     slightly. The largest movement is shown.
7. Click **Save INP file**.

## 12.2 Use it in Abaqus/CAE

1. Choose **File > Import > Model**, set the file filter to Abaqus Input File (`*.inp`) and select the file.
2. Each solid in the STEP file becomes its own part, in the original CAD position. Units are mm.
3. Create the material and section, and assign the section to the set `ALL_ELEMENTS`.
4. Use the surface `OUTER_SKIN` for contact. A solid mesh also has the node set `SKIN_NODES`.
5. To pick a face for a load or boundary condition, select element faces **by angle**, because there are no CAD faces.

For R3D3, add a reference point and a rigid body constraint. You can change the element type in the Mesh module
with **Mesh > Element Type**.

## 12.3 Limits

- The mesh uses tetrahedra and triangles only. Parts that can be swept with hexahedra are better meshed in Abaqus.
- The edges of second-order elements are straight.
- Solids that touch each other are not joined. Add a tie constraint in Abaqus.
- A STEP file with surfaces only can be filled with solid elements only if the surfaces close completely.
- A shell mesh follows the outside of the part, not its mid-surface.
- More than 3,000,000 elements are refused.
- A good mesh is not a converged result. Repeat the analysis with a smaller element size before you report a number.
