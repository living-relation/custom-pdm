using System.Net;
using System.Net.Sockets;
using System.Text;
using domain.Enums;
using domain.Models;
using infrastructure.Adapters;
using Xunit;

namespace CustomPdm.Tests;

// Failure round 2027-01-02: bytes lost or changed on the cable between board and PC. A line with a hole in it used to
// count as a message of eight zeros: battery 0 V and every output "off" on the screen for a moment.
public class SlcanDamageTests
{
    private static async Task<List<CanFrame>> Receive(string text)
    {
        var server = new TcpListener(IPAddress.Loopback, 0);
        server.Start();
        var got = new List<CanFrame>();
        var end = new TaskCompletionSource();
        var adapter = new SlcanTcpAdapter();
        adapter.DataReceived += (_, e) => { if (e.Frame.Id == 0x7FF) end.TrySetResult(); else got.Add(e.Frame); };
        Assert.True(await adapter.InitAsync($"127.0.0.1:{((IPEndPoint)server.LocalEndpoint).Port}", CanBitRate.BitRate1000K, default));
        using var board = await server.AcceptTcpClientAsync();
        Assert.True(await adapter.StartAsync(default));
        await board.GetStream().WriteAsync(Encoding.ASCII.GetBytes(text + "t7FF10" + "0\r"));
        await end.Task.WaitAsync(TimeSpan.FromSeconds(5));
        await adapter.StopAsync();
        server.Stop();
        return got;
    }

    [Theory]
    [InlineData("t50281122334455667\r")]        // the end is missing
    [InlineData("t502811223344556677889\r")]    // one character too many
    [InlineData("t502911223344556677889900\r")] // nine bytes
    [InlineData("t50281122334455G67788\r")]     // not a number
    [InlineData("t5#281122334455667788\r")]
    [InlineData("t502811t50281122334455\r")]    // two messages run into each other
    public async Task ADamagedLineIsDroppedAndTheNextOneIsRead(string bad)
    {
        var got = await Receive(bad + "t50281122334455667788\r");
        var f = Assert.Single(got);
        Assert.Equal(0x502, f.Id);
        Assert.Equal([0x11, 0x22, 0x33, 0x44, 0x55, 0x66, 0x77, 0x88], f.Payload);
    }

    // the board's own USB port sends all 16 digits whatever the length says; some adapters add a 4-digit time stamp
    [Theory]
    [InlineData("t50241122334400000000\r")]
    [InlineData("t5024112233441234\r")]
    [InlineData("t502411223344\r")]
    public async Task AShorterMessageIsReadHoweverItIsPadded(string line)
    {
        var f = Assert.Single(await Receive(line));
        Assert.Equal((4, "11-22-33-44"), (f.Len, BitConverter.ToString(f.Payload)));
    }

    [Fact]
    public async Task AnEmptyMessageStillCounts() => Assert.Equal(8, Assert.Single(await Receive("t5020\r")).Payload.Length);
}
