using System.Reflection;
using application.Models;
using application.Services;
using Bunit;
using domain.Devices.Generic;
using domain.Models;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using MudBlazor;
using MudBlazor.Services;
using web.Components.Devices.Generic.Tabs;
using web.Components.Devices.Shared;
using web.Services;
using Xunit;

namespace CustomPdm.Tests;

// failure tests, 2027-01-02: the plot of a single device, and CAN signals made by hand
public class PlotAndSignalTests : BunitContext, IAsyncLifetime
{
    private readonly DeviceManager _devices = new FakePdm().Mgr;
    private readonly DbcDevice _ecu = new("ECU", 1);
    private DevicePlotService _plots = null!;

    Task IAsyncLifetime.InitializeAsync() => Task.CompletedTask;
    Task IAsyncLifetime.DisposeAsync() => DisposeAsync().AsTask();

    private void Setup(int samples = 1200)
    {
        JSInterop.Mode = JSRuntimeMode.Loose;
        Services.AddMudServices();
        Services.AddSingleton(new SystemLogger(Path.Combine(Path.GetTempPath(), "cpdm-ui-test-logs")));
        Services.AddScoped<NotificationService>();
        _plots = new DevicePlotService(_devices, NullLogger<DevicePlotService>.Instance, samples);
        Services.AddSingleton(_plots);
        Services.AddSingleton(new ConfigFileManager(NullLogger<ConfigFileManager>.Instance, new FwDeviceDefManager()));
        for (var i = 0; i < 4; i++) _ecu.DbcSignals.Add(new DbcSignal { Name = $"S{i}", Id = 256, StartBit = 8 * i, Length = 8, Factor = 1 });
        _devices.AddDevices([_ecu]);
        Render<MudPopoverProvider>();
    }

    private List<IPlotReference> Props => _plots.GetAvailableProps(_ecu.Guid);
    private int Sent => JSInterop.Invocations.Count(i => i.Identifier.Contains("extendTraces", StringComparison.OrdinalIgnoreCase));

    // the plot holds one minute; once that was full it stood still (here: 10 samples instead of 1,200)
    [Fact]
    public async Task ThePlotGoesOnWhenItsMemoryIsFull()
    {
        Setup(10);
        _plots.AddSignal(_ecu.Guid, Props[0], "#fff");
        _plots.StartRecording(_ecu.Guid);
        Render<PlotTab<DbcDevice>>(p => p.Add(x => x.Device, _ecu));
        await Task.Delay(1500);
        var before = Sent;
        Assert.True(before > 0);
        await Task.Delay(1000);
        Assert.InRange(Sent - before, 5, 25);   // 20 samples a second
    }

    // a point was sent twice when the browser took longer than one tick
    [Fact]
    public void EachPointIsGivenOnce()
    {
        Setup();
        _plots.AddSignal(_ecu.Guid, Props[0], "#fff");
        _plots.StartRecording(_ecu.Guid);
        var seen = new List<DateTime>();
        var last = DateTime.MinValue;
        for (var i = 0; i < 40; i++)
        {
            Thread.Sleep(10);
            var fresh = _plots.GetPlotData(_ecu.Guid, Props[0], last);
            if (fresh.Count == 0) continue;
            seen.AddRange(fresh.Select(p => p.Timestamp));
            last = fresh[^1].Timestamp;
        }
        Assert.True(seen.Count >= 4);
        Assert.Equal(seen.Distinct().Count(), seen.Count);
    }

    // the same line added twice: one more line in the chart without data, and every line after it showed the values of another
    [Fact]
    public void TheSameSignalIsDrawnOnce()
    {
        Setup();
        var tab = Render<PlotTab<DbcDevice>>(p => p.Add(x => x.Device, _ecu));
        var pick = tab.Instance.GetType().GetField("_selectedProp", BindingFlags.Instance | BindingFlags.NonPublic)!;
        void Add(int i)
        {
            pick.SetValue(tab.Instance, Props[i]);
            tab.InvokeAsync(() => tab.FindAll("button").Single(b => b.TextContent.Trim() == "Add Signal").Click()).Wait();   // not between two refreshes
        }
        Add(0); Add(0); Add(1);
        var lines = (System.Collections.ICollection)tab.Instance.GetType().GetField("_data", BindingFlags.Instance | BindingFlags.NonPublic)!.GetValue(tab.Instance)!;
        Assert.Equal(_plots.GetActiveSignals(_ecu.Guid).Count, lines.Count);
    }

    // lines added and taken away while it records: the sampling thread met a list that changed, and the whole program ended
    [Fact]
    public void LinesMayComeAndGoWhileItRecords()
    {
        Setup();
        _plots.AddSignal(_ecu.Guid, Props[0], "#fff");
        _plots.StartRecording(_ecu.Guid);
        var sample = typeof(DevicePlotService).GetMethod("SampleAllSignals", BindingFlags.Instance | BindingFlags.NonPublic)!;
        var end = DateTime.UtcNow.AddSeconds(1);
        var adding = Task.Run(() =>
        {
            for (var i = 0; DateTime.UtcNow < end; i++)
                if (i % 2 == 0) _plots.AddSignal(_ecu.Guid, Props[1 + i / 2 % 3], "#fff"); else _plots.RemoveSignal(_ecu.Guid, Props[1 + i / 2 % 3]);
        });
        while (DateTime.UtcNow < end) { sample.Invoke(_plots, [_ecu.Guid]); _plots.GetActiveSignals(_ecu.Guid); }
        adding.Wait();
    }

    // the chart finds its lines by their place in this order
    [Fact]
    public void ANewLineComesLastAlsoAfterOneWasTakenAway()
    {
        Setup();
        for (var i = 0; i < 3; i++) _plots.AddSignal(_ecu.Guid, Props[i], "#fff");
        _plots.RemoveSignal(_ecu.Guid, Props[0]);
        _plots.AddSignal(_ecu.Guid, Props[3], "#fff");
        Assert.Equal(["S1", "S2", "S3"], _plots.GetActiveSignals(_ecu.Guid).Select(s => s.Name));
    }

    [Fact]
    public void ARemovedDeviceIsNoLongerRecorded()
    {
        Setup();
        _plots.AddSignal(_ecu.Guid, Props[0], "#fff");
        _plots.StartRecording(_ecu.Guid);
        _devices.RemoveDevice(_ecu.Guid);
        Assert.Equal(RecordingState.Stopped, _plots.GetRecordingState(_ecu.Guid));
    }

    // File > New and File > Open clear the list
    [Fact]
    public void TheOldProjectIsGoneFromThePlotsAfterNew()
    {
        Setup();
        using var all = new PlotService(_devices, NullLogger<PlotService>.Instance);
        _plots.AddSignal(_ecu.Guid, Props[0], "#fff");
        _plots.StartRecording(_ecu.Guid);
        Assert.NotEmpty(all.GetSignals());
        _devices.ClearDevices();
        Assert.Equal(RecordingState.Stopped, _plots.GetRecordingState(_ecu.Guid));
        Assert.Empty(all.GetSignals());
    }

    // two messages with a signal of the same name ("Counter", "Checksum"): the second could not be plotted
    [Fact]
    public void TwoSignalsWithOneNameCanBothBePlotted()
    {
        Setup();
        _ecu.DbcSignals.Add(new DbcSignal { Name = "S0", Id = 512, Length = 8, Factor = 1 });
        var names = application.Common.PlotReferenceFactory.Create(_ecu).Select(r => r.Name).ToList();
        Assert.Equal(names.Distinct(), names);
        Assert.Contains("S0", names);
        Assert.Contains("S0 (0x200)", names);
    }

    // the form kept writing into the signal it had added: a second one changed the first into itself
    [Fact]
    public void ASecondSignalMadeByHandLeavesTheFirstAlone()
    {
        Setup();
        _ecu.DbcSignals.Clear();
        _ecu.SetLogger(NullLogger<DbcDevice>.Instance);
        var tab = Render<ConfigurationTab<DbcDevice>>(p => p.Add(x => x.Device, _ecu));
        void Make(string name, int id)
        {
            tab.FindComponents<MudTextField<string>>().First(f => f.Instance.Label == "Name").Find("input").Change(name);
            tab.FindComponents<MudNumericField<int>>().First(f => f.Instance.Label == "ID").Find("input").Change(id.ToString());
            tab.FindComponents<MudNumericField<int>>().First(f => f.Instance.Label == "Length").Find("input").Change("8");
            tab.FindComponents<MudNumericField<double>>().First(f => f.Instance.Label == "Factor").Find("input").Change("1");
            tab.FindAll("button").Single(b => b.TextContent.Trim() == "Add Signal").Click();
        }
        Make("Oil", 256);
        Make("Fuel", 512);
        Assert.Equal([("Oil", 256), ("Fuel", 512)], _ecu.DbcSignals.Select(s => (s.Name, s.Id)));
    }

    // a typing mistake in an ID box set the ID to 0
    [Theory]
    [InlineData("zz")]
    [InlineData("")]
    [InlineData("99999999999")]
    public void ATypingMistakeKeepsTheId(string typed)
    {
        Setup();
        Assert.Equal(0x500, Utils.ParseId(typed, NumberFormat.Hex, Services.GetRequiredService<NotificationService>(), 0x500));
    }
}
