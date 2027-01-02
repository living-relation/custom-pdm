using domain.Common;
using domain.Devices;
using domain.Enums;

namespace domain.CustomPdm;

// Failure round 2027-01-02: a project file can be damaged and still be valid JSON (a block lost, a number gone, a
// value no message can carry). Before this check the blocks after a lost one moved up by one, or Write All stopped
// half way with an error. The file is refused as a whole instead, and the open project stays.
// Older files that only lack a newer setting still open: a missing setting takes its default, as before.
public static class PdmFileCheck
{
    // null = good. Else what is wrong, in plain words. Ours only: a stock board's file is not judged.
    public static string? Problem(FwDevice d)
    {
        if (!CustomPdmSettings.IsCustomType(d.DeviceTypeId)) return null;

        var right = new FwDevice(d.Name, d.BaseId, d.Def);
        if (!right.Params.Select(p => (p.Index, p.SubIndex)).SequenceEqual(d.Params.Select(p => (p.Index, p.SubIndex))))
            return $"board {d.Name} does not have all of its inputs, outputs and function blocks exactly once, in order";

        foreach (var p in d.Params)
            if (!Fits(p)) return $"board {d.Name}, {p.ParentName} {p.Name}: {p.GetValue()} is not a possible value";
        return null;
    }

    private static bool Fits(Models.DeviceParameter p)
    {
        try
        {
            if (p.ValueType == typeof(double) && !float.IsFinite(Convert.ToSingle(p.GetValue()))) return false;
            ParamCodec.ToFrame(MessageCommand.Null, p, 0);
            return true;
        }
        catch (Exception e) when (e is ArgumentException or OverflowException or InvalidCastException)
        {
            return false;
        }
    }
}
