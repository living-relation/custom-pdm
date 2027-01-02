using System.Diagnostics;
using application.Services;
using domain.CustomPdm;
using Xunit;

namespace CustomPdm.Tests;

// The same on the real firmware (host sim), in real time because the stock write code waits by the PC's clock: one message in
// a hundred is lost, both ways. Longer runs with 0.2, 1 and 3 % lost: docs/failure-campaign-2027-01.md section 6.
[Collection("sim")]
public class LostFramesLiveTests
{
    [SimFact]
    public void ReadAllComesThroughWithOneMessageInAHundredLost()
    {
        using var bus = new SimBus();
        var rig = new PdmRig(bus, newPdm: true);
        rig.Step(1500);
        var svc = new PdmOpsService(rig.Mgr, _ => true) { AutoTick = false };
        svc.AutoReader.Watch(svc.BuildView());
        var rnd = new Random(1);
        var lost = 0;
        rig.Lose = () => rnd.Next(100) == 0 && ++lost > 0;
        var (clock, t0) = (Stopwatch.StartNew(), rig.SimMs);
        Assert.Null(svc.Start(PdmOpKind.ReadAll, true, rig.Now));
        while (svc.Ops.Busy && clock.Elapsed.TotalSeconds < 60)
        {
            rig.Step(20);
            svc.Tick(rig.Now);
            var ahead = rig.SimMs - t0 - clock.ElapsedMilliseconds;
            if (ahead > 5) Thread.Sleep((int)ahead);
        }

        rig.Lose = null;
        Assert.True(lost > 10);
        Assert.Equal(["A1 read OK", "A2 read OK", "B read OK"], svc.Ops.Results.Select(r => $"{r.Role} {r.Text}"));
        foreach (var d in rig.All)
        {
            var truth = PcTool.For(bus, d.DeviceTypeId, d.BaseId);
            Assert.True(truth.ReadAll());
            Assert.Equal(truth.Dev.Params.Select(p => p.GetValue()), d.Params.Select(p => p.GetValue()));
        }
    }
}
