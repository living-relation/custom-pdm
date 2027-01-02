"""The board's own USB port: the text lines between it and the PC (SLCAN, LAWICEL: t + 3-digit ID + length + data, T + 8-digit ID for 29-bit
messages). The boards in the other tests get whole frames instead, so the text code itself (comms/usb.cpp, the two threads and Parse) is
compiled here from the real source with a small stand-in for the USB driver, with the address and undefined-behaviour checks on.
python3 s9_usb_line.py [out folder]   (about 5 s)"""
import os, random, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); FW = os.path.dirname(HERE); OUT = sys.argv[1] if len(sys.argv) > 1 else '/tmp/s9'; os.makedirs(OUT, exist_ok=True)
src = open(f'{FW}/comms/usb.cpp').read(); part = src[src.index('static THD_WORKING_AREA(waUsbTxThread'):src.index('msg_t InitUsb()')]
STUB = r'''
#include <cstdio>
#include <string>
#include <vector>
#include <stdexcept>
#include "can_frame.h"
#include "port.h"
#include "device_config.h"
#include "config.h"
#include "mailbox.h"
#include "param_protocol.h"
struct Sdu { int state; } SDU1{1}; struct Usb {} USBD1; struct End {};
#define SDU_READY 1
#define USB_ACTIVE 1
#undef TIME_MS2I
#define TIME_MS2I(x) (x)
DeviceConfig stConfig; std::string in; size_t at; std::vector<CANTxFrame> out; size_t outAt; std::string line;
int usbGetDriverStateI(Usb *) { return 1; }
void chRegSetThreadName(const char *) {}
void chThdSleepMilliseconds(uint32_t) {}
size_t chnReadTimeout(Sdu *, uint8_t *b, size_t, int) { if (at >= in.size()) throw End(); *b = in[at++]; return 1; }
size_t chnWriteTimeout(Sdu *, const uint8_t *b, size_t n, int) { line.append((const char *)b, n); return n; }
msg_t FetchTxUsbFrame(CANTxFrame *f, sysinterval_t) { if (outAt >= out.size()) throw End(); *f = out[outAt++]; return MSG_OK; }
void show(const char *what, uint32_t id, int ext, int dlc, const uint8_t *d) { printf("%s %x %d %d ", what, id, ext, dlc); for (int i = 0; i < dlc; i++) printf("%02x", d[i]); printf("\n"); }
bool RouteParamFrame(CANRxFrame *f) { if (CanIsExt(*f) || CanId(*f) != 0x501) return false; show("rx", CanId(*f), CanIsExt(*f), f->DLC, f->data8); return true; }
msg_t PostRxFrame(CANRxFrame *f, uint8_t) { show("rx", CanId(*f), CanIsExt(*f), f->DLC, f->data8); return MSG_OK; }
msg_t PostTxFrame(CANTxFrame *f, uint8_t) { show("can", CanId(*f), CanIsExt(*f), f->DLC, f->data8); return MSG_OK; }
'''
MAIN = r'''
int main(int argc, char **argv) {
    stConfig.stDevice.nBaseId = 0x500; stConfig.stDevice.bConnectUsbToCan = argv[1][0] == 'p'; int c;
    if (argv[1][0] != 't') { while ((c = getchar()) != EOF) in += (char)c; try { UsbRxThread(nullptr); } catch (End) {} return 0; }
    unsigned id, ext, dlc; char h[17];
    while (scanf("%x %u %u %16s", &id, &ext, &dlc, h) == 4) { CANTxFrame f{}; CanSetId(f, id, ext); f.DLC = dlc; for (int i = 0; i < 8; i++) { unsigned v; sscanf(h + 2 * i, "%2x", &v); f.data8[i] = v; } out.push_back(f); }
    try { UsbTxThread(nullptr); } catch (End) {} fwrite(line.data(), 1, line.size(), stdout); }
'''
open(f'{OUT}/s9.cpp', 'w').write(STUB + part + MAIN)
inc = ' '.join(f'-I{FW}/{d}' for d in ('sim/include', 'boards/custompdm_a', '.', 'core', 'comms', 'functions', 'functions/wiper', 'functions/keypad', 'functions/keypad/blink', 'functions/keypad/grayhill', 'utils', 'hardware'))
subprocess.run(f'g++ -DPDM_UNIT=1 -std=c++20 -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -w {inc} {OUT}/s9.cpp -o {OUT}/s9', shell=True, check=True)
res = []
def check(name, ok, detail=''): res.append(ok); print('PASS' if ok else 'FAIL', name, ('' if ok else f': {detail}'))
def run(mode, data): p = subprocess.run([f'{OUT}/s9', mode], input=data if isinstance(data, bytes) else data.encode(), capture_output=True); return p.returncode, p.stdout.decode('latin1'), p.stderr.decode('latin1')[-400:]
rnd = random.Random(9); H = '0123456789ABCDEF'
def text(id_, ext, d): return (f'T{id_:08X}' if ext else f't{id_:03X}') + str(len(d)) + d.hex().upper() + '\r'
def frame(ext=None): e = rnd.randrange(2) if ext is None else ext; return rnd.choice([0x501, 0x502, rnd.randrange(0x800)]) if not e else rnd.choice([0x501, 0x18DAF502, rnd.randrange(1 << 29)]), e, rnd.randbytes(rnd.randrange(9))

fr = [frame() for _ in range(3000)]; rc, got, err = run('t', '\n'.join(f'{i:x} {e} {len(d)} {(d + b"xxxxxxxx")[:8].hex()}' for i, e, d in fr)); want = [text(*f) for f in fr]; lines = re.findall(r'[^\r]*\r', got)
bad = [(w, g) for w, g in zip(want, lines) if w != g]
check(f'board to PC: {len(fr)} messages, each one line, a 29-bit number in full (never looking like an 11-bit one), only the bytes it has', rc == 0 and len(lines) == len(want) and not bad, (len(bad), bad[:2], err))
fr = [frame(0) for _ in range(3000)]; rc, got, err = run('r', ''.join(text(*f) if rnd.randrange(2) else text(*f).replace('t', '#').lower().replace('#', 't') for f in fr))
check('PC to board: every whole line is read right, capitals or not', rc == 0 and got.split('\n')[:-1] == [f'rx {i:x} 0 {len(d)} {d.hex()}' for i, e, d in fr], (got[:200], err))
lines = []
for _ in range(3000):
    i, e, d = frame(0); s = text(i, 0, d)[:-1]; k = rnd.randrange(1, len(s)); how = rnd.randrange(4)
    s = s[:k] + s[k + 1:] if how == 0 else s[:k] + rnd.choice('?;:/xz ~') + s[k + 1:] if how == 1 else s[:k] if how == 2 else s + rnd.choice(H)
    ok = re.fullmatch(r't([0-9A-F]{3})([0-8])((?:[0-9A-F]{2})*)', s); lines.append((s, bool(ok and len(ok[3]) == 2 * int(ok[2]))))
rc, got, err = run('r', ''.join(s + '\r' for s, _ in lines)); n = sum(ok for _, ok in lines)
check(f'PC to board: {len(lines) - n} damaged lines (a character lost, wrong or too many, cut off) are ignored, never run as another setting', rc == 0 and got.count('\n') == n, (got.count('\n'), n, err))
rc, got, err = run('p', ''.join(text(*f) for f in [(0x501, 0, b'\1' * 8), (0x500, 0, b'\2' * 8), (0x541, 0, b'\3' * 8), (0x100, 0, b'')]))
check('USB passed on to CAN: other boards\' settings messages go on, this board\'s own do not', rc == 0 and [x for x in got.split('\n') if x.startswith('can')] == ['can 541 0 8 ' + '03' * 8, 'can 100 0 0 '], (got, err))
junk = b''.join(rnd.choice([rnd.randbytes(rnd.randrange(90)), b't' * rnd.randrange(80), b't5018' + rnd.randbytes(16) + b'\r', b'\r\r', text(*frame()).encode()]) for _ in range(20000)); rc, got, err = run('r', junk)
check(f'PC to board: {len(junk) // 1000} kB of rubbish: no crash, nothing written outside its buffer', rc == 0, err)
print(f'{sum(res)} of {len(res)} PASS'); sys.exit(0 if all(res) else 1)
