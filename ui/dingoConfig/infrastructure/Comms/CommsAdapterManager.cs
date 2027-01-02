using System.IO.Ports;
using domain.Enums;
using domain.Models;
using domain.Interfaces;
using infrastructure.Adapters;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace infrastructure.Comms;

public class CommsAdapterManager(IServiceProvider serviceProvider, ILogger<CommsAdapterManager> logger) : ICommsAdapterManager
{
    private ICommsAdapter? _activeAdapter;
    private ICommsAdapter? _gone; // custom-pdm: the last one that was unplugged
    
    public ICommsAdapter?  ActiveAdapter => _activeAdapter;

    private string? _activePort;
    private CanBitRate _activeBitRate;

    public bool IsConnected => _activeAdapter?.IsConnected ?? false;

    public event EventHandler<CanFrameEventArgs>? DataReceived;
    public event EventHandler? Connected;
    public event EventHandler? Disconnected;
    

    public (string[] adapters, string[] ports) GetAvailable()
    {
        var serialPorts = SerialPort.GetPortNames();

        // Discover CAN interfaces (Linux only)
        string[] canIfaces = [];
        try
        {
            canIfaces = Directory.GetDirectories("/sys/class/net")
                .Select(Path.GetFileName)
                .Where(n => n != null && (n.StartsWith("can") || n.StartsWith("vcan")))
                .ToArray()!;
        }
        catch
        {
            // Windows: ignore
        }

        // Adapter list with platform guard
        var adapters = new List<string> { "USB", "SLCAN", "SLCAN TCP", "PCAN", "Sim" };

        if (OperatingSystem.IsWindows())
            adapters.Add("Kvaser");

        #if LINUX
        adapters.Add("SocketCAN");
        #endif

        return (
            adapters: adapters.ToArray(),
            ports: serialPorts.Concat(canIfaces).ToArray()
        );
    }        

    public (bool isConnected, string? activeAdapter, string? activePort, CanBitRate activeBitRate) GetStatus()
    {
        return (
            isConnected: IsConnected,
            activeAdapter: ActiveAdapter?.Name,
            activePort: _activePort,
            activeBitRate: _activeBitRate
        );
    }

    public ICommsAdapter ToAdapter(string adapterName)
    {
        return adapterName switch
        {
            "USB" => serviceProvider.GetRequiredService<UsbAdapter>(),
            "SLCAN" => serviceProvider.GetRequiredService<SlcanAdapter>(),
            "SLCAN TCP" => serviceProvider.GetRequiredService<SlcanTcpAdapter>(),
            "Kvaser" => serviceProvider.GetRequiredService<KvaserAdapter>(),
            #if LINUX
            "SocketCAN" => serviceProvider.GetRequiredService<SocketCanAdapter>(),
            #endif
            "PCAN" => serviceProvider.GetRequiredService<PcanAdapter>(),
            "Sim" => serviceProvider.GetRequiredService<SimAdapter>(),
            _ => throw new ArgumentException($"Unknown adapter type: {adapterName}")
        };
    }
    
    // custom-pdm: one connect at a time (two windows, or the tool connecting by itself): the second started the first one's adapter
    private readonly SemaphoreSlim _connecting = new(1, 1);

    public async Task<bool> ConnectAsync(ICommsAdapter commsAdapter, string port, CanBitRate bitRate, CancellationToken ct = default)
    {
        await _connecting.WaitAsync(ct);
        try { return await ConnectOneAsync(commsAdapter, port, bitRate, ct); }
        finally { _connecting.Release(); }
    }

    private async Task<bool> ConnectOneAsync(ICommsAdapter commsAdapter, string port, CanBitRate bitRate, CancellationToken ct)
    {
        // Stop the previous adapter whatever its link state. One that has gone quiet
        // still holds its port, read loop and event handlers.
        if (_activeAdapter != null)
        {
            await DisconnectAsync();
        }
        
        _gone = null;
        _activeAdapter = commsAdapter;
        _activePort = port;
        _activeBitRate = bitRate;

        OnConnect(commsAdapter);

        commsAdapter.DataReceived += OnDataReceived;
        commsAdapter.Disconnected += OnDisconnected;

        // custom-pdm: whatever goes wrong, close it again. It kept its port ("access denied" at the next try), and an adapter without
        // its driver was shown as connected. Disconnect pressed meanwhile: _activeAdapter is no longer this one
        var step = "initialize";
        try
        {
            if (await commsAdapter.InitAsync(port, bitRate, ct) && _activeAdapter == commsAdapter)
            {
                step = "start";
                if (await commsAdapter.StartAsync(ct) && _activeAdapter == commsAdapter)
                {
                    logger.LogInformation($"Adapter connected: {commsAdapter.Name}");
                    return true;
                }
            }
        }
        catch
        {
            await Close(commsAdapter);
            throw;
        }

        await Close(commsAdapter);
        logger.LogError("Failed to {Step} comms adapter", step);
        return false;
    }

    private async Task Close(ICommsAdapter adapter)
    {
        adapter.DataReceived -= OnDataReceived;
        adapter.Disconnected -= OnDisconnected;
        if (_activeAdapter == adapter) _activeAdapter = null;
        try { await adapter.StopAsync(); } catch (Exception ex) { logger.LogDebug(ex, "Closing {Adapter}", adapter.Name); }
    }

    // custom-pdm (uifix2): called just before the adapter goes (PdmOutputTestService.StopNow ends a running output test)
    public Action? BeforeDisconnect { get; set; }

    public async Task<bool> DisconnectAsync()
    {
        if (_activeAdapter == null) return await Task.FromResult(false);
        try { BeforeDisconnect?.Invoke(); } catch (Exception ex) { logger.LogError(ex, "Before disconnect"); } // custom-pdm (uifix2)

        // Null immediately so IsConnected returns false
        if (Interlocked.Exchange(ref _activeAdapter, null) is not { } adapter) return false; // custom-pdm: gone meanwhile

        adapter.DataReceived -= OnDataReceived;
        adapter.Disconnected -= OnDisconnected;
        await adapter.StopAsync();

        logger.LogInformation("Adapter disconnected: {AdapterName}", adapter.Name);

        return await Task.FromResult(true);
    }

    private void OnDataReceived(object sender, CanFrameEventArgs e)
    {
        DataReceived?.Invoke(this, e);
    }

    private void OnConnect(object sender)
    {
        Connected?.Invoke(this, EventArgs.Empty);
    }

    private void OnDisconnected(object? sender, EventArgs e)
    {
        // custom-pdm: once for each adapter (the stop of an output test fails as well and came back here), and with its name: it said "Unknown"
        if (sender is not ICommsAdapter gone || Interlocked.Exchange(ref _gone, gone) == gone) return;
        _ = DisconnectAsync();
        logger.LogWarning("Adapter disconnected: {AdapterName}", gone.Name);
        Disconnected?.Invoke(gone, EventArgs.Empty);
    }

}
