"""S6: pushed until it fails (Dan, 2027-01-01: "Run exhaustive simulations to failure to find real board design problems").
Board A and board B, real firmware logic (host sim), with the disturbances a car really makes:

 C. the settings memory (FRAM) and its I2C bus. I2C has no error check and the chips are not reset with the MCU:
    C1 one bit read wrong at start-up        C2 the bus busy once at start-up (no error flag, ChibiOS I2Cv1)
    C3 a chip cut off in mid-byte holds the data line low after an MCU reset, for every number of bits left (1-9)
    C4 the same while running (temperature reading)   C5 +3V3 still under the FRAM's 3.0 V when it is read
    C6 settings really damaged: factory settings, as before
 M. the current measurement (ADC) stops: M1 once (overrun), M2 for good
 P. settings that must be refused: P1 NaN in every number setting (a NaN current limit never trips), P2 a pair partner
    that is not an output
 T. the output test of the PC tool: the board itself ends it, also when the PC is gone (cable out, laptop dead)
 W. the PC cable pulled while it writes all settings: the old settings stay, whatever comes next
 F. random settings, random CAN frames, random wires and shorts: no crash, no watchdog reset, no blocked thread

Ground truth: the board answers with the settings it had (read back over CAN), its FRAM image, its output pins.
usage: python3 firmware/sim/s6_failure.py <sim out dir> [--fuzz rounds] [--seed n]     (exit 1 on any FAIL)
Memory errors: build with SAN=1 (sim/build.sh), then run this file with libasan / libubsan preloaded (build.sh prints how)."""
import zlib, ctypes, random, struct, sys
import pdmsim as ps

SO = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else '/tmp/simout'
opt = lambda k, d: int(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
res = []
def check(name, ok, detail=''):
    res.append((name, bool(ok))); print(('PASS ' if ok else 'FAIL ') + name + (' : ' + str(detail) if detail != '' else ''), flush=True)

MODELS = {'A': ps.BOARD_A, 'B': ps.BOARD_B}
LIMIT = 6.5                                                 # A, OUT1: not a factory value

def configured(which):
    """FRAM image of a board with the user's own settings: OUT1 on all the time, limit 6.5 A."""
    m = MODELS[which]; bus = ps.Bus(); tool = ps.Tool(bus); b = ps.Board(m, which, SO); bus.add(tool, b); bus.run_for(1200); base = m['base'][1]
    for sub, v in ((0, 1), (1, 1), (2, ps.f32(LIMIT))): tool.write(base, 0x1000, sub, v)
    assert tool.burn(base); return b.fram()

def boot(which, fram, prepare, ms=6000):
    """Start a board on that FRAM image, prepare(board) before the firmware runs. -> what a user sees after ms."""
    m = MODELS[which]; bus = ps.Bus(); tool = ps.Tool(bus); b = ps.Board(m, which, SO, fram=fram); bus.add(tool, b); prepare(b)
    bus.run_for(ms); base = m['base'][1]; v = tool.read(base, 0x1000, 2)
    return dict(alive=v is not None, limit=None if v is None else round(struct.unpack('<f', struct.pack('<I', v))[0], 2),
                out1=b.level(m['outputs'][0][0]), kept=b.fram() == fram, resets=len(b.resets), board=b, bus=bus, tool=tool)

def good(r): return r['alive'] and r['limit'] == LIMIT and r['out1'] == 1 and r['kept']
def tell(r): return {k: r[k] for k in ('alive', 'limit', 'out1', 'kept', 'resets')}

def flip(b, n, bit): b.L.sim_fram_flip(ctypes.c_int(n), ctypes.c_uint32(bit))
def stuck(b, n): b.L.sim_i2c_stuck(ctypes.c_int(n))
def busy(b, n): b.L.sim_i2c_busy(ctypes.c_int(n))

rnd = random.Random(opt('--seed', 20270101))
for w in MODELS:
    img = configured(w)
    nbits = ps.Board(MODELS[w], w, SO).counters()['config_bytes'] * 8
    r = boot(w, img, lambda b: None); check(f'{w} C0 normal start keeps the settings', good(r), tell(r))
    bad = []
    for bit in [rnd.randrange(nbits) for _ in range(40)]:
        r = boot(w, img, lambda b: flip(b, 1, bit))
        if not good(r): bad.append((bit, tell(r)))
    check(f'{w} C1 one bit read wrong at start-up (40 places): settings kept', not bad, f'{len(bad)} of 40 lost, e.g. {bad[0]}' if bad else '40 of 40')
    r = boot(w, img, lambda b: busy(b, 1)); check(f'{w} C2 bus busy once at start-up: settings kept', good(r), tell(r))
    bad = []
    for n in range(1, 10):
        r = boot(w, img, lambda b: stuck(b, n))
        if not good(r): bad.append((n, tell(r)))
    check(f'{w} C3 a chip holds the bus after a reset, 1-9 bits left: the board starts', not bad, f'{len(bad)} of 9 dead, e.g. {bad[0]}' if bad else '9 of 9')
    r = boot(w, img, lambda b: None); b = r['board']; stuck(b, 5); r['bus'].run_for(1500); b.set_temp(61.0); r['bus'].run_for(1500)
    st = ps.Status(MODELS[w]['base'][1]); r['bus'].watch.append(st.feed); r['bus'].run_for(300)
    check(f'{w} C4 a chip holds the bus while running: temperature readings come back', st.board_temp_x10() == 610, st.board_temp_x10())
    r = boot(w, img, lambda b: b.L.sim_fram_low_until(ctypes.c_uint64(540000)))
    check(f'{w} C5 +3V3 reaches the FRAM minimum 40 ms after the first read: settings kept', good(r), tell(r))
    def dead_sensor(b): b.mcp_fail(-1); b.set_temp(25.0, 41.0)
    r = boot(w, img, dead_sensor); b = r['board']; st = ps.Status(MODELS[w]['base'][1]); r['bus'].watch.append(st.feed); r['bus'].run_for(300); cold = (good(r), st.board_temp_x10())
    b.set_temp(25.0, 110.0); r['bus'].run_for(900); hot = b.level(MODELS[w]['outputs'][0][0]); b.L.sim_i2c_busy(1); r['bus'].run_for(600); b.mcp_fail(0); r['bus'].run_for(7000); back = (b.level(MODELS[w]['outputs'][0][0]), st.board_temp_x10())
    check(f'{w} C7 dead temperature sensor at start-up: the board starts, outputs work, heat protection runs on the chip temperature; the sensor is used once it answers',
          cold[0] and abs(cold[1] - ps.die_temp_can(41.0)) <= 6 and hot == 0 and back == (1, 250), (tell(r), cold, hot, back))
    # M. the current measurement (ADC + DMA) stops: overrun after a disturbance, or a dead converter
    o1 = MODELS[w]['outputs'][0][0]
    def overload(stall):
        r = boot(w, img, lambda b: None, ms=1500); b, bus = r['board'], r['bus']; b.set_load(0, 13.8 / 4.0); bus.run_for(300); on = b.level(o1)
        msgs = []; bus.watch.append(lambda f: msgs.append(f.data[2]) if f.id == MODELS[w]['base'][1] and f.data[:2] == b'R\x10' else None)
        b.L.sim_adc_stall(ctypes.c_int(stall)); bus.run_for(50); b.set_load(0, 13.8 / 12.0); log = []
        for _ in range(60): bus.run_for(50); log.append(b.level(o1))
        r['adc_msgs'] = msgs.count(5); return on, log, r
    on, log, r = overload(0); ref = log.index(0) if 0 in log else None
    on1, log1, r1 = overload(1); got = log1.index(0) if 0 in log1 else None
    check(f'{w} M1 current measuring stops (ADC overrun): it is started again and an overload still switches off in time, one warning', on == on1 == 1 and ref is not None and got is not None and abs(got - ref) <= 1 and not r1['board'].resets and (r['adc_msgs'], r1['adc_msgs']) == (0, 1), (f'off after {ref} / {got} x 50 ms', len(r1['board'].resets)))
    on2, log2, r2 = overload(2)
    check(f'{w} M2 the ADC is dead for good: outputs off at once and they stay off', on2 == 1 and not any(log2[3:]), ''.join(map(str, log2)))
    worn = bytearray(img); worn[100] ^= 0xFF; r = boot(w, bytes(worn), lambda b: None, ms=8000)
    check(f'{w} C6 settings really damaged: factory settings, board answers', r['alive'] and r['limit'] != LIMIT and r['out1'] == 0, tell(r))

    # ---------------------------------------------------------------- P: settings that must be refused
    m = MODELS[w]; bus = ps.Bus(); tool = ps.Tool(bus); b = ps.Board(m, w, SO, fram=img); bus.add(tool, b); bus.run_for(1200); base = m['base'][1]
    params = [(i, s) for i, s, v in tool.read_all(base)[0]]
    taken = []
    for (i, s) in [(0x1000, 2), (0x1000, 3), (0x7D00, 2), (0x1500, 3), (0x1300, 8)]:
        if (i, s) in params and tool.write(base, i, s, 0x7FC00000) is not None:
            v = tool.read(base, i, s)
            if v == 0x7FC00000: taken.append((hex(i), s))
    check(f'{w} P1 not-a-number is refused as a limit', (hex(0x1000), 2) not in taken and (hex(0x1000), 3) not in taken, taken)
    b.set_load(0, 0.1); bus.run_for(1000)
    check(f'{w} P1 a short on OUT1 still trips after that', b.level(m['outputs'][0][0]) == 0 or any(True for _ in [0] if b.L.sim_out_state(0) != 1), b.L.sim_out_state(0))
    bad = [v for v in (8, 9, 100, 127, 128, 200, 255, 300) if tool.write(base, 0x1001, 17, v) is not None]
    check(f'{w} P2 a pair partner that is not an output is refused', not bad, bad)
    check(f'{w} P2 every real partner and "none" is still taken', all(tool.write(base, 0x1001, 17, v) is not None for v in (0, 2, 7, 0xFFFFFFFF)))
    # a base ID whose block (base .. base + 0x27) runs past the last 11-bit ID: the command ID of 0x7FF does not exist, so nobody could ever
    # talk to the board again, and its status would go out as IDs 0x000 and up, before everything else on the car's bus
    bad = [hex(v) for v in (0x7FF, 0x7FE, 0x7E0, 0x7D9) if tool.write(base, 0, 0, v, reply_base=v) is not None]
    for v in map(lambda x: int(x, 16), bad[-1:]): tool.write(v, 0, 0, base, reply_base=base)
    top = [f.id for f in []]; bus.watch.append(lambda f: top.append(f.id)); ok_ = tool.write(base, 0, 0, 0x7D8, reply_base=0x7D8) is not None; bus.run_for(300); back = tool.write(0x7D8, 0, 0, base, reply_base=base) is not None; bus.watch.pop()
    check(f'{w} P3 a base ID that leaves the board without a command ID is refused (above 0x7D8); the highest one works', not bad and ok_ and back and max(top) == 0x7FF, (bad, ok_, back, hex(max(top)), hex(min(top))))
    # the whole-settings transfer, step by step: what the PC tool is told when values got lost, were changed on the way or are not taken
    def heard(ms=300): bus.run_for(ms); out = [(f.data[0], f.data[1] | f.data[2] << 8, f.data[3], struct.unpack('<I', f.data[4:8])[0]) for f in tool.rxlog if f.id == base and f.data[0] in (10, 11, 12, 13, 20, 21, 22, 23, 24, 25, 26, 27, 35)]; tool.rxlog.clear(); return out
    def put(cmd, i=0, s_=0, v=0): tool.send(base + 1, bytes([cmd, i & 255, i >> 8, s_]) + struct.pack('<I', v))
    def crc_of(vs): return zlib.crc32(b''.join(struct.pack('<I', v) for v in vs))
    def whole(send, count, crc, start=20): heard(1); put(start); bus.run_for(5); [(put(21, *x), bus.run_for(2)) for x in send]; put(22, count, 0, crc); return heard()
    all_, crc = tool.read_all(base); lim = lambda: tool.read(base, 0x1000, 2); before = lim(); new = [(i, s_, ps.f32(3.25) if (i, s_) == (0x1000, 2) else v) for i, s_, v in all_]; nc = crc_of([v for *_, v in new]); said = []
    check(f'{w} P4 the check sum the board gives is the one of its values', crc == crc_of([v for *_, v in all_]) and (put(34), heard())[1] == [(35, 0, 0, crc)], hex(crc))
    gone = {5, 40, len(new) - 1}; a = whole([x for k, x in enumerate(new) if k not in gone], len(new), nc)
    check(f'{w} P4 3 values lost on the way: nothing is taken, and the board names just those 3', a[0][0] == 20 and a[1][:3] == (22, len(new) - 3, 0) and [x[1:3] for x in a if x[0] == 24] == [new[k][:2] for k in sorted(gone)] and a[-1][:2] == (27, 3) and lim() == before, a[:6])
    a = whole(new[20:], len(new), nc); check(f'{w} P4 20 values lost: nothing is taken, and it asks for all of them again', a[1][2] == 0 and not [x for x in a if x[0] == 24] and a[-1][:2] == (27, 0xFFFF) and lim() == before, a[:4])
    a = whole([x if k != 7 else (*x[:2], x[2] ^ 1) for k, x in enumerate(new)], len(new), nc); check(f'{w} P4 one value changed on the way: nothing is taken', a[1][0] in (22, 25, 26) and all(x[2] == 0 for x in a if x[0] == 22) and lim() == before, a[:4])
    order = new[:]; rnd.shuffle(order); a = whole([(0x1000, 99, 1), (0x1000, 8, 77)] + order, len(new), nc)
    check(f'{w} P4 a setting that does not exist and a value out of range are each answered as such; the rest, in any order, is taken', sorted(x[1:3] for x in a if x[0] in (25, 26)) == [(0x1000, 8), (0x1000, 99)] and [x[2] for x in a if x[0] == 22] == [1] and lim() == ps.f32(3.25), a[:5])
    few = [(0x1000, 2, ps.f32(4.5)), (0x1001, 0, 1)]; bad_ = whole(few, 3, crc_of([v for *_, v in few]), 23); kept = lim() == ps.f32(3.25); a = whole(few, 2, crc_of([v for *_, v in few]), 23); put(13); m_ = heard(600)
    base_id = [x for x in m_ if x[0] == 11 and x[1:3] not in [y[:2] for y in few]]
    check(f'{w} P4 only the changed settings sent: one missing = nothing taken; complete = taken, all others at the factory value; and only those come back when asked', bad_[1][2] == 0 and kept and a[1][:3] == (22, 2, 1) and lim() == ps.f32(4.5) and len(base_id) <= 1 and (0x1000, 2) in [x[1:3] for x in m_ if x[0] == 11] and m_[-1][0] == 12 and m_[-1][1] == len([x for x in m_ if x[0] == 11]), (bad_[:2], kept, a[:2], m_[:4]))

    # the messages for the PC tool's log: what happened, which output, how much
    bus = ps.Bus(); tool = ps.Tool(bus); b = ps.Board(m, w, SO); bus.add(tool, b); bus.run_for(1200); said = []; bus.watch.append(lambda f: f.src == w and f.id == base and f.data[0] in (70, 82, 69) and said.append((chr(f.data[0]), f.data[1], *struct.unpack('<3H', f.data[2:8]))))
    for s_, v in {1: 1, 2: ps.f32(5.0), 3: ps.f32(50.0), 4: 0, 5: 1, 6: 300, 7: 2, 8: 0, 17: 0xFFFFFFFF, 0: 1}.items(): tool.write(base, 0x1002, s_, v)
    b.set_load(2, b.vbat / 7.0); bus.run_for(1000); b.set_vbat(9.5); bus.run_for(600); b.set_vbat(13.8); bus.run_for(600); b.set_vbat(16.6); bus.run_for(600)
    check(f'{w} P5 messages for the log: two trips and the fault of output 3 with its current (whole A), battery low and high, each once', [x[:3] for x in said[:3]] == [('R', 5, 2), ('R', 5, 2), ('E', 5, 2)] and all(x[3] in (6, 7) for x in said[:3]) and [x[:2] for x in said[3:]] == [('R', 6), ('R', 6)] and abs(said[3][2] - 95) <= 2 and abs(said[4][2] - 166) <= 4, said)

    # ---------------------------------------------------------------- W: the PC cable pulled while it writes all settings
    bus = ps.Bus(); tool = ps.Tool(bus); b = ps.Board(m, w, SO, fram=img); bus.add(tool, b); bus.run_for(1200); pin = m['outputs'][0][0]
    b.set_load(0, 6.0); bus.run_for(1000); vals, crc = tool.read_all(base); low = [0]; bus.run_for(200)
    watch = lambda f: low.__setitem__(0, low[0] + (b.level(pin) == 0)); bus.watch.append(watch)
    def half(n, change):                                     # the start and the first n values of a Write All, then silence
        tool._send_wait(base, bytes([20, 0, 0, 0, 0, 0, 0, 0]), 20)
        for i, s, v in vals[:n]:
            tool.send(base + 1, bytes([21, i & 255, i >> 8, s]) + struct.pack('<I', ps.f32(3.0) if (i, s) == (0x1000, 2) and change else v)); bus.run_for(2)
    half(len(vals) // 2, True); bus.run_for(5000); now = tool.read_all(base)
    check(f'{w} W1 cable pulled halfway through Write All: every setting as before, OUT1 never off', now == (vals, crc) and low[0] == 0,
          f'{sum(x != y for x, y in zip(now[0], vals)) if now else "no answer"} settings differ, OUT1 seen off {low[0]} times')
    half(len(vals) // 2, True); bus.run_for(50); saved = tool.burn(base); bus.run_for(200)
    r = boot(w, b.fram(), lambda b: None); check(f'{w} W2 settings saved right after that: the old ones are saved, not the half-written ones', saved and r['limit'] == LIMIT and r['out1'] == 1, tell(r))
    half(len(vals) // 2, True); tool.write(base, 0x1001, 2, ps.f32(4.0)); now = tool.read_all(base)
    diff = [(hex(i), s) for (i, s, v), (_, _, v0) in zip(now[0], vals) if v != v0]
    check(f'{w} W3 one setting changed after a cut-off Write All: only that one changes', diff == [('0x1001', 2)], diff[:5])
    low[0] = 0; done = tool.write_all(base, vals, crc, batch=1); bus.run_for(1000); now = tool.read_all(base)
    check(f'{w} W4 a whole Write All after that is taken, and a load that stays on never blinks', done and now == (vals, crc) and low[0] == 0, f'taken {done}, OUT1 seen off {low[0]} times')

    # ---------------------------------------------------------------- T: output test (cmd 37), one message, then silence from the PC
    bus = ps.Bus(); tool = ps.Tool(bus); b = ps.Board(m, w, SO, fram=img); bus.add(tool, b); bus.run_for(1200); vals, crc = tool.read_all(base)
    o1, o3 = m['outputs'][0][0], m['outputs'][2][0]
    def test(out, ms):
        f = tool._send_wait(base, bytes([37, out, 0, 0]) + struct.pack('<I', ms), 37); return None if f is None else (f.data[3], struct.unpack('<I', f.data[4:8])[0])
    def on_for(o, limit_ms):
        n = 0
        while b.level(o) and n < limit_ms: bus.run_for(10); n += 10
        return n
    rep = test(2, 1000); bus.run_for(50); n = on_for(o3, 15000)
    check(f'{w} T1 output test, then the PC is gone: a switched-off output goes on and off again by itself after its time', rep == (1, 1000) and 900 <= n + 50 <= 1100, (rep, n + 50))
    check(f'{w} T2 the settings of the board did not change', tool.read_all(base) == (vals, crc))
    rep = test(2, 5000); bus.run_for(300); was = b.level(o3); stop = test(2, 0); bus.run_for(30)
    check(f'{w} T3 Stop ends it at once', rep == (1, 5000) and was == 1 and stop == (1, 0) and b.level(o3) == 0, (rep, was, stop, b.level(o3)))
    rep = test(2, 60000); bus.run_for(50); n = on_for(o3, 15000)
    check(f'{w} T4 never longer than 10 s, whatever is asked', rep == (1, 10000) and 9900 <= n + 50 <= 10100, (rep, n + 50))
    check(f'{w} T5 an output that is not there is refused', [test(o, 1000) for o in (8, 200)] == [(0, 0)] * 2 and not any(b.level(m['outputs'][i][0]) for i in range(1, 8)))
    rep = test(0, 500); bus.run_for(1500)
    check(f'{w} T6 an output that was on stays on after its test', rep == (1, 500) and b.level(o1) == 1)
    b.set_load(2, 0.05); rep = test(2, 3000); bus.run_for(1500)
    check(f'{w} T7 a short during the test still switches it off', rep == (1, 3000) and b.level(o3) == 0, b.L.sim_out_state(2)); b.set_load(2, 0); bus.run_for(2500)

    # ---------------------------------------------------------------- U: a board on the bench with only a USB cable, nobody on CAN
    bus = ps.Bus(); b = ps.Board(m, w, SO, fram=img); bus.add(b); usb = ps.UsbTool(bus, b); bus.add(usb)
    bus.run_for(1500)
    for i in (0x1300, 0x1301, 0x1302, 0x1303, 0x1400, 0x1500, 0x1600, 0x1700, 0x1900, 0x1A00, 0x1C00, 0x1C01, 0x1C02, 0x3000, 0x3001): usb.write(base, i, 0, 1)   # CAN inputs, logic, keypads: many status messages
    bus.run_for(3000); usb.rxlog.clear(); bus.run_for(2000); seen = {}
    for f in usb.rxlog: seen[f.id] = seen.get(f.id, 0) + 1
    slow = {hex(k): n for k, n in seen.items() if base + 2 <= k < base + 40 and n < 18}
    check(f'{w} U1 USB only, nothing on CAN: all {len(seen)} status messages reach the PC ten times a second', len(seen) > 10 and not slow, slow or sorted(set(seen.values())))
    t_ = bus.now; got = usb.read_all(base); took = (bus.now - t_) / 1e6
    check(f'{w} U2 USB only: Read All is complete', got is not None and len(got[0]) == len(params), f'{len(got[0]) if got else None} of {len(params)} settings in {took:.1f} s')
    vals, crc = got if got and len(got[0]) == len(params) else ([], 0); t_ = bus.now
    done = bool(vals) and usb.write_all(base, vals, crc, batch=1); check(f'{w} U3 USB only: Write All is taken and saved', done and usb.burn(base), f'{(bus.now - t_) / 1e6:.1f} s')
    ecu = ps.PyNode('ecu'); heard = []; ecu.on_rx = heard.append; bus.add(ecu); t_ = bus.now; bus.run_for(1000)
    check(f'{w} U4 then the CAN plug goes in: status on CAN within 0.2 s, every message', heard and heard[0].t - t_ < 200000 and len({f.id for f in heard if base + 2 <= f.id < base + 40}) == len([k for k in seen if base + 2 <= k < base + 40]),
          (round((heard[0].t - t_) / 1000) if heard else None, len({f.id for f in heard})))

    # ---------------------------------------------------------------- F: fuzz
    rounds = opt('--fuzz', 60); bus = ps.Bus(); tool = ps.Tool(bus); b = ps.Board(m, w, SO); bus.add(tool, b); bus.run_for(1200)
    fatal = 0
    def rv():
        k = rnd.random()
        if k < .25: return rnd.choice([0, 1, 2, 0xFF, 0xFFFF, 0xFFFFFFFF, 0x7FC00000, 0x7F800000, 0xFF800000, 0x80000000, 0x7FFFFFFF])
        return rnd.randrange(0, 64) if k < .6 else rnd.randrange(0, 700) if k < .8 else ps.f32(rnd.uniform(-100, 100)) if k < .9 else rnd.getrandbits(32)
    for _ in range(rounds):
        for _ in range(150):
            i, s = rnd.choice(params)
            if i: tool.send(base + 1, bytes([ps.CMD['Write'], i & 255, i >> 8, s]) + struct.pack('<I', rv()))
        for _ in range(150):
            ext = rnd.random() < .3; i = rnd.getrandbits(29) if ext else rnd.choice([rnd.getrandbits(11), base + rnd.randrange(2, 34)])
            if ext or not base - 1 <= i <= base + 1: tool.q.append(ps.Frame(i, bytes(rnd.getrandbits(8) for _ in range(8)), int(ext), rnd.randrange(0, 9), 'x'))
        for _ in range(rnd.randrange(6)):    # settings commands in any order, real settings and nonsense (not: sleep, bootloader, restart)
            i, s = rnd.choice(params) if rnd.random() < .7 else (rnd.getrandbits(16), rnd.getrandbits(8))
            c = rnd.choice([1, 10, 13, 20, 21, 22, 23, 30, 31, 34, 37, 37, 37, 24, 27, 35, 200])
            if c == 37: i = rnd.choice([rnd.randrange(8), rnd.getrandbits(16)])
            tool.q.append(ps.Frame(base + 1, bytes([c, i & 255, i >> 8, s]) + struct.pack('<I', rv()), 0, rnd.choice([8, 8, 8, rnd.randrange(9)]), 'x'))
        for i in range(len(m['inputs'])): b.set_input(i, rnd.choice(['open', 'gnd', '12v']))
        for o in range(8): b.set_load(o, rnd.choice([0, 0.1, 1, 5, 50]), rnd.random() < .1)
        bus.run_for(rnd.choice([50, 500, 3000])); fatal += b.flags()['fatal']
    check(f'{w} F random settings, frames, wires and shorts ({rounds} rounds, {bus.now / 1e6:.0f} s): no crash, no reset', not fatal and not b.resets,
          f'fatal {fatal}, resets {b.resets[:3]}, longest watchdog gap {b.wdg()["max_gap_us"] / 1000:.0f} ms')

bad = [n for n, ok in res if not ok]
print(f'{len(res) - len(bad)} of {len(res)} PASS'); sys.exit(1 if bad else 0)
