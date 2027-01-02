using System.Collections.Concurrent;
using System.Globalization;
using System.IO;
using application.Models;
using application.Services;
using domain.Common;
using domain.Devices.Generic;
using domain.Enums;
using domain.Models;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace CustomPdm.Tests;

// failure tests, 2027-01-02: files that come from outside or go out: CAN recordings (.csv) and CAN description files (.dbc)
public class OutsideFileTests : IDisposable
{
    private readonly string _dir = Directory.CreateTempSubdirectory("cpdm-files").FullName;
    public void Dispose() => Directory.Delete(_dir, true);

    private string Put(string name, params string[] lines)
    {
        var p = Path.Combine(_dir, name);
        File.WriteAllLines(p, lines);
        return p;
    }

    private static readonly CanFrame F = new(0x500, 8, [1, 2, 3, 4, 5, 6, 7, 8]);
    private const string Head = "Timestamp,Direction,CAN ID,Length,Data";
    private string Recording => Directory.GetFiles(_dir, "canlog_*.csv").Single();

    private CanMsgLogger Recorder()
    {
        var r = new CanMsgLogger(1000, _dir) { LogToFile = true };
        r.CreateLogFile();
        return r;
    }

    // a full disk or a stick that is out: Log threw, and the message never reached the boards on the page (CommsDataPipeline)
    [Fact]
    public void ARecordingThatCannotBeWrittenDoesNotStopTheMessages()
    {
        using var r = new FullDisk(_dir) { LogToFile = true };
        r.CreateLogFile();
        Assert.Null(r.FileProblem);
        r.Log(DataDirection.Rx, F);
        r.Log(DataDirection.Rx, F);
        Assert.False(r.LogToFile);
        Assert.Contains("stopped", r.FileProblem);
        Assert.Equal(2, r.GetFullHistory().Count);
    }

    private sealed class FullDisk(string dir) : CanMsgLogger(1000, dir)
    {
        private sealed class Full : MemoryStream
        {
            private int _writes;
            public override void Write(byte[] b, int o, int n) { if (_writes++ > 0) throw new IOException("disk full"); }
            public override void Write(ReadOnlySpan<byte> b) { if (_writes++ > 0) throw new IOException("disk full"); }
        }
        protected override Stream OpenFile(string path) => new Full();
    }

    // the message log of the tool: a log line that could not be written threw into whatever wrote it
    [Fact]
    public void AMessageLogThatCannotBeWrittenStopsNothing()
    {
        var log = new SystemLogger(Path.Combine(_dir, "syslog")) { LogToFile = true };
        Directory.Delete(Path.Combine(_dir, "syslog"), true);
        File.WriteAllText(Path.Combine(_dir, "syslog"), "a file where the folder was");
        log.Log(application.Models.LogLevel.Info, "test", "hello");
        Assert.False(log.LogToFile);
        Assert.Contains(log.GetLogs(), e => e.Message == "hello");
    }

    [Fact]
    public void ARecordingFolderThatCannotBeMadeIsSaid()
    {
        using var r = new CanMsgLogger(1000, Path.Combine(Put("a.txt", "x"), "logs")) { LogToFile = true };
        r.CreateLogFile();
        Assert.False(r.LogToFile);
        Assert.NotNull(r.FileProblem);
    }

    // off and on again within a second: the second file had the name of the first
    [Fact]
    public void RecordingMayBeSwitchedOffAndOnQuickly()
    {
        using var r = Recorder();
        r.Log(DataDirection.Rx, F);
        for (var i = 0; i < 3; i++) { r.LogToFile = false; r.LogToFile = true; r.CreateLogFile(); }
        Assert.Null(r.FileProblem);
        Assert.Equal(1, Directory.GetFiles(_dir, "canlog_*.csv").Sum(f => ReadShared(f).Length - 1));   // the first message is still there
    }

    private static string[] ReadShared(string f)
    {
        using var s = new StreamReader(new FileStream(f, FileMode.Open, FileAccess.Read, FileShare.ReadWrite));
        return s.ReadToEnd().Split('\n', StringSplitOptions.RemoveEmptyEntries);
    }

    // sent and received messages are written by two threads: lines ran through each other, and the player stops at a bad line
    [Theory]
    [InlineData("en-US")]
    [InlineData("fi-FI")]   // 12.34.56: the player could not read it back
    public async Task EveryMessageComesBackFromARecording(string culture)
    {
        var was = CultureInfo.DefaultThreadCurrentCulture;
        CultureInfo.DefaultThreadCurrentCulture = CultureInfo.CurrentCulture = new CultureInfo(culture);
        try
        {
            using (var r = Recorder())
                await Task.WhenAll(Enumerable.Range(0, 4).Select(k => Task.Run(() =>
                {
                    for (var i = 0; i < 500; i++) r.Log(k % 2 == 0 ? DataDirection.Rx : DataDirection.Tx, F with { Id = 0x500 + k });
                })));
            var p = new SimPlayback(NullLogger<SimPlayback>.Instance);
            Assert.Equal((true, null), await p.LoadFile(Recording));
            Assert.Equal(2000, p.TotalMessages);
        }
        finally { CultureInfo.DefaultThreadCurrentCulture = was; }
    }

    // the oldest message of each number in the list changed with every new one
    [Fact]
    public void TheListKeepsWhatEachMessageSaid()
    {
        var r = new CanMsgLogger(1000, _dir);
        for (byte i = 0; i < 3; i++) r.Log(DataDirection.Rx, new CanFrame(0x500, 1, [i]));
        Assert.Equal([0, 1, 2], r.GetFullHistory().Select(e => e.Payload![0]));
        Assert.Equal(3, r.GetMessageSum().Single().Count);
    }

    // one message, or all in the same millisecond, played in a loop: the player called itself until the whole program died
    [Fact]
    public async Task AShortRecordingInALoopDoesNotKillTheProgram()
    {
        var p = new SimPlayback(NullLogger<SimPlayback>.Instance) { Loop = true };
        await p.LoadFile(Put("one.csv", Head, "2027-01-02 05:00:00.000,Rx,0x500,1,01"));
        var n = 0;
        p.MessageReady += (_, _) => { if (++n > 20000) throw new InvalidOperationException("no pause between the rounds"); };
        var play = Task.Run(() => p.Play());
        Assert.True(await Task.WhenAny(play, Task.Delay(2000)) == play, "Play does not come back");
        await Task.Delay(300);
        Assert.InRange(n, 2, 400);
        Assert.Equal(PlaybackState.Playing, p.State);
        await p.Reset();
    }

    [Theory]
    [InlineData("2027-01-02 05:00:01.000,Rx,0x500,200,01")]   // a CAN message holds 8 bytes at most
    [InlineData("2027-01-02 05:00:01.000,Rx,0xFFFFFFFF,1,01")]
    [InlineData("rubbish,Rx,0x500,1,01")]
    public async Task ABadLineIsSaidWithItsNumber(string bad)
    {
        var p = new SimPlayback(NullLogger<SimPlayback>.Instance);
        var (ok, note) = await p.LoadFile(Put("bad.csv", Head, "2027-01-02 05:00:00.000,Rx,0x500,1,01", bad, "2027-01-02 05:00:02.000,Rx,0x500,1,01"));
        Assert.True(ok);
        Assert.Contains("line 3", note);
        Assert.Equal(1, p.TotalMessages);
    }

    // a 29-bit message number is written as number + 2^31: it did not fit, and its values went to the message before it
    [Fact]
    public void ALongMessageNumberDoesNotLandOnTheMessageBefore()
    {
        var s = DbcParser.ParseFile(Put("x.dbc", "BO_ 256 Engine: 8 ECU", " SG_ Rpm : 0|16@1+ (1,0) [0|0] \"\" X",
            "BO_ 2566844926 Long: 8 ECU", " SG_ Torque : 0|16@1+ (1,0) [0|0] \"\" X", "BO_ 512 Brake: 8 ECU", " SG_ Bar : 0|16@1+ (1,0) [0|0] \"\" X"));
        Assert.Equal([("Rpm", 256), ("Bar", 512)], s.Select(x => (x.Name, x.Id)));
    }

    [Theory]
    [InlineData("0|0@1+")]
    [InlineData("0|65@1+")]
    [InlineData("200|8@0+")]
    [InlineData("-3|8@1+")]
    public void AValueThatCannotBeInTheMessageIsLeftOut(string where)
    {
        var s = DbcParser.ParseFile(Put("y.dbc", "BO_ 256 Engine: 8 ECU", $" SG_ Bad : {where} (1,0) [0|0] \"\" X", " SG_ Good : 8|8@1+ (1,0) [0|0] \"\" X"));
        Assert.Equal(["Good"], s.Select(x => x.Name));
    }

    // a message shorter than the file says (many ECUs): the value reads what is there; the others on the message still come in
    [Theory]
    [InlineData(ByteOrder.BigEndian, 39)]
    [InlineData(ByteOrder.LittleEndian, 32)]
    public void AShortMessageStillGivesItsOtherValues(ByteOrder order, int start)
    {
        var d = new DbcDevice("ECU", 1);
        d.SetLogger(NullLogger<DbcDevice>.Instance);
        d.DbcSignals.Add(new DbcSignal { Name = "Far", Id = 256, StartBit = start, Length = 8, ByteOrder = order, Factor = 1 });
        d.DbcSignals.Add(new DbcSignal { Name = "Near", Id = 256, StartBit = 0, Length = 8, ByteOrder = ByteOrder.LittleEndian, Factor = 1 });
        var q = new ConcurrentDictionary<(int, int, int), DeviceCanFrame>();
        d.Read(256, [42, 0], ref q!, []);
        Assert.Equal(42, d.DbcSignals[1].Value);
        Assert.True(d.UpdateIsConnected());
    }

    [Fact]
    public void ASigned64BitValueKeepsItsSign() =>
        Assert.Equal(-2, DbcSignalCodec.ExtractSignal([0xFE, 255, 255, 255, 255, 255, 255, 255], 0, 64, ByteOrder.LittleEndian, true));
}
