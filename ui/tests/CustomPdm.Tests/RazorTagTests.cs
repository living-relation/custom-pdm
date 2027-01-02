using System.Text.RegularExpressions;
using Xunit;

namespace CustomPdm.Tests;

// A Razor comment written between the settings of a tag goes to the browser as a setting with the comment as its name: the browser
// refuses it and the whole page dies ("An unhandled error has occurred"). bUnit does not notice. The page of every single board did that.
public class RazorTagTests
{
    // Anything the first picture of the page waits for comes from the PC itself (in a garage there may be no internet): a style sheet from
    // outside loads beside the page (media="print" until it is there), a script from outside is not used.
    [Fact]
    public void ThePageDoesNotWaitForTheInternet()
    {
        var text = string.Join("\n", Files().Select(File.ReadAllText));
        var links = Regex.Matches(text, """<link\b[^>]*https?://[^>]*>""").Select(m => m.Value).ToList();
        Assert.NotEmpty(links);
        Assert.All(links, l => Assert.Contains("media=\"print\"", l));
        Assert.DoesNotMatch("""<script\b[^>]*src="https?://""", text);
    }

    // The box "Rejoin failed... trying again" is white; with the white letters of the dark page in it, it stood there empty
    [Fact]
    public void TheLostConnectionBoxCanBeRead()
    {
        var css = Path.Combine(Path.GetDirectoryName(Files().Single(f => Path.GetFileName(f) == "App.razor"))!, "..", "wwwroot", "app.css");
        Assert.Matches(@"#components-reconnect-modal\s*\{[^}]*color:\s*#[0-3]", File.ReadAllText(css));
    }

    private static List<string> Files()
    {
        var dir = new DirectoryInfo(AppContext.BaseDirectory);
        while (dir != null && !Directory.Exists(Path.Combine(dir.FullName, "dingoConfig", "web", "Components"))) dir = dir.Parent;
        Assert.NotNull(dir);
        return Directory.GetFiles(Path.Combine(dir!.FullName, "dingoConfig", "web"), "*.razor", SearchOption.AllDirectories)
            .Where(f => !f.Contains($"{Path.DirectorySeparatorChar}obj{Path.DirectorySeparatorChar}")).ToList();
    }

    [Fact]
    public void NoCommentSitsInsideATag()
    {
        var files = Files();
        Assert.True(files.Count > 30);
        // <Tag, then settings (name, or name="value"), then a comment before the closing >
        var inTag = new Regex("""<[A-Za-z][\w.]*(?:\s+[@\w:.-]+(?:\s*=\s*(?:"[^"]*(?:"[^"<>]*"[^"]*)*"|'[^']*'|[^\s"'>]+))?)*\s*@\*""");
        var bad = files.SelectMany(f => inTag.Matches(File.ReadAllText(f)).Select(m => $"{Path.GetFileName(f)}: ...{m.Value[^Math.Min(80, m.Length)..]}")).ToList();
        Assert.True(bad.Count == 0, string.Join("\n", bad));
    }
}
