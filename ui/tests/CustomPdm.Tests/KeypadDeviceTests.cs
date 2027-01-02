using System.Collections.Concurrent;
using System.Reflection;
using application.Services;
using domain.Devices.Keypad.BlinkMarine;
using domain.Devices.Keypad.Grayhill;
using domain.Interfaces;
using domain.Models;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace CustomPdm.Tests;

/// <summary>The PC tool's own keypads (shown or simulated) against what the firmware sends and expects (firmware/functions/keypad).</summary>
public class KeypadDeviceTests
{
    private static readonly string[] Blink = ["pkp1100", "pkp1200", "pkp1500", "pkp1600", "pkp2200", "pkp2300", "pkp2400", "pkp2500", "pkp2600", "pkp3500", "pkp3500mt"];
    private static readonly string[] Gray = ["3kx06", "3kx08", "3kx12", "3kx15", "3kx20"];
    private ConcurrentDictionary<(int, int, int), DeviceCanFrame> _queue = new();

    private void Hear(IDevice d, int id, params byte[] data)
    {
        Assert.True(d.InIdRange(id));
        d.Read(id, data, ref _queue!, []);
    }

    [Fact]
    public void RandomMessagesOfAnyLengthNeverStopAKeypad()
    {
        var rnd = new Random(7);
        IEnumerable<IDevice> all = Blink.Select(m => (IDevice)new BlinkMarineKeypadDevice(m, 0x15, m)).Concat(Gray.Select(m => new GrayhillKeypadDevice(m, 0x0A, m)));
        foreach (var d in all)
            for (var id = 0; id < 0x800; id++)
            {
                if (!d.InIdRange(id)) continue;
                for (var n = 0; n < 200; n++)
                {
                    var data = new byte[rnd.Next(9)];
                    rnd.NextBytes(data);
                    d.Read(id, data, ref _queue!, []);
                }
            }
    }

    // firmware: node + 0x280 and + 0x380; without the node number no board heard a simulated dial
    [Fact]
    public void ASimulatedDialIsSentUnderTheKeypadsOwnNumber()
    {
        var d = new BlinkMarineKeypadDevice("k", 0x15, "pkp3500mt") { IsSim = true };
        d.Dials[0].Counter = 3;
        var ids = d.GetCyclicMsgs().Select(m => m.Id).ToList();
        Assert.Equal([0x195, 0x295, 0x395, 0x495], ids);
        Assert.Equal(ids.Count, ids.Distinct().Count());
    }

    // picking a key for a CAN input: the message the keys are really in
    [Fact]
    public void TheKeysOfAGrayhillKeypadAreOfferedUnderTheirRealMessage()
    {
        var d = new GrayhillKeypadDevice("k", 0x0A, "3kx08") { IsSim = true };
        Assert.All(d.GetCyclicSigs(), s => Assert.Equal(0x18A, s.MessageId));
        Assert.Equal(0x18A, d.GetCyclicMsgs().Single().Id);
        Assert.Equal(8, d.GetCyclicSigs().Count());
    }

    // the type was changed in the form after the model was picked: a keypad without keys
    [Theory]
    [InlineData("GrayhillKeypad-pkp2200")]
    [InlineData("BlinkKeypad-3kx08")]
    public void AModelOfAnotherMakerIsRefused(string type)
    {
        var m = new DeviceManager(NullLogger<DeviceManager>.Instance, NullLoggerFactory.Instance,
            new SystemLogger(Path.Combine(Path.GetTempPath(), "cpdm-ui-test-logs")), new FwDeviceDefManager());
        Assert.Throws<ArgumentException>(() => m.AddDevice(type, "k", 10));
        Assert.Empty(m.GetDevices());
    }

    // the model is what tells the board how many keys and dials to listen to
    [Fact]
    public void TheBoardGetsAsManyKeysAndDialsAsTheKeypadHas()
    {
        var page = typeof(web.Components.Devices.FwDevice.Tabs.KeypadConfigTab<domain.Devices.FwDevice>);
        const BindingFlags any = BindingFlags.NonPublic | BindingFlags.Instance | BindingFlags.Static;
        object tab = Activator.CreateInstance(page)!;
        foreach (var m in Blink.Concat(Gray))
        {
            var model = page.GetMethod("ModelToKeypadModel", any)!.Invoke(tab, [m])!;
            var (keys, dials) = ((int, int))page.GetMethod("GetDimensionsForModel", any)!.Invoke(null, [model])!;
            var real = m.StartsWith('p') ? BlinkMarineModels.Lookup(m) : (GrayhillModels.Lookup(m), 0, 0);
            Assert.Equal((m, real.Item1, real.Item2), (m, keys, dials));
        }
    }

    // firmware: 0.01 V for each step; 2.50 V was shown as 250 V
    [Fact]
    public void AnAnalogInputOfAKeypadIsShownInVolts()
    {
        var d = new BlinkMarineKeypadDevice("k", 0x15, "pkp3500mt");
        Hear(d, 0x495, 250, 0, 244, 1, 0, 0, 0, 0);
        Assert.Equal(2.5, d.AnalogInputs[0].Voltage, 3);
        Assert.Equal(5.0, d.AnalogInputs[1].Voltage, 3);
    }

    // brightness goes from 0 to 63 (firmware, and the picture of the keypad); every even backlight was drawn dark
    [Theory]
    [InlineData(0)]
    [InlineData(1)]
    [InlineData(32)]
    [InlineData(63)]
    public void BrightnessIsShownAsTheBoardSendsIt(byte sent)
    {
        var d = new BlinkMarineKeypadDevice("k", 0x15, "pkp2200");
        Hear(d, 0x515, sent, 1, 0, 0, 0, 0, 0, 0);
        Hear(d, 0x415, sent, 0, 0, 0, 0, 0, 0, 0);
        Assert.Equal(sent, d.BacklightBrightness);
        Assert.All(d.Buttons, b => Assert.Equal(sent, b.IndicatorBrightness));
    }
}
