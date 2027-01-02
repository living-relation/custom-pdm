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
        foreach (var (n, spec) in rules) Assert.Equal(spec, PdmTriggers.Of(m, n).Spec);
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
        var pc2 = PdmLiveSimTests.Boot(bus);
        var svc2 = new PdmOpsService(pc2.Mgr) { AutoTick = false };
        Run(pc2, svc2, PdmOpKind.ReadAll);
        var m2 = PdmModel.Build(svc2.BuildView());
        foreach (var n in rules.Keys) Assert.Equal(PdmTriggers.Of(m, n).Words, PdmTriggers.Of(m2, n).Words);

        var on = new bool[25];
        bool Says(PdmTriggerSpec s)
        {
            var t = s.Terms.Select(x => on[x.Input] != x.Not).ToList();
            return s.Kind != PdmTriggerKind.None && s.Timer != PdmTimerKind.Pulse     // a pulse is over by the time of the look
                && (s.Kind == PdmTriggerKind.Input ? t[0] : s.Op == PdmLogicOp.And ? t.All(x => x) : t.Any(x => x) != (s.Op == PdmLogicOp.Nor));
        }
        var wrong = new List<string>();
        for (var look = 0; look < 25; look++)
        {
            foreach (var i in v.Inputs.Where(i => i.Digital != null && (look == 0 || rnd.Next(4) == 0)))
            {
                on[i.Number] = look > 0 && rnd.Next(2) == 0;
                bus.Cmd($"IN {i.Board} {i.BoardInput - 1} {(on[i.Number] ? "12v" : "gnd")}");
            }
            bus.Run(900);
            foreach (var o in v.Outputs.Where(o => rules.ContainsKey(o.Number)))
                if (bus.Pin(o.Board, o.BoardOutput - 1) != Says(rules[o.Number]))
                    wrong.Add($"look {look}: output {o.Number} ({PdmTriggers.Of(m, o.Number).Words}) is {(Says(rules[o.Number]) ? "off" : "on")}, inputs on: {string.Join(" ", Enumerable.Range(1, 24).Where(n => on[n]))}");
        }
        Assert.True(wrong.Count == 0, $"{wrong.Count} wrong: " + string.Join("\n", wrong.Take(8)));
    }
}
