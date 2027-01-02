using domain.CustomPdm;
using domain.Enums;
using Xunit;

namespace CustomPdm.Tests;

// The PDM page used at random for a long time (rules, links, ECU commands, turn signals, wiper, counters, levels, keypad buttons, CAN outputs,
// starter, retry; made, replaced and removed in any order). After every step: a refused step changed nothing, no output but the ones named
// (or sharing a function with them) means anything else than before, and the page finds no problem. With everything removed again the boards are
// as new: nothing is left behind that fills them up.
public class RandomEditsTests
{
    [Theory]
    [InlineData(1)]
    [InlineData(2)]
    [InlineData(3)]
    public void AnyOrderOfEditsKeepsTheRestAndLeavesNothingBehind(int seed)
    {
        var rnd = new Random(seed);
        var v = PdmLinkedTests.NewPdm();
        foreach (var i in v.Inputs.Where(i => i.Digital != null)) i.Digital!.Enabled = true;
        var fresh = PdmSnapshot.Take(v);
        string[] roles = ["A1", "A2", "B"];
        int Out() => rnd.Next(1, 25);
        PdmTerm In(bool not = true) => PdmTerm.In(rnd.Next(1, 25), not && rnd.Next(3) == 0);
        T Pick<T>(IReadOnlyList<T> l) => l[rnd.Next(l.Count)];
        var made = 0;
        var log = new List<string>();
        Dictionary<int, string> Words(PdmModel m) => m.Triggers.ToDictionary(t => t.Out.Number, t => t.Words);
        List<string> Values(PdmModel m) => PdmValues.All(m).Select(f => $"{f.Board} {f.Words}").ToList();
        void Hold(bool ok, string what) => Assert.True(ok, what + "\nlast steps:\n" + string.Join("\n", log.TakeLast(6)));

        for (var step = 0; step < 300; step++)
        {
            var m0 = PdmModel.Build(v);
            var before = Words(m0);
            var values = Values(m0);
            var functions = PdmFunctions.All(m0);
            var partners = functions.Select(f => f.Outputs).ToList();
            var wipers = functions.Where(f => f.Kind == PdmFunctions.WiperKind).Select(f => f.Outputs).ToList();
            var snap = PdmSnapshot.Take(v);
            var (o, o2, role) = (Out(), Out(), Pick(roles));
            int[] named = [o];
            string what;
            string? why;
            var loss = (PdmLinkLoss)rnd.Next(4);
            var row = v.Outputs.Single(x => x.Number == o);
            var conds = PdmLinks.CondChoices(v, o);
            var cond = loss == PdmLinkLoss.Condition && conds.Count > 0 ? Pick(conds).Var : 0;
            var over = rnd.Next(3) > 0;
            switch (rnd.Next(15))
            {
                case 0 or 1:
                    PdmTerm T() => rnd.Next(4) == 0 && PdmTriggers.SignalChoices(m0, row.Board) is { Count: > 0 } sig ? PdmTerm.Of(Pick(sig).Var, rnd.Next(3) == 0) : In();
                    var spec = rnd.Next(4) == 0 ? PdmTriggerSpec.Input(T()) : PdmTriggerSpec.Logic((PdmLogicOp)rnd.Next(3), Enumerable.Range(0, rnd.Next(2, 4)).Select(_ => T()).ToArray());
                    if (rnd.Next(5) == 0) spec = PdmTriggerSpec.Level(new PdmThreshold(Pick(PdmTriggers.ValueChoices(m0, row.Board)).Var, true, 12, 11));
                    if (rnd.Next(3) == 0) spec = spec.WithTimer((PdmTimerKind)rnd.Next(1, 4), rnd.Next(1, 5000));
                    if (rnd.Next(4) == 0) spec = spec.WithFlash(300, 400);
                    (what, why) = ($"rule {PdmTriggers.Words(m0, row.Board, spec)}", PdmTriggers.Set(v, o, spec, over));
                    if (why == null) Hold(PdmTriggers.Stored(v, row.Board, spec) == PdmTriggers.Of(PdmModel.Build(v), o).Spec || PdmTriggers.Of(PdmModel.Build(v), o).Kind == PdmTriggerKind.Link,
                        $"step {step}: output {o} set to '{PdmTriggers.Words(m0, row.Board, spec)}' reads back as '{PdmTriggers.Of(PdmModel.Build(v), o).Words}'");
                    break;
                case 2 or 3:
                    var n = rnd.Next(1, 25);
                    (what, why) = ($"link IN{n} {loss}", PdmLinks.Add(v, n, o, loss, cond, over, Pick([300, 1000, 2000])));
                    break;
                case 4:
                    (what, why) = ($"ECU {loss}", PdmEcu.Set(v, o, Pick([0x3E8, 0x3E9]), rnd.Next(8), loss, 1000, cond, over));
                    break;
                case 5:
                    named = [o, o2];
                    (what, why) = ("turn signals", PdmFunctions.SetTurn(v, new PdmTurnSpec(o, o2, In(false), In(false), In(false)), over));
                    break;
                case 6:
                    named = rnd.Next(2) == 0 ? [o, o2] : [o];
                    (what, why) = ("wiper", PdmFunctions.SetWiper(v, new PdmWiperSpec(o, named.Length > 1 ? o2 : 0, In(false), rnd.Next(2) == 0 ? In(false) : null,
                        rnd.Next(2) == 0 ? In(false) : null, rnd.Next(1, 25), true, rnd.Next(2) == 0 ? In(false) : null), over));
                    break;
                case 7:
                    named = [];
                    (what, why) = ($"counter on {role}", PdmValues.AddCounter(v, new PdmCounterSpec(role, In(false), rnd.Next(2) == 0 ? In(false) : null, rnd.Next(2) == 0 ? In(false) : null), out _));
                    break;
                case 8:
                    named = [];
                    var val = Pick(PdmTriggers.ValueChoices(m0, role)).Var;
                    (what, why) = rnd.Next(3) switch
                    {
                        0 => ($"level on {role}", PdmValues.AddLevel(v, role, new PdmThreshold(val, false, 3, 5), out _)),
                        1 => ($"math on {role}", PdmValues.AddMath(v, new PdmMathSpec(role, MathOp.Add, val, 0, 2), out _)),
                        _ => ($"CAN out on {role}", PdmValues.AddCanOut(v, new PdmCanOutSpec(role, 0x700 + Array.IndexOf(roles, role), 8 * rnd.Next(8), 8, val), out _))
                    };
                    break;
                case 9:
                    named = [];
                    (what, why) = ($"keypad on {role}", PdmValues.AddKeypadButton(v, role, 0x28, rnd.Next(1, 9), out var no) < 0 ? no : null);
                    break;
                case 10:
                    named = [];
                    var t10 = In(false);
                    (what, why) = rnd.Next(2) == 0 ? ("starter", PdmValues.SetStarter(v, t10, Enumerable.Range(1, 24).Where(x => x != 10 && rnd.Next(4) == 0).ToList())) : ("retry", PdmValues.SetRetry(v, rnd.Next(4) == 0 ? null : t10));
                    break;
                case 11 or 12 when PdmValues.All(m0) is { Count: > 0 } vals:
                    named = [];
                    var f = Pick(vals);
                    (what, why) = ($"remove {f.Words}", PdmValues.Remove(v, f.Main));
                    break;
                default:
                    (what, why) = ("remove", PdmTriggers.Set(v, o, PdmTriggerSpec.None, true));
                    break;
            }
            log.Add($"{step}: output {string.Join("/", named)} {what}{(over ? " (overwrite)" : "")}: {why ?? "done"}");
            if (why != null)
            {
                Hold(snap.Changed().Count == 0, $"step {step} was refused, and changed {string.Join(", ", snap.Changed().Select(c => $"{c.P.ParentName} {c.P.Name} {c.Before} -> {c.Now}").Take(5))}");
                continue;
            }
            made++;
            var m = PdmModel.Build(v);
            var bad = m.Problems.Where(p => p.Kind != PdmProblemKind.MissingRef).ToList();   // a condition or table nobody switched on may be picked
            Hold(bad.Count == 0, $"step {step}: " + string.Join("; ", bad.Select(p => p.Text)));
            var gone = values.Except(Values(m)).ToList();
            Hold(gone.Count <= (what is "starter" or "retry" || what.StartsWith("remove starter") ? 3 : what.StartsWith("remove ") ? 1 : 0), $"step {step} changed: {string.Join("; ", gone)} (new: {string.Join("; ", Values(m).Except(values))})");
            // a board has one wiper: a new one, when the page was told to overwrite, takes the place of the one it had
            var mates = partners.Where(p => p.Intersect(named).Any() || what == "wiper" && wipers.Contains(p) && v.Outputs.Single(r => r.Number == p[0]).Board == row.Board).SelectMany(p => p).Concat(named).ToHashSet();
            foreach (var (k, w) in Words(m))
                if (!mates.Contains(k)) Hold(w == before[k], $"step {step} changed output {k} from '{before[k]}' to '{w}'");
        }
        Assert.True(made > 100, $"only {made} steps did anything");

        foreach (var o in v.Outputs.Where(o => PdmTriggers.Unsettable(o) == null)) Assert.Null(PdmTriggers.Set(v, o.Number, PdmTriggerSpec.None, true));
        for (var n = 0; n < 200 && PdmValues.All(PdmModel.Build(v)) is { Count: > 0 } left; n++)
            foreach (var f in left)
                if (PdmValues.Remove(v, f.Main) == null) break;
        var rest = fresh.Changed();
        Assert.True(rest.Count == 0, $"{rest.Count} left behind: " + string.Join(", ", rest.Take(12).Select(c => $"{c.P.ParentName} {c.P.Name} {c.Before} -> {c.Now}")));
    }
}
