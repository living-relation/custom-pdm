using System.Text.Json.Nodes;
using application.Services;
using domain.CustomPdm;
using domain.Devices;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace CustomPdm.Tests;

// Failure round 2027-01-02: a damaged project file, and a save that is cut off (PC crash, full disk).
public class ProjectFileDamageTests
{
    private static ConfigFileManager Files() => new(NullLogger<ConfigFileManager>.Instance, new FwDeviceDefManager());
    private static string TempFile(string name) => Path.Combine(Path.GetTempPath(), $"cpdm-{name}-{Guid.NewGuid():N}.json");

    private static async Task<string> Saved()
    {
        var a = new FakePdm();
        Assert.Null(a.Run(PdmOpKind.ReadAll));
        var path = TempFile("damage");
        await Files().SaveDevices(a.Mgr.GetDevices(), path);
        return path;
    }

    // the disk gives up in the middle of the file
    private sealed class HalfWriter() : ConfigFileManager(NullLogger<ConfigFileManager>.Instance, new FwDeviceDefManager())
    {
        protected override async Task WriteText(string path, string text)
        {
            await File.WriteAllTextAsync(path, text[..(text.Length / 2)]);
            throw new IOException("There is not enough space on the disk.");
        }
    }

    [Fact]
    public async Task ASaveThatIsCutOffLeavesTheOldFileWhole()
    {
        var path = await Saved();
        var before = File.ReadAllText(path);
        var half = new HalfWriter();
        var devices = (await half.LoadDevices(path))!;
        devices.OfType<FwDevice>().First().Outputs[0].Name = "Changed";

        await Assert.ThrowsAsync<IOException>(() => half.SaveDevices(devices, path));

        Assert.Equal(before, File.ReadAllText(path));
        Assert.Equal([path], Directory.GetFiles(Path.GetDirectoryName(path)!, Path.GetFileNameWithoutExtension(path) + "*"));
    }

    public static TheoryData<string, string?> Damage => new()
    {
        { "$.devices[0].timers", "null" },               // a whole block list gone
        { "$.devices[2].virtualInputs[13]", null },      // one block gone: the next ones would move up
        { "$.devices[1].outputs[3]", "null" },
        { "$.devices[1].canOutputs[11].number", null },  // a block that no longer says which one it is
        { "$.devices[1].outputs[3].number", "3" },       // two blocks with the same number
        { "$.devices[2].canInputs[12].bus", "-5" },      // does not fit the message to the board
        { "$.devices[0].outputs[0].currentLimit", "1e300" },
        { "$.dbcDevices", "null" },
    };

    [Theory]
    [MemberData(nameof(Damage))]
    public async Task ADamagedFileIsRefusedInPlainWordsAndTheOpenProjectStays(string where, string? value)
    {
        var good = await Saved();
        var root = JsonNode.Parse(File.ReadAllText(good))!;
        Change(root, where, value);
        var bad = TempFile("bad");
        File.WriteAllText(bad, root.ToJsonString());

        var files = Files();
        Assert.NotNull(await files.LoadDevices(good));
        var ex = await Assert.ThrowsAsync<InvalidDataException>(() => files.LoadDevices(bad));

        Assert.StartsWith("This project file is damaged", ex.Message);
        Assert.Equal(good, files.CurrentFilePath);   // Save must not write the open project over the damaged file
    }

    private static void Change(JsonNode root, string where, string? value)
    {
        JsonNode node = root;
        var steps = System.Text.RegularExpressions.Regex.Matches(where[1..], @"\.(\w+)|\[(\d+)\]").ToList();
        for (var i = 0; i < steps.Count; i++)
        {
            var last = i == steps.Count - 1;
            var v = value == null ? null : JsonNode.Parse(value);
            if (steps[i].Groups[1].Success)
            {
                var o = node.AsObject();
                var key = o.Single(k => k.Key.Equals(steps[i].Groups[1].Value, StringComparison.OrdinalIgnoreCase)).Key;
                if (!last) node = o[key]!;
                else if (value == null) o.Remove(key);
                else o[key] = v;
            }
            else
            {
                var a = node.AsArray();
                var n = int.Parse(steps[i].Groups[2].Value);
                if (!last) node = a[n]!;
                else if (value == null) a.RemoveAt(n);
                else a[n] = v;
            }
        }
    }
}
