using System;
using System.Globalization;
using ACadSharp;
using ACadSharp.Entities;
using ACadSharp.IO;
using ACadSharp.Tables;
using ACadSharp.Types.Units;
using CSMath;

// Writes a synthetic two-material section for tests/test_dwg_extrusion.py.
// Usage: ExtrusionFixture.exe <out.dwg> <noiseX> <noiseY> [plain|quarter-turn|negative-scale|tilted|base-point|array|nested]
// The optional fourth argument draws the section inside a placed block.
// World geometry is the same for every noise value: only the extrusions change.
internal static class ExtrusionFixture
{
    private static void Line(CadDocument doc, double x1, double y1, double x2, double y2)
    {
        doc.Entities.Add(new Line { StartPoint = new XYZ(x1, y1, 0), EndPoint = new XYZ(x2, y2, 0) });
    }

    // Draws the section inside one block reference with a -Z extrusion.
    private static CadDocument AsBlock(CadDocument section, string placement, double nx, double ny)
    {
        var doc = new CadDocument(ACadVersion.AC1027);
        doc.Header.InsUnits = UnitsType.Millimeters;
        var block = new BlockRecord("SECTION");
        foreach (Entity entity in section.Entities)
        {
            block.Entities.Add((Entity)entity.Clone());
        }
        doc.BlockRecords.Add(block);
        if (placement == "base-point" || placement == "nested")
        {
            block.BlockEntity.BasePoint = new XYZ(15, 5, 0);
        }
        if (placement == "nested")
        {
            var outer = new BlockRecord("OUTER");
            outer.Entities.Add(new Insert(block) { InsertPoint = new XYZ(30, 0, 0) });
            doc.BlockRecords.Add(outer);
            outer.BlockEntity.BasePoint = new XYZ(3, 4, 0);
            block = outer;
        }
        var insert = new Insert(block)
        {
            InsertPoint = new XYZ(-100, 7, 0),
            Normal = placement == "tilted" ? new XYZ(0, 1, 0) : new XYZ(nx, ny, -1)
        };
        if (placement == "quarter-turn")
        {
            insert.Rotation = Math.PI / 2;
        }
        else if (placement == "negative-scale")
        {
            insert.XScale = -1;
        }
        else if (placement == "base-point" || placement == "array")
        {
            insert.Rotation = Math.PI / 2;
            insert.XScale = insert.YScale = insert.ZScale = 2;
        }
        if (placement == "array")
        {
            insert.ColumnCount = 3;
            insert.ColumnSpacing = 40;
            insert.RowCount = 2;
            insert.RowSpacing = 50;
        }
        doc.Entities.Add(insert);
        return doc;
    }

    private static int Main(string[] args)
    {
        double nx = double.Parse(args[1], CultureInfo.InvariantCulture);
        double ny = double.Parse(args[2], CultureInfo.InvariantCulture);
        var doc = new CadDocument(ACadVersion.AC1027);
        doc.Header.InsUnits = UnitsType.Millimeters;

        // Clip body below y = 5 and bulb wall above it, both open along y = 5.
        Line(doc, 10, 5, 10, 0);
        Line(doc, 10, 0, 20, 0);
        Line(doc, 20, 0, 20, 5);
        Line(doc, 20, 5, 20, 15);
        Line(doc, 20, 15, 10, 15);
        Line(doc, 10, 15, 10, 5);

        // The shared dome closes both. Object X runs opposite to world X under -Z.
        doc.Entities.Add(new Arc
        {
            Center = new XYZ(-15, 5, 0), Radius = 5, StartAngle = 0, EndAngle = Math.PI,
            Normal = new XYZ(nx, ny, -1)
        });
        doc.Entities.Add(new Circle
        {
            Center = new XYZ(15, 12.5, 0), Radius = 1, Normal = new XYZ(nx, ny, 1)
        });
        var insert = new LwPolyline { IsClosed = true, Normal = new XYZ(nx, ny, -1) };
        insert.Vertices.Add(new LwPolyline.Vertex(-12, 1));
        insert.Vertices.Add(new LwPolyline.Vertex(-18, 1));
        insert.Vertices.Add(new LwPolyline.Vertex(-18, 3) { Bulge = -0.5 });
        insert.Vertices.Add(new LwPolyline.Vertex(-12, 3));
        doc.Entities.Add(insert);

        if (args.Length > 3)
        {
            doc = AsBlock(doc, args[3], nx, ny);
        }
        DwgWriter.Write(args[0], doc);
        return 0;
    }
}
