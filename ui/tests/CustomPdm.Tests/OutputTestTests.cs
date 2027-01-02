using application.Services;
using domain.CustomPdm;
using domain.Enums;
using Xunit;
using Xunit.Abstractions;

namespace CustomPdm.Tests;

// uifix2 (2026-11-23): the /pdm Output test (domain/CustomPdm/PdmOutputTest.cs, application/Services/PdmOutputTestService.cs)
// on the stand-in boards: what goes on the bus, what is refused, and that no setting of the board is ever touched. The board
// ends the test itself (2027-01-02; firmware/sim/s6_failure.py T1-T7).
public class OutputTestTests
{
    private const int BOut3 = 19;                        // B OUT3 = board B output index 2

    private sealed class Rig
    {
        public FakePdm Pdm { get; } = new();
        public PdmOutputTestService Test { get; }

        public Rig()
        {
            Pdm.Service.AutoReader.Watch(Pdm.View);       // as the app (AutoRead on): read / write snapshots
            Assert.Null(Pdm.Run(PdmOpKind.ReadAll));
            Test = new PdmOutputTestService(Pdm.Mgr, Pdm.Service, d => !Pdm.Offline.Contains(d.Name))
                { AutoTick = false, AdapterConnected = () => Pdm.Adapter, Wait = _ => { } };
        }

        public FakeBoard B => Pdm.Boards["B"];
        public domain.Devices.Functions.Output Out => Pdm.Dev("B").Outputs[2];

        public void Round(int n = 1)
        {
            for (var i = 0; i < n; i++)
            {
                Pdm.Rounds(1);
                Test.Tick(Pdm.Clock);
            }
        }

        public void NothingWasWritten() => Assert.All(Pdm.Boards.Values,
            b => Assert.Equal(0, b.Writes.Count + b.Burns + b.Count(MessageCommand.WriteAll) + b.Count(MessageCommand.BurnParams)));
    }

    [Fact]
    public void OneMessageSwitchesItOnAndNoSettingIsTouched()
    {
        var r = new Rig();
        Assert.Null(r.Test.Start(BOut3, 2, false, r.Pdm.Clock));
        r.Round();
        Assert.Equal([(2, 2000)], r.B.Tests);                      // the board knows the time: nothing else is needed to end it
        Assert.Equal(PdmOutputTestState.On, r.Test.Active!.State);
        foreach (var op in Enum.GetValues<PdmOpKind>()) Assert.Contains("Output test running", r.Pdm.Blocked(op));
        Assert.Contains("Output test running", r.Test.Check(1, false));   // one test at a time

        r.Round(18);
        Assert.Equal(PdmOutputTestState.On, r.Test.Active!.State);
        r.Round(6);                                                // 2 s: time up, then the last status messages
        Assert.Null(r.Test.Active);
        Assert.Equal("time up", r.Test.Last!.Why);
        Assert.Equal([(2, 2000), (2, 0)], r.B.Tests);
        Assert.Null(r.Pdm.Blocked(PdmOpKind.WriteAll));
        r.NothingWasWritten();
        Assert.Empty(r.Pdm.Boards["A1"].Tests);
        Assert.True(r.Pdm.Service.AutoReader.InSync(r.Pdm.Dev("B")));
    }

    [Fact]
    public void ABoardWithOlderFirmwareIsNamed()
    {
        var r = new Rig();
        r.B.OldFirmware = true;
        Assert.Null(r.Test.Start(BOut3, 5, false, r.Pdm.Clock));
        r.Round(12);
        Assert.Contains("B did not take the test", r.Test.Last!.Why);
        r.Round(60);
        Assert.Null(r.Test.Active);
    }

    [Fact]
    public void TimeIsHalfASecondToTenSecondsDefaultTwo()
    {
        Assert.Equal(2, PdmOutputTest.Seconds(double.NaN));
        Assert.Equal(10, PdmOutputTest.Seconds(60));
        Assert.Equal(0.5, PdmOutputTest.Seconds(0));
        var r = new Rig();
        Assert.Null(r.Test.Start(BOut3, 60, false, r.Pdm.Clock));
        Assert.Equal(TimeSpan.FromSeconds(10), r.Test.Active!.Until - r.Test.Active.Started);
    }

    [Fact]
    public void StopEndsItAtOnce()
    {
        var r = new Rig();
        Assert.Null(r.Test.Start(BOut3, 10, false, r.Pdm.Clock));
        r.Round();
        r.Test.Stop(r.Pdm.Clock);
        r.Round(5);
        Assert.Equal([(2, 10000), (2, 0)], r.B.Tests);
        Assert.Equal("stopped", r.Test.Last!.Why);
        Assert.Null(r.Test.Active);
    }

    [Fact]
    public void RefusedWhenThePageDoesNotKnowTheOutputOrItIsNotSafe()
    {
        var r = new Rig();
        r.Pdm.Adapter = false;
        Assert.Equal(PdmOutputTest.AdapterOff, r.Test.Start(BOut3, 2, false, r.Pdm.Clock));
        r.Pdm.Adapter = true;
        r.Pdm.Offline.Add("B");
        Assert.Contains("B is offline", r.Test.Start(BOut3, 2, false, r.Pdm.Clock));
        r.Pdm.Offline.Clear();
        Assert.Equal("Pick an output of the PDM.", r.Test.Start(99, 2, false, r.Pdm.Clock));

        // a safety-related function needs the tick: fuel pump (preset or name), EPS enable, starter
        foreach (var (name, what) in new[] { ("Fuel pump", "fuel pump"), ("EPS enable", "EPS / power steering"), ("Starter relay", "starter"), ("crank", "starter") })
        {
            r.Out.Name = name;                                     // names live on the PC only: still in step with the board
            Assert.Equal(what, r.Test.SafetyFunction(BOut3));
            Assert.Contains($"runs the {what}", r.Test.Start(BOut3, 2, false, r.Pdm.Clock));
        }
        r.Out.Name = "Fog lamps";
        Assert.Null(r.Test.SafetyFunction(BOut3));
        r.Out.Name = "Fuel pump";
        Assert.Null(r.Test.Start(BOut3, 0.5, true, r.Pdm.Clock));
        r.Round(10);
        Assert.Null(r.Test.Active);

        // a PC change not on the board: the page would not show what the output really runs
        r.Pdm.Dev("B").Outputs[5].CurrentLimit = 3;
        Assert.Contains("not on the board", r.Test.Start(BOut3, 2, true, r.Pdm.Clock));
        r.Pdm.Dev("B").Outputs[5].CurrentLimit = 15;
        Assert.Null(r.Test.Check(BOut3, true));

        // a paired follower: test its primary
        var pair = new Rig();
        pair.Pdm.Dev("B").Outputs[1].PrimaryOutput = 0;
        Assert.Contains("test OUT1", pair.Test.Start(18, 2, false, pair.Pdm.Clock));

        // never while a Read All / Write All / Burn runs
        var busy = new Rig();
        Assert.Null(busy.Pdm.Service.Start(PdmOpKind.ReadAll, true, busy.Pdm.Clock));
        Assert.Equal(PdmOutputTest.Running, busy.Test.Start(BOut3, 2, false, busy.Pdm.Clock));
    }

    [Fact]
    public void CablePulledMidTestThePageWaitsUntilTheBoardHasEndedIt()
    {
        var r = new Rig();
        Assert.Null(r.Test.Start(BOut3, 5, false, r.Pdm.Clock));
        r.Round();
        r.Pdm.Adapter = false;                                    // nothing can be sent
        r.Round(3);
        Assert.Equal(PdmOutputTestState.Stopping, r.Test.Active!.State);
        Assert.Contains("The board ends the test itself", r.Test.HoldReason());
        r.Round(62);                                              // 5 s + 1 s later it is over for sure
        Assert.Null(r.Test.Active);
        Assert.Equal([(2, 5000)], r.B.Tests);
        r.NothingWasWritten();
    }

    [Fact]
    public void CableBackBeforeTheEndStopIsSent()
    {
        var r = new Rig();
        Assert.Null(r.Test.Start(BOut3, 10, false, r.Pdm.Clock));
        r.Round();
        r.Pdm.Adapter = false;
        r.Round(3);
        r.Pdm.Adapter = true;
        r.Round(6);
        Assert.Equal([(2, 10000), (2, 0)], r.B.Tests);
        Assert.Null(r.Test.Active);
    }

    [Fact]
    public void BoardGoneMidTestStopIsSentUntilItAnswersOrTheTimeIsOver()
    {
        var r = new Rig();
        Assert.Null(r.Test.Start(BOut3, 5, false, r.Pdm.Clock));
        r.Round();
        r.Pdm.Offline.Add("B");
        r.B.Silent = true;
        r.Round();
        Assert.Equal("B went offline", r.Test.Last!.Why);
        r.Round(12);
        Assert.Equal(PdmOutputTestState.Stopping, r.Test.Active!.State);
        r.Pdm.Offline.Clear();
        r.B.Silent = false;
        r.Round(15);
        Assert.Null(r.Test.Active);
        r.NothingWasWritten();
    }

    // adapter Disconnect button / app close (Program.cs: CommsAdapterManager.BeforeDisconnect, ApplicationStopping)
    [Fact]
    public void DisconnectOrAppCloseSendsStopFirst()
    {
        var r = new Rig();
        Assert.Null(r.Test.Start(BOut3, 10, false, r.Pdm.Clock));
        r.Round();
        r.Test.StopNow("app closing");
        r.Pdm.Pump();
        Assert.Equal([(2, 10000), (2, 0)], r.B.Tests);
        Assert.Equal("app closing", r.Test.Last!.Why);
    }
}

// The same on the real firmware (host sim): pin on, current read, off again, no setting changed, nothing burned
[Collection("sim")]
public class OutputTestLiveSimTests(ITestOutputHelper output)
{
    private static void WriteAll(PdmRig rig, PdmOpsService svc)
    {
        var t = rig.SimMs;
        Assert.Null(svc.Start(PdmOpKind.WriteAll, true, rig.Now));
        while (svc.Ops.Busy && rig.SimMs - t < 300000)
        {
            rig.Step();
            svc.Tick(rig.Now);
        }

        Assert.All(svc.Ops.Results, r => Assert.Equal(PdmStepState.Ok, r.State));
    }

    // (number, board, board output index, enabled before, input before, seconds): B OUT3 enabled with "always off" as
    // its trigger, B OUT4 disabled, A1 OUT2 disabled
    [SimTheory]
    [InlineData(19, "B", 2, true, 0, 1.0, 5.0)]
    [InlineData(20, "B", 3, false, 0, 2.0, 5.0)]
    [InlineData(2, "A1", 1, false, 0, 0.5, 2.0)]
    [InlineData(3, "A1", 2, false, 0, 1.0, 5.0)]
    public void TheOutputIsOnForTheTestWithItsCurrentThenBackAsSaved(int number, string board, int o, bool enabled, int input, double seconds, double amps)
    {
        using var bus = new SimBus();
        var rig = new PdmRig(bus, newPdm: true);
        rig.Step(1500);
        var svc = new PdmOpsService(rig.Mgr, _ => true) { AutoTick = false };
        svc.AutoReader.Watch(svc.BuildView());
        var dev = board == "B" ? rig.B : rig.A1;
        var outp = dev.Outputs[o];
        (outp.Enabled, outp.Input) = (enabled, input);
        WriteAll(rig, svc);
        rig.Step(500);
        Assert.False(bus.Pin(board, o));
        Assert.True(svc.AutoReader.InSync(dev));
        bus.Cmd($"LOAD {board} {o} {amps}");

        var test = new PdmOutputTestService(rig.Mgr, svc, _ => true) { AutoTick = false, Wait = _ => { } };
        Assert.Null(test.Start(number, seconds, false, rig.Now));
        var t0 = rig.SimMs;
        double? on = null, off = null;
        var maxA = 0.0;
        while (test.Active != null && rig.SimMs - t0 < 15000)
        {
            rig.Step(20);
            test.Tick(rig.Now);
            var pin = bus.Pin(board, o);
            if (pin && on == null) on = rig.SimMs - t0;
            if (!pin && on != null && off == null) off = rig.SimMs - t0;
            maxA = Math.Max(maxA, outp.Current);
            if (test.Active?.State == PdmOutputTestState.On)
                Assert.Contains("Output test running", svc.BlockedReason(PdmOpKind.Burn, svc.BuildView(), true));
        }

        rig.Step(500);
        var last = test.Last!;
        output.WriteLine($"OUT{number}: pin on at {on} ms, off at {off} ms, peak {last.PeakA:0.00} A (PC saw {maxA:0.00} A), {last.Why}");
        Assert.Null(test.Active);
        Assert.NotNull(on);
        Assert.InRange(on!.Value, 0, 200);
        Assert.NotNull(off);
        Assert.InRange(off!.Value - on.Value, seconds * 1000 - 100, seconds * 1000 + 300);
        // CAN sends the nearest whole amp on both boards (job isdebug: board A read 2 A as 1.00 A and 5 A as 4.00 A while
        // the firmware's reading was 1.998 / 4.9995 A: stock msg.cpp truncated it; the custom boards now round)
        Assert.Equal(amps, last.PeakA);
        Assert.False(bus.Pin(board, o));
        Assert.Equal((enabled, input), (outp.Enabled, outp.Input));       // PC values unchanged

        // the board holds its own values again (a fresh PC reads them) and nothing was burned
        var pc2 = PcTool.For(bus, dev.DeviceTypeId, dev.BaseId);
        Assert.True(pc2.ReadAll());
        Assert.Equal((enabled, input), (pc2.Dev.Outputs[o].Enabled, pc2.Dev.Outputs[o].Input));
        Assert.Equal(0, rig.CountSent(dev.BaseId, MessageCommand.BurnParams));
        Assert.True(svc.AutoReader.InSync(dev));
        Assert.Null(svc.BlockedReason(PdmOpKind.Burn, svc.BuildView(), true));

        // back to its saved behaviour: a power cycle (burned = factory) and the trigger it had keep it off
        bus.Restart(board);
        rig.Step(1500);
        Assert.False(bus.Pin(board, o));
    }
}
