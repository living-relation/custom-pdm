using System.Globalization;
using System.Text.RegularExpressions;
using domain.Devices;
using domain.Models;

namespace domain.CustomPdm;

// The smallest and largest value a board takes for each setting (PdmParamRanges.Table.cs, from the firmware's own table). A value outside is
// refused by the board, and with it the whole Write All: nothing said which field it was until the write had failed.
public static partial class PdmParamRanges
{
    private static readonly Dictionary<int, Dictionary<(int Index, int Sub), (double Min, double Max)>> Tables = new() { [14] = Parse(BoardA), [15] = Parse(BoardB) };

    private static Dictionary<(int, int), (double, double)> Parse(string table)
    {
        var all = new Dictionary<(int, int), (double, double)>();
        foreach (var c in table.Split('\n', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries).Select(l => l.Split(' ')))
            for (var i = int.Parse(c[0], NumberStyles.HexNumber); i <= int.Parse(c[1], NumberStyles.HexNumber); i++)
                all[(i, int.Parse(c[2]))] = (double.Parse(c[3], CultureInfo.InvariantCulture), double.Parse(c[4], CultureInfo.InvariantCulture));
        return all;
    }

    public static (double Min, double Max)? Of(FwDevice d, DeviceParameter p) =>
        Tables.TryGetValue(d.DeviceTypeId, out var t) && t.TryGetValue((p.Index, p.SubIndex), out var r) ? r : null;

    // "output[3].inrushCurrentLimit" -> "output 3, inrush current limit"
    private static string Words(string name) =>
        CamelStep().Replace(Number().Replace(name.Replace("customPdm.", ""), " $1").Replace(".", ", "), " $0").ToLowerInvariant();
    [GeneratedRegex(@"\[(\d+)\]")] private static partial Regex Number();
    [GeneratedRegex("(?<=[a-z])[A-Z]")] private static partial Regex CamelStep();

    public static IEnumerable<string> Refused(FwDevice d)
    {
        foreach (var p in d.Params)
        {
            var v = p.GetValue();
            if (v is string or not IConvertible || Of(d, p) is not { } r) continue;
            var value = Convert.ToDouble(v is Enum ? Convert.ToInt64(v) : v, CultureInfo.InvariantCulture);
            if (value >= r.Min - 1e-6 && value <= r.Max * (1 + 1e-6) + 1e-6) continue;
            yield return FormattableString.Invariant($"{Words(p.Name)} is {value:0.###}, the board takes {r.Min:0.###} to {r.Max:0.###}");
        }
    }
}
