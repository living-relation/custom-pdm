using application.Models;
using domain.Models;
using System.Collections.Concurrent;

namespace application.Services;

public class CanMsgLogger(int maxHistorySize = 100000, string logDirectory = "./logs")
    : IDisposable
{
    // custom-pdm: switching it off closes the file
    public bool LogToFile
    {
        get;
        set
        {
            field = value;
            if (!value) CloseFile();
        }
    }
    // custom-pdm: why the recording stopped by itself (disk full, stick out), null = all well. Before, each received message
    // died with it: the page said that every board was offline
    public string? FileProblem { get; private set; }
    private readonly Lock _fileLock = new(); // the send and the receive thread both write
    public NumberFormat IdFormat { get; set; }
    public NumberFormat PayloadFormat { get; set; }

    // Use ConcurrentDictionary for O(1) lookups and thread safety
    private readonly ConcurrentDictionary<int, CanLogEntry> _messageSum = new();

    // Keep full history in a separate list
    private readonly List<CanLogEntry> _fullHistory = new();
    private readonly Lock _historyLock = new();

    private StreamWriter? _logWriter;

    /// <summary>
    /// Get the message summary for each unique CAN ID (for UI grid display)
    /// </summary>
    public List<CanLogEntry> GetMessageSum() => _messageSum.Values.ToList();

    /// <summary>
    /// Get full message history (for detailed log view)
    /// </summary>
    public List<CanLogEntry> GetFullHistory()
    {
        lock (_historyLock)
        {
            return [.._fullHistory];
        }
    }

    /// <summary>
    /// Get the most recent N messages from history
    /// </summary>
    public List<CanLogEntry> GetRecentHistory(int count)
    {
        lock (_historyLock)
        {
            return _fullHistory.TakeLast(count).ToList();
        }
    }

    public void Log(DataDirection dir, CanFrame msg)
    {
        var entry = new CanLogEntry
        {
            Id = msg.Id,
            Payload = msg.Payload,
            Len = msg.Len,
            Direction = dir,
            Timestamp = DateTime.UtcNow,
            Count = 1
        };

        // Update or add to message summary dictionary (O(1) operation)
        _messageSum.AddOrUpdate(
            msg.Id,
            // custom-pdm: its own copy; the entry of the history was changed with every new message
            _ => new CanLogEntry { Id = entry.Id, Payload = entry.Payload, Len = entry.Len, Direction = dir, Timestamp = entry.Timestamp, Count = 1 },
            (_, existing) => // Update existing
            {
                existing.Payload = msg.Payload;
                existing.Len = msg.Len;
                existing.Timestamp = DateTime.UtcNow;
                existing.Direction = dir;
                existing.Count++;
                return existing;
            });

        // Add to full history if tracking all messages
        lock (_historyLock)
        {
            _fullHistory.Add(entry);

            // Remove oldest if over limit
            if (_fullHistory.Count > maxHistorySize)
            {
                _fullHistory.RemoveAt(0);
            }
        }

        // Write to file if enabled
        if (LogToFile)
        {
            WriteToFile(entry);
        }
    }

    public void CreateLogFile()
    {
        if (!LogToFile) return;

        lock (_fileLock)
        {
            CloseFile();
            FileProblem = null;
            try
            {
                Directory.CreateDirectory(logDirectory);
                var name = FormattableString.Invariant($"canlog_{DateTime.Now:yyyyMMdd_HHmmss}");
                var filePath = Path.Combine(logDirectory, name + ".csv");
                for (var n = 2; File.Exists(filePath); n++) filePath = Path.Combine(logDirectory, $"{name}_{n}.csv");

                _logWriter = new StreamWriter(OpenFile(filePath));
                _logWriter.WriteLine("Timestamp,Direction,CAN ID,Length,Data");
                _logWriter.Flush();
            }
            catch (Exception e) when (e is IOException or UnauthorizedAccessException)
            {
                Stop(e);
            }
        }
    }

    protected virtual Stream OpenFile(string path) => new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.Read);

    private void Stop(Exception e)
    {
        FileProblem = $"The recording to a file has stopped: {e.Message}";
        LogToFile = false;
    }

    private void CloseFile()
    {
        lock (_fileLock)
        {
            try { _logWriter?.Dispose(); } catch (IOException) { }
            _logWriter = null;
        }
    }

    private void WriteToFile(CanLogEntry entry)
    {
        if (entry.Payload == null) return;

        //Always write ID and payload as hex to make parsing easier later
        var idStr = $"0x{entry.Id:X}";

        var dataStr = BitConverter.ToString(entry.Payload).Replace("-", " ");

        lock (_fileLock)
        {
            if (_logWriter == null) return;
            try
            {
                // custom-pdm: Invariant, or the player cannot read the time of a PC that writes 12.34.56
                _logWriter.WriteLine(FormattableString.Invariant(
                    $"{entry.Timestamp:yyyy-MM-dd HH:mm:ss.fff},{entry.Direction},{idStr},{entry.Len},{dataStr}"));
                _logWriter.Flush(); // Ensure data is written immediately
            }
            catch (IOException e)
            {
                Stop(e);
            }
        }
    }

    /// <summary>
    /// Clear all logged messages (both summary and history)
    /// </summary>
    public void Clear()
    {
        _messageSum.Clear();

        lock (_historyLock)
        {
            _fullHistory.Clear();
        }
    }

    public void Dispose() => CloseFile();
}
