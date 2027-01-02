using System.Globalization;
using application.Services;
using domain.CustomPdm;
using domain.Devices;
using domain.Models;
using domain.Enums;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace CustomPdm.Tests;

// Every setting of the three boards at a random value its board takes: saved and opened again, and sent and taken in again as the CAN messages
// of a Write All / Read All, each one is what it was.
public class RandomSettingsFileTests
{
    private static object Random(Random rnd, DeviceParameter p, (double Min, double Max) r)
    {
        var old = p.GetValue();
        var x = rnd.Next(5) switch { 0 => r.Min, 1 => r.Max, _ => r.Min + rnd.NextDouble() * (r.Max - r.Min) };
        return old switch
        {
            bool => x >= 0.5,
            Enum e => Enum.GetValues(e.GetType()).Cast<object>().ToArray() is var all ? all[rnd.Next(all.Length)] : old,
            float or double => Convert.ChangeType((double)(float)x, old.GetType(), CultureInfo.InvariantCulture),
            _ => Convert.ChangeType(Math.Floor(x), old.GetType(), CultureInfo.InvariantCulture)
        };
    }

    [Theory]
    [InlineData(1)]
    [InlineData(2)]
    [InlineData(3)]
    public async Task EverySettingComesBackFromAFileAndFromTheBus(int seed)
    {
        var rnd = new Random(seed);
        var a = new FakePdm();
        Assert.Null(a.Run(PdmOpKind.ReadAll));
        var n = 0;
        foreach (var d in PdmOps.Roles.Select(a.Dev))
            foreach (var p in d.Params)
                if (PdmParamRanges.Of(d, p) is { } r && (p.Index, p.SubIndex) is not ((0, 1) or (0, 0))) { p.SetValue(Random(rnd, p, r)); n++; }
        Assert.True(n > 7900, $"{n} settings");

        var path = Path.Combine(Path.GetTempPath(), $"cpdm-random-{Guid.NewGuid():N}.json");
        ConfigFileManager Files() => new(NullLogger<ConfigFileManager>.Instance, new FwDeviceDefManager());
        await Files().SaveDevices(a.Mgr.GetDevices(), path);
        var loaded = (await Files().LoadDevices(path))!.OfType<FwDevice>().ToDictionary(d => d.Name);
        File.Delete(path);

        var wrong = new List<string>();
        var was = PdmOps.Roles.ToDictionary(x => x, x => a.Dev(x).Params.Select(p => p.GetValue()).ToList());
        foreach (var d in PdmOps.Roles.Select(a.Dev))
        {
            var l = loaded[d.Name];
            Assert.Equal(d.Params.Count, l.Params.Count);
            for (var i = 0; i < d.Params.Count; i++)
            {
                var p = d.Params[i];
                if (!Equals(p.GetValue(), l.Params[i].GetValue())) wrong.Add($"file: {d.Name} {p.Name} {p.GetValue()} -> {l.Params[i].GetValue()}");
            }
        }
        Assert.Null(a.Run(PdmOpKind.WriteAll));
        foreach (var role in PdmOps.Roles) foreach (var p in a.Dev(role).Params) if (p.Index != 0 && p.GetValue() is not string) p.SetValue(p.DefaultValue);
        Assert.Null(a.Run(PdmOpKind.ReadAll));
        foreach (var role in PdmOps.Roles)
            wrong.AddRange(a.Dev(role).Params.Zip(was[role]).Where(x => !Equals(x.First.GetValue(), x.Second)).Select(x => $"bus: {role} {x.First.Name} {x.Second} -> {x.First.GetValue()}"));
        Assert.True(wrong.Count == 0, $"{wrong.Count} of {n}: " + string.Join("\n", wrong.GroupBy(w => System.Text.RegularExpressions.Regex.Replace(w.Split(" -> ")[0].Split(" ")[2], @"\d+", "N")).Select(g => $"{g.Count()} x {g.First()}").Take(40)));
    }
}
