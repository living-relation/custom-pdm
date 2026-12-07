using System.Diagnostics;

namespace CustomPdm.Tests;

// custom-pdm buildcheck (2026-12-07): start the sim bridge / a shell line through WSL on Windows and directly on
// Linux (CI, cloud), as SimBus does. Paths are given in the OS's own form; Windows paths become /mnt/<drive>/...
public static class SimProcess
{
    public static string BridgeFile()
    {
        var dir = new DirectoryInfo(AppContext.BaseDirectory);
        while (dir != null && !File.Exists(Path.Combine(dir.FullName, "ui", "tests", "sim_bridge.py"))) dir = dir.Parent;
        if (dir == null) throw new InvalidOperationException("repo root with ui/tests/sim_bridge.py not found");
        return Path.Combine(dir.FullName, "ui", "tests", "sim_bridge.py");
    }

    public static string ForWsl(string path) =>
        OperatingSystem.IsWindows() ? "/mnt/" + char.ToLowerInvariant(path[0]) + path[2..].Replace('\\', '/') : path;

    // python3 sim_bridge.py <args>, stdout redirected
    public static ProcessStartInfo Bridge(string args)
    {
        var p = OperatingSystem.IsWindows()
            ? new ProcessStartInfo("wsl.exe", $"-e python3 {ForWsl(BridgeFile())} {args}")
            : new ProcessStartInfo("python3", $"{BridgeFile()} {args}");
        (p.RedirectStandardOutput, p.UseShellExecute) = (true, false);
        return p;
    }

    // bash -c "<line>"
    public static ProcessStartInfo Bash(string line)
    {
        var p = OperatingSystem.IsWindows()
            ? new ProcessStartInfo("wsl.exe", $"-e bash -c \"{line}\"")
            : new ProcessStartInfo("bash", $"-c \"{line}\"");
        p.UseShellExecute = false;
        return p;
    }
}
