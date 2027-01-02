using domain.Common;
using domain.Enums;
using domain.Models;

namespace domain.CustomPdm;

// custom-pdm (2027-01-02, docs/failure-campaign-2027-01.md): a full Read All is about 2,500 messages for the three boards. The
// stock code started the whole read again when one of them was lost, so a cable that loses 1 message in 500 never got a
// read through. This class keeps the raw values of the read and asks the board only for the ones that did not come.
// It decides nothing: ParamProtocol uses the values only when their check sum equals the board's.
internal class ReadAllPatch(List<DeviceParameter> @params)
{
    private const int MaxRounds = 8;
    private const int MaxPerRound = 100;   // the board queues 256 config messages

    private readonly Dictionary<(int Index, int SubIndex), byte[]> _raw = new();
    private int _round;

    public bool Asking { get; private set; }

    private static (int, int) Key(byte[] data) => (data[2] << 8 | data[1], data[3]);
    private IEnumerable<DeviceParameter> Lost => @params.Where(p => !_raw.ContainsKey((p.Index, p.SubIndex)));

    public int Missing => Lost.Count();

    public void Reset()
    {
        _raw.Clear();
        _round = 0;
        Asking = false;
    }

    public void Add(byte[] data) => _raw[Key(data)] = data;

    // a reply to one of our questions (true), or a reply somebody else asked for (false)
    public bool Take(byte[] data)
    {
        if (!Asking || _raw.ContainsKey(Key(data)) || @params.All(p => (p.Index, p.SubIndex) != Key(data))) return false;
        Add(data);
        return true;
    }

    // Asks for the lost values. False: nothing is lost, or so much that a new Read All is the better way.
    public bool Ask(int baseId, int txId, List<DeviceCanFrame> outgoing)
    {
        var lost = Lost.ToList();
        if (lost.Count == 0 || lost.Count > @params.Count / 4 || _round >= MaxRounds) return false;
        _round++;
        Asking = true;
        outgoing.AddRange(lost.Take(MaxPerRound).Select(p => new DeviceCanFrame
        {
            DeviceBaseId = baseId,
            SendOnly = true,
            Frame = new CanFrame(Id: txId, Len: 8, Payload:
                [Convert.ToByte(MessageCommand.Read), (byte)p.Index, (byte)(p.Index >> 8), (byte)p.SubIndex, 0, 0, 0, 0]),
            Name = p.Name
        }));
        return true;
    }

    // what came, in the board's own order
    public IEnumerable<(DeviceParameter Param, byte[] Raw)> Values() =>
        @params.Where(p => _raw.ContainsKey((p.Index, p.SubIndex))).Select(p => (p, _raw[(p.Index, p.SubIndex)]));
}
