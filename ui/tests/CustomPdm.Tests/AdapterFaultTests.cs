using domain.Enums;
using domain.Interfaces;
using domain.Models;
using infrastructure.Adapters;
using infrastructure.Comms;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using Peak.Can.Basic;
using Xunit;
using MessageType = Peak.Can.Basic.MessageType;

namespace CustomPdm.Tests;

/// <summary>A CAN adapter that cannot start, has no driver, is taken away half way, or hears messages that are not the PDM's.</summary>
public class AdapterFaultTests
{
    private readonly CommsAdapterManager _manager = new(new ServiceCollection().BuildServiceProvider(), NullLogger<CommsAdapterManager>.Instance);

    private sealed class Fake : ICommsAdapter
    {
        public Func<Task<bool>> Init = () => Task.FromResult(true), Start = () => Task.FromResult(true);
        public int Started, Stopped;
        public bool Open;
        public string Name => "Fake";
        public TimeSpan RxTimeDelta => TimeSpan.Zero;
        public bool IsConnected => true;
        public event DataReceivedHandler? DataReceived;
        public event EventHandler? Disconnected;
        public async Task<bool> InitAsync(string port, CanBitRate bitRate, CancellationToken ct) { var ok = await Init(); Open = true; return ok; }
        public Task<bool> StartAsync(CancellationToken ct) { Started++; return Start(); }
        public Task<bool> StopAsync() { Stopped++; Open = false; return Task.FromResult(true); }
        public Task<bool> WriteAsync(CanFrame frame, CancellationToken ct) => Task.FromResult(true);
        public Task<bool> WriteBatchAsync(IReadOnlyList<CanFrame> frames, CancellationToken ct) => Task.FromResult(true);
        public void Hear() => DataReceived?.Invoke(this, new CanFrameEventArgs(new CanFrame(1, 1, [0])));
        public void Unplug() => Disconnected?.Invoke(this, EventArgs.Empty);
    }

    private Task<bool> Connect(ICommsAdapter a) => _manager.ConnectAsync(a, "", CanBitRate.BitRate1000K);

    // the port stayed open: the next try said "access denied" until the program was started again
    [Fact]
    public async Task AnAdapterThatDoesNotStartIsClosedAgain()
    {
        var a = new Fake { Start = () => Task.FromResult(false) };
        Assert.False(await Connect(a));
        Assert.Equal(1, a.Stopped);
        Assert.False(_manager.IsConnected);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task AnAdapterThatFailsWithAnErrorIsNotShownAsConnected(bool init)
    {
        Func<Task<bool>> bad = () => throw new DllNotFoundException("PCANBasic");
        var a = init ? new Fake { Init = bad } : new Fake { Start = bad };
        try { Assert.False(await Connect(a)); } catch (DllNotFoundException) { }
        Assert.False(_manager.IsConnected);
        Assert.Equal(1, a.Stopped);
        var heard = 0;
        _manager.DataReceived += (_, _) => heard++;
        a.Hear();
        Assert.Equal(0, heard);
    }

    // this computer has no PCAN driver: the real adapter
    [Fact]
    public async Task WithoutThePcanDriverTheToolSaysNotConnected()
    {
        try { Assert.False(await Connect(new PcanAdapter())); } catch (Exception e) when (e is DllNotFoundException or TypeInitializationException) { }
        Assert.False(_manager.IsConnected);
    }

    // two windows press Connect, or Connect is pressed while the tool connects by itself
    [Fact]
    public async Task TwoConnectsAtOnceLeaveOneAdapterOpen()
    {
        var gate = new TaskCompletionSource<bool>();
        Fake a = new() { Init = () => gate.Task }, b = new();
        var first = Connect(a);
        var second = Connect(b);
        gate.SetResult(true);
        await Task.WhenAll(first, second);
        Assert.True(a.Open ^ b.Open);
        Assert.Same(_manager.ActiveAdapter, a.Open ? a : b);
        Assert.Equal(1, ((Fake)_manager.ActiveAdapter!).Started);
    }

    // Disconnect pressed while a slow connect is still busy
    [Fact]
    public async Task DisconnectDuringASlowConnectLeavesNothingOpen()
    {
        var gate = new TaskCompletionSource<bool>();
        var a = new Fake { Init = () => gate.Task };
        var connect = Connect(a);
        var off = _manager.DisconnectAsync();
        gate.SetResult(true);
        try { await connect; } catch (NullReferenceException) { }
        await off;
        Assert.False(_manager.IsConnected);
        Assert.False(a.Open);
    }

    [Fact]
    public async Task AnUnpluggedAdapterIsClosedAndSaidOnce()
    {
        var a = new Fake();
        var said = 0;
        _manager.Disconnected += (_, _) => said++;
        Assert.True(await Connect(a));
        a.Unplug();
        a.Unplug();
        Assert.Equal(1, said);
        Assert.False(a.Open);
        Assert.False(_manager.IsConnected);
    }

    // the last message before it goes (the stop of an output test) fails too, and says "unplugged" again
    [Fact]
    public async Task UnpluggedDuringAnOutputTestIsSaidOnceWithItsName()
    {
        var a = new Fake();
        var said = new List<string?>();
        _manager.Disconnected += (s, _) => said.Add((s as ICommsAdapter)?.Name);
        var times = 0;
        _manager.BeforeDisconnect = () => { if (times++ < 5) a.Unplug(); };
        Assert.True(await Connect(a));
        a.Unplug();
        Assert.Equal(["Fake"], said);
        Assert.Equal(1, times);
        // and it can be plugged in again
        Assert.True(await Connect(a));
        a.Unplug();
        Assert.Equal(2, said.Count);
    }

    // a PDM sends and hears 11-bit messages only; 29-bit ones, remote requests and the adapter's own status notes are not its
    [Theory]
    [InlineData(MessageType.Standard, true)]
    [InlineData(MessageType.Extended, false)]
    [InlineData(MessageType.RemoteRequest, false)]
    [InlineData(MessageType.Status, false)]
    [InlineData(MessageType.Error, false)]
    public void OnlyElevenBitDataCountsOnPcan(MessageType type, bool counts) => Assert.Equal(counts, PcanAdapter.IsData(type));
}
