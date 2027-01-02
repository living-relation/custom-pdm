using Bunit;
using domain.CustomPdm;
using domain.Devices;
using domain.Enums;
using MudBlazor.Services;
using web.Components.CustomPdm;
using Xunit;
using Xunit.Abstractions;

namespace CustomPdm.Tests;

// faultline (BACKLOG 2026-11-21 uipolish): an output that is on with no load, and a CAN message a board waits for that
// has stopped, are said on /pdm. The boards send both in the free bits of cyclic msg 3 (firmware custompdm_*/msg.cpp).
public class WarningTests : BunitContext, IAsyncLifetime
{
    public WarningTests()
    {
        JSInterop.Mode = JSRuntimeMode.Loose;
        Services.AddMudServices();
    }

    Task IAsyncLifetime.InitializeAsync() => Task.CompletedTask;
    Task IAsyncLifetime.DisposeAsync() => DisposeAsync().AsTask();

    // msg 3 of a board: open-load bits (bit i = OUT i + 1), lowest silent CAN input (1-32, 0 = none)
    private static byte[] Msg3(int openLoad, int lost, int wipers = 0, int flashers = 0, int thermal = 0) =>
        [0x11, 0x11, 0x11, 0x11, (byte)((lost << 2) | wipers), 0, (byte)(((openLoad & 0x0F) << 4) | flashers), (byte)((openLoad & 0xF0) | thermal)];

    private static void Feed(FwDevice d, byte[] msg3) => DefinitionsTests.Feed(d, d.BaseId + 5, msg3);

    [Theory]
    [InlineData("A1")]
    [InlineData("B")]
    public void TheBitsOfMessage3AreDecodedBesideTheStockOnes(string role)
    {
        var d = new FakePdm().Dev(role);
        for (var i = 0; i < 8; i++)
        {
            Feed(d, Msg3(1 << i, 0));
            Assert.Equal(Enumerable.Range(0, 8).Select(k => k == i), Enumerable.Range(0, 8).Select(d.CustomPdm!.OpenLoad));
            Assert.Equal((0, 0), (d.CustomPdm!.LostCanInput, d.CustomPdm.ThermalFlags));
            Assert.All(d.Flashers, f => Assert.False(f.Value));
        }

        // everything beside them set, they are clear; and the other way round
        Feed(d, Msg3(0, 0, wipers: 3, flashers: 0xF, thermal: 7));
        Assert.All(Enumerable.Range(0, 8), i => Assert.False(d.CustomPdm!.OpenLoad(i)));
        Assert.Equal((0, 7), (d.CustomPdm!.LostCanInput, d.CustomPdm.ThermalFlags));
        Assert.True(d.Wipers.SlowState && d.Wipers.FastState && d.Flashers.All(f => f.Value));
        Feed(d, Msg3(0xFF, 32));
        Assert.All(Enumerable.Range(0, 8), i => Assert.True(d.CustomPdm.OpenLoad(i)));
        Assert.Equal((32, 0), (d.CustomPdm.LostCanInput, d.CustomPdm.ThermalFlags));
        Assert.False(d.Wipers.SlowState || d.Wipers.FastState || d.Flashers.Any(f => f.Value));
        Assert.All(d.Outputs, o => Assert.Equal(OutState.On, o.State));
    }

    // A board that falls asleep and cannot be woken: the car stays dark until the battery is taken off
    [Fact]
    public void SettingsThatPutABoardToSleepForGoodAreSaid()
    {
        var pdm = new FakePdm();
        var b = pdm.Dev("B");
        string? Said() => PdmFaults.Warnings(pdm.View, _ => false).SingleOrDefault(w => !w.Contains("sending on CAN"));   // also before the board is connected

        b.SleepEnabled = true;
        Assert.Null(Said());                                  // wakes by CAN
        b.DisableCanWake = true;
        Assert.StartsWith("Board B: it can fall asleep, but no switch and no CAN message may wake it", Said());
        b.CustomPdm!.WakeInputMask = 2;
        Assert.Null(Said());                                  // wakes by input 2
        b.DisableDigInWake = true;
        Assert.NotNull(Said());
        b.SleepEnabled = false;
        Assert.Null(Said());                                  // never sleeps
        b.ForceSleepInput = 9;
        Assert.NotNull(Said());
        b.DisableCanWake = false;
        Assert.Null(Said());
        b.ForceSleepInput = PdmFaults.AlwaysTrueVar;
        Assert.StartsWith("Board B: its force-sleep input is \"always on\"", Said());
        (b.ForceSleepInput, b.MuteCanTxInput) = (0, PdmFaults.AlwaysTrueVar);
        Assert.StartsWith("Board B: its \"mute CAN\" input is \"always on\"", Said());
    }

    // Each board's own status messages keep the others awake: auto sleep needs all of them quiet, or the parked car's battery runs down
    [Fact]
    public void AutoSleepThatNeverComesIsSaid()
    {
        var pdm = new FakePdm();
        string[] Said() => PdmFaults.Warnings(pdm.View, _ => true).Where(w => w.Contains("sending on CAN, so")).ToArray();
        Assert.Empty(Said());
        pdm.Dev("B").SleepEnabled = true;
        Assert.StartsWith("Boards A1 and A2 never stop sending on CAN", Assert.Single(Said())); // board B waits for the others
        foreach (var b in pdm.View.Boards) b.Device.MuteCanTxInput = 9;
        Assert.Empty(Said());
        pdm.Dev("A1").MuteCanTxInput = 0;
        Assert.StartsWith("Board A1 never stops sending on CAN", Assert.Single(Said()));
        pdm.Dev("A1").ForceSleepInput = 9;                                        // it sleeps itself, and is quiet then
        Assert.Empty(Said());
    }

    // Made by hand on the Advanced screen or in a file. On another board's command ID (its base ID) the bytes are read as orders: a 5 in the
    // first byte writes a setting. Two boards that send one ID at the same moment destroy each other's messages.
    [Fact]
    public void ASentCanMessageOnATakenIdIsSaid()
    {
        var pdm = new FakePdm();
        var (a1, b) = (pdm.Dev("A1"), pdm.Dev("B"));
        string[] Said() => PdmFaults.Warnings(pdm.View, _ => true).ToArray();
        (a1.CanOutputs[3].Enabled, a1.CanOutputs[3].Id) = (true, 0x3A0);
        (a1.CanOutputs[4].Enabled, a1.CanOutputs[4].Id) = (true, 0x3A0);          // one board, one message: fine
        (b.CanOutputs[0].Enabled, b.CanOutputs[0].Id, b.CanOutputs[0].Ide) = (true, 0x3A0, true); // a long ID is another ID
        Assert.Empty(Said());
        b.CanOutputs[0].Ide = false;
        Assert.Equal("Boards A1 and B both send CAN message 0x3A0: they disturb each other. Give one of them another ID.", Assert.Single(Said()));
        b.CanOutputs[0].Id = a1.BaseId;
        Assert.Equal($"Board B: CAN output 1 sends on 0x{a1.BaseId:X3}, an ID of board A1. Its bytes could be read as a command and change a setting. Choose another ID.", Assert.Single(Said()));
        b.CanOutputs[0].Enabled = false;
        Assert.Empty(Said());
        Assert.Contains("already sent by board A1", PdmValues.CanOutProblem(pdm.View, new PdmCanOutSpec("B", 0x3A0, 0, 8, 1)));
    }

    [Fact]
    public void AMissingLoadAndASilentMessageAreSaidInPlainWords()
    {
        var pdm = new FakePdm();
        Assert.Empty(PdmFaults.Warnings(pdm.View, _ => true));

        var (a1, a2, b) = (pdm.Dev("A1"), pdm.Dev("A2"), pdm.Dev("B"));
        b.Outputs[4].Name = "Brake lamps";
        b.CustomPdm!.OutputProtection[4].MinCurrent = 0.5;
        (a1.CanInputs[6].Enabled, a1.CanInputs[6].Id, a1.CanInputs[6].Name) = (true, 0x580 + 39, "Ignition from B");
        (a2.CanInputs[0].Enabled, a2.CanInputs[0].Id) = (true, 0x3F4);
        Feed(b, Msg3(0b1001_0000, 0));      // OUT5 and OUT8; the PC knows no minimum for OUT8 (not read yet)
        Feed(a1, Msg3(0, 7));
        Feed(a2, Msg3(0, 1));
        Assert.Equal(
        [
            "Board A1: hears nothing from board B (message 0x5A7, CAN input 7 \"Ignition from B\"). Check that board B has power and the CAN wires between the boards",
            "Board A2: message 0x3F4 has stopped (CAN input 1). Normal while the key is off; with the key on, check the CAN wires and the unit that sends it",
            "Brake lamps (B OUT5): on, but draws less than its 0.5 A minimum. Blown bulb, loose plug or broken wire?",
            "Output 24 (B OUT8): on, but draws less than its minimum current. Blown bulb, loose plug or broken wire?"
        ], PdmFaults.Warnings(pdm.View, _ => true));
        Assert.Empty(PdmFaults.Lines(pdm.View, _ => true));     // not faults: nothing is off, Reset faults clears nothing

        // a CAN input this PC knows nothing about (settings not read): said by its number
        Feed(a2, Msg3(0, 9));
        Assert.Contains("Board A2: a message it waits for has stopped (CAN input 9). Read the PDM to see which one", PdmFaults.Warnings(pdm.View, _ => true));

        // extended ID: never taken for a board of this PDM
        (a2.CanInputs[0].Id, a2.CanInputs[0].Ide) = (0x501, true);   // in this order: setting Id sets Ide
        Feed(a2, Msg3(0, 1));
        Assert.Contains(PdmFaults.Warnings(pdm.View, _ => true), l => l.StartsWith("Board A2: message 0x00000501 has stopped (CAN input 1)"));

        // a board that is off the bus: nothing from its last values
        Assert.All(PdmFaults.Warnings(pdm.View, d => d.Name != "B"), l => Assert.DoesNotContain("OUT", l));
        b.CustomPdm.ClearStatus();
        Assert.False(b.CustomPdm.OpenLoad(4));
        a1.CustomPdm!.ClearStatus();
        Assert.Equal(0, a1.CustomPdm.LostCanInput);
    }

    [Fact]
    public void ThePageShowsThemInAYellowBoxAndNoBoxWhenAllIsWell()
    {
        var pdm = new FakePdm();
        var cut = Render<PdmWarnings>(p => p.Add(x => x.View, pdm.View).Add(x => x.IsConnected, _ => true));
        Assert.Empty(cut.FindAll("#pdm-warnings"));

        Feed(pdm.Dev("B"), Msg3(0b0001_0000, 0));
        cut = Render<PdmWarnings>(p => p.Add(x => x.View, pdm.View).Add(x => x.IsConnected, _ => true));
        Assert.Contains("mud-alert-text-warning", cut.Find("#pdm-warnings").ClassName);
        Assert.Contains("B OUT5", Assert.Single(cut.FindAll(".pdm-warning-line")).TextContent);
    }
}

[Collection("sim")]
public class WarningLiveSimTests(ITestOutputHelper output)
{
    // The whole chain on the real firmware logic: a lamp that burns out on B, a board that drops off the bus
    [SimFact]
    public void ABlownBulbAndASilentBoardShowOnThePageAndGoAwayAgain()
    {
        using var bus = new SimBus();
        var rig = new PdmRig(bus, newPdm: true);
        rig.Step(1500);
        var svc = new application.Services.PdmOpsService(rig.Mgr, _ => true) { AutoTick = false };
        var lamp = rig.B.Outputs[4];
        (lamp.Name, lamp.Enabled, lamp.Input, lamp.CurrentLimit) = ("Brake lamps", true, PdmFaults.AlwaysTrueVar, 10);
        rig.B.CustomPdm!.OutputProtection[4].MinCurrent = 1.5;
        var c = rig.A1.CanInputs[4];     // A1 waits for B's input message
        (c.Enabled, c.Id, c.StartBit, c.BitLength, c.TimeoutEnabled, c.Timeout, c.Name) = (true, 0x580 + 39, 0, 1, true, 500, "Door switch from B");
        FaultLiveSimTests.WriteAll(rig, svc);
        bus.Cmd("LOAD B 4 4");
        rig.Step(1500);
        IReadOnlyList<string> Now() => PdmFaults.Warnings(svc.BuildView(), _ => true);
        Assert.Empty(Now());

        bus.Cmd("LOAD B 4 0");
        rig.Step(1000);
        output.WriteLine(string.Join(" | ", Now()));
        Assert.Equal(["Brake lamps (B OUT5): on, but draws less than its 1.5 A minimum. Blown bulb, loose plug or broken wire?"], Now());
        Assert.Equal(OutState.On, lamp.State);
        Assert.True(bus.Pin("B", 4));
        bus.Cmd("LOAD B 4 4");
        rig.Step(300);
        Assert.Empty(Now());

        // B's plug comes off the CAN bus: A1 misses B's message, and hears it again once B is back
        const string noB = "Board A1: hears nothing from board B (message 0x5A7, CAN input 5 \"Door switch from B\"). Check that board B has power and the CAN wires between the boards";
        bus.Cmd("LINK B off");
        rig.Step(1000);
        Assert.Contains(noB, Now());
        bus.Cmd("LINK B on");
        rig.Step(1000);
        Assert.Empty(Now());

        // the PC tool moves A1's input to a message nobody sends: the time-out runs out and A1 says so
        c.Id = 0x3F4;
        FaultLiveSimTests.WriteAll(rig, svc);
        rig.Step(1000);
        output.WriteLine(string.Join(" | ", Now()));
        Assert.Equal(["Board A1: message 0x3F4 has stopped (CAN input 5 \"Door switch from B\"). Normal while the key is off; with the key on, check the CAN wires and the unit that sends it"], Now());
        c.TimeoutEnabled = false;
        FaultLiveSimTests.WriteAll(rig, svc);
        rig.Step(500);
        Assert.Empty(Now());
    }
}
