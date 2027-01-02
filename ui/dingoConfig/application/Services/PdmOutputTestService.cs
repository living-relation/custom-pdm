using domain.CustomPdm;
using domain.Devices;
using domain.Enums;

namespace application.Services;

// custom-pdm uifix2 (2026-11-23), new way 2027-01-02: the /pdm Output test (domain/CustomPdm/PdmOutputTest.cs) with the
// clock of the page. The board ends the test itself; this side only shows it, stops it early and says when the board did
// not answer. A singleton with its own 10 Hz timer, so it goes on when the browser tab is closed. While a test runs,
// PdmOps refuses Read All / Write All / Burn (PdmOps.Hold). Adapter disconnect (CommsAdapterManager.BeforeDisconnect) and
// app close (ApplicationStopping) call StopNow.
public sealed class PdmOutputTestRun
{
    public required string Label { get; init; }
    public required string Role { get; init; }
    public required int Number { get; init; }
    public required FwDevice Dev { get; init; }
    public required int Index { get; init; }              // board output, 0-based
    public required DateTime Started { get; init; }
    public DateTime Until { get; set; }
    public DateTime? Ended { get; set; }
    public PdmOutputTestState State { get; set; } = PdmOutputTestState.On;
    public double LastA { get; set; }
    public double PeakA { get; set; }
    public OutState LastState { get; set; }
    public string Why { get; set; } = "";                 // why it ended
    public DateTime? SentAt { get; set; }                 // the last Stop went out
}

public sealed class PdmOutputTestService : IDisposable
{
    private readonly DeviceManager _mgr;
    private readonly PdmOpsService _pdm;
    private readonly Func<FwDevice, bool> _isConnected;
    private readonly object _lock = new();
    private Timer? _timer;

    public Func<bool> AdapterConnected { get; set; } = () => true;
    public bool AutoTick { get; set; } = true;                               // false in tests: they call Tick
    public TimeSpan Settle { get; set; } = TimeSpan.FromMilliseconds(300);   // after the end: the last status messages
    public TimeSpan Resend { get; set; } = TimeSpan.FromSeconds(1);          // no answer: Stop is sent again / the test never began
    public Action<TimeSpan> Wait { get; set; } = Thread.Sleep;              // StopNow: let the frames go out

    public PdmOutputTestRun? Active { get; private set; }   // on now, or its end not sure yet
    public PdmOutputTestRun? Last { get; private set; }

    public PdmOutputTestService(DeviceManager mgr, PdmOpsService pdm, Func<FwDevice, bool>? isConnected = null)
    {
        _mgr = mgr;
        _pdm = pdm;
        _isConnected = isConnected ?? (d => d.Connected);
        pdm.Ops.Hold = HoldReason;
    }

    // why no PDM run may start now (PdmOps.Hold), or null
    public string? HoldReason()
    {
        var r = Active;
        return r?.State switch
        {
            PdmOutputTestState.On => $"Output test running on {r.Label}: wait until it ends, or press Stop.",
            PdmOutputTestState.Stopping => $"Output test of {r.Label}: {r.Role} has not confirmed the stop yet ({r.Why}). " +
                                           "The board ends the test itself when its time is up.",
            PdmOutputTestState.Settling => $"Output test of {r.Label}: done.",
            _ => null
        };
    }

    // why this output cannot be tested now (the page shows it next to the button), or null
    public string? Check(int number, bool safetyConfirmed)
    {
        if (HoldReason() is { } hold) return hold;
        var view = _pdm.BuildView();
        var row = view.Outputs.FirstOrDefault(o => o.Number == number);
        return PdmOutputTest.Refused(view, row, AdapterConnected(), _pdm.Ops.Busy,
            row != null && _pdm.AutoReader.InSync(row.Device), _isConnected, safetyConfirmed);
    }

    public string? SafetyFunction(int number)
    {
        var view = _pdm.BuildView();
        return view.Outputs.FirstOrDefault(o => o.Number == number) is { } row ? PdmOutputTest.SafetyFunction(view, row) : null;
    }

    // Switches output `number` (PDM-wide, 1-24) on for `seconds` (0.5-10 s). Returns why it was refused, or null.
    public string? Start(int number, double seconds, bool safetyConfirmed, DateTime? now = null)
    {
        lock (_lock)
        {
            if (Check(number, safetyConfirmed) is { } why) return why;
            var t = now ?? DateTime.UtcNow;
            var row = _pdm.BuildView().Outputs.Single(o => o.Number == number);
            var run = new PdmOutputTestRun
            {
                Label = PdmFaults.OutputLabel(row), Role = row.Board, Number = number, Dev = row.Device, Index = row.BoardOutput - 1,
                Started = t,
                Until = t + TimeSpan.FromSeconds(PdmOutputTest.Seconds(seconds))
            };
            Active = run;
            Last = run;
            run.Dev.CustomPdm!.TestReply = null;
            _mgr.SendCustomPdmFrames([PdmOutputTest.Frame(run.Dev, run.Index, (int)(run.Until - t).TotalMilliseconds)]);
            if (AutoTick) _timer ??= new Timer(_ => SafeTick(), null, 100, 100);
            return null;
        }
    }

    // the Stop button
    public void Stop(DateTime? now = null)
    {
        lock (_lock)
            if (Active is { State: PdmOutputTestState.On } r) End(r, now ?? DateTime.UtcNow, "stopped");
    }

    private void SafeTick()
    {
        try { Tick(); }
        catch (Exception) { /* next tick */ }
    }

    public void Tick(DateTime? now = null)
    {
        lock (_lock)
        {
            var t = now ?? DateTime.UtcNow;
            var r = Active;
            if (r == null)
            {
                _timer?.Dispose();
                _timer = null;
                return;
            }

            if (r.State == PdmOutputTestState.On)
            {
                var o = r.Dev.Outputs[r.Index];
                (r.LastA, r.LastState) = (o.Current, o.State);
                r.PeakA = Math.Max(r.PeakA, o.Current);
                var answer = r.Dev.CustomPdm?.TestReply;
                if (!AdapterConnected()) End(r, t, "the CAN adapter went away");
                else if (!_isConnected(r.Dev)) End(r, t, $"{r.Role} went offline");
                else if (answer is { Taken: false } || (answer == null && t - r.Started >= Resend))
                    End(r, t, $"{r.Role} did not take the test: is its firmware older than this tool?");
                else if (t >= r.Until) End(r, t, "time up");
            }
            else if (r.State == PdmOutputTestState.Stopping)
            {
                // confirmed, or the time of the test is over anyway (the board counts it too; 1 s for its start and the clocks)
                if (r.Dev.CustomPdm?.TestReply != null || t >= r.Until + TimeSpan.FromSeconds(1)) (r.State, r.SentAt) = (PdmOutputTestState.Settling, t);
                else if (r.SentAt == null || t - r.SentAt >= Resend) Send(r, t);
            }
            else if (r.State == PdmOutputTestState.Settling && t - r.SentAt >= Settle)
            {
                r.State = PdmOutputTestState.Done;
                Active = null;
            }
        }
    }

    private void End(PdmOutputTestRun r, DateTime t, string why)
    {
        r.Ended = t;
        r.Why = why;
        r.State = PdmOutputTestState.Stopping;
        r.Dev.CustomPdm!.TestReply = null;   // the answer to the start is no answer to the stop
        Send(r, t);
    }

    private void Send(PdmOutputTestRun r, DateTime t)
    {
        if (!AdapterConnected()) return;
        r.Dev.CustomPdm!.TestReply = null;
        _mgr.SendCustomPdmFrames([PdmOutputTest.Frame(r.Dev, r.Index, 0)]);
        r.SentAt = t;
    }

    // Adapter disconnect / app close: Stop goes out now, while the adapter is still there
    public void StopNow(string why)
    {
        bool sent;
        lock (_lock)
        {
            if (Active is not { State: PdmOutputTestState.On or PdmOutputTestState.Stopping } r) return;
            sent = AdapterConnected();
            if (r.State == PdmOutputTestState.On) End(r, DateTime.UtcNow, why);
            else Send(r, DateTime.UtcNow);
        }

        if (sent) Wait(TimeSpan.FromMilliseconds(200));
    }

    public void Dispose()
    {
        lock (_lock)
        {
            _timer?.Dispose();
            _timer = null;
        }
    }
}
