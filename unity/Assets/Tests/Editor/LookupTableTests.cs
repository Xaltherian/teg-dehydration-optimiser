using System;
using NUnit.Framework;
using TegViewer;

// Edit Mode tests (Window > General > Test Runner). CI runs the same file with plain .NET,
// see tools/unity-tests. The table values are made up, only to exercise the parser.
public class LookupTableTests
{
    const string Csv =
        "case,a,b\n" +
        "c1,1.5,-2\r\n" +
        "\n" +
        "c2,3e2,\n";

    [Test]
    public void ReadsRowsByKey()
    {
        var t = LookupTable.Parse(Csv, "case");
        Assert.AreEqual(new[] { "a", "b" }, t.Columns);
        Assert.AreEqual(2, t.Rows.Count);
        Assert.AreEqual(1.5, t.Rows["c1"]["a"]);
        Assert.AreEqual(-2.0, t.Rows["c1"]["b"]);
        Assert.AreEqual(300.0, t.Rows["c2"]["a"]);
    }

    [Test]
    public void EmptyCellIsNaN()
    {
        var t = LookupTable.Parse(Csv, "case");
        Assert.IsTrue(double.IsNaN(t.Rows["c2"]["b"]));
    }

    [Test]
    public void TryGetMissesCleanly()
    {
        var t = LookupTable.Parse(Csv, "case");
        Assert.IsTrue(t.TryGet("c1", "a", out var x));
        Assert.AreEqual(1.5, x);
        Assert.IsFalse(t.TryGet("nope", "a", out _));
        Assert.IsFalse(t.TryGet("c1", "nope", out _));
    }

    [Test]
    public void KeyColumnCanBeAnywhere()
    {
        var t = LookupTable.Parse("a,case\n1,x\n2,y\n", "case");
        Assert.AreEqual(2.0, t.Rows["y"]["a"]);
    }

    [Test]
    public void QuotedCells()
    {
        var t = LookupTable.Parse("case,a\n\"k, \"\"1\"\"\",4\n", "case");
        Assert.AreEqual(4.0, t.Rows["k, \"1\""]["a"]);
    }

    [Test]
    public void DecimalMarkIsAlwaysADot()
    {
        var before = System.Threading.Thread.CurrentThread.CurrentCulture;
        try
        {
            System.Threading.Thread.CurrentThread.CurrentCulture =
                new System.Globalization.CultureInfo("de-DE");
            var t = LookupTable.Parse("case,a\nk,0.25\n", "case");
            Assert.AreEqual(0.25, t.Rows["k"]["a"]);
        }
        finally
        {
            System.Threading.Thread.CurrentThread.CurrentCulture = before;
        }
    }

    [TestCase("", "empty")]
    [TestCase("x,a\nk,1\n", "no column named 'case'")]
    [TestCase("case,a,a\nk,1,2\n", "appears twice")]
    [TestCase("case,a\nk,1,2\n", "3 cells, header has 2")]
    [TestCase("case,a\nk,1\nk,2\n", "key 'k' appears twice")]
    [TestCase("case,a\nk,hot\n", "'hot' is not a number")]
    [TestCase("case,a\n\"k,1\n", "never closed")]
    public void RejectsBadTables(string csv, string message)
    {
        var e = Assert.Throws<FormatException>(() => LookupTable.Parse(csv, "case"));
        StringAssert.Contains(message, e.Message);
    }
}
