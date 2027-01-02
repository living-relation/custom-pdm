using domain.Devices;
using domain.Devices.Functions;
using domain.Enums;
using domain.Interfaces;

namespace domain.CustomPdm;

// custom-pdm route B, phase B4 (docs/ui-route-b-plan.md) with the w1 recipe (DECISIONS 2026-11-16, sim-proven in
// firmware/sim s1 "S7", PR #93): any digital input of the PDM as the trigger of any output.
// Nothing is set on the source board: every board sends ALL its digital inputs in cyclic msg 37 (TxMsg37: base + 2 +
// 37, bytes 0-1 little endian, bit i = input i + 1, every 100 ms, real inputs from the first frame on).
// A link "input X on board P -> output Y on board Q":
// - P == Q: output Y's trigger is the input itself (nothing else).
// - P != Q: L = one stock CAN input on Q on bit i of P's msg 37 (length 1, Equal 1). Loss mode per OUTPUT (w1):
//     off       = L, time-out on (1 s)                       -> off 1 s after P's last frame
//     hold      = L, time-out off                            -> keeps its last state (off at power-up)
//     on        = virtual input "LOST OR L"                  -> on 1 s after P's last frame
//     condition = virtual input "(LOST AND C) OR L"          -> follows C (an input / condition of Q) at loss
//   Every linked output stays off until boot is done and P's first frame has arrived (DECISIONS 2026-11-16: no
//   "critical" start-up exception). A board read back with the dropped critical recipe (NOT ALIVE in place of LOST)
//   shows it as an old recipe; Upgrade converts it.
//   Shared by all on / condition links from P on Q (made with the first, freed with the last):
//     ALIVE = CAN input on P's msg 37, bit 0, '>= 0' (true for every frame), time-out on (= the link time-out)
//     SEEN  = the same with the time-out off (0 until P's first frame after Q powers up)
//     LOST  = virtual input "SEEN AND NOT ALIVE", with a LOWER index than every link virtual input that uses it
//             (virtual inputs run in index order: else a 2.2 ms drop at the time-out, s1 S7)
//   Outputs stay off until P's first frame after power-up (SEEN = 0 -> LOST = 0): no start-up blip.
// Loss delay per OUTPUT (editor2, DECISIONS 2026-11-16 "per-output link-loss delay, default 1 s"): the time-out of the
// link's own CAN input L (off / on / condition) = the delay; on / condition links read the LOST of an ALIVE with the
// SAME time-out, so L and ALIVE (same frames, same time-out) drop in the same firmware cycle. One ALIVE + LOST per
// (source board, delay) on Q; SEEN (no time-out) is shared by every delay of that source. Range: 3 x the 100 ms msg 37
// period (a single late frame never trips it) to 10 s; the trigger editor's other-board terms keep 1 s.
// Cost on Q: per source board 2 CAN inputs + 1 virtual input (+ 1 CAN input + 1 virtual input per extra delay) (only while it has on / condition links); per link 1 CAN
// input, + 1 virtual input for on / condition.
// Ownership: links live only in the boards' params (no PC-only state), so they survive Read All, an app restart and a
// fresh project. A CAN input / virtual input is ours only when ALL its fields match one of the patterns above (ID = the
// msg 37 ID of another board of this PDM); the old B4 "on" recipe (slot Equal 0 with time-out + "NOT slot OR false")
// is recognised as OldRecipe and converted only by Upgrade (the user's OK). Anything else is the user's and is never
// changed. Free = disabled with ID 0 (virtual input: disabled, no variables), never A2's fan CAN inputs 25-28, A2's fan
// virtual inputs 12-14 or the load-shed ones 15-16. The lowest free one is used. Removing a link puts what it used
// back to fresh-board values and the output trigger to none. Edits are all-or-nothing (refused = nothing changed).
// All of it is a PC edit: it reaches the boards with the /pdm Write All (PdmOps), and is kept after Burn.
// Numbers: Slot / Virt count from 0 (param index); the UI shows them from 1.
public enum PdmLinkLoss { Off, Hold, On, Condition }

// OldOn: bit Equal 0 with time-out: the old B4 'on' link, or a trigger's NOT of another board's input (MakeTermSlot)
public enum PdmSlotKind { Link, OldOn, Alive, Seen }

public enum PdmVirtKind { Lost, On, Condition, OldOn }

public record PdmSlotRole(PdmSlotKind Kind, PdmBoard Source, int Bit);

// OldCritical: the dropped critical recipe (NOT ALIVE in place of LOST), read back from a board: offered for Upgrade
public record PdmVirtRole(PdmVirtKind Kind, PdmBoard Source, int Slot, bool OldCritical, int Cond);

// ALIVE / SEEN CAN inputs and the LOST virtual input on board Board for the links from Source
public record PdmShared(PdmBoard Board, PdmBoard Source, int Alive, int Seen, int Lost, int DelayMs = PdmLinks.TimeoutMs)
{
    public string Text => $"{Board.Role} CAN inputs {Alive + 1} (alive) / {Seen + 1} (seen) + virtual input {Lost + 1} (lost)";
}

public record PdmCondChoice(int Var, string Text);

// OldCritical: read back from a board written with the dropped "critical" recipe (NOT ALIVE in place of LOST, on
// from power-up before the first frame; DECISIONS 2026-11-16: no critical start-up exception): an old recipe, Upgrade
// converts it.
public record PdmLink(PdmOutputRow Out, PdmInputRow In, PdmLinkLoss? Loss, int? Slot, int? Virt,
    int Cond = 0, string? CondText = null, bool OldRecipe = false, PdmShared? Shared = null, bool OldCritical = false,
    int DelayMs = PdmLinks.TimeoutMs)
{
    public bool CrossBoard => Slot != null;

    private string D => PdmLinks.DelayText(DelayMs);

    public string LossText => (Loss, OldRecipe, OldCritical) switch
    {
        (PdmLinkLoss.On, true, false) => $"on {D} after the message stops (old recipe: on at power-up until the first frame)",
        (PdmLinkLoss.On, _, true) => $"on {D} after the message stops (old recipe: critical, on at power-up before the first frame)",
        (PdmLinkLoss.Condition, _, true) => $"follows {CondText} {D} after the message stops (old recipe: critical, acts at power-up before the first frame)",
        (PdmLinkLoss.Off, _, _) => $"off {D} after the message stops",
        (PdmLinkLoss.Hold, _, _) => "keeps its last state (off at power-up)",
        (PdmLinkLoss.On, _, _) => $"on {D} after the message stops; off until the first frame",
        (PdmLinkLoss.Condition, _, _) => $"follows {CondText} {D} after the message stops; off until the first frame",
        _ => "same board: no CAN message"
    };

    public string SlotText => Slot is { } s
        ? $"{Out.Board} CAN input {s + 1}" + (Virt is { } k ? $" + virtual input {k + 1}" : "")
        : "none (same board)";
}

// Shared: an ALIVE / SEEN / LOST of links (else OurLink = a link's own slot / virtual input)
public record PdmSlotUse(string Board, int Slot, bool Free, bool OurLink, string UsedBy, bool Shared = false)
{
    public bool Unused => UsedBy.EndsWith("(Remove unused)");
}

public record PdmBoardSlots(string Board, IReadOnlyList<PdmSlotUse> CanInputs, IReadOnlyList<PdmSlotUse> VirtualInputs)
{
    public int FreeCanInputs => CanInputs.Count(u => u.Free);
    public int LinkCanInputs => CanInputs.Count(u => u.OurLink && !u.Shared);
    public int SharedCanInputs => CanInputs.Count(u => u.OurLink && u.Shared);
    public int FreeVirtuals => VirtualInputs.Count(u => u.Free);
    public int LinkVirtuals => VirtualInputs.Count(u => u.OurLink && !u.Shared);
    public int SharedVirtuals => VirtualInputs.Count(u => u.OurLink && u.Shared);

    public string Summary =>
        $"{Board}: CAN inputs {CanInputs.Count - FreeCanInputs} of {CanInputs.Count} used ({LinkCanInputs} by links, {SharedCanInputs} shared ALIVE / SEEN), {FreeCanInputs} free; " +
        $"virtual inputs {VirtualInputs.Count - FreeVirtuals} of {VirtualInputs.Count} used ({LinkVirtuals} by links, {SharedVirtuals} shared LOST), {FreeVirtuals} free";
}

public static class PdmLinks
{
    public const int StatusMsg = 37;                                                // TxMsg37: all digital inputs
    public const int StatusOffset = PdmFactoryDefaults.CyclicTxOffset + StatusMsg;  // base + 0x27
    public const int TimeoutMs = 1000;                                              // stock default time-out (D3a)
    public const PdmLinkLoss DefaultLoss = PdmLinkLoss.Off;                          // u3c
    public const int StatusPeriodMs = 100;                                           // msg 37 period (CAN_TX_CYCLIC_MSG_DELAY)
    public const int MinDelayMs = 3 * StatusPeriodMs, MaxDelayMs = 10000;            // editor2: per-output loss delay

    // "1 s", "0.5 s", "2.25 s"
    public static string DelayText(int ms) => (ms / 1000.0).ToString("0.###", System.Globalization.CultureInfo.InvariantCulture) + " s";

    public static string? BadDelay(int ms, int periodMs = StatusPeriodMs) => ms < 3 * periodMs || ms > MaxDelayMs
        ? $"The loss delay must be {3 * periodMs} to {MaxDelayMs} ms (at least 3 message periods of {periodMs} ms, so one late frame never counts as a loss)."
        : null;

    public static readonly PdmLinkLoss[] LossChoices = [PdmLinkLoss.Off, PdmLinkLoss.Hold, PdmLinkLoss.On, PdmLinkLoss.Condition];

    public static string LossName(PdmLinkLoss l) => l switch
    {
        PdmLinkLoss.Off => "Off (after the loss delay)",
        PdmLinkLoss.Hold => "Hold (keeps its last state)",
        PdmLinkLoss.On => "On (after the loss delay)",
        _ => "Condition (follows a condition after the loss delay)"
    };

    // on / condition use the shared ALIVE / SEEN / LOST
    public static bool UsesShared(PdmLinkLoss l) => l is PdmLinkLoss.On or PdmLinkLoss.Condition;

    private static string Word(PdmLinkLoss l) => l.ToString().ToLowerInvariant();

    // ---------------- reserved slots (port_boards.py: FAN_CANIN0, FAN_VIRT0, SHED_VIRT0) ----------------

    public static bool IsFanSlot(PdmBoard q, int s) =>
        q.Role == "A2" && s >= PdmFactoryDefaults.FanCanIn0 && s < PdmFactoryDefaults.FanCanIn0 + 4;

    private static bool IsFanVirt(PdmBoard q, int k) =>
        q.Role == "A2" && k >= PdmFactoryDefaults.FanVirt0(q.Device) && k < PdmFactoryDefaults.FanVirt0(q.Device) + 3;

    public static bool IsReservedVirt(PdmBoard q, int k)
    {
        var d = q.Device;
        return k >= PdmFactoryDefaults.ShedVirt0(d) && k < PdmFactoryDefaults.ShedVirt0(d) + 2 || IsFanVirt(q, k);
    }

    public static bool IsFreeSlot(PdmBoard q, int s)
    {
        var c = q.Device.CanInputs[s];
        return !IsFanSlot(q, s) && !c.Enabled && c.Id == 0;
    }

    public static bool IsFreeVirt(PdmBoard q, int k)
    {
        var vi = q.Device.VirtualInputs[k];
        return !IsReservedVirt(q, k) && !vi.Enabled && vi is { Var0: 0, Var1: 0, Var2: 0 };
    }

    // ---------------- pattern match ----------------

    private static PdmBoard? BoardOf(PdmView v, FwDevice d) => v.Boards.FirstOrDefault(b => ReferenceEquals(b.Device, d));

    private static PdmInputRow? DigitalRow(PdmView v, string role, int i) =>
        v.Inputs.FirstOrDefault(r => r.Digital != null && r.Board == role && r.BoardInput == i + 1);

    private static IDeviceFunction? OwnerOf(FwDevice d, int var)
    {
        var owner = d.VarMap.FirstOrDefault(x => x.VariableIndex == var)?.Owner;
        return owner != null && PdmFactoryDefaults.VarOf(d, owner) == var ? owner : null; // its first (state) variable
    }

    private static int SlotOfVar(FwDevice d, int var) => var != 0 && OwnerOf(d, var) is CanInput c ? d.CanInputs.IndexOf(c) : -1;

    private static string VarName(FwDevice d, int var) => d.VarMap.FirstOrDefault(x => x.VariableIndex == var)?.GetName() ?? "?";

    // What CAN input s on board q is for the links, or null (not ours)
    public static PdmSlotRole? RoleOfSlot(PdmView v, PdmBoard q, int s)
    {
        if (IsFanSlot(q, s)) return null;
        var c = q.Device.CanInputs[s];
        if (c is not { Enabled: true, Ide: false, BitLength: 1, Factor: 1.0, Offset: 0.0, ByteOrder: ByteOrder.LittleEndian,
                Signed: false, Mode: InputMode.Momentary, Bus: 0 }) return null;
        var p = v.Boards.FirstOrDefault(b => b.Role != q.Role && b.Device.BaseId + StatusOffset == c.Id);
        if (p == null) return null;
        PdmSlotKind? kind = (c.Operator, c.Operand) switch
        {
            (Operator.Equal, 1.0) => PdmSlotKind.Link,
            (Operator.Equal, 0.0) when c.TimeoutEnabled => PdmSlotKind.OldOn,
            (Operator.GreaterThanOrEqual, 0.0) when c.StartBit == 0 => c.TimeoutEnabled ? PdmSlotKind.Alive : PdmSlotKind.Seen,
            _ => null
        };
        if (kind is PdmSlotKind.Link or PdmSlotKind.OldOn && DigitalRow(v, p.Role, c.StartBit) == null) return null;
        return kind is { } k ? new PdmSlotRole(k, p, c.StartBit) : null;
    }

    private static PdmSlotRole? RoleOfVar(PdmView v, PdmBoard q, int var)
    {
        var s = SlotOfVar(q.Device, var);
        return s < 0 ? null : RoleOfSlot(v, q, s);
    }

    private static bool IsLostVirt(PdmBoard q, int k, int seenVar, int aliveVar)
    {
        if (IsReservedVirt(q, k)) return false;
        var vi = q.Device.VirtualInputs[k];
        return vi is { Enabled: true, Not0: false, Cond0: Conditional.And, Not1: true, Not2: false, Var2: 0, Mode: InputMode.Momentary }
               && vi.Var0 == seenVar && vi.Var1 == aliveVar;
    }

    // ALIVE / SEEN shape on any frame ID (another board's msg 37, or the ECU stream, PdmEcu): bit 0, length 1, '>= 0'
    internal static bool IsAliveSeenShape(CanInput c, int id) =>
        c is { Enabled: true, Ide: false, BitLength: 1, Factor: 1.0, Offset: 0.0, ByteOrder: ByteOrder.LittleEndian, Signed: false,
            Mode: InputMode.Momentary, Bus: 0, StartBit: 0, Operator: Operator.GreaterThanOrEqual, Operand: 0.0 } && c.Id == id;

    // the lowest SEEN on q for frame id (no time-out), or -1
    internal static int SeenAt(PdmBoard q, int id)
    {
        for (var s = 0; s < q.Device.CanInputs.Count; s++)
            if (!IsFanSlot(q, s) && IsAliveSeenShape(q.Device.CanInputs[s], id) && !q.Device.CanInputs[s].TimeoutEnabled) return s;
        return -1;
    }

    // (ALIVE, SEEN, LOST) on q for frame id and loss delay (ALIVE's time-out), the lowest of each, or null
    internal static (int Alive, int Seen, int Lost)? SharedAt(PdmBoard q, int id, int delayMs)
    {
        var d = q.Device;
        var seen = SeenAt(q, id);
        if (seen < 0) return null;
        for (var a = 0; a < d.CanInputs.Count; a++)
        {
            var c = d.CanInputs[a];
            if (IsFanSlot(q, a) || !IsAliveSeenShape(c, id) || !c.TimeoutEnabled || c.Timeout != delayMs) continue;
            for (var k = 0; k < d.VirtualInputs.Count; k++)
                if (IsLostVirt(q, k, PdmFactoryDefaults.CanInState(d, seen), PdmFactoryDefaults.CanInState(d, a)))
                    return (a, seen, k);
        }
        return null;
    }

    // every (ALIVE, SEEN, LOST) on q for frame id, one per delay
    internal static IReadOnlyList<(int Alive, int Seen, int Lost, int DelayMs)> SharedAllAt(PdmBoard q, int id)
    {
        var d = q.Device;
        var list = new List<(int, int, int, int)>();
        foreach (var delay in d.CanInputs.Where((c, a) => !IsFanSlot(q, a) && IsAliveSeenShape(c, id) && c.TimeoutEnabled).Select(c => c.Timeout).Distinct())
            if (SharedAt(q, id, delay) is { } sh) list.Add((sh.Alive, sh.Seen, sh.Lost, delay));
        return list;
    }

    // The shared ALIVE / SEEN / LOST on q for the links from p with this loss delay, or null when one is missing
    public static PdmShared? SharedOf(PdmView v, PdmBoard q, PdmBoard p, int delayMs = TimeoutMs) =>
        SharedAt(q, p.Device.BaseId + StatusOffset, delayMs) is { } sh ? new PdmShared(q, p, sh.Alive, sh.Seen, sh.Lost, delayMs) : null;

    // the shared ALIVE / SEEN / LOST an on / condition virtual input reads: the one with the link's delay, else (a
    // time-out changed by hand: Warnings says so) the one whose LOST (or ALIVE, old critical recipe) it reads
    private static PdmShared? SharedForVirt(PdmView v, PdmBoard q, PdmBoard p, VirtualInput vi, int delayMs)
    {
        var d = q.Device;
        bool Reads(PdmShared sh) => vi.Var0 == (vi.Not0 ? PdmFactoryDefaults.CanInState(d, sh.Alive) : PdmFactoryDefaults.VarOf(d, d.VirtualInputs[sh.Lost]));
        return SharedOf(v, q, p, delayMs) is { } own && Reads(own) ? own
            : Shared(v).FirstOrDefault(sh => sh.Board.Role == q.Role && sh.Source.Role == p.Role && Reads(sh));
    }

    public static IReadOnlyList<PdmShared> Shared(PdmView v) =>
        v.Boards.SelectMany(q => v.Boards.Where(p => p.Role != q.Role)
            .SelectMany(p => SharedAllAt(q, p.Device.BaseId + StatusOffset).Select(x => new PdmShared(q, p, x.Alive, x.Seen, x.Lost, x.DelayMs)))).ToList();

    // ALIVE / SEEN / LOST made on q for frame id and delay (SEEN reused when there): the free lists are consumed.
    // null = made; else why not (nothing consumed)
    internal static string? MakeShared(PdmBoard q, int id, int delayMs, string label, List<int> free, List<int> freeV, out (int Alive, int Seen, int Lost) made)
    {
        made = default;
        var d = q.Device;
        var seen = SeenAt(q, id);
        var needS = seen < 0 ? 2 : 1;
        if (free.Count < needS || freeV.Count < 1) return "too few";
        var a = free[0];
        SetSlot(d.CanInputs[a], $"{label} alive {DelayText(delayMs)}", id, 0, Operator.GreaterThanOrEqual, 0.0, true, delayMs);
        if (seen < 0)
        {
            seen = free[1];
            SetSlot(d.CanInputs[seen], $"{label} seen", id, 0, Operator.GreaterThanOrEqual, 0.0, false);
        }
        var l = freeV[0];
        SetVirt(d.VirtualInputs[l], $"{label} lost {DelayText(delayMs)}", false, PdmFactoryDefaults.CanInState(d, seen), Conditional.And,
            true, PdmFactoryDefaults.CanInState(d, a));
        free.RemoveRange(0, needS);
        freeV.RemoveAt(0);
        made = (a, seen, l);
        return null;
    }

    // ALIVE + LOST that nothing reads any more, and a SEEN with no ALIVE left: back to fresh-board values
    internal static void FreeSharedAt(PdmBoard q, int id, Func<int, bool> inUse)
    {
        var d = q.Device;
        foreach (var sh in SharedAllAt(q, id))
        {
            var lostVar = PdmFactoryDefaults.VarOf(d, d.VirtualInputs[sh.Lost]);
            if (inUse(lostVar)) continue;
            Reset(d.CanInputs[sh.Alive]);
            Reset(d.VirtualInputs[sh.Lost]);
        }
        var seen = SeenAt(q, id);
        if (seen >= 0 && !d.CanInputs.Where((c, a) => !IsFanSlot(q, a) && IsAliveSeenShape(c, id) && c.TimeoutEnabled).Any()
            && !EverythingReads(d, PdmFactoryDefaults.CanInState(d, seen)))
            Reset(d.CanInputs[seen]);
    }

    // does any function of d read var (virtual inputs included)
    private static bool EverythingReads(FwDevice d, int var) => PdmEngine.IsRead(d, var);

    // What virtual input k on board q is for the links, or null (not ours)
    public static PdmVirtRole? RoleOfVirt(PdmView v, PdmBoard q, int k)
    {
        if (IsReservedVirt(q, k)) return null;
        var d = q.Device;
        var vi = d.VirtualInputs[k];
        if (vi is not { Enabled: true, Mode: InputMode.Momentary, Not2: false }) return null;
        // old B4 'on': NOT slot OR false
        if (vi is { Not0: true, Cond0: Conditional.Or, Not1: false, Var1: 0, Var2: 0 } && RoleOfVar(v, q, vi.Var0) is { Kind: PdmSlotKind.OldOn } ro)
            return new PdmVirtRole(PdmVirtKind.OldOn, ro.Source, SlotOfVar(d, vi.Var0), false, 0);
        // LOST: SEEN AND NOT ALIVE
        if (vi is { Not0: false, Cond0: Conditional.And, Not1: true, Var2: 0 } && RoleOfVar(v, q, vi.Var0) is { Kind: PdmSlotKind.Seen } rs
            && RoleOfVar(v, q, vi.Var1) is { Kind: PdmSlotKind.Alive } ra && rs.Source.Role == ra.Source.Role)
            return new PdmVirtRole(PdmVirtKind.Lost, rs.Source, -1, false, 0);
        if (vi.Not1) return null;
        // on: LOST OR L | condition: (LOST AND C) OR L | old critical recipe (dropped): NOT ALIVE in place of LOST
        var three = vi.Var2 != 0;
        var ls = SlotOfVar(d, three ? vi.Var2 : vi.Var1);
        if (ls < 0 || RoleOfSlot(v, q, ls) is not { Kind: PdmSlotKind.Link } rl || !d.CanInputs[ls].TimeoutEnabled) return null;
        if (three ? vi.Cond0 != Conditional.And || vi.Cond1 != Conditional.Or || vi.Var1 == 0 : vi.Cond0 != Conditional.Or) return null;
        if (SharedForVirt(v, q, rl.Source, vi, d.CanInputs[ls].Timeout) is not { } sh) return null;
        var want = vi.Not0 ? PdmFactoryDefaults.CanInState(d, sh.Alive) : PdmFactoryDefaults.VarOf(d, d.VirtualInputs[sh.Lost]);
        return vi.Var0 == want
            ? new PdmVirtRole(three ? PdmVirtKind.Condition : PdmVirtKind.On, rl.Source, ls, vi.Not0, three ? vi.Var1 : 0)
            : null;
    }

    // The link that drives this output, or null (no trigger, or one set by something else)
    public static PdmLink? LinkOf(PdmView v, PdmOutputRow o)
    {
        var q = BoardOf(v, o.Device);
        if (q == null || o.Output.Input == 0) return null;
        var d = o.Device;
        switch (OwnerOf(d, o.Output.Input))
        {
            case DigitalInput di:
                return v.Inputs.FirstOrDefault(r => ReferenceEquals(r.Digital, di)) is { } same ? new PdmLink(o, same, null, null, null) : null;
            case CanInput ci:
            {
                var s = d.CanInputs.IndexOf(ci);
                return RoleOfSlot(v, q, s) is { Kind: PdmSlotKind.Link } r
                    ? new PdmLink(o, DigitalRow(v, r.Source.Role, r.Bit)!, ci.TimeoutEnabled ? PdmLinkLoss.Off : PdmLinkLoss.Hold, s, null,
                        DelayMs: ci.TimeoutEnabled ? ci.Timeout : TimeoutMs)
                    : null;
            }
            case VirtualInput vi:
            {
                var k = d.VirtualInputs.IndexOf(vi);
                if (RoleOfVirt(v, q, k) is not { } vr || vr.Kind == PdmVirtKind.Lost) return null;
                var src = RoleOfSlot(v, q, vr.Slot)!;
                var row = DigitalRow(v, src.Source.Role, src.Bit)!;
                var delay = d.CanInputs[vr.Slot].Timeout;
                if (vr.Kind == PdmVirtKind.OldOn) return new PdmLink(o, row, PdmLinkLoss.On, vr.Slot, k, OldRecipe: true, DelayMs: delay);
                return new PdmLink(o, row, vr.Kind == PdmVirtKind.Condition ? PdmLinkLoss.Condition : PdmLinkLoss.On, vr.Slot, k,
                    vr.Cond, vr.Cond != 0 ? CondText(v, q, vr.Cond) : null, vr.OldCritical, SharedForVirt(v, q, vr.Source, vi, delay), vr.OldCritical, delay);
            }
            default:
                return null;
        }
    }

    public static IReadOnlyList<PdmLink> Links(PdmView v) =>
        v.Outputs.Select(o => LinkOf(v, o)).OfType<PdmLink>().ToList();

    public static IReadOnlyList<PdmLink> OldLinks(PdmView v) => Links(v).Where(l => l.OldRecipe).ToList();

    // ---------------- condition picker: the inputs and conditions of the output's board ----------------

    // Not the conditions inside a trigger or a level: removing that one frees them, and the link's condition read nothing from then on.
    // A level is picked as itself.
    public static IReadOnlyList<PdmCondChoice> CondChoices(PdmView v, PdmBoard q)
    {
        var (d, m) = (q.Device, PdmModel.Build(v));
        PdmClaimKind Of(PdmResKind k, int i) => m.ClaimOf(new PdmRes(q.Role, k, i)).Kind;
        return AllConds(v, q).Where(c => !d.Conditions.Any(x => PdmFactoryDefaults.VarOf(d, x) == c.Var && Of(PdmResKind.Condition, d.Conditions.IndexOf(x)) is PdmClaimKind.Trigger or PdmClaimKind.Value))
            .Concat(d.VirtualInputs.Where((_, k) => Of(PdmResKind.VirtualInput, k) == PdmClaimKind.Value)
                .Select(x => PdmFactoryDefaults.VarOf(d, x)).Select(x => new PdmCondChoice(x, $"{q.Role} {PdmTriggers.VarText(m, q.Role, x)}")))
            .ToList();
    }

    private static IReadOnlyList<PdmCondChoice> AllConds(PdmView v, PdmBoard q)
    {
        var d = q.Device;
        var list = v.Inputs.Where(r => r.Board == q.Role && r.Digital != null)
            .Select(r => new PdmCondChoice(PdmFactoryDefaults.VarOf(d, r.Digital!), $"{r.Board} IN{r.BoardInput} (input {r.Number}) {r.Name}"))
            .ToList();
        for (var i = 0; i < d.Conditions.Count; i++)
            list.Add(new PdmCondChoice(PdmFactoryDefaults.VarOf(d, d.Conditions[i]), $"{q.Role} condition {i + 1}: {d.Conditions[i].Name}"));
        return list;
    }

    public static IReadOnlyList<PdmCondChoice> CondChoices(PdmView v, int output) =>
        v.Outputs.FirstOrDefault(r => r.Number == output) is { } o && BoardOf(v, o.Device) is { } q ? CondChoices(v, q) : [];

    private static string CondText(PdmView v, PdmBoard q, int var) =>
        AllConds(v, q).FirstOrDefault(c => c.Var == var)?.Text ?? $"{q.Role} variable {var} ({VarName(q.Device, var)})";

    // ---------------- slot / virtual input use per board ----------------

    public static IReadOnlyList<PdmBoardSlots> Slots(PdmView v)
    {
        var links = Links(v);
        var list = new List<PdmBoardSlots>();
        foreach (var q in v.Boards)
        {
            var d = q.Device;
            var mine = links.Where(l => l.Out.Board == q.Role).ToList();
            var shared = Shared(v).Where(x => x.Board.Role == q.Role).ToList();
            int Users(PdmShared sh) => mine.Count(l => l.Shared is { } ls && ls.Source.Role == sh.Source.Role && ls.Alive == sh.Alive);
            int SeenUsers(PdmShared sh) => mine.Count(l => l.Shared is { } ls && ls.Source.Role == sh.Source.Role && ls.Seen == sh.Seen);
            string LinkText(PdmLink l) =>
                $"link: {l.In.Board} IN{l.In.BoardInput} (input {l.In.Number}) -> OUT{l.Out.BoardOutput} (output {l.Out.Number}), {l.LossText}";

            var cans = new List<PdmSlotUse>();
            for (var s = 0; s < d.CanInputs.Count; s++)
            {
                var c = d.CanInputs[s];
                var link = mine.FirstOrDefault(l => l.Slot == s);
                var sh = shared.FirstOrDefault(x => x.Alive == s) ?? shared.FirstOrDefault(x => x.Seen == s);
                var role = RoleOfSlot(v, q, s);
                var ecu = PdmEcu.SlotText(v, q, s); // editor2: the ECU stream's command / ALIVE / SEEN slots
                cans.Add(link != null ? new PdmSlotUse(q.Role, s, false, true, LinkText(link))
                    : ecu != null ? new PdmSlotUse(q.Role, s, false, false, ecu)
                    : sh != null && (sh.Alive == s ? Users(sh) : SeenUsers(sh)) > 0
                        ? new PdmSlotUse(q.Role, s, false, true, sh.Alive == s
                            ? $"shared: {sh.Source.Role} alive (its message 37 heard in the last {DelayText(c.Timeout)}), for {Users(sh)} on / condition link(s)"
                            : $"shared: {sh.Source.Role} seen (a message 37 heard since power-up), for {SeenUsers(sh)} on / condition link(s)", true)
                    : role is { Kind: PdmSlotKind.Alive or PdmSlotKind.Seen }
                        ? new PdmSlotUse(q.Role, s, false, true, $"shared {role.Kind.ToString().ToUpperInvariant()} for {role.Source.Role}, no link uses it (Remove unused)", true)
                    : role != null && TriggerTerm(v, q, s) // editor1: a trigger term
                        ? new PdmSlotUse(q.Role, s, false, true, $"link slot for {role.Source.Role} IN{role.Bit + 1}, used by a trigger (Triggers panel)")
                    : role != null
                        ? new PdmSlotUse(q.Role, s, false, true, $"link slot for {role.Source.Role} IN{role.Bit + 1}, no output uses it (Remove unused)")
                    : IsFanSlot(q, s) ? new PdmSlotUse(q.Role, s, false, false, "fan logic (A1 / B board temperature), reserved")
                    : IsFreeSlot(q, s) ? new PdmSlotUse(q.Role, s, true, false, "free")
                    : new PdmSlotUse(q.Role, s, false, false, $"set by hand ({(c.Enabled ? "enabled" : "disabled")}, ID 0x{c.Id:X3}): never changed here"));
            }

            var virts = new List<PdmSlotUse>();
            for (var k = 0; k < d.VirtualInputs.Count; k++)
            {
                var link = mine.FirstOrDefault(l => l.Virt == k);
                var sh = shared.FirstOrDefault(x => x.Lost == k);
                var role = RoleOfVirt(v, q, k);
                var ecuV = PdmEcu.VirtText(v, q, k); // editor2
                virts.Add(link != null ? new PdmSlotUse(q.Role, k, false, true, LinkText(link))
                    : ecuV != null ? new PdmSlotUse(q.Role, k, false, false, ecuV)
                    : sh != null && Users(sh) > 0
                        ? new PdmSlotUse(q.Role, k, false, true, $"shared: {sh.Source.Role} lost (seen AND NOT alive), for {Users(sh)} on / condition link(s)", true)
                    : role is { Kind: PdmVirtKind.Lost }
                        ? new PdmSlotUse(q.Role, k, false, true, $"shared LOST for {role.Source.Role}, no link uses it (Remove unused)", true)
                    : role != null
                        ? new PdmSlotUse(q.Role, k, false, true, $"link virtual input for {role.Source.Role}, no output uses it (Remove unused)")
                    : IsFanVirt(q, k) ? new PdmSlotUse(q.Role, k, false, false, "fan logic, reserved")
                    : IsReservedVirt(q, k) ? new PdmSlotUse(q.Role, k, false, false, "load-shed example, reserved")
                    : IsFreeVirt(q, k) ? new PdmSlotUse(q.Role, k, true, false, "free")
                    : new PdmSlotUse(q.Role, k, false, false, "set by hand: never changed here"));
            }
            list.Add(new PdmBoardSlots(q.Role, cans, virts));
        }
        return list;
    }

    // ---------------- edits (PC side) ----------------

    internal static void Reset(CanInput c)
    {
        var f = new CanInput(c.Number, "canInput" + c.Number); // fresh-board values (proven equal: PdmB3LiveSimTests)
        (c.Name, c.Enabled, c.TimeoutEnabled, c.Timeout, c.Id, c.StartBit, c.BitLength) = (f.Name, f.Enabled, f.TimeoutEnabled, f.Timeout, f.Id, f.StartBit, f.BitLength);
        (c.Factor, c.Offset, c.ByteOrder, c.Signed, c.Operator, c.Operand, c.Mode, c.Bus) = (f.Factor, f.Offset, f.ByteOrder, f.Signed, f.Operator, f.Operand, f.Mode, f.Bus);
    }

    internal static void Reset(VirtualInput vi)
    {
        var f = new VirtualInput(vi.Number, "virtualInput" + vi.Number);
        (vi.Name, vi.Enabled, vi.Not0, vi.Var0, vi.Cond0, vi.Not1, vi.Var1) = (f.Name, f.Enabled, f.Not0, f.Var0, f.Cond0, f.Not1, f.Var1);
        (vi.Cond1, vi.Not2, vi.Var2, vi.Mode) = (f.Cond1, f.Not2, f.Var2, f.Mode);
    }

    internal static void SetSlot(CanInput c, string name, int id, int bit, Operator op, double operand, bool timeout, int timeoutMs = TimeoutMs, int length = 1)
    {
        (c.Name, c.Enabled, c.TimeoutEnabled, c.Timeout, c.Id, c.StartBit, c.BitLength) = (name, true, timeout, timeout ? timeoutMs : TimeoutMs, id, bit, length);
        (c.Factor, c.Offset, c.ByteOrder, c.Signed, c.Operator, c.Operand, c.Mode, c.Bus) =
            (1.0, 0.0, ByteOrder.LittleEndian, false, op, operand, InputMode.Momentary, 0);
    }

    internal static void SetVirt(VirtualInput vi, string name, bool not0, int var0, Conditional c0, bool not1, int var1,
        Conditional c1 = Conditional.And, int var2 = 0)
    {
        (vi.Name, vi.Enabled, vi.Not0, vi.Var0, vi.Cond0, vi.Not1, vi.Var1) = (name, true, not0, var0, c0, not1, var1);
        (vi.Cond1, vi.Not2, vi.Var2, vi.Mode) = (c1, false, var2, InputMode.Momentary);
    }

    // editor1 (one-PDM editor): a link-recipe CAN input that something other than a link virtual input reads, i.e. a
    // term of a /pdm trigger (PdmTriggers): in use, never "Remove unused"
    private static bool TriggerTerm(PdmView v, PdmBoard q, int s)
    {
        var d = q.Device;
        var var = PdmFactoryDefaults.CanInState(d, s);
        for (var k = 0; k < d.VirtualInputs.Count; k++)
            if (d.VirtualInputs[k] is var vi && (vi.Var0 == var || vi.Var1 == var || vi.Var2 == var) && RoleOfVirt(v, q, k) == null)
                return true;
        return PdmEngine.IsRead(d, var, virtualInputs: false);
    }

    // editor1: the 'off' recipe slot (bit of P's msg 37, Equal 1, time-out on) for a trigger term from another board.
    // not: Equal 0, for NOT that input. The NOT has to be in the slot: a slot reads 0 once its board is lost or not heard
    // yet, so a NOT behind it switched the output on then. (The same slot as the old B4 'on' link's, which has its own virtual input.)
    internal static void MakeTermSlot(PdmView v, PdmBoard q, int s, PdmInputRow inRow, string tag, bool not = false)
    {
        var p = v.Boards.Single(b => b.Role == inRow.Board);
        SetSlot(q.Device.CanInputs[s], $"{tag}: {(not ? "NOT " : "")}{inRow.Board} IN{inRow.BoardInput}", p.Device.BaseId + StatusOffset, inRow.BoardInput - 1,
            Operator.Equal, not ? 0.0 : 1.0, true);
    }

    // all-or-nothing: the CAN inputs, virtual inputs and outputs of a board as they are now
    private static Action Snapshot(FwDevice d)
    {
        var ps = d.CanInputs.SelectMany(c => c.Params).Concat(d.VirtualInputs.SelectMany(x => x.Params))
            .Concat(d.Outputs.SelectMany(x => x.Params)).ToList();
        var vals = ps.Select(p => p.GetValue()).ToList();
        var names = d.CanInputs.Select(c => c.Name).ToList();
        var vnames = d.VirtualInputs.Select(x => x.Name).ToList();
        return () =>
        {
            for (var i = 0; i < ps.Count; i++) ps[i].SetValue(vals[i]);
            for (var i = 0; i < names.Count; i++) d.CanInputs[i].Name = names[i];
            for (var i = 0; i < vnames.Count; i++) d.VirtualInputs[i].Name = vnames[i];
        };
    }

    // Why this output can never be linked, or null
    private static string? Unlinkable(PdmOutputRow o)
    {
        var what = $"Output {o.Number} ({o.Board} OUT{o.BoardOutput})";
        if (o.Board == "A2" && o.BoardOutput - 1 == PdmFactoryDefaults.FanOutput) return $"{what} runs the fans: its trigger is the fan logic.";
        if (o.Output.PrimaryOutput >= 0) return $"{what} is paired: it follows output {o.Output.PrimaryOutput + 1} of {o.Board}.";
        return null;
    }

    private static string? BadMode(PdmView v, PdmBoard q, PdmInputRow inRow, PdmOutputRow o, PdmLinkLoss loss, int cond, int delayMs)
    {
        if (inRow.Board == q.Role) return null; // same board: no CAN message, no loss mode
        if (loss != PdmLinkLoss.Hold && BadDelay(delayMs) is { } bad) return bad;
        if (loss == PdmLinkLoss.Condition && CondChoices(v, q).All(c => c.Var != cond))
            return $"Pick the condition for output {o.Number}: one of {q.Role}'s inputs or conditions.";
        return null;
    }

    // The output already has a trigger (a link or set elsewhere): the text for "already assigned. Overwrite?" (g1)
    public static string? Conflict(PdmView v, int output)
    {
        var o = v.Outputs.FirstOrDefault(r => r.Number == output);
        if (o == null || o.Output.Input == 0) return null;
        var what = $"Output {o.Number} ({o.Board} OUT{o.BoardOutput})";
        return LinkOf(v, o) is { } l
            ? $"{what} is already assigned: linked to input {l.In.Number} ({l.In.Board} IN{l.In.BoardInput})."
            : $"{what} is already assigned: its trigger was set elsewhere ({VarName(o.Device, o.Output.Input)}, variable {o.Output.Input}).";
    }

    // Writes the link (the output has no trigger now). null = made; else why not (the caller restores the board)
    private static string? Make(PdmView v, PdmBoard q, PdmOutputRow o, PdmInputRow inRow, PdmLinkLoss loss, int cond, int delayMs)
    {
        var d = q.Device;
        if (inRow.Board == q.Role)
        {
            o.Output.Input = PdmFactoryDefaults.VarOf(d, inRow.Digital!);
            return null;
        }
        var p = v.Boards.Single(b => b.Role == inRow.Board);
        var msg = p.Device.BaseId + StatusOffset;
        var free = Enumerable.Range(0, d.CanInputs.Count).Where(i => IsFreeSlot(q, i)).ToList();
        var freeV = Enumerable.Range(0, d.VirtualInputs.Count).Where(k => IsFreeVirt(q, k)).ToList();
        var needShared = UsesShared(loss);
        var sh = needShared ? SharedOf(v, q, p, delayMs) : null;
        var hasSeen = SeenAt(q, msg) >= 0;
        var needSlots = needShared && sh == null ? (hasSeen ? 2 : 3) : 1;
        if (free.Count < needSlots)
        {
            var u = Slots(v).Single(b => b.Board == q.Role);
            var what = needSlots switch
            {
                3 => $"3 (the shared '{p.Role} alive' and '{p.Role} seen' and its own)",
                2 => $"2 (a shared '{p.Role} alive' for its {DelayText(delayMs)} delay and its own)",
                _ => "1"
            };
            return $"{q.Role} has too few free CAN inputs: this link needs {what}, " +
                   $"{free.Count} free ({u.LinkCanInputs + u.SharedCanInputs} used by links, the rest by the fan logic or set by hand).";
        }
        int? k = null;
        if (needShared)
        {
            var needV = sh == null ? 2 : 1;
            if (freeV.Count < needV)
                return $"{q.Role} has too few free virtual inputs: this '{Word(loss)}' link needs {(needV == 2 ? $"2 (the shared '{p.Role} lost'{(delayMs != TimeoutMs ? $" for its {DelayText(delayMs)} delay" : "")} and its own)" : "1")}, " +
                       $"{freeV.Count} free. Choose 'off' or 'hold'.";
            if (sh == null)
            {
                MakeShared(q, msg, delayMs, $"{p.Role}", free, freeV, out var made);
                sh = new PdmShared(q, p, made.Alive, made.Seen, made.Lost, delayMs);
            }
            var lost = sh.Lost;
            k = freeV.Where(x => x > lost).Cast<int?>().FirstOrDefault();
            if (k == null)
                return $"{q.Role} has no free virtual input after the shared '{p.Role} lost' (virtual input {lost + 1}), which a " +
                       $"'{Word(loss)}' link must run after: free one above it, or choose 'off' / 'hold'.";
        }

        var s = free[0];
        var name = $"Link {inRow.Board} IN{inRow.BoardInput} -> OUT{o.BoardOutput}";
        SetSlot(d.CanInputs[s], name, msg, inRow.BoardInput - 1, Operator.Equal, 1.0, loss != PdmLinkLoss.Hold, delayMs);
        var lvar = PdmFactoryDefaults.CanInState(d, s);
        if (k is { } kk)
        {
            var vi = d.VirtualInputs[kk];
            var lostVar = PdmFactoryDefaults.VarOf(d, d.VirtualInputs[sh!.Lost]);
            if (loss == PdmLinkLoss.On) SetVirt(vi, name + " (on at loss)", false, lostVar, Conditional.Or, false, lvar);
            else SetVirt(vi, name + " (condition at loss)", false, lostVar, Conditional.And, false, cond, Conditional.Or, lvar);
            o.Output.Input = PdmFactoryDefaults.VarOf(d, vi);
        }
        else o.Output.Input = lvar;
        return null;
    }

    private static void RemoveLink(PdmLink link)
    {
        link.Out.Output.Input = 0;
        if (link.Slot is { } s) Reset(link.Out.Device.CanInputs[s]);
        if (link.Virt is { } k) Reset(link.Out.Device.VirtualInputs[k]);
    }

    private static string? KeepFor(PdmBoard q, PdmInputRow inRow, PdmLinkLoss loss) =>
        UsesShared(loss) && inRow.Board != q.Role ? inRow.Board : null;

    // a shared ALIVE / SEEN / LOST that no on / condition link uses any more: back to fresh-board values
    private static void FreeUnusedShared(PdmView v, PdmBoard q, string? keep = null)
    {
        var links = Links(v);
        var d = q.Device;
        foreach (var p in v.Boards.Where(b => b.Role != q.Role && b.Role != keep))
            FreeSharedAt(q, p.Device.BaseId + StatusOffset, lostVar =>
                links.Any(l => l.Out.Board == q.Role && l.Shared is { } sh && sh.Source.Role == p.Role
                               && PdmFactoryDefaults.VarOf(d, d.VirtualInputs[sh.Lost]) == lostVar));
    }

    // null = link made on the PC; else why not (nothing changed). An output that already has a trigger (Conflict) is
    // only replaced with overwrite (the UI asks "already assigned. Overwrite?" first); a trigger set elsewhere is only
    // unhooked from the output, the function behind it is never changed.
    public static string? Add(PdmView v, int input, int output, PdmLinkLoss loss = DefaultLoss, int cond = 0, bool overwrite = false,
        int delayMs = TimeoutMs)
    {
        var inRow = v.Inputs.FirstOrDefault(r => r.Number == input && r.Digital != null);
        if (inRow == null) return $"Input {input} is not a digital input of this PDM (1-24, its board must be in the project).";
        var o = v.Outputs.FirstOrDefault(r => r.Number == output);
        if (o == null) return $"Output {output} is not in this PDM (1-24, its board must be in the project).";
        if (Unlinkable(o) is { } no) return no;
        var q = BoardOf(v, o.Device)!;
        if (BadMode(v, q, inRow, o, loss, cond, delayMs) is { } bad) return bad;
        if (!overwrite && Conflict(v, output) is { } taken) return taken;

        var restore = PdmSnapshot.Take([o.Device]); // editor1: every function (a trigger's conditions / timer / flasher too)
        if (LinkOf(v, o) is { } old) RemoveLink(old);
        else if (o.Output.Input != 0) PdmTriggers.Release(v, o); // editor1: a /pdm trigger's own parts are freed, anything else only unhooked
        o.Output.Input = 0;
        FreeUnusedShared(v, q, KeepFor(q, inRow, loss)); // so a mode without them gets the lowest slots
        if (Make(v, q, o, inRow, loss, cond, delayMs) is { } why)
        {
            restore.Restore();
            return why;
        }
        FreeUnusedShared(v, q);
        return null;
    }

    // null = removed on the PC (what it used back to fresh-board values, output trigger none)
    public static string? Remove(PdmView v, int output)
    {
        var o = v.Outputs.FirstOrDefault(r => r.Number == output);
        if (o == null || LinkOf(v, o) is not { } link) return $"Output {output} has no link.";
        RemoveLink(link);
        FreeUnusedShared(v, BoardOf(v, o.Device)!);
        return null;
    }

    // Change a link's source input and / or loss mode (re-made in place; it may move to a lower free slot)
    public static string? Change(PdmView v, int output, int input, PdmLinkLoss loss, int cond = 0, int? delayMs = null)
    {
        var o = v.Outputs.FirstOrDefault(r => r.Number == output);
        if (o == null || LinkOf(v, o) is not { } link) return $"Output {output} has no link.";
        var inRow = v.Inputs.FirstOrDefault(r => r.Number == input && r.Digital != null);
        if (inRow == null) return $"Input {input} is not a digital input of this PDM (1-24, its board must be in the project).";
        var q = BoardOf(v, o.Device)!;
        var delay = delayMs ?? link.DelayMs;
        if (BadMode(v, q, inRow, o, loss, cond, delay) is { } bad) return bad;
        var restore = Snapshot(o.Device);
        RemoveLink(link);
        FreeUnusedShared(v, q, KeepFor(q, inRow, loss));
        if (Make(v, q, o, inRow, loss, cond, delay) is { } why)
        {
            restore();
            return why;
        }
        FreeUnusedShared(v, q);
        return null;
    }

    public static string? SetMode(PdmView v, int output, PdmLinkLoss loss, int cond = 0)
    {
        var o = v.Outputs.FirstOrDefault(r => r.Number == output);
        if (o == null || LinkOf(v, o) is not { } link) return $"Output {output} has no link.";
        if (!link.CrossBoard) return "A same-board link has no CAN message to lose.";
        return Change(v, output, link.In.Number, loss, cond);
    }

    // editor2: the loss delay of a cross-board link (off / on / condition: the time its message may stay away)
    public static string? SetDelay(PdmView v, int output, int delayMs)
    {
        var o = v.Outputs.FirstOrDefault(r => r.Number == output);
        if (o == null || LinkOf(v, o) is not { } link) return $"Output {output} has no link.";
        if (!link.CrossBoard) return "A same-board link has no CAN message to lose.";
        if (link.Loss == PdmLinkLoss.Hold) return "A 'hold' link keeps its state: it has no loss delay.";
        return Change(v, output, link.In.Number, link.Loss!.Value, link.Cond, delayMs);
    }

    // a new source input, the loss mode kept (a new cross-board link gets the default)
    public static string? SetInput(PdmView v, int output, int input)
    {
        var o = v.Outputs.FirstOrDefault(r => r.Number == output);
        if (o == null || LinkOf(v, o) is not { } link) return $"Output {output} has no link.";
        return link.Loss is { } l
            ? Change(v, output, input, l, link.Cond)
            : Change(v, output, input, DefaultLoss);
    }

    // Old B4 "on" links (on at power-up until the first frame) -> the w1 'on' recipe; old "critical" on / condition links
    // (NOT ALIVE, on at power-up before the first frame) -> the same mode without it (off until the first frame).
    // Returns what could not be done (those links are kept as they were).
    public static IReadOnlyList<string> Upgrade(PdmView v)
    {
        var fails = new List<string>();
        foreach (var l in OldLinks(v))
            if (Change(v, l.Out.Number, l.In.Number, l.OldCritical ? l.Loss!.Value : PdmLinkLoss.On, l.Cond) is { } why)
                fails.Add($"Output {l.Out.Number}: {why}");
        return fails;
    }

    // Link slots / virtual inputs and shared ALIVE / SEEN / LOST that no output uses (e.g. the output trigger was
    // changed by hand): back to fresh-board values
    public static int RemoveUnused(PdmView v)
    {
        var links = Links(v);
        var resets = new List<Action>();
        foreach (var q in v.Boards)
        {
            var d = q.Device;
            var mine = links.Where(l => l.Out.Board == q.Role).ToList();
            var usedS = mine.Where(l => l.Slot != null).Select(l => l.Slot!.Value)
                .Concat(mine.Where(l => l.Shared != null).SelectMany(l => new[] { l.Shared!.Alive, l.Shared.Seen })).ToHashSet();
            var usedV = mine.Where(l => l.Virt != null).Select(l => l.Virt!.Value)
                .Concat(mine.Where(l => l.Shared != null).Select(l => l.Shared!.Lost)).ToHashSet();
            for (var s = 0; s < d.CanInputs.Count; s++)
                if (!usedS.Contains(s) && RoleOfSlot(v, q, s) != null && !TriggerTerm(v, q, s)) // editor1: not a trigger term
                {
                    var c = d.CanInputs[s];
                    resets.Add(() => Reset(c));
                }
            for (var k = 0; k < d.VirtualInputs.Count; k++)
                if (!usedV.Contains(k) && RoleOfVirt(v, q, k) != null)
                {
                    var vi = d.VirtualInputs[k];
                    resets.Add(() => Reset(vi));
                }
        }
        foreach (var r in resets) r();
        return resets.Count;
    }

    // Before board `role` moves to newBase: the slots on the other boards that listen to its msg 37 follow it
    public static IReadOnlyList<string> FollowBaseId(PdmView v, string role, int newBase)
    {
        var list = new List<string>();
        foreach (var q in v.Boards.Where(b => b.Role != role))
        {
            var moves = new List<(int Slot, PdmSlotRole Role)>();
            for (var s = 0; s < q.Device.CanInputs.Count; s++)
                if (RoleOfSlot(v, q, s) is { } r && r.Source.Role == role) moves.Add((s, r));
            foreach (var (s, r) in moves)
            {
                q.Device.CanInputs[s].Id = newBase + StatusOffset;
                var what = r.Kind is PdmSlotKind.Alive or PdmSlotKind.Seen
                    ? $"shared {r.Kind.ToString().ToLowerInvariant()} for {role}"
                    : $"link from {role} IN{r.Bit + 1}";
                list.Add($"{q.Role} CAN input {s + 1} ({what}) -> 0x{newBase + StatusOffset:X3}");
            }
        }
        return list;
    }

    // Is slot s on board q one of ours that follows `role`? (PdmLinked.BaseIdWarnings leaves those out)
    public static bool FollowsBoard(PdmView v, PdmBoard q, int s, string role) =>
        RoleOfSlot(v, q, s) is { } r && r.Source.Role == role;

    // Things that make a link do nothing or not do what its mode says (shown next to it; not refused)
    public static IReadOnlyList<string> Warnings(PdmLink l)
    {
        var w = new List<string>();
        var d = l.Out.Device;
        if (!l.Out.Output.Enabled) w.Add($"output {l.Out.Number} is not enabled");
        if (l.In.Digital is { Enabled: false }) w.Add($"input {l.In.Number} is not enabled on {l.In.Board}");
        if (l.Cond != 0)
            switch (OwnerOf(d, l.Cond))
            {
                case Condition { Enabled: false }:
                case DigitalInput { Enabled: false }:
                    w.Add($"the condition {l.CondText} is not enabled");
                    break;
            }
        if (l.OldRecipe) w.Add(l.OldCritical
            ? "old recipe: critical, on at power-up before the first frame (Upgrade: off until the first frame)"
            : "old recipe: on at power-up until the first frame (Upgrade)");
        if (l is { Shared: { } sh, Virt: { } k, OldCritical: false } && k < sh.Lost)
            w.Add($"virtual input {k + 1} runs before the shared '{sh.Source.Role} lost' (virtual input {sh.Lost + 1}): a short drop (about 2 ms) at the time-out");
        if (l is { Shared: { } sh2, Slot: { } s } && d.CanInputs[s].Timeout != d.CanInputs[sh2.Alive].Timeout)
            w.Add($"time-out {d.CanInputs[s].Timeout} ms differs from the shared '{sh2.Source.Role} alive' ({d.CanInputs[sh2.Alive].Timeout} ms): the output can blip at loss");
        return w;
    }
}
