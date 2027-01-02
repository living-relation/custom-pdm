using System.IO;
using application.Services;
using Bunit;
using domain.Interfaces;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using MudBlazor;
using MudBlazor.Services;
using web.Components.Dialogs;
using web.Services;
using Xunit;

namespace CustomPdm.Tests;

// failure tests, 2027-01-02: three ways in which Save As or Open wrote over another saved project without a word
public class SaveAsTests : BunitContext, IAsyncLifetime
{
    private readonly string _dir = Directory.CreateTempSubdirectory("cpdm-saveas").FullName;
    private readonly ConfigFileManager _files = new(NullLogger<ConfigFileManager>.Instance, new FwDeviceDefManager());
    private IRenderedComponent<MudDialogProvider> _page = null!;
    private IDialogReference _dialog = null!;

    public async Task InitializeAsync()
    {
        JSInterop.Mode = JSRuntimeMode.Loose;
        Services.AddMudServices();
        Services.AddSingleton(_files);
        Services.AddSingleton(new UserPreferencesManager(NullLogger<UserPreferencesManager>.Instance));
        _files.WorkingDirectory = _dir;
        File.WriteAllText(Path.Combine(_dir, "car.json"), "{}");
        Services.AddSingleton(new SystemLogger(Path.Combine(Path.GetTempPath(), "cpdm-ui-test-logs")));
        Services.AddScoped<NotificationService>();
        Render<MudPopoverProvider>();
        _page = Render<MudDialogProvider>();
        await _page.InvokeAsync(async () => _dialog = await Services.GetRequiredService<IDialogService>().ShowAsync<SaveAsDialog>("Save As"));
    }

    async Task IAsyncLifetime.DisposeAsync()
    {
        await DisposeAsync();
        Directory.Delete(_dir, true);
    }

    private void Tab(string name) => _page.FindAll(".mud-tab").Single(t => t.TextContent.Contains(name)).Click();
    private void Type(string label, string text)
    {
        var box = _page.FindComponents<MudTextField<string>>().Single(f => f.Instance.Label == label);
        box.Find("input, textarea").Input(text);
    }
    private bool Warned => _page.Markup.Contains("will be overwritten");
    private string Save()
    {
        _page.FindAll("button").Single(b => b.TextContent.Trim() == "Save").Click();
        var r = _dialog.Result;
        Assert.True(r.Wait(2000), "the dialog stays open");
        var name = (string)r.Result!.Data!;
        return Path.GetFullPath(Path.Combine(_dir, name.EndsWith(".json") ? name : name + ".json"));
    }

    [Theory]
    [InlineData("Quick Save", "Filename", "car")]
    [InlineData("Browse", "Save as filename", "car")]
    [InlineData("Browse", "Save as filename", "car.json")]
    [InlineData("Custom Path", "Full path", "DIR/car")]
    [InlineData("Custom Path", "Full path", "DIR/car.json")]
    public void AFileThatIsThereIsSaidBeforeItIsWrittenOver(string tab, string label, string text)
    {
        Tab(tab);
        Type(label, text.Replace("DIR", _dir));
        Assert.True(Warned);
        Assert.Equal(Path.Combine(_dir, "car.json"), Save());
    }

    [Theory]
    [InlineData("Quick Save", "Filename", "car2")]
    [InlineData("Browse", "Save as filename", "car2")]
    [InlineData("Custom Path", "Full path", "DIR/car2")]
    public void ANewNameIsNotWarnedAbout(string tab, string label, string text)
    {
        Tab(tab);
        Type(label, text.Replace("DIR", _dir));
        Assert.False(Warned);
        Assert.Equal(Path.Combine(_dir, "car2.json"), Save());
    }

    // what counts is the tab on the screen, not a path typed on another one before
    [Fact]
    public void TheTabOnTheScreenCounts()
    {
        Tab("Custom Path");
        Type("Full path", Path.Combine(_dir, "car.json"));
        Tab("Browse");
        Type("Save as filename", "other");
        Tab("Quick Save");
        Type("Filename", "mine");
        Assert.False(Warned);
        Assert.Equal(Path.Combine(_dir, "mine.json"), Save());
    }

    // "No devices found in ..." left the project on the screen but made that file the one Save writes to
    [Fact]
    public async Task AFileWithoutDevicesDoesNotBecomeTheProjectFile()
    {
        var mine = Path.Combine(_dir, "mine.json");
        await _files.SaveDevices(new FakePdm().Mgr.GetDevices(), mine);
        Assert.Empty((await _files.LoadDevices(Path.Combine(_dir, "car.json")))!);
        Assert.Equal(mine, _files.CurrentFilePath);
    }

    // the work folder on a USB stick that is out (a file stands in for it here: no folder can be made under a file)
    [Fact]
    public void AWorkFolderThatIsGoneStopsNothing()
    {
        _files.WorkingDirectory = Path.Combine(_dir, "car.json", "stick");
        Assert.Empty(_files.ListFilesWithExtension("*.json"));
    }

    private async Task<(IRenderedComponent<MudDialogProvider> Page, IDialogReference Dialog)> Settings(string folder)
    {
        Services.GetRequiredService<UserPreferencesManager>().Preferences.WorkingDirectory = _dir;
        IDialogReference d = null!;
        await _page.InvokeAsync(async () => d = await Services.GetRequiredService<IDialogService>().ShowAsync<SettingsDialog>("Settings"));
        Type("Working Directory", folder);
        _page.FindAll("button").Single(b => b.TextContent.Trim() == "Apply").Click();
        return (_page, d);
    }

    // before: Apply closed the box, but files went on to the old folder until the page was loaded again
    [Fact]
    public async Task ANewWorkFolderCountsAtOnce()
    {
        var (_, d) = await Settings(Path.Combine(_dir, "new"));
        Assert.True(d.Result.Wait(2000));
        Assert.Equal(Path.Combine(_dir, "new"), d.Result.Result!.Data);   // what the toolbar takes as the new folder
        Assert.True(Directory.Exists(Path.Combine(_dir, "new")));
    }

    [Fact]
    public async Task AFolderNameAloneBecomesAFullPath()
    {
        var name = $"cpdm-{Guid.NewGuid():N}";
        var (_, d) = await Settings(name);
        Assert.True(d.Result.Wait(2000));
        Assert.Equal(Path.GetFullPath(name), d.Result.Result!.Data);
        Directory.Delete(name);
    }

    [Fact]
    public async Task AFolderThatCannotBeMadeIsRefused()
    {
        var (page, d) = await Settings(Path.Combine(_dir, "car.json", "x"));
        Assert.Contains("Please enter a valid directory path", page.Markup);
        Assert.False(d.Result.IsCompleted);
        Assert.Equal(_dir, Services.GetRequiredService<UserPreferencesManager>().Preferences.WorkingDirectory);
    }
}

// Linux: the page died at every start when the adapter used last had no port to offer
public class AdapterMenuTests : BunitContext, IAsyncLifetime
{
    public class NoPorts : System.Reflection.DispatchProxy
    {
        protected override object? Invoke(System.Reflection.MethodInfo? m, object?[]? a) => m!.Name switch
        {
            "GetAvailable" => (new[] { "USB", "SocketCAN", "Sim" }, Array.Empty<string>()),
            "GetStatus" => (false, (string?)null, (string?)null, domain.Enums.CanBitRate.BitRate500K),
            _ => m.ReturnType == typeof(bool) ? false : null
        };
    }

    Task IAsyncLifetime.InitializeAsync() => Task.CompletedTask;
    Task IAsyncLifetime.DisposeAsync() => DisposeAsync().AsTask();

    [Theory]
    [InlineData("Sim", "can0")]
    [InlineData("SocketCAN", "ttyACM0")]
    [InlineData("SocketCAN", "")]
    public void ThePageOpensWithoutTheAdapterUsedLast(string adapter, string port)
    {
        JSInterop.Mode = JSRuntimeMode.Loose;
        Services.AddMudServices();
        var manager = System.Reflection.DispatchProxy.Create<ICommsAdapterManager, NoPorts>();
        Services.AddSingleton(manager);
        Services.AddSingleton(new SystemLogger(Path.Combine(Path.GetTempPath(), "cpdm-ui-test-logs")));
        Services.AddScoped<NotificationService>();
        Services.AddSingleton(new SimPlayback(NullLogger<SimPlayback>.Instance));
        var prefs = new UserPreferencesManager(NullLogger<UserPreferencesManager>.Instance);
        (prefs.Preferences.SelectedAdapter, prefs.Preferences.SelectedPort) = (adapter, port);
        Services.AddSingleton(prefs);
        Render<MudPopoverProvider>();
        Assert.Contains("Adapter", Render<web.Components.Shared.AdapterToolbarControl>().Markup);
    }
}
