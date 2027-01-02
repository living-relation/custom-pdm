"""S8: every logic block against a second, independent version of it, with random settings (2027-01-02).

Mutation runs (one line of the firmware broken on purpose) showed that s0 - s6 hardly touch some corners of the logic blocks:
counting down, a minimum above 0, switched-off blocks, signals across a byte border. Here each block also exists as a few
lines of Python, written from what its settings mean (dingoElec docs, param_defs.h), not from the firmware. Both get the
same settings and the same inputs over CAN and wires; the board's own numbers must equal the model's. A value is compared
only where the model stands still for 12 ms around it, so one 2 ms loop more or less never matters.
Board A (unit 1) and B. Usage: python3 s8_blocks.py <so-dir> [--rounds n] [--seed n]     (exit 1 on any FAIL)"""
import random, struct, sys
import pdmsim as ps
SO = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else '/tmp/simout'
opt = lambda n, d: int(sys.argv[sys.argv.index(n) + 1]) if n in sys.argv else d
ROUNDS = opt('--rounds', 12); rnd = random.Random(opt('--seed', 20270102)); GUARD = 6
EQ, NE, GT, LT, GE, LE, BAND, BNAND = range(8)
f32 = lambda x: struct.unpack('<f', struct.pack('<f', x))[0]
res = []
def check(name, ok, detail=''):
    res.append((name, bool(ok))); print(('PASS ' if ok else 'FAIL ') + name + (f' : {detail}' if detail != '' else ''))

def compare(op, a, b):
    if op in (BAND, BNAND): hit = (min(int(max(a, 0)), 2**32 - 1) & min(int(max(b, 0)), 2**32 - 1)) != 0; return hit if op == BAND else not hit
    return {EQ: a == b, NE: a != b, GT: a > b, LT: a < b, GE: a >= b, LE: a <= b}[op]
class Push:
    """momentary / latching (a latching one changes over at every switch-on)"""
    def __init__(s): s.last = s.out = False
    def __call__(s, latching, val):
        if not latching: s.out = val
        elif val != s.last: s.out = not s.out if val else s.out
        s.last = val; return s.out
def edge(kind, before, now): return [not before and now, before and not now, before != now][kind]

class Counter:
    def __init__(s): s.c = None; s.val = 0; s.was = [False] * 3
    def set(s, c): s.c = c; s.val = 0; s.since = [0, 0]; s.held = [False, False]; s.was = [False] * 3
    def tick(s, t, x):
        c = s.c; now = [bool(x[c['inc']]), bool(x[c['dec']]), bool(x[c['rst']])]; hit = [edge(c[k], w, n) for k, w, n in zip(('ei', 'ed', 'er'), s.was, now)]
        for i in (0, 1):
            if now[i] and not s.was[i]: s.since[i] = t
            if not now[i] and s.held[i]: s.held[i] = False; hit[i] = False            # letting go after a finished hold is no count
        s.was = now; s.val = min(max(s.val, c['min']), c['max'])
        if hit[2]: s.val = c['min']; return
        for i in (0, 1):
            if c['hold'] and now[i] and t - s.since[i] >= c['ms']: s.held[i] = True; s.val = c['min']; return
        if hit[0]: s.val = s.val + 1 if s.val < c['max'] else c['min'] if c['wrap'] else c['max']
        if hit[1]: s.val = s.val - 1 if s.val > c['min'] else c['max'] if c['wrap'] else c['min']
class Timer:
    def set(s, c): s.c = c; s.first = True; s.val = 0; s.t0 = None
    def tick(s, t, x):
        c = s.c; on = bool(x[c['in']])
        if s.first: s.first = False; s.was = on; s.val = 0; return
        if x[c['rst']]: s.val = 0; s.t0 = None; s.was = on; return
        rise, fall, mode = on and not s.was, s.was and not on, c['mode']; s.was = on; done = s.t0 is not None and t - s.t0 >= c['ms']
        if mode == 0:                                                                 # on delay
            if not on: s.val = 0; s.t0 = None
            elif not s.val:
                if s.t0 is None: s.t0 = t
                elif done: s.val = 1
        elif mode == 1:                                                               # off delay
            if on: s.val = 1; s.t0 = None
            elif fall: s.t0 = t
            elif done: s.val = 0; s.t0 = None
        elif rise and (mode == 2 or not s.val): s.val = 1; s.t0 = t                   # pulse, retriggerable or not
        elif done: s.val = 0; s.t0 = None
class Flasher:
    def set(s, c): s.c = c; s.val = 0; s.done = False; s.off = -1e9; s.on = 0; s.n = 0
    def tick(s, t, x):
        c = s.c
        if not x[c['in']]: s.val = 0; s.done = False; s.n = 2 if t - s.off < c['off_ms'] + 30 else 0; return   # 2 = still in the off time of a flash whose end is not exactly known
        if s.val == 0 and not (c['single'] and s.done) and t - s.off > c['off_ms']: s.val = 1; s.on = t; s.n += 1
        elif s.val == 1 and t - s.on > c['on_ms']: s.val = 0; s.off = t; s.done = True
class Virtual:
    def __init__(s): s.push = Push(); s.val = 0
    def set(s, c): s.c = c
    def tick(s, t, x):
        c = s.c; v = [bool(x[c['v'][i]]) != bool(c['n'][i]) for i in range(3)]; op = lambda o, a, b: [a and b, a or b, not (a or b)][o]
        r = op(c['op'][0], v[0], v[1])
        if c['v'][2] != 0: r = op(c['op'][1], r, v[2])
        s.val = int(s.push(c['latch'], r))
class Condition:
    def set(s, c): s.c = c
    def tick(s, t, x): s.val = int(compare(s.c['op'], x[s.c['in']], f32(s.c['arg'])))
class Math:
    def set(s, c): s.c = c
    def tick(s, t, x):
        c = s.c; a = x[c['a']]; b = x[c['b']] if c['b'] else f32(c['k'])
        r = [a + b, a - b, a * b, a / b if b else 0, min(a, b), max(a, b), (a + b) / 2][c['op']]; s.val = r * f32(c['f']) + f32(c['o'])
class Starter:
    def set(s, c): s.c = c
    def tick(s, t, x): s.val = [int(not (d and x[s.c['in']])) for d in s.c['dis']]

same = lambda a, b: a == b or abs(a - b) <= 1e-5 * max(1, abs(a), abs(b))

class Rig:
    def __init__(s, model, name):
        s.bus = ps.Bus(); s.tool = ps.Tool(s.bus); s.ecu = ps.PyNode('ecu'); s.b = ps.Board(model, name, SO); s.base = model['base'][1]; s.rx = []
        s.bus.add(s.tool, s.ecu, s.b); s.bus.watch.append(s.rx.append); s.bus.run_for(1500); s.m = model
        n_di, n_out = len(model['inputs']), len(model['outputs']); s.n_out = n_out
        L = s.b.counters()['var_map']; s.di0 = 5
        # var map order (core/device.cpp InitVarMap), counted from its end, so the analog inputs of a board do not matter here
        s.uc0 = L - n_out; s.tab0 = s.uc0 - 4; s.dipwm0 = s.tab0 - 2 * n_di; s.math0 = s.dipwm0 - 8; s.tm0 = s.math0 - 16; s.kp0 = s.tm0 - 52
        s.wip0 = s.kp0 - 6; s.cnt0 = s.wip0 - 4; s.cond0 = s.cnt0 - 32; s.fl0 = s.cond0 - 4; s.out0 = s.fl0 - 4 * n_out; s.vi0 = s.out0 - 16; s.can0 = s.vi0 - 64
    def W(s, i, sub, v):
        if s.tool.write(s.base, i, sub, ps.f32(v) if isinstance(v, float) else v) is None: raise RuntimeError(f'no reply {i:#x}/{sub}')
    def P(s, i, vals, en=1):
        s.W(i, 0, 0)
        for sub, v in vals.items(): s.W(i, sub, v)
        if en: s.W(i, 0, 1)
    def var(s, i): return s.b.L.sim_var(i)
    def ok(s): c = s.b.counters(); return not c['rx_overruns'] and not s.b.flags()['fatal'] and not s.b.resets

def blocks(r, tag):
    """counters, timers, flashers, virtual inputs, conditions, math, starter: random settings, random switches and numbers"""
    for k in range(5): r.P(0x1300 + k, {4: 0x4F0, 5: k, 6: 1, 7: 1.0, 8: 0.0, 9: 0, 10: 0, 11: EQ, 12: 1.0, 13: 0, 1: 0})
    for k in (5, 6, 7): r.P(0x1300 + k, {4: 0x4F0, 5: 8 + 16 * (k - 5), 6: 16, 7: [1.0, 0.1, 0.25][k - 5], 8: [0.0, -40.0, 0.0][k - 5], 9: 0, 10: 1, 11: EQ, 12: 1.0, 13: 0, 1: 0})
    sw = [r.can0 + 2 * k for k in range(5)]; num = [r.can0 + 2 * k + 1 for k in (5, 6, 7)]; x = {0: 0, 1: 1}; x.update({v: 0 for v in sw + num})
    M = dict(cnt=[Counter() for _ in range(4)], tm=[Timer() for _ in range(8)], fl=[Flasher() for _ in range(4)], vi=[Virtual() for _ in range(16)],
             cond=[Condition() for _ in range(32)], math=[Math() for _ in range(8)], st=[Starter()])
    at = dict(cnt=lambda k: r.cnt0 + k, tm=lambda k: r.tm0 + 2 * k, fl=lambda k: r.fl0 + k, vi=lambda k: r.vi0 + k, cond=lambda k: r.cond0 + k, math=lambda k: r.math0 + k)
    bad = {k: [] for k in M}; n = dict.fromkeys(M, 0); live = []; t = 0
    def send(bits, vals): r.ecu.q.append(ps.Frame(0x4F0, bytes([bits]) + struct.pack('<3h', *vals) + b'\0', src='ecu'))
    sc = lambda v: [f32(v[0]), f32(f32(v[1] * f32(0.1)) - 40), f32(v[2] * 0.25)]
    for k in range(10):                                                               # the boards' own default settings latch some of them: bring all to off
        for v in (1, 0): r.P(0x1400 + k, {1: 0, 2: v, 3: 0, 4: 0, 5: v, 6: 0, 7: 0, 8: 0, 9: 0}); r.bus.run_for(8)
    for _ in range(ROUNDS):
        send(0, (0, 0, 0)); r.bus.run_for(40)                                         # all off before the settings change
        for s_ in sw: x[s_] = 0
        x.update(zip(num, sc((0, 0, 0)))); [m.tick(t, x) for kind, _, m, en in live if en and kind == 'vi']; live = []   # a latching one may change over here
        R = rnd.randrange; pick = lambda: rnd.choice(sw + [0]); any_ = lambda: rnd.choice(sw + num + [0, 1])
        for k, m in enumerate(M['cnt']):
            lo = R(0, 6); c = dict(inc=rnd.choice(sw), dec=pick(), rst=pick(), min=lo, max=lo + R(1, 6), ei=R(3), ed=R(3), er=R(3), wrap=R(2), hold=R(2), ms=R(10, 50) * 10 + 5)
            m.set(c); en = R(8) > 0; r.P(0x1600 + k, {1: c['inc'], 2: c['dec'], 3: c['rst'], 4: c['min'], 5: c['max'], 6: c['ei'], 7: c['ed'], 8: c['er'], 9: c['wrap'], 10: c['hold'], 11: c['ms']}, en); live.append(('cnt', k, m, en))
        for k, m in enumerate(M['tm']):
            c = {'in': rnd.choice(sw + [1]), 'rst': rnd.choice(sw + [0] * 9), 'mode': k % 4, 'ms': rnd.choice([0, R(2, 60) * 10 + 5, R(2, 20) * 10 + 5])}   # inputs change every 10 x n ms, so never just when it ends
            m.set(c); en = R(8) > 0; r.P(0x1A00 + k, {1: c['in'], 2: c['rst'], 3: c['mode'], 4: c['ms']}, en); live.append(('tm', k, m, en))
        for k, m in enumerate(M['fl']):
            c = {'in': rnd.choice(sw), 'on_ms': R(30, 300), 'off_ms': R(30, 200), 'single': R(2)}
            m.set(c); en = R(8) > 0; r.P(0x1700 + k, {1: c['in'], 2: c['on_ms'], 3: c['off_ms'], 4: c['single']}, en); live.append(('fl', k, m, en))
        for k, m in enumerate(M['vi'][:10]):
            c = dict(v=[any_(), any_(), rnd.choice([0, any_()])], n=[R(2) for _ in range(3)], op=[R(3), R(3)], latch=R(2))
            m.set(c); en = R(8) > 0; r.P(0x1400 + k, {1: c['n'][0], 2: c['v'][0], 3: c['op'][0], 4: c['n'][1], 5: c['v'][1], 6: c['op'][1], 7: c['n'][2], 8: c['v'][2], 9: c['latch']}, en); live.append(('vi', k, m, en))
        for k, m in enumerate(M['cond'][:12]):
            c = {'in': any_(), 'op': R(8), 'arg': float(rnd.choice([0, 1, 5, 50, -40, 12.5, 200, 3]))}
            m.set(c); en = R(8) > 0; r.P(0x1500 + k, {1: c['in'], 2: c['op'], 3: c['arg']}, en); live.append(('cond', k, m, en))
        for k, m in enumerate(M['math']):
            c = dict(op=R(7), a=any_(), b=rnd.choice([0, any_()]), k=float(rnd.choice([0, 2, -3.5, 100])), f=rnd.choice([1.0, 0.5, -2.0]), o=rnd.choice([0.0, 10.0]))
            m.set(c); en = R(8) > 0; r.P(0x1C00 + k, {1: c['op'], 2: c['a'], 3: c['b'], 4: c['k'], 5: c['f'], 6: c['o']}, en); live.append(('math', k, m, en))
        c = {'in': rnd.choice(sw), 'dis': [R(2) for _ in range(r.n_out)]}; M['st'][0].set(c); st_en = R(4) > 0
        r.P(0x1800, {1: c['in'], **{2 + i: d for i, d in enumerate(c['dis'])}}, st_en)
        for o in range(r.n_out): r.W(0x1000 + o, 1, 1); r.W(0x1000 + o, 0, 1)
        r.bus.run_for(700)                                                            # flasher off times of the round before are over
        log = []; t = 0
        for _ in range(700): t += 1; [m.tick(t, x) for _, _, m, en in live if en]      # the models see the same quiet start
        for _ in range(25):
            bits = R(32); vals = (rnd.choice([0, 1, 5, 50, R(-300, 300)]), rnd.choice([0, 400, 900, 525, R(-3000, 3000)]), rnd.choice([0, 4, 12, 50, R(-999, 999)]))
            send(bits, vals); new = {v: bits >> i & 1 for i, v in enumerate(sw)}; new.update(zip(num, sc(vals)))
            for ms in range(rnd.choice([30, 60, 150, 400, 700])):
                t += 1
                if ms == 2: x.update(new)
                for kind, k, m, en in live:
                    if en: m.tick(t, x)
                M['st'][0].tick(t, x); r.bus.run_for(1)
                if t % 7 == 0: log.append((t, [r.var(at[kind](k)) for kind, k, m, en in live], [r.b.level(p[0]) for p in r.m['outputs']]))
                hist.append([(None if kind == 'fl' and m.n > 1 else m.val) if en else 0 for kind, _, m, en in live] + [list(M['st'][0].val) if st_en else [1] * r.n_out])
        for t_, got, outs in log:
            i = t_ - 701
            if i < GUARD or i + GUARD >= len(hist): continue
            win = hist[i - GUARD:i + GUARD + 1]
            for j, (kind, k, m, en) in enumerate(live):
                if win[0][j] is not None and all(w[j] == win[0][j] for w in win):   # None: a flasher in its second flash, its clock may have run off by a few ms
                    n[kind] += 1
                    if not same(got[j], win[0][j]): bad[kind].append((k, t_, got[j], win[0][j], dict(m.c) if en else 'off'))
            if all(w[-1] == win[0][-1] for w in win):
                n['st'] += 1
                if outs != win[0][-1]: bad['st'].append((t_, outs, win[0][-1], c if st_en else 'off'))
        hist.clear()
    for kind, name in dict(cnt='counters', tm='timers', fl='flashers', vi='virtual inputs', cond='conditions', math='math blocks', st='starter cut-out (output pins)').items():
        check(f'{tag} {name}: {n[kind]} readings equal the model', n[kind] > 200 and not bad[kind], bad[kind][:2] if bad[kind] else '')
hist = []

def raw_bits(data, start, length, be):
    """the DBC rule: little-endian counts up from the start bit; big-endian starts at the top bit and goes down, then to the top of the next byte"""
    pos = []; p = start
    for _ in range(length): pos.append(p); p = p + 1 if not be else p - 1 if p % 8 else p + 15
    if max(pos) > 63: return None, None
    bits = [data[q // 8] >> (q % 8) & 1 for q in pos]
    if not be: bits.reverse()
    v = 0
    for b_ in bits: v = v * 2 + b_
    return v, max(q // 8 for q in pos) + 1

def can_in(r, tag):
    push = [Push() for _ in range(12)]; r.ecu.q.clear(); bad = []; short = []; n = ns = 0
    for k in range(12): r.P(0x1300 + k, {3: 0, 4: 0x4F2, 5: 0, 6: 1, 7: 1.0, 8: 0.0, 9: 0, 10: 0, 11: EQ, 12: 1.0, 13: 0, 1: 0})
    for v in (1, 0): r.ecu.q.append(ps.Frame(0x4F2, bytes([v] * 8), src='ecu')); r.bus.run_for(8)
    for _ in range(ROUNDS * 2):
        cfg = []
        for k in range(12):
            while True:
                be = rnd.randrange(2); length = rnd.choice([1, 2, 7, 8, 12, 16, 24, 32, rnd.randrange(1, 33)]); start = rnd.randrange(64); _, need = raw_bits(bytes(8), start, length, be)
                if need: break
            c = dict(be=be, len=length, start=start, need=need, sg=rnd.randrange(2) if length > 1 else 0, f=rnd.choice([1.0, 0.1, 0.5, -1.0]), o=rnd.choice([0.0, -40.0]), op=rnd.randrange(8), arg=float(rnd.choice([0, 1, 10, 100])), latch=rnd.randrange(2), ext=rnd.randrange(2), val=0.0, out=0)
            cfg.append(c); r.P(0x1300 + k, {3: c['ext'], 4: 0x18FF0100 if c['ext'] else 0x4F2, 5: start, 6: length, 7: c['f'], 8: c['o'], 9: be, 10: c['sg'], 11: c['op'], 12: c['arg'], 13: c['latch'], 1: 0}); push[k].out = False        # switched off and on again: a latching one starts at off
            c['val'], c['out'] = r.var(r.can0 + 2 * k + 1), r.var(r.can0 + 2 * k)      # a new setting keeps the last number until its message comes
        for _ in range(12):
            data = bytes(rnd.choice([0, 255, rnd.getrandbits(8)]) for _ in range(8)); ext = rnd.randrange(2); dlc = rnd.choice([8, 8, 8, rnd.randrange(9)])
            r.ecu.q.append(ps.Frame(0x18FF0100 if ext else 0x4F2, data[:dlc], ide=ext, dlc=dlc, src='ecu')); r.bus.run_for(14)   # a 29-bit ID waits for the board's own status round
            for k, c in enumerate(cfg):
                if c['ext'] == ext and c['need'] <= dlc:
                    v, _ = raw_bits(data, c['start'], c['len'], c['be']); v -= (1 << c['len']) if c['sg'] and v >> (c['len'] - 1) else 0
                    c['val'] = f32(f32(f32(v) * f32(c['f'])) + c['o']); c['out'] = int(push[k](c['latch'], compare(c['op'], c['val'], c['arg'])))
                got = (r.var(r.can0 + 2 * k + 1), r.var(r.can0 + 2 * k)); right = same(got[0], c['val']) and got[1] == c['out']; cut = c['ext'] == ext and c['need'] > dlc
                n += not cut; ns += cut
                if not right: (short if cut else bad).append((k, dlc, data.hex(), got, (c['val'], c['out']), {a: c[a] for a in ('be', 'start', 'len', 'sg', 'f', 'o', 'op', 'arg', 'latch')})); c['val'], c['out'] = got
    check(f'{tag} CAN inputs: {n} numbers and switches decode as the DBC rule says (both byte orders, signed, factor, latching, 29-bit)', n > 500 and not bad, bad[:2] if bad else '')
    check(f'{tag} CAN inputs: a message too short for the signal leaves the input as it was ({ns} cases)', ns > 20 and not short, short[:2] if short else '')
    for k in range(12): r.W(0x1300 + k, 0, 0)

def can_out(r, tag):
    bad = []; dl = []; n = 0
    for k in range(4): r.P(0x1300 + k, {3: 0, 4: 0x4F2, 5: 16 * k, 6: 16, 7: 1.0, 8: 0.0, 9: 0, 10: 1, 11: EQ, 12: 1.0, 13: 0, 1: 0})
    r.W(0x2200, 0, 1)
    for _ in range(ROUNDS * 3):
        outs = []; used = {0x6A0: set(), 0x18FF0200: set()}
        for k in range(8):
            for _ in range(60):
                i = rnd.choice(list(used)); be = rnd.randrange(2); length = rnd.choice([1, 4, 8, 12, 16]); start = rnd.randrange(64); pos = []; p = start
                for _ in range(length): pos.append(p); p = p + 1 if not be else p - 1 if p % 8 else p + 15
                if max(pos) <= 63 and not used[i] & set(pos): break
            else: r.W(0x2000 + k, 0, 0); continue
            used[i] |= set(pos); c = dict(id=i, be=be, len=length, start=start, src=rnd.randrange(4), f=rnd.choice([1.0, 0.5, 2.0]), ms=rnd.choice([20, 50])); outs.append(c)
            r.P(0x2000 + k, {1: r.can0 + 2 * c['src'] + 1, 2: int(i > 0x7FF), 3: i, 4: start, 5: length, 6: c['f'], 7: 0.0, 8: be, 9: 1, 10: c['ms']})
        vals = [rnd.choice([0, 1, -1, rnd.randrange(-30000, 30000)]) for _ in range(4)]
        r.ecu.q.append(ps.Frame(0x4F2, struct.pack('<4h', *vals), src='ecu')); r.bus.run_for(120); r.rx.clear(); r.bus.run_for(60)
        for i in used:
            mine = [c for c in outs if c['id'] == i]; fr = [f for f in r.rx if f.id == i]
            if not mine: continue
            if not fr: bad.append((i, 'not sent')); continue
            f = fr[-1]; need = max(raw_bits(bytes(8), c['start'], c['len'], c['be'])[1] for c in mine)
            if f.dlc != need: dl.append((hex(i), f.dlc, need, [(c['be'], c['start'], c['len']) for c in mine]))
            for c in mine:
                raw, _ = raw_bits(f.data, c['start'], c['len'], c['be']); x = vals[c['src']] / c['f']; want = {int(x // 1) & (1 << c['len']) - 1, -int(-x // 1) & (1 << c['len']) - 1}; n += 1
                if raw not in want: bad.append((raw, want, vals[c['src']], c))
    check(f'{tag} CAN outputs: {n} signals packed as the DBC rule says', n > 100 and not bad, bad[:2] if bad else '')
    check(f'{tag} CAN outputs: the message is exactly as long as its signals need', not dl, dl[:3] if dl else '')
    for k in range(8): r.W(0x2000 + k, 0, 0)

def wires(r, tag):
    """wire inputs: debounce, invert, latching"""
    n_di = len(r.m['inputs']); bad = []; n = 0; push = [Push() for _ in range(n_di)]; cfg = []
    for i in range(n_di): r.b.set_input(i, 'gnd')
    r.bus.run_for(1100)
    for i in range(n_di):
        c = dict(latch=rnd.randrange(2), inv=rnd.randrange(2), ms=rnd.choice([0, 20, 100, 300]), en=rnd.randrange(8) > 0); cfg.append(c)
        r.P(0x1200 + i, {1: c['latch'], 2: c['inv'], 3: c['ms'], 5: 0}, 0)
    lv = [r.b.level(p[0]) for p in r.m['inputs']]; val = [0] * n_di
    for i, c in enumerate(cfg):
        if c['en']: r.W(0x1200 + i, 0, 1)
    r.bus.run_for(400)
    # the first edge tells where a latching input stands; from there on the model follows
    st = [dict(level=lv[i], at=None, chg=None, val=r.var(r.di0 + i)) for i in range(n_di)]
    for i in range(n_di): push[i].last = bool(r.var(r.di0 + i)) if not cfg[i]['latch'] else False; push[i].out = bool(r.var(r.di0 + i))
    synced = [not c['latch'] for c in cfg]; sync = [None] * n_di; t = 0; log = []; h = []
    for _ in range(ROUNDS * 6):
        hold = rnd.choice([8, 8, 50, 150, 400])                                       # 8 ms = contact bounce, long enough for the board's loop to see it
        for i in range(n_di):
            s = st[i]; near = s['chg'] is not None and abs(t - s['chg'] - cfg[i]['ms']) <= GUARD + 2     # not just when the debounce time ends: both answers are right then
            if rnd.random() < .5 and not near and (hold > 20 or cfg[i]['ms']): r.b.set_input(i, rnd.choice(['gnd', '12v']))
        now = [r.b.level(p[0]) for p in r.m['inputs']]
        for i in range(n_di):
            if now[i] != st[i]['level']: st[i]['level'] = now[i]; st[i]['at'] = st[i]['chg'] = t
        for _ in range(hold):
            t += 1; r.bus.run_for(1)
            for i, c in enumerate(cfg):
                s = st[i]
                if s['at'] is not None and t - s['at'] > c['ms']:
                    s['at'] = None; s['val'] = int(push[i](c['latch'], bool(s['level']) != bool(c['inv'])))
                    if not synced[i]: sync[i] = t + GUARD
                if sync[i] == t: synced[i] = True; push[i].out = bool(r.var(r.di0 + i)); s['val'] = int(push[i].out); sync[i] = None
                if not synced[i]: s['val'] = None
            h.append([s['val'] for s in st]); log.append([r.var(r.di0 + i) for i in range(n_di)])
    for i, c in enumerate(cfg):
        for j in range(GUARD, len(h) - GUARD):
            w = [h[q][i] for q in range(j - GUARD, j + GUARD + 1)]; pend = len(set(w)) > 1
            if pend: continue
            if not c['en']: want = 0
            else: want = w[0]
            if want is None: continue                                                 # a latching input whose start is not known yet
            n += 1
            if log[j][i] != want: bad.append((i, j, log[j][i], want, c)); break
    check(f'{tag} wire inputs (debounce, invert, latching): {n} readings equal the model', n > 1000 and not bad, bad[:3] if bad else '')

def outputs(r, tag):
    """outputs: pin, current and the three flags, in every state and when switched off in the settings; pairs: the second output's own numbers"""
    for k in range(3): r.P(0x1300 + k, {3: 0, 4: 0x4F0, 5: k, 6: 1, 7: 1.0, 8: 0.0, 9: 0, 10: 0, 11: EQ, 12: 1.0, 13: 0, 1: 0})
    sw = [r.can0 + 2 * k for k in range(3)]; N = r.n_out; L = 4.0
    floor = [{'BTS7008-2EPA': .2, 'BTS7004-1EPP': .5, 'BTS70012-1ESP': 1.0}[p[5]] for p in r.m['outputs']]
    def go(bits, ms): r.ecu.q.append(ps.Frame(0x4F0, bytes([bits]), src='ecu')); r.bus.run_for(ms)
    def see(o): return [r.b.level(r.m['outputs'][o][0])] + [r.var(r.out0 + 4 * o + i) for i in range(4)]      # pin, output, current, overcurrent, fault
    def load(o, amps): r.b.set_load(o, r.b.vbat / amps if amps else 0)
    def setup(o, src, mode=0, tries=3, pair=-1, pwm=0, limit=L): r.P(0x1000 + o, {1: src, 2: limit, 3: 12.0, 4: 0, 5: mode, 6: 60, 7: tries, 8: pwm, 9: 0, 10: 0, 12: 50, 13: 100, 17: pair & 0xFFFFFFFF}); r.W(0x7D00 + o, 0, 0)
    r.W(0x1800, 0, 0); go(0, 30); bad = []; n = 0
    def want(o, where, pin, amps, oc=0, fault=0):
        nonlocal n
        s = see(o); n += 1; near = floor[o] * .8 <= amps <= floor[o] * 1.2; amps = amps if amps > floor[o] else 0
        if s[0] != pin or s[1] != pin or (not near and abs(s[2] - amps) > .12 * amps) or s[3:] != [oc, fault]: bad.append((where, o + 1, s, (pin, amps, oc, fault)))
    for _ in range(ROUNDS):                                                           # no overload: follow the switch, read the current
        src = [rnd.randrange(3) for _ in range(N)]; en = [rnd.randrange(5) > 0 for _ in range(N)]; I = [rnd.choice([0, .1, .15, .6, 1.5, 3, rnd.uniform(0, 3.4)]) for _ in range(N)]
        for o in range(N): load(o, I[o]); setup(o, sw[src[o]]); r.W(0x1000 + o, 0, int(en[o]))
        for bits in (rnd.randrange(8), 7, rnd.randrange(8), 0):
            go(bits, 40)
            for o in range(N): on = en[o] and bits >> src[o] & 1; want(o, f'switch {bits:03b}', int(on), I[o] * on)
        go(7, 40); off = rnd.sample(range(N), 3)
        for o in off: r.W(0x1000 + o, 0, 0)
        r.bus.run_for(20)
        for o in range(N): on = en[o] and o not in off; want(o, 'switched off in the settings while on', int(on), I[o] * on)
    check(f'{tag} outputs: pin, "output" and current ({n} readings) follow the switch and the load; switched off in the settings all go to 0', n > 20 * ROUNDS and not bad, bad[:3] if bad else '')
    bad = []; n = 0                                                                   # overload: none / count / endless
    for mode in (0, 1, 2):
        go(0, 30)
        for o in range(N): load(o, 6.0); setup(o, sw[0], mode, tries=3)
        r.ecu.q.append(ps.Frame(0x4F0, b'\1', src='ecu')); pulses = [0] * N; was = [0] * N; flags = [set() for _ in range(N)]
        for _ in range(500):
            r.bus.run_for(1)
            for o in range(N): s = see(o); pulses[o] += s[0] and not was[o]; was[o] = s[0]; flags[o].add((int(s[3]), int(s[4])))
        for o in range(N):
            tries = {0: 1, 1: 3, 2: None}[mode]; n += 1
            if (pulses[o] != tries) if tries else not 6 <= pulses[o] <= 9: bad.append(('tries', mode, o + 1, pulses[o]))
            if (1, 0) not in flags[o] or (1, 1) in flags[o] or ((0, 1) in flags[o]) != (mode < 2): bad.append(('flags', mode, o + 1, flags[o]))
            want(o, f'after the tries, mode {mode}', 0, 0, 0, 1) if mode < 2 else None
        go(0, 80)
        for o in range(N): want(o, f'switch off, mode {mode}', 0, 0, 0, int(mode < 2)); load(o, 2.0)
        go(1, 80)
        for o in range(N): want(o, f'load repaired, mode {mode}', int(mode == 2), 2.0 * (mode == 2), 0, int(mode < 2))
        for o in range(N): r.W(0x1000 + o, 0, 0)
        r.bus.run_for(20)
        for o in range(N): want(o, f'switched off in the settings, mode {mode}', 0, 0); r.W(0x1000 + o, 0, 1)
        r.bus.run_for(40)
        for o in range(N): want(o, f'and on again, mode {mode}', 1, 2.0)
    check(f'{tag} outputs: an overload is tried once / 3 times / without end, with the right flags; the fault goes when the output is switched off and on in the settings', n > 60 and not bad, bad[:3] if bad else '')
    bad = []; n = 0                                                                   # pairs: output 2 follows output 1, 4 follows 3
    for o in range(4): load(o, 2.0); setup(o, sw[0], 1, tries=2, pair=-1 if o % 2 == 0 else o - 1, limit=6.0)
    go(0, 40)
    for a in (0, 2):
        want(a, 'pair off', 0, 0); want(a + 1, 'pair off', 0, 0)
    go(1, 60)
    for a in (0, 2): want(a, 'pair on', 1, 4.0); want(a + 1, 'pair on', 1, 2.0)
    for a in (0, 2): r.W(0x1000 + a, 8, 1)                                            # PWM set, then taken away, while on
    r.bus.run_for(50); duty = [0] * 4
    for _ in range(400):
        r.bus.run_for(.5)
        for o in range(4): duty[o] += see(o)[0] / 400
    if any(not .42 <= d <= .58 for d in duty): bad.append(('pair at 50 % PWM', duty))
    for a in (0, 2): r.W(0x1000 + a, 8, 0)
    r.bus.run_for(50); low = [0] * 4
    for _ in range(100):
        r.bus.run_for(.5)
        for o in range(4): low[o] += not see(o)[0]
    if any(low): bad.append(('pair back to fully on', low))
    for a in (0, 2): r.W(0x1000 + a, 0, 0)                                            # the first switched off in the settings: the pair is off, not half of it
    r.bus.run_for(40)
    for a in (0, 2): want(a, 'pair on, first output switched off in the settings', 0, 0); want(a + 1, 'pair on, first output switched off in the settings', 0, 0); r.W(0x1000 + a, 0, 1)
    r.bus.run_for(60)
    for a in (0, 2): want(a, 'pair on again', 1, 4.0); want(a + 1, 'pair on again', 1, 2.0)
    for o in range(4): load(o, 5.0)
    r.bus.run_for(30)
    for a in (0, 2): want(a, 'pair tripped', 0, 0, 1, 0); want(a + 1, 'pair tripped', 0, 0, 1, 0)
    r.bus.run_for(300)
    for a in (0, 2): want(a, 'pair: both tries used', 0, 0, 0, 1); want(a + 1, 'pair: both tries used', 0, 0, 0, 1)
    for o in range(4): load(o, 2.0)
    for a in (0, 2): r.W(0x1000 + a, 0, 0)
    r.bus.run_for(30)
    for a in (0, 2): want(a, 'pair: first output switched off in the settings', 0, 0); want(a + 1, 'pair: first output switched off in the settings', 0, 0); r.W(0x1000 + a, 0, 1)
    r.bus.run_for(60)
    for a in (0, 2): want(a, 'pair: and on again', 1, 4.0); want(a + 1, 'pair: and on again', 1, 2.0)
    check(f'{tag} output pairs: the second output shows its own pin, current and flags, PWM on and off while running, trips and comes back with the first', n > 20 and not bad, bad[:4] if bad else '')
    for o in range(N): r.W(0x1000 + o, 17, 0xFFFFFFFF); r.W(0x1000 + o, 0, 0)

def status(r, tag):
    """the status messages, read with the DBC file other devices get, against the board's own numbers"""
    import os, re
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'dbc', {'A': 'custompdm_A1_0x500.dbc', 'B': 'custompdm_B_0x580.dbc'}[tag]); sig = []; mid = None
    for line in open(path):
        if m := re.match(r'BO_ (\d+) ', line): mid = int(m[1])
        if m := re.match(r' SG_ \w+?_(\w+) : (\d+)\|(\d+)@(\d)([+-]) \(([^,]+),([^)]+)\)', line): sig.append((mid, m[1], int(m[2]), int(m[3]), m[4] == '0', m[5] == '-', float(m[6]), float(m[7])))
    N = r.n_out; n_di = len(r.m['inputs']); R = rnd.randrange; can = lambda k: r.can0 + 2 * k
    fac = [rnd.choice([1.0, .1, .5, .01]) for _ in range(32)]; off = [rnd.choice([0.0, -40.0, 10.0]) for _ in range(32)]
    for k in range(8): r.P(0x1300 + k, {3: 0, 4: 0x4F0, 5: k, 6: 1, 7: 1.0, 8: 0.0, 9: 0, 10: 0, 11: EQ, 12: 1.0, 13: 0, 1: 0}); fac[k], off[k] = 1.0, 0.0
    for k in range(8, 32): r.P(0x1300 + k, {3: 0, 4: 0x600 + k // 4, 5: 16 * (k % 4), 6: 16, 7: fac[k], 8: off[k], 9: 0, 10: 1, 11: GT, 12: 0.0, 13: 0, 1: int(k >= 12), 2: 60000})
    r.ecu.q.append(ps.Frame(0x4F0, b'\0', src='ecu')); r.bus.run_for(20); need = {m for m, *_ in sig}; bad = []; n = 0; seen = set()
    for i in range(n_di): r.P(0x1200 + i, {1: 0, 2: R(2), 3: 20, 5: 0})
    for i in (0, 2, 4): r.P(0x1200 + i, {1: 0, 2: 0, 3: 20, 5: 1})                    # these measure PWM
    r.W(0x2200, 0, 1)
    for k in range(16): r.P(0x1400 + k, {1: R(2), 2: can(R(8)), 3: 0, 4: 0, 5: 1, 6: 0, 7: 0, 8: 0, 9: 0})
    for k in range(32): r.P(0x1500 + k, {1: can(R(8)), 2: R(2), 3: 1.0})
    for k in range(4): r.P(0x1600 + k, {1: can(k), 2: 0, 3: 0, 4: 0, 5: 9, 6: 2, 7: 0, 8: 0, 9: 1, 10: 0}); r.P(0x1700 + k, {1: can(k + 4), 2: 5000, 3: 20, 4: 0})
    for k in range(8): r.P(0x1A00 + k, {1: can(k), 2: 0, 3: 0, 4: 700}); r.P(0x1C00 + k, {1: 2, 2: can(8 + k) + 1, 3: 0, 4: rnd.choice([.123, -2.5, 1.0]), 5: 1.0, 6: 0.0})
    for o in range(N):
        r.b.set_load(o, r.b.vbat / rnd.choice([.7, 1.6, 2.4, 2.9, 3.6])); r.P(0x1000 + o, {1: can(R(8)), 2: 6.0, 3: 12.0, 4: 0, 5: 0, 8: int(o in (4, 5)), 9: 0, 10: 0, 12: 60 if o == 4 else 35, 13: 200, 17: 0xFFFFFFFF}); r.W(0x7D00 + o, 1, 5.0 if o < 4 else 0.0)
    r.b.set_analog(1.9); r.W(0x1900, 0, 0); duty = {4: 60, 5: 35}; t_on = None; clear = {k: R(-9999, 9999) for k in range(8, 32)}
    for turn in range(max(3, ROUNDS // 2)):
        bits = [0xFF, 0, R(256)][turn % 3]; r.ecu.q.append(ps.Frame(0x4F0, bytes([bits]), src='ecu'))
        for f in range(2, 8): r.ecu.q.append(ps.Frame(0x600 + f, struct.pack('<4h', *[clear[4 * f + j] for j in range(4)]), src='ecu'))
        for i in range(1, n_di): r.b.set_input(i, rnd.choice(['gnd', '12v']))
        r.bus.run_for(1000); r.rx.clear(); r.bus.run_for(260)
        last = {f.id: f.data for f in r.rx if not f.ide}; seen |= need & set(last); V = r.var
        for m_, name_, st, ln, be, sg, f_, o_ in sig:
            if m_ not in last: continue
            raw, _ = raw_bits(last[m_], st, ln, be); raw -= (1 << ln) if sg and raw >> (ln - 1) else 0; got = raw * f_ + o_; k = int((re.search(r'\d+', name_) or [0])[0]) - 1; x = re.sub(r'\d+', '#', name_.replace('_M37', '')); tol = f_ * (1.0001 if f_ < 1 else .5001)                          # numbers are cut off, not rounded
            out = lambda o: [V(r.out0 + 4 * o + i) for i in range(4)]
            want = {'DigitalInput#_State': lambda: V(r.di0 + k), 'Output#_State': lambda: 1 if out(k)[0] else 2 if out(k)[2] else 3 if out(k)[3] else 0, 'Output#_Current': lambda: out(k)[1],
                    'TotalCurrent': lambda: sum(out(o)[1] for o in range(N)), 'BatteryVoltage': lambda: V(4), 'BoardTemp': lambda: V(3), 'Output#_OpenLoad': lambda: V(r.uc0 + k), 'Output#_DutyCycle': lambda: duty.get(k, 0) * out(k)[0] if k in duty else None,
                    'Output#_ResetCount': lambda: 0, 'CanInput#': lambda: V(can(k)), 'VirtualInput#': lambda: V(r.vi0 + k), 'Counter#': lambda: V(r.cnt0 + k), 'Condition#': lambda: V(r.cond0 + k), 'Flasher#': lambda: V(r.fl0 + k),
                    'CanInput#_Value': lambda: clear[k] if k >= 8 else bits >> k & 1, 'Timer#_Output': lambda: V(r.tm0 + 2 * k), 'Timer#_Running': lambda: 0, 'Timer#_Elapsed': lambda: 0, 'Math#_Value': lambda: V(r.math0 + k),
                    'DigitalInput#_Duty': lambda: V(r.dipwm0 + 2 * k), 'DigitalInput#_Frequency': lambda: V(r.dipwm0 + 2 * k + 1), 'WiperSlowState': lambda: 0, 'WiperFastState': lambda: 0, 'LostCanInput': lambda: 0,
                    'AnalogInput#_Millivolts': lambda: V(r.di0 + n_di + 1), 'DeviceState': lambda: 0}.get(x, lambda: None)()
            if want is None: continue
            n += 1; tol = max(tol, {'AnalogInput#_Millivolts': 3, 'BatteryVoltage': .11, 'BoardTemp': .11}.get(x, 0)) + 4e-7 * abs(want)
            if abs(got - want) > tol: bad.append((name_, round(got, 3), round(want, 3)))
    check(f'{tag} status messages: {n} signals read with the DBC file equal the board\'s own numbers', n > 300 and not bad, bad[:12] if bad else '')
    check(f'{tag} status messages: every message of the DBC file is sent when its blocks are in use', seen == need, sorted(hex(i) for i in need - seen))
    bad = []; f = lambda i: struct.unpack('<4H', [q.data for q in r.rx if q.id == i][-1]); r.ecu.q.append(ps.Frame(0x4F0, b'\0', src='ecu')); r.bus.run_for(100)
    r.ecu.q.append(ps.Frame(0x4F0, b'\xFF', src='ecu')); r.bus.run_for(400); r.rx.clear(); r.bus.run_for(110); m27 = [q.data for q in r.rx if q.id == r.base + 2 + 27][-1]
    for i, b_ in enumerate((28, 29)):
        for j, e in enumerate(f(r.base + 2 + b_)):
            if not 28 <= e <= 53: bad.append((f'timer {4 * i + j + 1} elapsed', e))
    if m27[:2] != b'\0\xFF': bad.append(('timers running', m27.hex()))
    for k in (14, 17): r.P(0x1300 + k, {1: 1, 2: 100})
    r.bus.run_for(400); r.rx.clear(); r.bus.run_for(110); lost = [q.data for q in r.rx if q.id == r.base + 2 + 3][-1][4] >> 2
    if lost != 15: bad.append(('lowest lost CAN input', lost, 15))
    check(f'{tag} status messages: timers show running and the time gone by; the lowest lost CAN input is named', not bad, bad)
    for o in range(N): r.W(0x1000 + o, 0, 0)

def single(r, tag):
    """one block alone: its status message comes, and none without it; one output alone in trouble: the two lamps on the board"""
    N = r.n_out; fam = {'CAN input': (0x1300, 32, lambda k: {5, 7 + k // 2}), 'virtual input': (0x1400, 16, lambda k: {5}), 'condition': (0x1500, 32, lambda k: {6}), 'counter': (0x1600, 4, lambda k: {6}),
                        'timer': (0x1A00, 8, lambda k: {27, 28 + k // 4}), 'math': (0x1C00, 8, lambda k: {30 + k // 2}), 'PWM output': (0x1000, N, lambda k: {23}), 'keypad': (0x3000, 2, lambda k: {24})}
    for b_, cnt, _ in fam.values(): [r.W(b_ + k, 8 if b_ == 0x1000 else 0, 0) for k in range(cnt)]
    for i in range(len(r.m['inputs'])): r.W(0x1200 + i, 5, 0)
    def seen(): r.bus.run_for(60); r.rx.clear(); r.bus.run_for(210); return {f.id - r.base - 2 for f in r.rx if not f.ide}
    every = set().union(*(f(k) for _, c, f in fam.values() for k in range(c))); got = seen() & every; bad = [('nothing on', sorted(got))] if got else []
    for what, (b_, cnt, f) in fam.items():
        for k in (0, cnt - 1):
            r.W(b_ + k, 8 if b_ == 0x1000 else 0, 1); got = seen(); r.W(b_ + k, 8 if b_ == 0x1000 else 0, 0)
            if not f(k) <= got: bad.append((what, k + 1, sorted(f(k) - got)))
    check(f'{tag} status messages: the first or last block of a kind alone brings its message; with none on it stays away', not bad, bad)
    def lamps():
        v = []
        for _ in range(120): r.bus.run_for(10); v.append((r.b.level('PC1'), r.b.level('PC0')))
        return ['blinks' if len(set(x)) > 1 else 'on' if x[0] else 'off' for x in zip(*v)]                     # green, red
    for o in range(N): r.P(0x1000 + o, {1: 1, 2: 4.0, 3: 12.0, 4: 0, 5: 0, 6: 400, 7: 3, 17: 0xFFFFFFFF}); r.b.set_load(o, r.b.vbat / 2.0)
    r.bus.run_for(100); bad = []
    if lamps() != ['on', 'off']: bad.append(('all well', lamps()))
    for o in (0, N // 2, N - 1):
        for mode, want in ((2, ['blinks', 'off']), (0, ['blinks', 'on'])):
            r.W(0x1000 + o, 5, mode); r.b.set_load(o, r.b.vbat / 7.0); r.bus.run_for(100); got = lamps()
            if got != want: bad.append((f'output {o + 1}', 'tries again and again' if mode == 2 else 'given up', got))
            r.b.set_load(o, r.b.vbat / 2.0); r.W(0x1000 + o, 0, 0); r.bus.run_for(450); r.W(0x1000 + o, 0, 1); r.bus.run_for(50)
            if lamps() != ['on', 'off']: bad.append((f'output {o + 1} well again', lamps()))
    check(f'{tag} lamps on the board: green on = well; green blinks = an output is overloaded; red too = it has given up; any one output', not bad, bad)
    for o in range(N): r.W(0x1000 + o, 0, 0)

for model, name in ((ps.BOARD_A, 'A'), (ps.BOARD_B, 'B')):
    r = Rig(model, name + '1' if name == 'A' else name)
    blocks(r, name); can_in(r, name); can_out(r, name); wires(r, name); outputs(r, name); status(r, name); single(r, name)
    check(f'{name} nothing lost, no reset, no fatal error', r.ok(), r.b.counters())
bad = [n for n, ok in res if not ok]; print(f'{len(res) - len(bad)} of {len(res)} PASS'); sys.exit(1 if bad else 0)
