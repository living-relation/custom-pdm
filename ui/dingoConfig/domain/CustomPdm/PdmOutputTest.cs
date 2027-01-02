using System.Text.RegularExpressions;
using domain.Devices;
using domain.Enums;
using domain.Models;

namespace domain.CustomPdm;

// custom-pdm uifix2 (2026-11-23), new way 2027-01-02: the /pdm "Output test" for real hardware. One message switches ONE
// output on for a short time (MessageCommand.OutputTest, firmware/core/param_protocol.cpp + functions/profet.h Test) and
// the BOARD ends it. No setting changes, so nothing has to be put back. Before, the PC wrote "always on" into the output
// and wrote the old values back at the end: with the cable out or the PC dead the output stayed on until a power cycle.
// The clock of the page, Stop, adapter disconnect and app close are in application/Services/PdmOutputTestService.cs.
// Proof: OutputTestTests, OutputTestLiveSimTests, firmware/sim/s6_failure.py T1-T7.
public record PdmOutputTestReply(int Output, bool Taken, int Ms);   // the board's answer

public enum PdmOutputTestState { On, Stopping, Settling, Done }

public static partial class PdmOutputTest
{
    public const double DefaultSeconds = 2, MinSeconds = 0.5, MaxSeconds = 10;

    public static double Seconds(double s) => double.IsNaN(s) ? DefaultSeconds : Math.Clamp(s, MinSeconds, MaxSeconds);

    [GeneratedRegex(@"fuel|pump|\beps\b|steer|starter|\bstart\b|crank", RegexOptions.IgnoreCase)]
    private static partial Regex SafetyName();

    // The safety-related function an output runs (fuel pump, EPS enable, starter), by its preset or its name; null = none.
    // The test of such an output needs a tick in the confirm box (Refused).
    public static string? SafetyFunction(PdmView v, PdmOutputRow row)
    {
        if (PdmPresets.KindOf(v, row) == PdmDeviceKind.FuelPump) return "fuel pump";
        var m = SafetyName().Match(row.Output.Name ?? "");
        if (!m.Success) return null;
        return m.Value.ToLowerInvariant() switch
        {
            "fuel" or "pump" => "fuel pump",
            "eps" or "steer" => "EPS / power steering",
            _ => "starter"
        };
    }

    public const string AdapterOff = "CAN adapter not connected.";
    public const string Running = "A Read All / Write All / Burn is running: the output test waits until it ends.";

    // Why this output must not be tested now (null = it may). inSync: the PC values of the output's board are what the
    // board was last seen to hold (PdmAutoRead.InSync): only then its name, limit and safety function are the real ones.
    public static string? Refused(PdmView v, PdmOutputRow? row, bool adapterConnected, bool busy, bool inSync,
        Func<FwDevice, bool> isConnected, bool safetyConfirmed)
    {
        if (!adapterConnected) return AdapterOff;
        if (busy) return Running;
        if (v.Blocking.Count > 0) return string.Join(" ", v.Blocking);
        if (row == null) return "Pick an output of the PDM.";
        var label = PdmFaults.OutputLabel(row);
        if (!isConnected(row.Device)) return $"{row.Board} is offline: the board must hear the test.";
        if (row.Output.PrimaryOutput >= 0)
            return $"{label} follows {row.Board} OUT{row.Output.PrimaryOutput + 1} (paired outputs): test OUT{row.Output.PrimaryOutput + 1}, it switches both.";
        if (!inSync)
            return $"The PC holds settings for {row.Board} that are not on the board (or the board was not read or written in this session): " +
                   "Write All or Read All first, so this page shows what the output really runs.";
        if (SafetyFunction(v, row) is { } f && !safetyConfirmed)
            return $"{label} runs the {f}: tick the box to say it is safe to switch it on now.";
        return null;
    }

    // ms 0 = stop
    public static DeviceCanFrame Frame(FwDevice dev, int i, int ms) => new()
    {
        DeviceBaseId = dev.BaseId,
        SendOnly = true,
        Frame = new CanFrame(dev.BaseId + FwDevice.ConfigTxOffset, 8,
            [(byte)MessageCommand.OutputTest, (byte)i, (byte)(i >> 8), 0, .. BitConverter.GetBytes(ms)]),
        Name = ms == 0 ? $"Output test: OUT{i + 1} stop" : $"Output test: OUT{i + 1} on for {ms} ms"
    };

    private static string A(double a) => FormattableString.Invariant($"{a:0.0} A");
    private static string S(double s) => FormattableString.Invariant($"{s:0.0} s");

    public static string OnText(string label, double nowA, double peakA, OutState state, double leftS) =>
        $"{label} is ON for the test: {A(nowA)} now, peak {A(peakA)}, state {state}, {S(Math.Max(0, leftS))} left.";

    public static string DoneText(string label, double onS, double lastA, double peakA, string why) =>
        $"{label}: tested {S(onS)} ({why}): {A(lastA)} at the end, peak {A(peakA)}. No setting on the board was changed.";
}
