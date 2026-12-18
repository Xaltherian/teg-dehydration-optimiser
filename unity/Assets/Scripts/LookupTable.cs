using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace TegViewer
{
    /// <summary>
    /// A CSV table read into a dictionary: one row per key, each row a map from column name
    /// to number. The first line is the header. Numbers use a dot as the decimal mark.
    /// An empty cell is read as NaN; any other cell that isn't a number is an error.
    /// No UnityEngine types here, so it can be tested outside the editor too.
    /// Typical use: LookupTable.Parse(textAsset.text, "case").
    /// </summary>
    public sealed class LookupTable
    {
        public string KeyColumn { get; }
        public IReadOnlyList<string> Columns { get; }
        public IReadOnlyDictionary<string, IReadOnlyDictionary<string, double>> Rows { get; }

        LookupTable(
            string keyColumn,
            List<string> columns,
            Dictionary<string, IReadOnlyDictionary<string, double>> rows)
        {
            KeyColumn = keyColumn;
            Columns = columns;
            Rows = rows;
        }

        public bool TryGet(string key, string column, out double value)
        {
            value = double.NaN;
            return Rows.TryGetValue(key, out var row) && row.TryGetValue(column, out value);
        }

        public static LookupTable Parse(string csv, string keyColumn)
        {
            if (csv == null) throw new ArgumentNullException(nameof(csv));
            var lines = csv.Replace("\r\n", "\n").Replace('\r', '\n').Split('\n');

            int lineNo = 0;
            List<string> header = null;
            while (lineNo < lines.Length && header == null)
            {
                if (lines[lineNo].Trim().Length > 0) header = SplitLine(lines[lineNo], lineNo + 1);
                lineNo++;
            }
            if (header == null) throw new FormatException("CSV is empty");

            int keyIndex = header.IndexOf(keyColumn);
            if (keyIndex < 0)
                throw new FormatException($"no column named '{keyColumn}' in the header");
            var seen = new HashSet<string>();
            foreach (var name in header)
                if (!seen.Add(name)) throw new FormatException($"column '{name}' appears twice");

            var columns = new List<string>(header);
            columns.RemoveAt(keyIndex);
            var rows = new Dictionary<string, IReadOnlyDictionary<string, double>>();

            for (; lineNo < lines.Length; lineNo++)
            {
                if (lines[lineNo].Trim().Length == 0) continue;
                var cells = SplitLine(lines[lineNo], lineNo + 1);
                if (cells.Count != header.Count)
                    throw new FormatException(
                        $"line {lineNo + 1}: {cells.Count} cells, header has {header.Count}");

                string key = cells[keyIndex].Trim();
                if (rows.ContainsKey(key))
                    throw new FormatException($"line {lineNo + 1}: key '{key}' appears twice");

                var row = new Dictionary<string, double>();
                for (int c = 0; c < header.Count; c++)
                {
                    if (c == keyIndex) continue;
                    row[header[c]] = ParseNumber(cells[c], lineNo + 1, header[c]);
                }
                rows[key] = row;
            }
            return new LookupTable(keyColumn, columns, rows);
        }

        static double ParseNumber(string cell, int line, string column)
        {
            var text = cell.Trim();
            if (text.Length == 0) return double.NaN;
            if (double.TryParse(text, NumberStyles.Float, CultureInfo.InvariantCulture, out var x))
                return x;
            throw new FormatException($"line {line}, column '{column}': '{text}' is not a number");
        }

        // Splits one CSV line. Handles double-quoted cells with commas and "" inside them.
        static List<string> SplitLine(string line, int lineNo)
        {
            var cells = new List<string>();
            var cell = new StringBuilder();
            bool quoted = false;
            for (int i = 0; i < line.Length; i++)
            {
                char ch = line[i];
                if (quoted)
                {
                    if (ch == '"' && i + 1 < line.Length && line[i + 1] == '"') { cell.Append('"'); i++; }
                    else if (ch == '"') quoted = false;
                    else cell.Append(ch);
                }
                else if (ch == '"') quoted = true;
                else if (ch == ',') { cells.Add(cell.ToString()); cell.Clear(); }
                else cell.Append(ch);
            }
            if (quoted) throw new FormatException($"line {lineNo}: a quote is never closed");
            cells.Add(cell.ToString());
            for (int i = 0; i < cells.Count; i++) cells[i] = cells[i].Trim();
            return cells;
        }
    }
}
