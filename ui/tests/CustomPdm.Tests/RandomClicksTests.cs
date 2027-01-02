using AngleSharp.Dom;
using application.Services;
using Bunit;
using domain.CustomPdm;
using domain.Interfaces;
using domain.Models;
using Microsoft.AspNetCore.Hosting;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using MudBlazor;
using MudBlazor.Services;
using web.Components.CustomPdm;
using web.Services;
using Xunit;

namespace CustomPdm.Tests;

// The whole PDM page in the hands of somebody who clicks on everything: any button, switch, list or number box, in any order, with nonsense
// typed in, questions answered either way. The page never crashes and never lets a number through that a board could not hold.
public class RandomClicksTests : BunitContext, IAsyncLifetime
{
    // No cable in: every button that needs one is off, so nothing goes to a board
    public class NoCable : System.Reflection.DispatchProxy
    {
        protected override object? Invoke(System.Reflection.MethodInfo? m, object?[]? a) => m!.Name switch
        {
            "GetAvailable" => (Array.Empty<string>(), Array.Empty<string>()),
            "GetStatus" => (false, (string?)null, (string?)null, default(domain.Enums.CanBitRate)),
            "get_IsConnected" => false,
            "DisconnectAsync" or "ConnectAsync" => Task.FromResult(false),
            _ => null,
        };
    }

    private readonly DeviceManager _devices;
    private readonly PdmOpsService _pdm;

    public RandomClicksTests()
    {
        JSInterop.Mode = JSRuntimeMode.Loose;
        Services.AddMudServices();
        (_devices, _pdm) = St185CarTests.NewApp();
        _pdm.AutoTick = false;
        var cable = System.Reflection.DispatchProxy.Create<ICommsAdapterManager, NoCable>();
        Services.AddSingleton(new SystemLogger(Path.Combine(Path.GetTempPath(), "cpdm-ui-test-logs")));
        Services.AddSingleton(_devices);
        Services.AddSingleton(_pdm);
        Services.AddSingleton(cable);
        Services.AddSingleton<PdmOutputTestService>();
        Services.AddSingleton<PdmSimService>();
        Services.AddSingleton(new ConfigFileManager(NullLogger<ConfigFileManager>.Instance, new FwDeviceDefManager()));
        Services.AddSingleton<IWebHostEnvironment>(new St185CarButtonTests.Env());
        Services.AddScoped<NotificationService>();
    }

    Task IAsyncLifetime.InitializeAsync() => Task.CompletedTask;
    Task IAsyncLifetime.DisposeAsync() => DisposeAsync().AsTask();

    // A PC that is busy for a moment: the page shows the newest state once, it does not work off every refresh it missed (a slow PC fell behind for good)
    [Fact]
    public async Task ABusyPcDoesNotPileUpRefreshes()
    {
        Render<MudPopoverProvider>();
        Assert.Null(_pdm.NewPdm());
        var page = Render<PdmPage>();
        var one = page.RenderCount;
        page.Render();
        one = page.RenderCount - one;
        var before = 0;
        await page.InvokeAsync(() => { before = page.RenderCount; Thread.Sleep(1500); });
        var after = 0;
        await page.InvokeAsync(() => after = page.RenderCount);
        Assert.True(after - before <= 2 * one, $"{after - before} drawings after the pause, one refresh is {one}");
    }

    [Theory]
    [InlineData(1)]
    [InlineData(2)]
    public void AnyClickAnywhereNeverCrashesThePage(int seed)
    {
        var steps = int.Parse(Environment.GetEnvironmentVariable("CLICKS") ?? "150");
        seed += int.Parse(Environment.GetEnvironmentVariable("CLICKSEED") ?? "0");   // more rounds by hand
        var rnd = new Random(seed);
        var pop = Render<MudPopoverProvider>();
        var dlg = Render<MudDialogProvider>();
        Assert.Null(_pdm.NewPdm());
        var page = Render<PdmPage>();
        string[] typed = ["0", "-1", "1", "7", "24", "99999", "abc", "", "12.5", "1e9", "-0.1", "300", "0x7FF", "3.4e39"];
        var log = new List<string>();
        for (var step = 0; step < steps; step++)
        {
            // an open question or list first (three times in four), as a person has to
            IRenderedComponent<Microsoft.AspNetCore.Components.IComponent>[] places = [pop, dlg, page];
            List<IElement> Things(IRenderedComponent<Microsoft.AspNetCore.Components.IComponent> c) =>
                c.FindAll("button:not([disabled]), input:not([disabled]), .mud-list-item, .mud-tab, .mud-expand-panel-header").ToList();
            var front = places.Take(2).SelectMany(Things).ToList();
            var all = front.Count > 0 && rnd.Next(4) > 0 ? front : Things(page);
            if (all.Count == 0) continue;
            var e = all[rnd.Next(all.Count)];
            var text = typed[rnd.Next(typed.Length)];
            log.Add($"{e.TagName} {e.GetAttribute("type")} id={e.Id} '{e.TextContent.Trim()}' {(e.TagName == "INPUT" ? text : "")}");
            try
            {
                if (e.TagName != "INPUT") e.Click();
                else if (e.GetAttribute("type") == "checkbox") e.Change(rnd.Next(2) == 0);
                else if (e.Closest(".mud-select") is { } s) (s.QuerySelector(".mud-input-control") ?? s).MouseDown();
                else { e.Input(text); e.Change(text); e.Blur(); }
            }
            catch (MissingEventHandlerException) { log[^1] += " (nothing there)"; }
            catch (Exception x) { Assert.Fail($"seed {seed} step {step}: {x.GetType().Name}: {x.Message}\n{string.Join("\n", log.TakeLast(12))}\n{x.StackTrace}"); }
            var bad = _pdm.BuildView().Boards.SelectMany(b => PdmParamRanges.Refused(b.Device)).ToList();
            Assert.True(bad.Count == 0, $"seed {seed} step {step}: a number no board can hold: {string.Join("; ", bad)}\n{string.Join("\n", log.TakeLast(12))}");
            if (step % 10 == 9) page.Render();
        }
        if (Environment.GetEnvironmentVariable("CLICKLOG") is { } f) File.WriteAllLines($"{f}{seed}.txt", log);
    }
}
