using application.Services;
using domain.CustomPdm;
using Xunit;
using Xunit.Abstractions;

namespace CustomPdm.Tests;

// Random rules for every output, made with the PDM page's own code (and changed again a few times, as a person trying things out does), written
// to the three simulated boards and held against plain logic for random switch positions: the output pin is on when the rule says so, whichever
// board the switches are on. A second PC must read the same rules back. Every other live test uses a setup somebody thought of.
[Collection("sim")]
public class RandomPdmLiveSimTests(ITestOutputHelper output)
{
    [SimTheory]
    [InlineData(1)]
    [InlineData(2)]
    [InlineData(3)]
    public void RandomRulesFromThePdmPageDoWhatTheySay(int seed)
    {
        var rnd = new Random(seed);
        using var bus = new SimBus();
        var rig = new PdmRig(bus, newPdm: true);
        rig.Step(1500);
        var svc = new PdmOpsService(rig.Mgr) { AutoTick = false };
        var v = svc.BuildView();
        foreach (var i in v.Inputs.Where(i => i.Digital != null)) i.Digital!.Enabled = true;
        var rules = new Dictionary<int, PdmTriggerSpec>();
        var refused = new Dictionary<string, int>();
        PdmTerm Term() => PdmTerm.In(rnd.Next(1, 25), rnd.Next(3) == 0);
        for (var round = 0; round < 3; round++)
            foreach (var o in v.Outputs.OrderBy(_ => rnd.Next()).Where(o => round == 0 || rnd.Next(2) == 0))
            {
                var spec = rnd.Next(8) switch
                {
                    0 => PdmTriggerSpec.None,
                    1 or 2 => PdmTriggerSpec.Input(Term()),
                    var k => PdmTriggerSpec.Logic((PdmLogicOp)rnd.Next(3), Enumerable.Range(0, k % 2 + 2).Select(_ => Term()).DistinctBy(t => t.Input).ToArray())
                };
                if (spec.Kind != PdmTriggerKind.None && rnd.Next(3) == 0) spec = spec.WithTimer((PdmTimerKind)rnd.Next(1, 4), rnd.Next(1, 300));
                if (PdmTriggers.Set(v, o.Number, spec, overwrite: true) is { } why) { refused[why] = refused.GetValueOrDefault(why) + 1; continue; } // all or nothing: the old rule stays
                rules[o.Number] = spec;
                o.Output.Enabled = spec.Kind != PdmTriggerKind.None;
            }
        foreach (var (why, n) in refused) output.WriteLine($"refused {n} x: {why}");
        var m = PdmModel.Build(v);
        Assert.Empty(m.Problems);
        foreach (var (n, spec) in rules) Assert.Equal(PdmTriggers.Stored(v, v.Outputs.Single(o => o.Number == n).Board, spec), PdmTriggers.Of(m, n).Spec);
        Assert.True(rules.Count(r => r.Value.Kind != PdmTriggerKind.None) > 12, "too few rules to mean anything");

        void Run(PdmRig r, PdmOpsService s, PdmOpKind op)
        {
            var t = r.SimMs;
            Assert.Null(s.Start(op, true, r.Now));
            while (s.Ops.Busy && r.SimMs - t < 180000) { r.Step(); s.Tick(r.Now); }
            Assert.All(s.Ops.Results, x => Assert.Equal(PdmStepState.Ok, x.State));
        }
        rig.Step(300);                                             // making the rules took real time: hear the boards again
        Run(rig, svc, PdmOpKind.WriteAll);
        Run(rig, svc, PdmOpKind.Burn);                             // the boards are switched off and on again below
        var pc2 = PdmLiveSimTests.Boot(bus);
        var svc2 = new PdmOpsService(pc2.Mgr) { AutoTick = false };
        Run(pc2, svc2, PdmOpKind.ReadAll);
        var m2 = PdmModel.Build(svc2.BuildView());
        foreach (var n in rules.Keys) Assert.Equal(PdmTriggers.Of(m, n).Words, PdmTriggers.Of(m2, n).Words);

        var on = new bool[25];
        string? cut = null;                                        // the board whose messages do not arrive
        bool Says(PdmOutputRow o)
        {
            var s = rules[o.Number];
            if (s.Kind == PdmTriggerKind.None || s.Timer == PdmTimerKind.Pulse) return false;     // a pulse is over by the time of the look
            bool Far(PdmTerm t) => v.Inputs.Single(i => i.Number == t.Input && i.Digital != null).Board != o.Board;
            // a term of a board that is not heard counts as not met, with NOT too: a lost board switches nothing on
            bool Met(PdmTerm t, bool not) => (v.Inputs.Single(i => i.Number == t.Input && i.Digital != null).Board != cut || !Far(t)) && on[t.Input] != not;
            if (s.Kind == PdmTriggerKind.Input) return Met(s.Terms[0], s.Terms[0].Not);
            return s.Op switch
            {
                PdmLogicOp.And => s.Terms.All(t => Met(t, t.Not)),
                PdmLogicOp.Or => s.Terms.Any(t => Met(t, t.Not)),
                _ => s.Terms.All(t => Met(t, !t.Not))
            };
        }
        var wrong = new List<string>();
        void Look(string when)
        {
            foreach (var o in v.Outputs.Where(o => rules.ContainsKey(o.Number) && o.Board != cut))
                if (bus.Pin(o.Board, o.BoardOutput - 1) != Says(o))
                    wrong.Add($"{when}: output {o.Number} on {o.Board} ({PdmTriggers.Of(m, o.Number).Words}) is {(Says(o) ? "off" : "on")}, inputs on: {string.Join(" ", Enumerable.Range(1, 24).Where(n => on[n]))}");
        }
        for (var look = 0; look < 25; look++)
        {
            foreach (var i in v.Inputs.Where(i => i.Digital != null && (look == 0 || rnd.Next(4) == 0)))
            {
                on[i.Number] = look > 0 && rnd.Next(2) == 0;
                bus.Cmd($"IN {i.Board} {i.BoardInput - 1} {(on[i.Number] ? "12v" : "gnd")}");
            }
            bus.Run(900);
            Look($"look {look}");
        }
        foreach (var b in new[] { "A1", "A2", "B" })
        {
            (cut, var was) = (b, cut);
            if (was != null) bus.Cmd($"LINK {was} on");
            bus.Cmd($"LINK {b} off");
            bus.Run(2000);
            Look($"{b} lost");
            bus.Restart("A1", "A2", "B");                          // ... and not there from the start
            bus.Run(3000);
            Look($"{b} missing at power-up");
        }
        Assert.True(wrong.Count == 0, $"{wrong.Count} wrong: " + string.Join("\n", wrong.Take(8)));
    }
}
