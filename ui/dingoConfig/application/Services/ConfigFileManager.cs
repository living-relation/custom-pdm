using System.Text.Json;
using application.Models;
using domain.Devices;
using domain.Devices.Generic;
using domain.Devices.Keypad.BlinkMarine;
using domain.Devices.Keypad.Grayhill;
using domain.Interfaces;
using Microsoft.Extensions.Logging;

namespace application.Services;

public class ConfigFileManager(ILogger<ConfigFileManager> logger, FwDeviceDefManager fwDeviceDefManager)
{
    private readonly JsonSerializerOptions _options = new() { WriteIndented = true, PropertyNameCaseInsensitive = true};

    private string _workingDirectory = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments),
        "dingoConfig");

    public event Action? OnStateChanged;

    public string WorkingDirectory
    {
        get => _workingDirectory;
        set
        {
            if (_workingDirectory != value)
            {
                _workingDirectory = value;
                EnsureWorkingDirectoryExists();
                OnStateChanged?.Invoke();
            }
        }
    }

    /// <summary>
    /// Full path of the currently open/saved file. Used as the target for re-saves.
    /// </summary>
    public string? CurrentFilePath
    {
        get;
        private set
        {
            if (field != value)
            {
                field = value;
                OnStateChanged?.Invoke();
            }
        }
    }

    /// <summary>
    /// File name (no directory) of the current file, for display purposes.
    /// </summary>
    public string? CurrentFileName =>
        string.IsNullOrEmpty(CurrentFilePath) ? null : Path.GetFileName(CurrentFilePath);

    private void EnsureWorkingDirectoryExists()
    {
        if (Directory.Exists(_workingDirectory)) return;
        try
        {
            Directory.CreateDirectory(_workingDirectory);
            logger.LogInformation($"Created working directory: {_workingDirectory}");
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException)
        {
            // custom-pdm: a folder on a USB stick that is out stopped every page and the Open window
            logger.LogWarning(e, $"Working directory not there: {_workingDirectory}");
        }
    }

    public List<FileInfo> ListFilesWithExtension(string extension)
    {
        EnsureWorkingDirectoryExists();
        var directory = new DirectoryInfo(_workingDirectory);
        if (!directory.Exists) return []; // custom-pdm
        return directory.GetFiles(extension)
            .OrderByDescending(f => f.LastWriteTime)
            .ToList();
    }

    public bool FileExists(string fileName)
    {
        var fullPath = GetFullPath(fileName);
        return File.Exists(fullPath);
    }

    public void NewFile()
    {
        CurrentFilePath = null;
        logger.LogInformation("New file started");
    }

    /// <summary>
    /// Save devices to file, preserving all properties by grouping by concrete type
    /// </summary>
    public async Task SaveDevices(List<IDevice> devices, string? fileName = null)
    {
        var targetFileName = fileName ?? CurrentFilePath;

        if (string.IsNullOrWhiteSpace(targetFileName))
        {
            throw new InvalidOperationException("No filename specified");
        }

        var fullPath = GetFullPath(targetFileName);

        try
        {
            var directory = Path.GetDirectoryName(fullPath);
            if (!string.IsNullOrEmpty(directory))
                Directory.CreateDirectory(directory);

            domain.CustomPdm.PdmProjectFile.MarkForSave(devices); // custom-pdm: which boards hold a complete set (writable when loaded)
            var config = new ConfigFile()
            {
                Devices = devices.OfType<FwDevice>().ToList(),
                DbcDevices = devices.Where(d => d.GetType() == typeof(DbcDevice)).Cast<DbcDevice>().ToList(),
                BlinkMarineKeypads = devices.OfType<BlinkMarineKeypadDevice>().ToList(),
                GrayhillKeypads = devices.OfType<GrayhillKeypadDevice>().ToList()
            };

            var jsonString = JsonSerializer.Serialize(config, _options);
            await WriteWhole(fullPath, jsonString); // custom-pdm: was File.WriteAllTextAsync (a save that was cut off left half a file)

            CurrentFilePath = fullPath;

            logger.LogInformation($"Saved {devices.Count} devices to {targetFileName}");
        }
        catch (Exception ex)
        {
            logger.LogError(ex, $"Error saving devices to {targetFileName}");
            throw;
        }
    }

    /// <summary>
    /// Load devices from file, returning all devices as a single list
    /// </summary>
    public async Task<List<IDevice>?> LoadDevices(string fileName)
    {
        var fullPath = GetFullPath(fileName);

        if (!File.Exists(fullPath))
        {
            logger.LogError($"File not found: {fullPath}");
            return null;
        }

        try
        {
            var jsonString = await File.ReadAllTextAsync(fullPath);
            var config = JsonSerializer.Deserialize<ConfigFile>(jsonString, _options);

            if (config == null)
            {
                return null;
            }

            foreach (var device in config.Devices)
            {
                var def = fwDeviceDefManager.GetByDeviceType(device.DeviceTypeId) ?? FwDeviceDefManager.DefaultFwDevice;
                var deviceSigsConfig = fwDeviceDefManager.GetDeviceCyclicSigsConfig(def.DeviceType);
                device.ApplyDefinition(def, deviceSigsConfig);
                if (domain.CustomPdm.PdmFileCheck.Problem(device) is { } problem) // custom-pdm
                    throw new InvalidDataException(Damaged(problem));
            }

            var allDevices = new List<IDevice>();
            allDevices.AddRange(config.Devices);
            allDevices.AddRange(config.DbcDevices);
            allDevices.AddRange(config.BlinkMarineKeypads);
            allDevices.AddRange(config.GrayhillKeypads);
            domain.CustomPdm.PdmProjectFile.MarkLoaded(allDevices); // custom-pdm: boards saved with a complete set are writable
            // custom-pdm: was set before the file was checked, so Save could go over a file that never opened; the same for a file
            // without devices: it is not opened, the project on the screen stays
            if (allDevices.Count > 0) CurrentFilePath = fullPath;

            logger.LogInformation($"Loaded {allDevices.Count} devices from {fileName}");
            return allDevices;
        }
        catch (Exception ex)
        {
            logger.LogError(ex, $"Error loading devices from {fileName}");
            // custom-pdm: a part that is empty or missing gave "Object reference not set ..." on the screen
            if (ex is JsonException or NullReferenceException or ArgumentException)
                throw new InvalidDataException(Damaged(ex is JsonException { Path: { } at } ? $"it cannot be read at {at}" : "a part of it is missing"), ex);
            throw;
        }
    }

    private static string Damaged(string why) =>
        $"This project file is damaged: {why}. It was not opened; the project on the screen is unchanged.";

    // custom-pdm: written beside the old file first, then put in its place. A crash or a full disk keeps the old file.
    private async Task WriteWhole(string fullPath, string text)
    {
        var fresh = fullPath + ".new";
        try
        {
            await WriteText(fresh, text);
            File.Move(fresh, fullPath, overwrite: true);
        }
        catch
        {
            try { File.Delete(fresh); } catch (IOException) { }
            throw;
        }
    }

    protected virtual async Task WriteText(string path, string text)
    {
        await using var file = new FileStream(path, FileMode.Create, FileAccess.Write);
        await file.WriteAsync(System.Text.Encoding.UTF8.GetBytes(text));
        file.Flush(flushToDisk: true);
    }

    private string GetFullPath(string fileName)
    {
        // Ensure .json extension
        if (!fileName.EndsWith(".json", StringComparison.OrdinalIgnoreCase))
        {
            fileName += ".json";
        }

        // If already a full path, return it
        if (Path.IsPathRooted(fileName))
        {
            return fileName;
        }

        // Otherwise, combine with working directory
        return Path.Combine(_workingDirectory, fileName);
    }
}