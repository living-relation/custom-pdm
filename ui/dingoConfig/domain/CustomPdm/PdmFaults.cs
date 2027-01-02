using System.Text.RegularExpressions;
using domain.Devices;
using domain.Devices.Functions;
using domain.Enums;
using domain.Models;

namespace domain.CustomPdm;

// custom-pdm uipolish (2026-11-21): faults in plain words.
// 1. Lines: what is wrong on the PDM right now, for the top of /pdm, from the live values the boards send
//    (output state + trip count, the three thermal flags, board temperature). Before: only the small FAULT chip in the
//    output's row and the stock log line "B ID: 1408, Src: OverCurrent 2 39 0".
//    Warnings: what is wrong while nothing is switched off for it: an output that is on without its load, a CAN message
//    a board waits for that has stopped (free bits of msg 3, firmware custompdm_*/msg.cpp).
// 2. Reset: the firmware has no "clear faults" command. What it has (read in firmware/core/device.cpp and
//    functions/profet.h, PRO_FEATURES P3): the rising edge of the var picked by param 0x7F00 sub 6 (master retry
//    input) takes every output out of Overcurrent / Fault; a latched Fault has no other way out but a power cycle
//    (functions/profet.cpp "Fault requires power cycle"). The button makes that edge with three live single-param
//    writes (stock MsgCmd::Write, applied at once, nothing burned): sub 6 = 0 (always false), = 1 (always true: the
//    edge), = the value it had. Proven on the sim boards in FaultLiveSimTests.
// 3. LogWords: words added to the stock log lines of our boards (firmware/comms/infomsg.cpp: what each line's three
//    numbers are).
public record PdmFaultLine(string Text, bool Reset);   // Reset: the Reset faults button clears it

public static partial class PdmFaults
{
    public const int AlwaysFalseVar = 0, AlwaysTrueVar = 1;   // firmware/core/device.cpp InitVarMap: the first two vars
    public const string ResetButton = "Reset faults";

    [GeneratedRegex(@"^output\d+$", RegexOptions.IgnoreCase)]
    private static partial Regex StockOutputName();

    // "Fuel pump (B OUT5)"; an output that still has its stock name: "Output 21 (B OUT5)"
    public static string OutputLabel(PdmOutputRow row) =>
        $"{Named(row.Output.Name, $"Output {row.Number}")} ({row.Board} OUT{row.BoardOutput})";

    private static string Named(string? name, string fallback) =>
        string.IsNullOrWhiteSpace(name) || StockOutputName().IsMatch(name.Trim()) ? fallback : name.Trim();

    private static string Trips(int n) => n == 1 ? "1 trip" : $"{n} trips";

    // The state of one output in words (null = nothing wrong)
    public static string? OutputFault(Output o) => o.State switch
    {
        // latched: profet.cpp goes to Fault at once with reset mode None, and at the reset limit with mode Count
        OutState.Fault => $"overcurrent, {Trips(Math.Max(o.ResetCount, 1))}, off until reset",
        OutState.Overcurrent => o.ResetMode == ResetMode.Count
            ? $"overcurrent, trip {Math.Max(o.ResetCount, 1)} of {o.ResetCountLimit}, off for {Seconds(o.ResetTime)} then it tries again"
            : $"overcurrent, {Trips(Math.Max(o.ResetCount, 1))}, off for {Seconds(o.ResetTime)} then it tries again",
        _ => null
    };

    private static string Seconds(int ms) => FormattableString.Invariant($"{ms / 1000.0:0.##} s");
    private static string Temp(double c) => FormattableString.Invariant($"{c:0} C");

    public static IReadOnlyList<PdmFaultLine> Lines(PdmView view, Func<FwDevice, bool>? isConnected = null)
    {
        isConnected ??= d => d.Connected;
        var lines = new List<PdmFaultLine>();
        foreach (var b in view.Boards.Where(b => isConnected(b.Device)))
        {
            var c = b.Device.CustomPdm;
            if (c == null) continue;
            var limits = FormattableString.Invariant($"sensor {b.Device.BoardTempC:0} C, critical at {c.TempCrit} C");
            if (c.Critical)
                lines.Add(new($"Board {b.Role}: over temperature ({limits}): its outputs are off until it has cooled by {c.TempCritHyst} C", false));
            else if (c.CriticalSoon)
                lines.Add(new($"Board {b.Role}: close to its critical temperature ({limits}): its outputs go off there", false));
            else if (c.OverWarn)
                lines.Add(new($"Board {b.Role}: hot ({Temp(b.Device.BoardTempC)}, warning from {c.TempWarn} C)", false));
        }

        foreach (var row in view.Outputs.Where(r => isConnected(r.Device)))
            if (OutputFault(row.Output) is { } what)
                lines.Add(new($"{OutputLabel(row)}: {what}", true));
        return lines;
    }

    public static IReadOnlyList<string> Warnings(PdmView view, Func<FwDevice, bool>? isConnected = null)
    {
        isConnected ??= d => d.Connected;
        var lines = new List<string>();
        foreach (var b in view.Boards.Where(b => isConnected(b.Device)))
            if (b.Device.CustomPdm?.LostCanInput is { } lost and > 0)
                lines.Add($"Board {b.Role}: {LostMessage(view, b.Device, lost)}");

        foreach (var b in view.Boards)
            if (SleepProblem(b.Device) is { } sleep)
                lines.Add($"Board {b.Role}: {sleep}");

        // Auto sleep waits for a quiet bus: a board that never mutes keeps the others awake, and the car battery runs down
        if (view.Boards.Count > 1 && view.Boards.Where(b => b.Device.SleepEnabled).Select(b => b.Role).ToList() is { Count: > 0 } sleepers)
            if (view.Boards.Where(b => b.Device is { MuteCanTxInput: 0, ForceSleepInput: 0 } && sleepers.Any(r => r != b.Role)).Select(b => b.Role).ToList() is { Count: > 0 } loud)
                lines.Add($"{(loud.Count > 1 ? "Boards" : "Board")} {string.Join(" and ", loud)} never stop{(loud.Count > 1 ? "" : "s")} sending on CAN, so auto sleep never comes and the car battery may run down. Use the key-off setting on this page, or choose a \"mute CAN\" input");

        lines.AddRange(SentIdProblems(view));

        foreach (var row in view.Outputs.Where(r => isConnected(r.Device) && r.Device.CustomPdm?.OpenLoad(r.BoardOutput - 1) == true))
        {
            // 0 = this PC has not read the settings yet: the board has a minimum, or it would not send the flag
            var min = row.Device.CustomPdm!.OutputProtection.ElementAtOrDefault(row.BoardOutput - 1)?.MinCurrent ?? 0;
            lines.Add($"{OutputLabel(row)}: on, but draws less than its " +
                      (min > 0 ? FormattableString.Invariant($"{min:0.##} A minimum") : "minimum current") +
                      ". Blown bulb, loose plug or broken wire?");
        }
        return lines;
    }

    // CAN outputs on an ID that is taken: by a board of this PDM (its commands or status), or sent by two boards
    private static IEnumerable<string> SentIdProblems(PdmView view)
    {
        var sent = view.Boards.SelectMany(b => b.Device.CanOutputs.Where(c => c is { Enabled: true, Ide: false }).Select(c => (Board: b, Out: c))).ToList();
        foreach (var (b, c) in sent)
            if (view.Boards.FirstOrDefault(x => PdmEcu.IsBoardId(x, c.Id)) is { } taken)
                yield return $"Board {b.Role}: CAN output {c.Number} sends on 0x{c.Id:X3}, an ID of board {taken.Role}. Its bytes could be read as a command and change a setting. Choose another ID.";
        foreach (var g in sent.Where(x => !PdmEcu.IsPdmId(view, x.Out.Id)).GroupBy(x => x.Out.Id))
            if (g.Select(x => x.Board.Role).Distinct().ToList() is { Count: > 1 } roles)
                yield return $"Boards {string.Join(" and ", roles)} both send CAN message 0x{g.Key:X3}: they disturb each other. Give one of them another ID.";
    }

    // Settings that put a board to sleep for good: the car would stay dark until the battery is taken off or a USB cable plugged in
    public static string? SleepProblem(FwDevice d)
    {
        if (d.MuteCanTxInput == AlwaysTrueVar)
            return "its \"mute CAN\" input is \"always on\": it sends nothing, so the other boards and this page take it for switched off. Choose another input, or none";
        if (d.ForceSleepInput == AlwaysTrueVar)
            return "its force-sleep input is \"always on\": it falls asleep 3 seconds after every start. Choose another input, or none";
        if ((d.SleepEnabled || d.ForceSleepInput != 0) && d.DisableCanWake && (d.DisableDigInWake || d.CustomPdm?.WakeInputMask == 0))
            return "it can fall asleep, but no switch and no CAN message may wake it. Turn on wake-up by CAN, or choose a wake-up input";
        return null;
    }

    // The ECU going quiet at the end of its power hold is not a fault (.claude/rules/firmware.md): said as such
    private static string LostMessage(PdmView view, FwDevice dev, int number)
    {
        var c = dev.CanInputs.ElementAtOrDefault(number - 1);
        if (c is not { Enabled: true })
            return $"a message it waits for has stopped (CAN input {number}). Read the PDM to see which one";
        var named = string.IsNullOrWhiteSpace(c.Name) || StockCanInputName().IsMatch(c.Name.Trim()) ? "" : $" \"{c.Name.Trim()}\"";
        var id = c.Ide ? $"0x{c.Id:X8}" : $"0x{c.Id:X3}";
        var from = c.Ide ? null : view.Boards.FirstOrDefault(b => PdmEcu.IsBoardId(b, c.Id));
        return from != null
            ? $"hears nothing from board {from.Role} (message {id}, CAN input {number}{named}). Check that board {from.Role} has power and the CAN wires between the boards"
            : $"message {id} has stopped (CAN input {number}{named}). Normal while the key is off; with the key on, check the CAN wires and the unit that sends it";
    }

    [GeneratedRegex(@"^canInput\d+$", RegexOptions.IgnoreCase)]
    private static partial Regex StockCanInputName();

    // ---------------- Reset faults ----------------

    private static DeviceCanFrame RetryWrite(FwDevice dev, int var) => new()
    {
        DeviceBaseId = dev.BaseId,
        SendOnly = true,
        Frame = Common.ParamCodec.ToFrame(MessageCommand.Write, new DeviceParameter
        {
            Index = CustomPdmSettings.BaseIndex, SubIndex = CustomPdmSettings.MasterRetrySub,
            GetValue = () => var, ValueType = typeof(int)
        }, dev.BaseId + FwDevice.ConfigTxOffset),
        Name = $"Reset faults: master retry input = {var}"
    };

    // The three writes of one board, in order. The caller waits ResetStepGap after each, so the board's logic loop
    // sees every value (FaultLiveSimTests runs it with 10 / 50 / 200 ms between them).
    public static IReadOnlyList<DeviceCanFrame> ResetFrames(FwDevice dev, int keep) =>
        [RetryWrite(dev, AlwaysFalseVar), RetryWrite(dev, AlwaysTrueVar), RetryWrite(dev, keep)];

    public static readonly TimeSpan ResetStepGap = TimeSpan.FromMilliseconds(50);

    // ---------------- stock log lines in words ----------------

    // null = no words for this line (it stays as it is). Numbers: firmware/comms/infomsg.cpp.
    public static string? LogWords(FwDevice dev, MessageType type, MessageSrc src, int d0, int d1, int d2)
    {
        string Out(int i) => i >= 0 && i < dev.Outputs.Count
            ? $"{Named(dev.Outputs[i].Name, $"output {i + 1}")} (OUT{i + 1})"
            : $"output {i + 1}";
        var t0 = FormattableString.Invariant($"{d0 / 10.0:0.#} C");
        return (type, src) switch
        {
            (MessageType.Warning, MessageSrc.OverCurrent) => $"{Out(d0)}: overcurrent trip at {d1} A (it tries again by its reset setting)",
            (MessageType.Error, MessageSrc.OverCurrent) => $"{Out(d0)}: overcurrent fault at {d1} A, off until reset (Reset faults on the PDM page, the master retry input, or a power cycle)",
            (MessageType.Error, MessageSrc.StateOvertemp) => $"over temperature: board at {t0}",
            (MessageType.Error, MessageSrc.OverTemp) => FormattableString.Invariant($"critical temperature: board at {t0}, limit {d1 / 10.0:0.#} C, outputs off (but the ones kept on at critical)"),
            (MessageType.Warning, MessageSrc.OverTemp) => FormattableString.Invariant($"close to critical temperature: board at {t0}, critical at {d1 / 10.0:0.#} C (warned {d2} C before)"),
            (MessageType.Error, MessageSrc.TempSensor) => $"board temperature sensor not answering ({d0} failed reads in a row), the temperature inside the control chip is used instead",
            (MessageType.Error, MessageSrc.StateError) => "the board stopped in its error state",
            (MessageType.Warning, MessageSrc.BatteryVoltage) => FormattableString.Invariant($"battery voltage {d0 / 10.0:0.0} V is {(d0 > 130 ? "above 16 V" : "below 10 V")}"),
            (MessageType.Info, MessageSrc.StateRun) => "running",
            (MessageType.Info, MessageSrc.StateSleep) => "going to sleep",
            _ => null
        };
    }
}
