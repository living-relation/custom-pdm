"""S3: feature parity with pro PDMs (ECUMaster PMU, MoTeC PDM, Link PDM), proven on the real firmware logic.

Each check is written from what a pro PDM does (vendor manual, cited in docs/feature-parity.md) and drives the
board only the way a car and a PC tool would: CAN frames from an ECU / keypad stand-in, wires on the inputs,
loads on the outputs, parameter writes over CAN. Ground truth is the PROFET IN pin of each output.
XFAIL checks are features our firmware does not have yet: each has a firmware proposal in docs/feature-parity.md
and must fail until that proposal is built (an XPASS means the doc is out of date and counts as a failure).
One board A (unit 1, factory base 0x500) per scenario. ECU stand-in sends 0x4F0 (switch bits) and 0x4F1 (values).
Usage: python3 s3_features.py <so-dir>"""
import sys, json, struct, pdmsim as ps
SO = sys.argv[1] if len(sys.argv) > 1 else '/tmp/simout'
SW_ID, VAL_ID = 0x4F0, 0x4F1
EQ, NE, GT, LT, GE, LE, BAND, BNAND = range(8)            # core/enums.h Operator
AND, OR, NOR = range(3)                                  # BoolOperator
ON_DELAY, OFF_DELAY, PULSE_RETRIG, PULSE_ONESHOT = range(4)   # TimerMode
M_ADD, M_SUB, M_MUL, M_DIV, M_MIN, M_MAX, M_AVG = range(7)    # MathOp
RISING, FALLING, BOTH = range(3)                         # InputEdge
MOMENTARY, LATCHING = 0, 1
res = []; info = {}

def check(name, ok, detail='', xfail=False):
    """xfail: the feature is a gap with a proposal; expected to fail until the proposal is built."""
    ok = bool(ok)
    tag = ('XPASS' if ok else 'XFAIL') if xfail else ('PASS' if ok else 'FAIL')
    res.append((name, tag, str(detail))); print(f'{tag} {name}' + (f' : {detail}' if detail != '' else ''))

class V:
    """Var-map indices of a custompdm_a board, in InitVarMap order (core/device.cpp); checked against VAR_MAP_SIZE."""
    def __init__(s, b):
        m = b.model; n_di = len(m['inputs']); n_out = len(m['outputs'])
        s.FALSE, s.TRUE, s.STATE, s.TEMP, s.BATT = range(5)
        s.di0 = 5; s.an0 = s.di0 + n_di; s.can0 = s.an0 + 4; s.vi0 = s.can0 + 2 * 32; s.out0 = s.vi0 + 16
        s.fl0 = s.out0 + 4 * n_out; s.cond0 = s.fl0 + 4; s.cnt0 = s.cond0 + 32; s.wip0 = s.cnt0 + 4
        s.kp0 = s.wip0 + 6; s.tm0 = s.kp0 + 2 * (20 + 2 + 4); s.math0 = s.tm0 + 2 * 8; s.dipwm0 = s.math0 + 8
        s.tab0 = s.dipwm0 + 2 * n_di; s.uc0 = s.tab0 + 4         # PRO_FEATURES (port.h VAR_MAP_PRO_VARS): 4 table outputs, then 1 undercurrent flag per output
        s.size = s.uc0 + n_out
    def di(s, i): return s.di0 + i
    def an_mv(s): return s.an0 + 1
    def an_rot(s): return s.an0 + 2
    def an_sw(s): return s.an0 + 3
    def can(s, k): return s.can0 + 2 * k              # fOutput (operator result)
    def canval(s, k): return s.can0 + 2 * k + 1       # fVal (decoded number)
    def vi(s, k): return s.vi0 + k
    def out(s, o): return s.out0 + 4 * o
    def cur(s, o): return s.out0 + 4 * o + 1
    def fault(s, o): return s.out0 + 4 * o + 3
    def fl(s, k): return s.fl0 + k
    def cond(s, k): return s.cond0 + k
    def cnt(s, k): return s.cnt0 + k
    def wiper(s, name): return s.wip0 + ['slow', 'fast', 'park', 'inter', 'wash', 'swipe'].index(name)
    def kp_btn(s, k, b): return s.kp0 + 26 * k + b
    def tm(s, k): return s.tm0 + 2 * k
    def math(s, k): return s.math0 + k
    def di_duty(s, i): return s.dipwm0 + 2 * i
    def di_freq(s, i): return s.dipwm0 + 2 * i + 1
    def tab(s, n): return s.tab0 + n                  # T1 table n output
    def uc(s, o): return s.uc0 + o                    # P2 undercurrent (open-load) flag of output o

class Rig:
    """One board A1 + PC tool + ECU stand-in on a 1 Mbit/s bus."""
    def __init__(s, unit=1):
        s.bus = ps.Bus(); s.tool = ps.Tool(s.bus); s.ecu = ps.PyNode('ecu')
        s.b = ps.Board(ps.BOARD_A, 'A1', SO, unit=unit); s.base = ps.BOARD_A['base'][unit]; s.v = V(s.b)
        s.frames = {SW_ID: bytearray(8), VAL_ID: bytearray(8)}; s.rx = []
        s.ecu.every(10000, lambda t: [s.ecu.send(i, bytes(d)) for i, d in s.frames.items()], start=3000)
        s.bus.add(s.tool, s.ecu, s.b); s.bus.watch.append(s.rx.append); s.rx_on = False
        s.bus.run_for(1500)
    def W(s, idx, sub, val):
        if isinstance(val, float): val = ps.f32(val)
        if s.tool.write(s.base, idx, sub, val) is None: raise RuntimeError(f'no reply {idx:#x}/{sub}')
    def run(s, ms): s.bus.run_for(ms)
    def pin(s, o): return s.b.level(s.b.model['outputs'][o][0])
    def var(s, i): return s.b.L.sim_var(i)
    def sw(s, bit, val):
        d = s.frames[SW_ID]; d[bit // 8] = (d[bit // 8] | (1 << (bit % 8))) if val else (d[bit // 8] & ~(1 << (bit % 8)) & 255)
    def val16(s, byte, x, signed=False, be=False):
        s.frames[VAL_ID][byte:byte + 2] = struct.pack(('>' if be else '<') + ('h' if signed else 'H'), int(x))
    def sample(s, outs, ms, step=1.0, vars=()):
        """[(t_ms, (pin levels..., var truth values...))] every step ms for ms, the first one at 0 (before anything new can act)."""
        now = lambda: ((s.bus.now - t0) / 1000, tuple(s.pin(o) for o in outs) + tuple(int(bool(s.var(x))) for x in vars))
        t0 = s.bus.now; out = [now()]
        while s.bus.now < t0 + ms * 1000: s.bus.run_for(step); out.append(now())
        return out
    def ok_bus(s):
        c = s.b.counters(); return c['rx_overruns'] == 0 and c['tx_timeouts'] == 0 and not s.b.flags()['fatal']

# ---- parameter helpers (index / sub numbers: core/param_defs.h)
def canin(r, k, can_id, start, length=1, op=EQ, operand=1.0, factor=1.0, offset=0.0, signed=0, be=0, mode=MOMENTARY, ext=0, timeout_ms=0):
    for sub, val in [(3, ext), (4, can_id), (5, start), (6, length), (7, float(factor)), (8, float(offset)), (9, be), (10, signed),
                     (11, op), (12, float(operand)), (13, mode), (2, timeout_ms or 1000), (1, 1 if timeout_ms else 0), (0, 1)]:
        r.W(0x1300 + k, sub, val)
def switch(r, k, mode=MOMENTARY): canin(r, k, SW_ID, k, mode=mode)        # CAN switch k = bit k of 0x4F0
def value(r, k, byte, **kw): canin(r, k, VAL_ID, 8 * byte, length=16, op=GT, operand=-1e9, **kw)   # 16-bit number
def vi(r, k, v0, op0, v1, op1=AND, v2=0, n=(0, 0, 0), mode=MOMENTARY):
    for sub, val in [(1, n[0]), (2, v0), (3, op0), (4, n[1]), (5, v1), (6, op1), (7, n[2]), (8, v2), (9, mode), (0, 1)]: r.W(0x1400 + k, sub, val)
def cond(r, k, var, op, arg):
    for sub, val in [(1, var), (2, op), (3, float(arg)), (0, 1)]: r.W(0x1500 + k, sub, val)
def timer(r, k, var, mode, ms, reset=0):
    for sub, val in [(1, var), (2, reset), (3, mode), (4, ms), (0, 1)]: r.W(0x1A00 + k, sub, val)
def flasher(r, k, var, on_ms, off_ms, single=0):
    for sub, val in [(1, var), (2, on_ms), (3, off_ms), (4, single), (0, 1)]: r.W(0x1700 + k, sub, val)
def math(r, k, op, a, b=0, const=0.0, factor=1.0, offset=0.0):
    for sub, val in [(1, op), (2, a), (3, b), (4, float(const)), (5, float(factor)), (6, float(offset)), (0, 1)]: r.W(0x1C00 + k, sub, val)
def output(r, o, var, limit=7.5, inrush=15.0, inrush_ms=None, reset_mode=None, reset_ms=None, reset_limit=None, primary=None,
           trip_ms=None, min_a=None, min_ms=None):
    # custom block 0x7D00 + o (PRO_FEATURES): sub 0 trip time ms (P1), 1 min current A, 2 min-current time ms (P2)
    for sub, val in [(0, trip_ms), (1, None if min_a is None else float(min_a)), (2, min_ms)]:
        if val is not None: r.W(0x7D00 + o, sub, val)
    subs = [(1, var), (2, float(limit)), (3, float(inrush))]
    if inrush_ms is not None: subs.append((4, inrush_ms))
    if reset_mode is not None: subs.append((5, reset_mode))
    if reset_ms is not None: subs.append((6, reset_ms))
    if reset_limit is not None: subs.append((7, reset_limit))
    if primary is not None: subs.append((17, primary & 0xFFFFFFFF))
    for sub, val in subs + [(0, 1)]: r.W(0x1000 + o, sub, val)
def pwm(r, o, duty=None, freq=100, soft_ms=None, var=None, denom=1, min_dc=0):
    subs = [(13, freq), (16, min_dc)]
    if duty is not None: subs += [(12, duty), (10, 0)]
    if var is not None: subs += [(11, var), (15, denom), (10, 1)]
    if soft_ms is not None: subs += [(14, soft_ms), (9, 1)]
    for sub, val in subs + [(8, 1)]: r.W(0x1000 + o, sub, val)

def edges(samples, i=0):
    """(t_ms, new level) for every change of channel i."""
    out = []; last = samples[0][1][i]
    for t, lv in samples:
        if lv[i] != last: out.append((t, lv[i])); last = lv[i]
    return out
def duty_freq(samples, i=0):
    e = edges(samples, i); rises = [t for t, l in e if l == 1]
    if len(rises) < 3: return None, None
    per = (rises[-1] - rises[0]) / (len(rises) - 1)
    span = [lv[i] for t, lv in samples if rises[0] <= t < rises[-1]]
    return round(100.0 * sum(span) / len(span), 1), round(1000.0 / per, 1)

# ====================================================================== F1 logic: AND / OR / NOR / NOT / NAND / XOR
print('--- F1 logic (virtual inputs)')
r = Rig(); v = r.v
check('var-map layout used by this file matches the firmware (VAR_MAP_SIZE)', r.b.counters()['var_map'] == v.size, (r.b.counters()['var_map'], v.size))
switch(r, 0); switch(r, 1); switch(r, 2)                   # A, B, C = CAN switches
A, B, C = v.can(0), v.can(1), v.can(2)
vi(r, 0, A, AND, B)                                        # AND
vi(r, 1, A, OR, B)                                         # OR
vi(r, 2, A, NOR, B)                                        # NOR
vi(r, 3, A, OR, B, n=(1, 1, 0))                            # NAND = !A OR !B
vi(r, 4, A, OR, B, AND, v.vi(0), n=(0, 0, 1))              # XOR = (A OR B) AND NOT (A AND B): one more virtual input
vi(r, 5, A, AND, B, OR, C)                                 # three terms: (A AND B) OR C
vi(r, 6, A, AND, v.TRUE, n=(1, 0, 0))                      # NOT A
for o in range(7): output(r, o, v.vi(o))
want = {0: lambda a, b, c: a and b, 1: lambda a, b, c: a or b, 2: lambda a, b, c: not (a or b), 3: lambda a, b, c: not (a and b),
        4: lambda a, b, c: a != b, 5: lambda a, b, c: (a and b) or c, 6: lambda a, b, c: not a}
bad = []
for a in (0, 1):
    for b_ in (0, 1):
        for c in (0, 1):
            r.sw(0, a); r.sw(1, b_); r.sw(2, c); r.run(40)
            got = [r.pin(o) for o in range(7)]; exp = [int(bool(want[o](a, b_, c))) for o in range(7)]
            if got != exp: bad.append(((a, b_, c), got, exp))
check('logic on output pins, all 8 input combinations: AND, OR, NOR, NAND (NOT inputs), XOR (2 virtual inputs), (A AND B) OR C, NOT', not bad, bad)

# isTrue / compare operators on a CAN value (conditions; vendor: =, !=, <, <=, >, >=, bit test)
value(r, 8, 0)
ops = [EQ, NE, GT, LT, GE, LE, BAND, BNAND]; args = [50, 50, 50, 50, 50, 50, 4, 4]
for k, (op, arg) in enumerate(zip(ops, args)): cond(r, k, v.canval(8), op, arg)
table = {}; shown = {}
for x in (49, 50, 51, 4, 3):
    r.val16(0, x); r.rx.clear(); r.run(240); table[x] = [int(bool(r.var(v.cond(k)))) for k in range(8)]
    shown[x] = [[f for f in r.rx if f.id == r.base + 2 + 6][-1].data[4] >> k & 1 for k in range(8)]           # msg 6 bytes 4-7: one bit per condition (boards/custompdm_a/msg.cpp)
    if x == 4: and4 = r.var(v.cond(6))
exp = {49: [0, 1, 0, 1, 0, 1, 0, 1], 50: [1, 0, 0, 0, 1, 1, 0, 1], 51: [0, 1, 1, 0, 1, 0, 0, 1], 4: [0, 1, 0, 1, 0, 1, 1, 0], 3: [0, 1, 0, 1, 0, 1, 0, 1]}
check('conditions on a CAN number: =, !=, >, <, >=, <= at 49 / 50 / 51, bit test (AND / NAND 0x04) at 4 / 3 (true = non-zero)', table == exp, table)
check('conditions: the screen and CAN show the same as the logic uses, and a true bit test is 1 (stock: the masked number, 4, shown as off)', shown == table and and4 == 1, (shown[4], table[4], and4))
check('F1: no CAN overruns / time-outs, no fatal error', r.ok_bus())

# ====================================================================== F2 toggle, set / reset latch, hysteresis, edges
print('--- F2 toggle, latch, hysteresis, edges')
r = Rig(); v = r.v
switch(r, 0, mode=LATCHING)                                # CAN switch in latching mode: each press toggles
output(r, 0, v.can(0))
seq = []
for _ in range(2):
    r.sw(0, 1); r.run(60); seq.append(r.pin(0)); r.sw(0, 0); r.run(60); seq.append(r.pin(0))
check('toggle (CAN input latching mode): press on, release stays on, press off, release stays off', seq == [1, 1, 0, 0], seq)
# physical input in latching mode (push button on IN_1, 20 ms debounce)
for sub, val in [(1, LATCHING), (4, 0), (0, 1)]: r.W(0x1200 + 0, sub, val)
r.b.set_input(0, 'gnd'); r.run(100); output(r, 1, v.di(0)); seq = []
for _ in range(2):
    r.b.set_input(0, '12v'); r.run(60); seq.append(r.pin(1)); r.b.set_input(0, 'gnd'); r.run(60); seq.append(r.pin(1))
r.b.set_input(0, '12v'); r.run(10); r.b.set_input(0, 'gnd'); r.run(60); seq.append(r.pin(1))   # 10 ms bounce: ignored
check('toggle (digital input latching mode, 20 ms debounce): two presses = on then off; a 10 ms blip is ignored', seq == [1, 1, 0, 0, 0], seq)
# set / reset latch: VI = (SET OR itself) AND NOT RESET (reset wins)
switch(r, 1); switch(r, 2)
vi(r, 0, v.can(1), OR, v.vi(0), AND, v.can(2), n=(0, 0, 1)); output(r, 2, v.vi(0)); seq = []
for s_, rs in [(1, 0), (0, 0), (0, 1), (0, 0), (1, 1), (0, 1), (0, 0)]:
    r.sw(1, s_); r.sw(2, rs); r.run(40); seq.append(r.pin(2))
check('set / reset latch (one virtual input reading itself): set on, holds, reset off, stays off, set + reset = off (reset wins)', seq == [1, 1, 0, 0, 0, 0, 0], seq)
# hysteresis: on at >= 95, off at <= 90 (two conditions + one latch virtual input), like a fan on coolant temperature
value(r, 8, 0); cond(r, 0, v.canval(8), GE, 95); cond(r, 1, v.canval(8), LE, 90)
vi(r, 1, v.cond(0), OR, v.vi(1), AND, v.cond(1), n=(0, 0, 1)); output(r, 3, v.vi(1)); seq = []
for x in (85, 94, 95, 93, 91, 90, 92, 96, 89):
    r.val16(0, x); r.run(40); seq.append((x, r.pin(3)))
check('hysteresis on a CAN value (on >= 95, off <= 90): off to 94, on at 95, stays on 93 / 91, off at 90, stays off at 92, on at 96, off at 89',
      [p for _, p in seq] == [0, 0, 1, 1, 1, 0, 0, 1, 0], seq)
# edges: rising-edge pulse and falling-edge pulse (timer one-shot, 100 ms), counter on both edges
switch(r, 3); timer(r, 0, v.can(3), PULSE_ONESHOT, 100)
vi(r, 2, v.can(3), AND, v.TRUE, n=(1, 0, 0)); timer(r, 1, v.vi(2), PULSE_ONESHOT, 100)
output(r, 4, v.tm(0)); output(r, 5, v.tm(1))
for sub, val in [(1, v.can(3)), (2, 0), (3, 0), (4, 0), (5, 255), (6, BOTH), (0, 1)]: r.W(0x1600, sub, val)
r.run(300); c0 = r.var(v.cnt(0))
r.sw(3, 1); s_on = r.sample([4, 5], 400); r.sw(3, 0); s_off = r.sample([4, 5], 400)
e_r = edges(s_on, 0); e_f = edges(s_off, 1)
pr = e_r[1][0] - e_r[0][0] if len(e_r) == 2 else None; pf = e_f[1][0] - e_f[0][0] if len(e_f) == 2 else None
check('edge pulses: rising edge -> one 100 ms pulse on OUT5, falling edge -> one 100 ms pulse on OUT6 (2 ms cycle tolerance)',
      pr is not None and pf is not None and abs(pr - 100) <= 4 and abs(pf - 100) <= 4 and not any(l[1] for _, l in s_on) and not any(l[0] for _, l in s_off), (e_r, e_f))
check('edge counter (both edges): +2 for one press and release', r.var(v.cnt(0)) - c0 == 2, (c0, r.var(v.cnt(0))))
check('F2: no CAN overruns / time-outs, no fatal error', r.ok_bus())

# ====================================================================== F3 timers
print('--- F3 timers')
r = Rig(); v = r.v
for k in range(5): switch(r, k)
timer(r, 0, v.can(0), ON_DELAY, 500)                       # e.g. fuel pump prime / delayed fan
timer(r, 1, v.can(1), OFF_DELAY, 1000)                     # courtesy light stays on after the door closes
timer(r, 2, v.can(2), PULSE_RETRIG, 300)
timer(r, 3, v.can(3), PULSE_ONESHOT, 300, reset=v.can(4))
for o in range(4): output(r, o, v.tm(o))
r.run(100)
def lag(smp, out_i, var_i):
    """ms from the first edge of the CAN switch (as the firmware saw it) to each edge of the output."""
    ev = edges(smp, var_i); eo = edges(smp, out_i)
    return [(round(t - ev[0][0]), l) for t, l in eo] if ev else None
r.sw(0, 1); s1_ = r.sample([0], 300, vars=[v.can(0)]); r.sw(0, 0); r.run(50)                  # 300 ms press: no output
r.sw(0, 1); s2_ = r.sample([0], 800, vars=[v.can(0)]); r.sw(0, 0); r.run(50); off_ = r.pin(0)
e = lag(s2_, 0, 1)
check('on delay 500 ms: a 300 ms input gives nothing; a held input switches on 500 ms (+0..4 ms) after the switch, off with it',
      not edges(s1_, 0) and len(e) == 1 and 500 <= e[0][0] <= 504 and off_ == 0, (edges(s1_, 0), e))
r.sw(1, 1); r.run(50); on_ = r.pin(1); r.sw(1, 0); s_ = r.sample([1], 1300, vars=[v.can(1)]); e = lag(s_, 0, 1)
check('off delay 1000 ms: on with the input, stays on 1000 ms (+0..4 ms) after it goes off', on_ == 1 and len(e) == 1 and 1000 <= e[0][0] <= 1004, (on_, e))
r.sw(2, 1); r.run(25); r.sw(2, 0); r.run(175); r.sw(2, 1); s_ = r.sample([2], 400, vars=[v.can(2)]); r.sw(2, 0); e = lag(s_, 0, 1)
check('pulse, retriggerable 300 ms: a second edge 200 ms in restarts it (off 300 ms after the second edge, +0..4 ms)', len(e) == 1 and 300 <= e[0][0] <= 304, e)
r.sw(3, 0); r.run(400)
r.sw(3, 1); s_ = r.sample([3], 25, vars=[v.can(3)]); r.sw(3, 0); s_ += [(t + 25, l) for t, l in r.sample([3], 175, vars=[v.can(3)])]
r.sw(3, 1); s_ += [(t + 200, l) for t, l in r.sample([3], 300, vars=[v.can(3)])]; r.sw(3, 0); e = lag(s_, 0, 1)
r.run(300); r.sw(3, 1); r.run(25); r.sw(3, 0); r.run(50); r.sw(4, 1); r.run(25); cut = r.pin(3); r.sw(4, 0); r.run(300)
check('pulse, one-shot 300 ms: a second edge 200 ms in is ignored (off 300 ms after the first edge, +0..4 ms); the reset input cuts a running pulse',
      e is not None and [l for _, l in e] == [1, 0] and e[0][0] <= 4 and 300 <= e[1][0] <= 304 and cut == 0, (e, cut))
check('F3: no CAN overruns / time-outs, no fatal error', r.ok_bus())

# ====================================================================== F4 turn signals and hazards
print('--- F4 turn signals, hazards, lane-change flash')
r = Rig(); v = r.v
L, R_, HAZ, LANE = 0, 1, 2, 3
for k in (L, R_, HAZ): switch(r, k)
switch(r, LANE)
# one shared flasher, so left, right and hazard always flash in step (ECUMaster blinker module: left / right / hazard)
timer(r, 0, v.can(LANE), PULSE_ONESHOT, 1800)              # lane-change tap: 3 flashes (3 periods of 2 x 352 ms - 1 off)
vi(r, 0, v.can(L), OR, v.can(R_), OR, v.can(HAZ))          # any request
vi(r, 1, v.vi(0), OR, v.tm(0))
flasher(r, 0, v.vi(1), 350, 350)
vi(r, 2, v.can(L), OR, v.can(HAZ), AND, v.fl(0))           # left lamps
vi(r, 3, v.can(R_), OR, v.can(HAZ), AND, v.fl(0))          # right lamps
vi(r, 4, v.tm(0), AND, v.fl(0))                            # lane-change flashes go to the left side here
vi(r, 5, v.vi(2), OR, v.vi(4))
output(r, 0, v.vi(5)); output(r, 1, v.vi(3))
r.run(1000)
r.sw(L, 1); s_ = r.sample([0, 1], 3000, vars=[v.can(L)]); r.sw(L, 0); r.run(30); off_now = r.pin(0)
d, f = duty_freq(s_, 0); e = lag(s_, 0, 2)
check('left signal: left lamps flash at about 1.4 Hz, 50 % (350 / 350 ms), first flash within 6 ms of the switch (3 logic cycles); right lamps stay off; off at once with the switch',
      d is not None and 47 <= d <= 53 and 1.35 <= f <= 1.45 and e[0][0] <= 6 and not any(l[1] for _, l in s_) and off_now == 0, (d, f, e[:2]))
info['turn_signal_duty_freq'] = (d, f)
r.run(1000); r.sw(HAZ, 1); s_ = r.sample([0, 1], 3000); r.sw(HAZ, 0); r.run(30)
e0, e1 = edges(s_, 0), edges(s_, 1)
check('hazard: both sides flash, edges on the same 1 ms sample (in step)', len(e0) >= 6 and e0 == e1, (e0[:4], e1[:4]))
r.run(1000); r.sw(HAZ, 1); r.sw(L, 1); s_ = r.sample([0, 1], 2000); r.sw(HAZ, 0); r.sw(L, 0)
check('hazard with the left signal also on: both sides still flash in step', edges(s_, 0) == edges(s_, 1) and len(edges(s_, 0)) >= 4)
r.run(1500); r.sw(LANE, 1); s_ = r.sample([0, 1], 100); r.sw(LANE, 0); s_ += [(t + 100, l) for t, l in r.sample([0, 1], 2900)]
n = len([1 for t, l in edges(s_, 0) if l == 1]) + s_[0][1][0]
check('lane-change tap (100 ms): exactly 3 flashes on the left (vendor "comfort blink"), from a one-shot timer + the flasher; right side dark',
      n == 3 and r.pin(0) == 0 and not any(l[1] for _, l in s_), edges(s_, 0))
check('F4: no CAN overruns / time-outs, no fatal error', r.ok_bus())

# ====================================================================== F5 counters: a multi-position mode button
print('--- F5 counters')
r = Rig(); v = r.v
switch(r, 0); switch(r, 1)
# counter 0: inc on rising edge of switch 0, 0..3 wrap, hold switch 0 for 2 s -> back to 0; switch 1 resets
for sub, val in [(1, v.can(0)), (2, 0), (3, v.can(1)), (4, 0), (5, 3), (6, RISING), (7, RISING), (8, RISING), (9, 1), (10, 1), (11, 2000), (0, 1)]: r.W(0x1600, sub, val)
for k in range(4): cond(r, k, v.cnt(0), EQ, k); output(r, k, v.cond(k))
r.run(100); seq = []
for _ in range(5):
    r.sw(0, 1); r.run(50); r.sw(0, 0); r.run(50); seq.append((int(r.var(v.cnt(0))), [r.pin(o) for o in range(4)]))
check('counter as a 4-position mode button: 1, 2, 3, wrap to 0, 1; exactly one mode output on each time',
      [c for c, _ in seq] == [1, 2, 3, 0, 1] and all(p == [int(o == c) for o in range(4)] for c, p in seq), seq)
r.sw(1, 1); r.run(50); r.sw(1, 0); r.run(50); a = int(r.var(v.cnt(0)))
r.sw(0, 1); r.run(50); r.sw(0, 0); r.run(50); r.sw(0, 1); r.run(2300); b = int(r.var(v.cnt(0))); r.sw(0, 0); r.run(50)
check('counter reset input -> 0; holding the button 2 s (hold-to-reset) -> 0', a == 0 and b == 0, (a, b))
# The same button used the way a driver uses it: first press long after key on, presses further apart than the hold time.
def press(ms): r.sw(0, 1); r.run(ms); r.sw(0, 0); r.run(50); return int(r.var(v.cnt(0)))
r = Rig(); v = r.v; switch(r, 0); switch(r, 1); r.run(3000)
for sub, val in [(1, v.can(0)), (2, 0), (3, v.can(1)), (4, 0), (5, 3), (6, RISING), (7, RISING), (8, RISING), (9, 1), (10, 1), (11, 2000), (0, 1)]: r.W(0x1600, sub, val)
r.run(100); seq = []
for _ in range(5): seq.append(press(100)); r.run(2500)
check('counter with hold-to-reset (2 s): presses 2.6 s apart, the first 3 s after power-up, still count 1, 2, 3, 0, 1', seq == [1, 2, 3, 0, 1], seq)
press(100); r.sw(0, 1); r.run(1900); a = int(r.var(v.cnt(0))); r.run(200); b = int(r.var(v.cnt(0))); r.sw(0, 0); r.run(50); c = press(100)
check('counter hold-to-reset: 1.9 s keeps the count, 2.1 s resets it, the next press counts 1', (a, b, c) == (3, 0, 1), (a, b, c))
r.W(0x1600, 6, FALLING); r.run(2500); seq = [press(1900), press(100)]; r.sw(0, 1); r.run(2100); b = int(r.var(v.cnt(0))); r.sw(0, 0); r.run(50); c = int(r.var(v.cnt(0)))
check('counter on the button release (falling edge): counts after a 1.9 s and a 0.1 s press; a 2.1 s hold resets it and that release does not count',
      (seq, b, c) == ([2, 3], 0, 0), (seq, b, c))
check('F5: no CAN overruns / time-outs, no fatal error', r.ok_bus())

# ====================================================================== F6 math, linear fan PWM from coolant temperature, lookup table (gap)
print('--- F6 math, fan PWM from coolant temperature, lookup table')
r = Rig(); v = r.v
value(r, 8, 0); value(r, 9, 2)                             # A = bytes 0-1, B = bytes 2-3 of 0x4F1
A_, B_ = v.canval(8), v.canval(9)
math(r, 0, M_ADD, A_, B_); math(r, 1, M_SUB, A_, B_); math(r, 2, M_MUL, A_, B_); math(r, 3, M_DIV, A_, B_)
math(r, 4, M_MIN, A_, B_); math(r, 5, M_MAX, A_, B_); math(r, 6, M_AVG, A_, B_); math(r, 7, M_ADD, A_, 0, const=10, factor=0.5, offset=-3)
got = {}
for a, b_ in [(30, 6), (7, 0)]:
    r.val16(0, a); r.val16(2, b_); r.run(40); got[(a, b_)] = [round(r.var(v.math(k)), 3) for k in range(8)]
exp = {(30, 6): [36, 24, 180, 5, 6, 30, 18, 17], (7, 0): [7, 7, 0, 0, 0, 7, 3.5, 5.5]}
check('math blocks on two CAN numbers: + - x / min max average, constant B with factor / offset ((A + 10) x 0.5 - 3); divide by 0 = 0', got == exp, got)
# fan PWM duty from coolant temperature, 2-point linear map: duty = clamp((T - 80) x 5, 20, 100) % at 200 Hz
math(r, 0, M_SUB, A_, 0, const=80, factor=5); math(r, 1, M_MIN, v.math(0), 0, const=100); math(r, 2, M_MAX, v.math(1), 0, const=20)
for k in range(3, 8): r.W(0x1C00 + k, 0, 0)
output(r, 0, v.TRUE); pwm(r, 0, var=v.math(2), denom=1, freq=200)
fan = {}
for t in (70, 85, 90, 96, 110):
    r.val16(0, t); r.run(60); fan[t] = duty_freq(r.sample([0], 30, step=0.05))
check('fan PWM from coolant temperature (linear, math blocks): 70 C -> 20 % (floor), 85 -> 25 %, 90 -> 50 %, 96 -> 80 %, 110 -> 100 % (always on); 200 Hz',
      all(abs(fan[t][0] - d) <= 1.5 and abs(fan[t][1] - 200) <= 2 for t, d in [(70, 20), (85, 25), (90, 50), (96, 80)]) and fan[110] == (None, None) and r.pin(0) == 1, fan)
info['fan_linear_duty'] = fan
# T1 (docs/feature-parity.md): vendor 1D table (ECUMaster 2D table p. 111). Custom block 0x7E00 + n: sub 0 enable,
# 1 input var, 2 points, 3..10 x[0..7], 11..18 y[0..7]; output var = v.tab(n) (end of the var map)
def table(r, n, var, xs, ys, enable=1, points=None):
    for sub, val in ([(1, var), (2, len(xs) if points is None else points)] + [(3 + i, float(x)) for i, x in enumerate(xs)]
                     + [(11 + i, float(y)) for i, y in enumerate(ys)] + [(0, enable)]):
        r.W(0x7E00 + n, sub, val)
def tab_at(r, n, xs_):
    """table n output for each coolant temperature in xs_ (CAN input 10, 0.1 C per count, signed)"""
    out = {}
    for t in xs_:
        r.val16(4, round(t * 10), signed=True); r.run(20); out[t] = round(r.var(v.tab(n)), 2)
    return out
dflt = [r.tool.read(r.base, 0x7E00 + n, s_) for n in range(4) for s_ in range(19)]
check('T1 factory default: the 4 tables are empty (every sub of 0x7E00-0x7E03 reads 0) and their outputs read 0',
      dflt == [0] * 76 and [r.var(v.tab(n)) for n in range(4)] == [0, 0, 0, 0], [d for d in dflt if d])
value(r, 10, 4, factor=0.1, signed=1); T_ = v.canval(10)  # coolant temperature, 0.1 C per count, bytes 4-5 of 0x4F1
table(r, 0, T_, [80, 85, 90, 95, 100], [0, 30, 40, 70, 100])   # 80 C 0 %, 85 C 30 %, 90 C 40 %, 95 C 70 %, 100 C 100 %
pwm(r, 0, var=v.tab(0), denom=1, freq=200)
tab = {}
for t in (82.5, 92.5, 97):
    r.val16(4, round(t * 10)); r.run(60); tab[t] = duty_freq(r.sample([0], 30, step=0.05))[0]
check('T1: 1D lookup table (5 points, interpolated) drives the fan duty: 82.5 C -> 15 %, 92.5 C -> 55 %, 97 C -> 82 % (200 Hz PWM)',
      all(abs((tab[t] or 0) - d) <= 1.5 for t, d in [(82.5, 15), (92.5, 55), (97, 82)]), tab)
got = tab_at(r, 0, (81, 85, 87.5, 99.9))
check('T1: linear interpolation between points (81 C -> 6, 85 -> 30 on a point, 87.5 -> 35, 99.9 -> 99.4)', got == {81: 6, 85: 30, 87.5: 35, 99.9: 99.4}, got)
table(r, 1, T_, [0, 50, 100], [20, 60, 10])                 # 3 points, a falling segment, first y not 0
got = tab_at(r, 1, (-10, 0, 25, 75, 100, 150))
check('T1: held at the end values outside the x range (-10 C -> 20 = y1, 150 C -> 10 = y3); rising and falling segments (25 -> 40, 75 -> 35)',
      got == {-10: 20, 0: 20, 25: 40, 75: 35, 100: 10, 150: 10}, got)
table(r, 3, T_, [0, 10, 20, 30, 40, 50, 60, 70], [0, 1, 4, 9, 16, 25, 36, 49])   # all 8 points
got = tab_at(r, 3, (5, 65, 70, 80))
check('T1: an 8-point table (x 0-70, y = x^2 / 100): 5 -> 0.5, 65 -> 42.5, 70 -> 49, 80 -> 49 (held)', got == {5: 0.5, 65: 42.5, 70: 49, 80: 49}, got)
table(r, 2, T_, [10, 5, 20], [1, 2, 3]); r.val16(4, 125); r.run(20); uns = r.var(v.tab(2))
for sub, val in [(3 + 1, 10.0)]: r.W(0x7E02, sub, val)    # x2 = x1: not rising either
r.run(20); same = r.var(v.tab(2)); r.W(0x7E02, 4, 15.0); r.run(20); fixed = round(r.var(v.tab(2)), 2)
check('T1: an unsorted table (x 10, 5, 20) or one with two equal x gives 0 (safe, like a disabled math block); once x rises (10, 15, 20) the same table works (12.5 C -> 1.5)',
      uns == 0 and same == 0 and fixed == 1.5, (uns, same, fixed))
r.W(0x7E02, 2, 1); r.run(20); one = r.var(v.tab(2)); r.W(0x7E02, 2, 0); r.run(20); zero = r.var(v.tab(2))
nine = r.tool.write(r.base, 0x7E02, 2, 9); r.W(0x7E02, 2, 3); r.W(0x7E02, 0, 0); r.run(20); off_ = r.var(v.tab(2)); r.W(0x7E02, 0, 1); r.run(20); on_ = r.var(v.tab(2))
check('T1: 1 or 0 points (empty) give 0; 9 points is refused (no write reply); a disabled table gives 0, enabled again it works',
      one == 0 and zero == 0 and nine is None and r.tool.read(r.base, 0x7E02, 2) == 3 and off_ == 0 and round(on_, 2) == 1.5, (one, zero, nine, off_, on_))
cond(r, 0, v.tab(0), GE, 50); r.val16(4, 940); r.run(20); hi = r.var(v.cond(0)); r.val16(4, 900); r.run(20); lo = r.var(v.cond(0))
check('T1: a table output is a normal var: a condition on it (table 1 >= 50) is true at 94 C (64) and false at 90 C (40)', hi == 1 and lo == 0, (hi, lo))
check('F6: no CAN overruns / time-outs, no fatal error', r.ok_bus())

# ====================================================================== F7 PWM outputs: duty, frequency, soft start, variable duty
print('--- F7 PWM outputs')
r = Rig(); v = r.v
switch(r, 0); value(r, 8, 0)
output(r, 0, v.can(0)); pwm(r, 0, duty=30, freq=100)
output(r, 1, v.can(0)); pwm(r, 1, duty=75, freq=400)
output(r, 2, v.can(0)); pwm(r, 2, var=v.canval(8), denom=1, freq=150, min_dc=10)
r.val16(0, 40); r.sw(0, 1); r.run(100); smp = r.sample([0, 1, 2], 60, step=0.05)
pf = [duty_freq(smp, i) for i in range(3)]
check('fixed duty: OUT1 30 % at 100 Hz, OUT2 75 % at 400 Hz (vendor range 4-400 Hz); OUT3 duty from a CAN value (40 %) at 150 Hz',
      abs(pf[0][0] - 30) <= 1 and abs(pf[0][1] - 100) <= 1 and abs(pf[1][0] - 75) <= 2 and abs(pf[1][1] - 400) <= 4 and abs(pf[2][0] - 40) <= 1 and abs(pf[2][1] - 150) <= 2, pf)
r.val16(0, 65); r.run(50); d65 = duty_freq(r.sample([2], 40, step=0.05))[0]; r.val16(0, 3); r.run(50); d3 = duty_freq(r.sample([2], 40, step=0.05))[0]
check('variable duty follows the CAN value (65 %) and is floored at the minimum duty (3 % asked -> 10 %)', abs(d65 - 65) <= 1 and abs(d3 - 10) <= 1, (d65, d3))
r.sw(0, 0); r.run(100); pwm(r, 0, duty=100, freq=100, soft_ms=1000)
r.sw(0, 1); s_ = r.sample([0], 1300, step=0.05, vars=[v.can(0)])
t_on = edges(s_, 1)[0][0]
win = lambda a, b: [lv[0] for t, lv in s_ if t_on + a <= t < t_on + b]
ramp = [round(100 * sum(win(a, a + 50)) / len(win(a, a + 50))) for a in (200, 450, 700, 1100)]
check('soft start 1000 ms to 100 %: duty about 22 / 47 / 72 % in the windows at 200 / 450 / 700 ms, then fully on after 1000 ms',
      abs(ramp[0] - 22) <= 6 and abs(ramp[1] - 47) <= 6 and abs(ramp[2] - 72) <= 6 and ramp[3] == 100, ramp)
info['soft_start_ramp'] = ramp
check('F7: no CAN overruns / time-outs, no fatal error', r.ok_bus())

# ====================================================================== F8 wiper: slow / fast / park / intermittent / wash
print('--- F8 wiper')
r = Rig(); v = r.v
SLOW, FAST, INT, WASH = 0, 1, 2, 3
for k in (SLOW, FAST, INT, WASH): switch(r, k)
for sub, val in [(1, MOMENTARY), (2, 0), (3, 0), (4, 0), (0, 1)]: r.W(0x1200 + 1, sub, val)    # IN_2 = park switch: no invert, no debounce, no pull (driven both ways)
for sub, val in [(1, 0), (2, v.can(SLOW)), (3, v.can(FAST)), (4, v.can(INT)), (7, v.di(1)), (8, 1), (10, v.can(WASH)), (11, 3), (20, 1500), (0, 1)]:
    r.W(0x1900, sub, val)                                  # DigIn mode; park switch closed (high) in the park zone; 3 wipes after wash; delay 1.5 s
output(r, 0, v.wiper('slow')); output(r, 1, v.wiper('fast')); output(r, 2, v.can(WASH))   # OUT1 motor run, OUT2 high speed, OUT3 washer pump
class Motor:
    """Wiper motor + park cam: one turn = 1.0 s slow / 0.6 s fast; park contact closed for the first 10 % of a turn."""
    def __init__(s, r): s.r = r; s.pos = 0.02; s.turns = 0; s.r.b.set_input(1, '12v')
    def step(s, ms):
        on, fast = s.r.pin(0), s.r.pin(1)
        if on:
            p = s.pos + ms / (600.0 if fast else 1000.0)
            if int(p) > int(s.pos): s.turns += 1
            s.pos = p
        s.r.b.set_input(1, '12v' if (s.pos % 1.0) < 0.10 else 'gnd')
    def run(s, ms, rec=None):
        for _ in range(int(ms)):
            s.r.run(1); s.step(1)
            if rec is not None: rec.append((s.r.pin(0), s.r.pin(1), round(s.pos % 1.0, 3)))
m = Motor(r); m.run(300)
r.sw(SLOW, 1); m.run(2500); t_slow = m.turns; r.sw(SLOW, 0); rec = []; m.run(1500, rec)
check('slow: motor runs (OUT1 on, OUT2 off) about 2.5 turns in 2.5 s; switched off mid-wipe it carries on to park and stops inside the park zone',
      t_slow in (2, 3) and rec[0][0] == 1 and rec[-1][0] == 0 and rec[-1][2] < 0.10 and not any(x[1] for x in rec), (t_slow, rec[0], rec[-1]))
r.sw(FAST, 1); m.turns = 0; rec = []; m.run(1800, rec); r.sw(FAST, 0); m.run(1500)
check('fast: OUT1 + OUT2 on (relay-style speed select), about 3 turns in 1.8 s, parks after the switch is off',
      all(x[0] and x[1] for x in rec[100:]) and m.turns in (2, 3) and r.pin(0) == 0 and (m.pos % 1) < 0.10, (m.turns, round(m.pos % 1, 3)))
r.sw(INT, 1); rec = []; m.run(6000, rec); r.sw(INT, 0); m.run(1500)
starts = [i for i in range(1, len(rec)) if rec[i][0] and not rec[i - 1][0]]
gaps = [starts[i + 1] - starts[i] for i in range(len(starts) - 1)]
check('intermittent (delay 1.5 s): one wipe, park, pause, wipe again: wipe starts about 2.5 s apart (1 s turn + 1.5 s pause), parked at the end',
      len(starts) >= 2 and all(2400 <= g <= 2700 for g in gaps) and r.pin(0) == 0, (starts, gaps))
r.sw(WASH, 1); m.turns = 0; m.run(800); pump = r.pin(2); r.sw(WASH, 0); m.run(5000)
check('wash: washer pump on with the switch, wiper runs and gives 3 more wipes after release, then parks (vendor "wash wipe cycles")',
      pump == 1 and m.turns in (3, 4) and r.pin(0) == 0 and (m.pos % 1) < 0.10, (pump, m.turns, round(m.pos % 1, 3)))
info['wash_turns'] = m.turns
# The other two ways to drive it: one speed number (position knob), and an on switch plus that number. Map: 0 park, 1 and 2 pauses, 3 slow, 4 fast.
value(r, 5, 0); r.W(0x1900, 0, 0)
for sub, val in [(1, 1), (2, 0), (3, 0), (4, 0), (6, v.canval(5)), (12, 0), (13, 3), (14, 4), (15, 1), (16, 2), (20, 1500), (21, 600), (0, 1)]: r.W(0x1900, sub, val)
output(r, 2, v.wiper('wash')); m.run(1500); got = []
for pos in (3, 4, 3, 0):
    r.val16(0, pos); m.run(1500); got.append((r.pin(0), r.pin(1)))
check('wiper speed knob: slow, fast, slow, park', got == [(1, 0), (1, 1), (1, 0), (0, 0)] and (m.pos % 1) < 0.10, got)
pauses = []
for pos in (1, 2):
    r.val16(0, pos); rec = []; m.run(6500, rec); st = [i for i in range(1, len(rec)) if rec[i][0] and not rec[i - 1][0]]; pauses.append([b - a for a, b in zip(st, st[1:])][-1])
r.val16(0, 0); m.run(2500)
check('wiper speed knob: two pause positions, a wipe starts every 2.5 s and every 1.6 s; then parks', abs(pauses[0] - 2500) < 200 and abs(pauses[1] - 1600) < 200 and r.pin(0) == 0, pauses)
def wash(): m.turns = 0; r.sw(WASH, 1); m.run(800); p_ = r.pin(2); r.sw(WASH, 0); m.run(5000); return p_, m.turns, r.pin(0), r.pin(2), round(m.pos % 1, 3)
w_ = wash(); check('wiper speed knob at park, wash: washer output on with the switch, 3 more wipes after it, parked', w_[0] == 1 and w_[1] in (3, 4) and w_[2:4] == (0, 0) and w_[4] < 0.10, w_)
r.W(0x1900, 5, v.can(SLOW)); r.W(0x1900, 1, 2); r.val16(0, 3); m.run(500); off_ = r.pin(0); r.sw(SLOW, 1); m.run(1500); on_ = r.pin(0); r.sw(SLOW, 0); m.run(1500)
check('wiper on switch + speed number: runs only with the switch on, parks after it', (off_, on_, r.pin(0)) == (0, 1, 0) and (m.pos % 1) < 0.10, (off_, on_, r.pin(0)))
w_ = wash(); check('wiper on switch off, wash: washer output on with the switch, 3 more wipes after it, parked', w_[0] == 1 and w_[1] in (3, 4) and w_[2:4] == (0, 0) and w_[4] < 0.10, w_)
# The same wiper on a motor that needs time to spin up and coasts on after it is switched off (no brake: high-side outputs), and every
# mix of switch and wash / one-wipe button, in the three ways to drive it. Then a park switch that breaks.
SWIPE = 4; switch(r, SWIPE); r.W(0x1900, 9, v.can(SWIPE))
class RealMotor(Motor):
    def __init__(s, r, turn=1300.0, cam=0.08): super().__init__(r); s.turn, s.cam, s.w, s.stuck = turn, cam, 0.0, None
    def step(s, ms):
        want = (1.6 if s.r.pin(1) else 1.0) / s.turn if s.r.pin(0) else 0.0
        s.w += (want - s.w) * ms / 120.0; p = s.pos + s.w * ms
        if int(p) > int(s.pos): s.turns += 1
        s.pos = p; s.r.b.set_input(1, '12v' if (s.stuck if s.stuck is not None else (s.pos % 1.0) < s.cam) else 'gnd')
def knob(how, pos):                                        # 'park', 'slow', 'fast', 'inter' in the three ways
    if how == 0: [r.sw(k, int(n == pos)) for k, n in ((SLOW, 'slow'), (FAST, 'fast'), (INT, 'inter'))]
    else: r.val16(0, {'park': 0, 'inter': 1, 'slow': 3, 'fast': 4}[pos] if how == 1 or pos != 'park' else 3); r.sw(SLOW, int(pos != 'park'))
def parked(m): return r.pin(0) == 0 and r.pin(1) == 0 and (m.pos % 1) < m.cam + 0.16 and bool(r.var(v.wiper('park')))
for how, name in enumerate(('switches', 'speed number', 'on switch + speed number')):
    r.W(0x1900, 0, 0)
    if how == 0: [r.W(0x1900, k_, x_) for k_, x_ in ((2, v.can(SLOW)), (3, v.can(FAST)), (4, v.can(INT)))]
    else: [r.W(0x1900, k_, 0) for k_ in (2, 3, 4)]
    r.W(0x1900, 1, how); knob(how, 'park'); m = RealMotor(r); r.W(0x1900, 0, 1); m.run(3500); bad = []
    for pos in ('park', 'slow', 'fast', 'inter'):
        knob(how, pos); m.run(900); m.turns = 0; r.sw(WASH, 1); rec = []
        for _ in range(900): m.run(1); rec.append((r.pin(0), r.pin(2)))
        if sum(x[1] for x in rec[60:]) < 840: bad.append((pos, 'washer output on only', sum(x[1] for x in rec[60:]), 'of 840 ms'))
        if sum(x[0] for x in rec[60:]) < 840: bad.append((pos, 'wiper runs only', sum(x[0] for x in rec[60:]), 'of 840 ms'))
        r.sw(WASH, 0); m.run(6500); now_ = (r.pin(0), r.pin(1), r.pin(2))
        if pos != 'inter' and now_ != {'park': (0, 0, 0), 'slow': (1, 0, 0), 'fast': (1, 1, 0)}[pos]: bad.append((pos, 'after the wash', now_))
        if pos == 'inter' and (r.pin(2) or not r.var(v.wiper('inter'))): bad.append((pos, 'after the wash', now_))
        knob(how, 'park'); m.run(3500)
        if not parked(m): bad.append((pos, 'not parked', r.pin(0), round(m.pos % 1, 3)))
    check(f'wiper by {name}, motor that coasts: wash works from park, slow, fast and intermittent, the wiper goes on as before, then parks', not bad, bad)
    bad = []
    for at in range(0, 3000, 250):                          # switched off at any moment of an intermittent turn and its pause
        knob(how, 'inter'); m.run(1600 + at); knob(how, 'park'); m.run(3500)
        if not parked(m): bad.append((at, r.pin(0), round(m.pos % 1, 3)))
    check(f'wiper by {name}, motor that coasts: intermittent switched off at any moment, it parks', not bad, bad)
    bad = []
    for start in (0.0, 0.01, 0.05, 0.12):
        m.pos = start; m.w = 0; m.turns = 0; m.run(50); r.sw(SWIPE, 1); m.run(100); r.sw(SWIPE, 0); m.run(4000)
        if m.turns != 1 or not parked(m): bad.append((start, m.turns, round(m.pos % 1, 3)))
    check(f'wiper by {name}: the one-wipe button gives one whole wipe, wherever in the park zone the blade rests', not bad, bad)
    bad = []
    for stuck in (False, True):
        for pos in ('slow', 'inter', 'wash', 'swipe'):
            m.stuck = stuck
            if pos in ('wash', 'swipe'): k_ = WASH if pos == 'wash' else SWIPE; r.sw(k_, 1); m.run(500); r.sw(k_, 0)
            else: knob(how, pos); m.run(2500); knob(how, 'park')
            m.run(25000)
            if r.pin(0) or r.pin(2): bad.append((pos, 'park switch stuck ' + ('on' if stuck else 'off')))
    check(f'wiper by {name}, broken park switch: the motor stops by itself within 25 s of switching off', not bad, bad); m.stuck = None
    knob(how, 'park'); m.run(3500)
r.W(0x1900, 1, 1); names = ('slow', 'fast', 'park', 'inter', 'wash', 'swipe'); bad = []
def says(want): got_ = tuple(n_ for n_ in names if r.var(v.wiper(n_))); got_ == want or bad.append((want, got_))
knob(1, 'park'); m.run(3500); says(('park',)); knob(1, 'slow'); m.run(300); says(('slow',)); knob(1, 'fast'); m.run(300); says(('slow', 'fast')); knob(1, 'inter'); m.run(5000)
while r.pin(0): m.run(20)
says(('inter',)); knob(1, 'park'); m.run(3500); r.sw(SWIPE, 1); m.run(300); says(('slow', 'fast', 'swipe')); r.sw(SWIPE, 0); m.run(4000); says(('park',))
m.stuck = False; r.sw(WASH, 1); m.run(14000); says(('slow', 'wash')); m.stuck = None; r.sw(WASH, 0); m.run(9000); says(('park',))
check('the wiper says what it does: slow, fast, parked, intermittent, washing (as long as the button is held, 14 s, park switch broken), one wipe', not bad, bad)
knob(1, 'slow'); r.W(0x1900, 1, 1); m.run(500); r.sw(WASH, 1); m.run(500); r.W(0x1900, 0, 0); r.run(50)
check('wiper block switched off in the middle of a wash: motor and washer output off', (r.pin(0), r.pin(1), r.pin(2)) == (0, 0, 0), (r.pin(0), r.pin(1), r.pin(2)))
check('F8: no CAN overruns / time-outs, no fatal error', r.ok_bus())

# ====================================================================== F9 starter interlock / master shutdown, load shedding on battery voltage
print('--- F9 starter interlock, battery load shedding')
r = Rig(); v = r.v
switch(r, 0); switch(r, 1)                                 # 0 = crank request (ECU / start switch), 1 = accessories wanted
for o in range(3): output(r, o, v.can(1))
for sub, val in [(1, v.can(0)), (2 + 1, 1), (2 + 2, 1), (0, 1)]: r.W(0x1800, sub, val)   # starter block: OUT2 / OUT3 shed while cranking
r.sw(1, 1); r.run(50); before = [r.pin(o) for o in range(3)]; r.sw(0, 1); r.run(50); crank = [r.pin(o) for o in range(3)]; r.sw(0, 0); r.run(50); after = [r.pin(o) for o in range(3)]
check('starter interlock: while cranking OUT2 / OUT3 are held off (OUT1 stays on), all back after (vendor: shed loads while cranking / master shutdown)',
      before == [1, 1, 1] and crank == [1, 0, 0] and after == [1, 1, 1], (before, crank, after))
for sub in (3, 4): r.W(0x1800, sub, 0)
# battery load shedding: off after 2 s at <= 11.5 V (ignores a crank dip), back at >= 12.5 V
cond(r, 0, v.BATT, LE, 11.5); cond(r, 1, v.BATT, GE, 12.5); timer(r, 0, v.cond(0), ON_DELAY, 2000)
vi(r, 0, v.tm(0), OR, v.vi(0), AND, v.cond(1), n=(0, 0, 1))  # shed latch
vi(r, 1, v.can(1), AND, v.vi(0), n=(0, 1, 0))                # accessory = wanted AND NOT shed
output(r, 2, v.vi(1)); seq = []
for vb, ms in [(13.8, 300), (10.5, 1000), (13.8, 300), (11.2, 1500), (11.2, 800), (12.0, 500), (12.6, 300)]:
    r.b.set_vbat(vb); r.run(ms); seq.append((vb, r.pin(2)))
check('battery load shed: a 1 s dip to 10.5 V does not shed; 11.2 V sheds after 2 s (not at 1.5 s); stays off at 12.0 V; back on at 12.6 V',
      [p for _, p in seq] == [1, 1, 1, 1, 0, 0, 1], seq)
check('F9: no CAN overruns / time-outs, no fatal error', r.ok_bus())

# ====================================================================== F10 CAN inputs (bit masks, signed / big-endian / scaled, extended IDs) and CAN output streams
print('--- F10 CAN in / out')
r = Rig(); v = r.v
canin(r, 0, VAL_ID, 32, length=8, op=BAND, operand=0x10)                                      # byte 4, bit mask 0x10
canin(r, 1, VAL_ID, 47, length=16, op=GT, operand=100.0, factor=0.1, offset=-40, signed=1, be=1)   # bytes 5-6 BE (DBC Motorola: start = MSB, byte 5 bit 7), signed x0.1 - 40, > 100
canin(r, 2, 0x18FF1234, 0, length=8, op=EQ, operand=7, ext=1)                                 # 29-bit ID
r.frames[0x18FF1234] = bytearray(8)
ecu_ext = r.ecu.timers[0]
r.ecu.timers[0][2] = lambda t: [r.ecu.q.append(ps.Frame(i, bytes(d), ide=1 if i > 0x7FF else 0, src='ecu')) for i, d in r.frames.items()]
for o in range(3): output(r, o, v.can(o))
got = []
for byte4, raw, ext in [(0x00, 1300, 0), (0x10, 1500, 7), (0xEF, -1000, 3), (0x3F, 1401, 7)]:
    r.frames[VAL_ID][4] = byte4; r.frames[VAL_ID][5:7] = struct.pack('>h', raw); r.frames[0x18FF1234][0] = ext; r.run(40)
    got.append((byte4, raw, ext, [r.pin(o) for o in range(3)], round(r.var(v.canval(1)), 2)))
check('CAN input decode: bit mask 0x10 on a byte; 16-bit signed big-endian x0.1 - 40 (1300 -> 90.0, 1500 -> 110.0, -1000 -> -140.0, 1401 -> 100.1 > 100); 29-bit ID equal 7',
      [g[3] for g in got] == [[0, 0, 0], [1, 1, 1], [0, 0, 0], [1, 1, 1]] and [g[4] for g in got] == [90.0, 110.0, -140.0, 100.1], got)
# one-byte command, big-endian (DBC Motorola): the start bit is the byte's MSB (byte x 8 + 7); byte x 8 reads across into the next byte
canin(r, 3, VAL_ID, 7 * 8 + 7, length=8, op=GT, operand=-1e9, be=1); canin(r, 4, VAL_ID, 7 * 8, length=8, op=GT, operand=-1e9, be=1)
r.frames[VAL_ID][7] = 0x01; r.run(40); be_ok, be_wrong = r.var(v.canval(3)), r.var(v.canval(4))
check('one-byte big-endian command (byte 7 = 1): start bit 63 (MSB, DBC Motorola) reads 1; start bit 56 (byte x 8, as the ECU control plan dummy says) does not',
      be_ok == 1 and be_wrong != 1, (be_ok, be_wrong))
# CAN output stream (DBC scaling: raw = (value - offset) / factor): OUT1 current at factor 0.1 (16 bit) + OUT1 state (8 bit) + analog input mV in one frame 0x6A0 every 50 ms
r.frames[VAL_ID][4] = 0x10; output(r, 0, v.TRUE); r.b.set_load(0, r.b.vbat / 4.0); r.b.set_analog(2.5)
for sub, val in [(0, 1)]: r.W(0x2200, sub, val)
for k, (var, start, length, factor) in enumerate([(v.cur(0), 0, 16, 0.1), (v.out(0), 16, 8, 1.0), (v.an_mv(), 24, 16, 1.0)]):
    for sub, val in [(1, var), (2, 0), (3, 0x6A0), (4, start), (5, length), (6, factor), (10, 50), (0, 1)]: r.W(0x2000 + k, sub, val)
r.run(200); fr = [f for f in r.rx if f.id == 0x6A0]; r.rx.clear(); r.run(1000); fr = [f for f in r.rx if f.id == 0x6A0]
per = [round((fr[i + 1].t - fr[i].t) / 1000) for i in range(len(fr) - 1)]
cur10, st, mv = struct.unpack('<H', fr[-1].data[0:2])[0], fr[-1].data[2], struct.unpack('<H', fr[-1].data[3:5])[0]
check('CAN output stream 0x6A0 every 50 ms: three channels packed in one frame (OUT1 current x10 ~ 40, OUT1 state 1, analog ~2500 mV)',
      19 <= len(fr) <= 21 and all(49 <= p <= 51 for p in per) and 38 <= cur10 <= 42 and st == 1 and abs(mv - 2500) <= 30 and fr[-1].dlc == 5, (len(fr), sorted(set(per)), cur10, st, mv, fr[-1].dlc))
# A number with a decimal factor is sent on (status msg 7: CAN inputs 1 / 2; CAN output) as the nearest count. 126 x 0.1 is stored
# as 12.5999994; divided by 0.1 again and cut off it goes out as 125, so the screen and the ECU read 12.5 for 12.6.
value(r, 0, 0, factor=0.1); value(r, 1, 2, factor=0.1, offset=-40.0, signed=1)
for sub, val in [(0, 1)]: r.W(0x2200, sub, val)
for sub, val in [(1, v.canval(0)), (2, 0), (3, 0x6A1), (4, 0), (5, 16), (6, 0.1), (10, 50), (0, 1)]: r.W(0x2000 + 3, sub, val)
raws = (1, 3, 7, 59, 121, 126, 139, 147, 251, 999, 3333, 12601); off1 = []
for n in raws:
    r.frames[VAL_ID][0:4] = struct.pack('<Hh', n, -n); r.run(200); r.rx.clear(); r.run(250)
    m7 = [f for f in r.rx if f.id == 0x500 + 2 + 7]; o = [f for f in r.rx if f.id == 0x6A1]
    got = (struct.unpack('<i', m7[-1].data[0:4])[0], struct.unpack('<i', m7[-1].data[4:8])[0], struct.unpack('<H', o[-1].data[0:2])[0]) if m7 and o else None
    if got != (n, -n, n): off1.append((n, got))
check('numbers with a 0.1 factor are passed on unchanged: status message (CAN inputs 1 / 2, offset and minus sign too) and CAN output', off1 == [], off1)
check('F10: no CAN overruns / time-outs, no fatal error', r.ok_bus())

# ====================================================================== F11 CAN keypad (Blink Marine 12-key, CANopen)
print('--- F11 keypad')
r = Rig(); v = r.v; NODE = 0x20
kp = ps.PyNode('keypad'); r.bus.add(kp); kp_btn = [0]
kp.every(20000, lambda t: kp.send(0x180 + NODE, bytes([kp_btn[0] & 255, kp_btn[0] >> 8, 0, 0, 0, 0, 0, 0])), start=7000)
for sub, val in [(1, NODE), (4, 6), (0, 1)]: r.W(0x3000, sub, val)                       # keypad 1: Blink 12 key at node 0x20
for sub, val in [(1, LATCHING), (2, 2), (7, v.out(0)), (0, 1)]: r.W(0x3100 + 0, sub, val)   # button 1 toggles; LED green while OUT1 is on
output(r, 0, v.kp_btn(0, 0)); r.run(300)
def led_green_b1():
    f = [x for x in r.rx if x.id == 0x200 + NODE]; return ((f[-1].data[1] >> 4) & 1) if f else None   # 12-key: red bits 0-11, green 12-23 (blink_keypad.cpp)
seq = []
for _ in range(2):
    kp_btn[0] = 1; r.run(80); kp_btn[0] = 0; r.rx.clear(); r.run(300); seq.append((r.pin(0), led_green_b1()))
c_before = r.b.counters()['tx_timeouts']
check('keypad button 1 (latching): press toggles OUT1 on then off; the button LED (0x220, green bit 12) follows the output', seq == [(1, 1), (0, 0)], seq)
r.run(2000); c = r.b.counters(); info['keypad_tx_timeouts_at_enable'] = c['tx_timeouts']
check('F11: no CAN overruns, no fatal error; no transmit time-out after the keypad start-up burst (one is seen when the keypad is enabled)',
      c['rx_overruns'] == 0 and not r.b.flags()['fatal'] and c['tx_timeouts'] == c_before, c['tx_timeouts'])

# A keypad as its maker ships it (Blink Marine PKP-2600-SI CANopen manual 1.0, factory settings): at power-up it sends its boot-up
# message (700h + ID, one byte 0) and then says nothing more until a Start message names it; button messages only on a change.
r = Rig(); v = r.v; kp = ps.PyNode('keypad'); r.bus.add(kp); kp.powered = False; kp.started = False
def kp_rx(f):
    if f.id == 0 and f.data[0] == 1 and f.data[1] in (0, NODE): kp.started = True
kp.on_rx = kp_rx
def kp_power(on): kp.powered = on; kp.started = False; kp.q.clear(); on and kp.send(0x700 + NODE, bytes([0]))
def kp_set(b): kp.started and kp.send(0x180 + NODE, bytes([b & 255, b >> 8, 0, 0, 0, 0, 0, 0]))
for sub, val in [(1, NODE), (4, 6), (0, 1)]: r.W(0x3000, sub, val)
for n_, mode in ((0, LATCHING), (1, MOMENTARY)):
    for sub, val in [(1, mode), (0, 1)]: r.W(0x3100 + n_, sub, val)
    output(r, n_, v.kp_btn(0, n_))
def press(b): kp_set(b); r.run(60); a_ = (r.pin(0), r.pin(1)); kp_set(0); r.run(60); return a_, (r.pin(0), r.pin(1))
r.W(0x0000, 3, 1)                                                                   # CAN ID filter on: the boot-up message must pass it
r.run(3000); kp_power(True); r.run(300); got = press(1)
check('keypad that gets its power 3 s after the board: it is started and its buttons work', got == ((1, 0), (1, 0)), got)
kp_set(2); r.run(60); on_ = (r.pin(0), r.pin(1)); kp_power(False); r.run(500); kp_power(True); r.run(300); back = (r.pin(0), r.pin(1)); got = press(2)
check('keypad loses power for 0.5 s with button 2 held (momentary) and button 1 on (latching): back at once, button 2 is let go, button 1 stays on, buttons work',
      on_ == (1, 1) and back == (1, 0) and got == ((1, 1), (1, 0)), (on_, back, got))

# The keypad with two dials, by its maker's manual (Blink Marine PKP-3500-SI-MT CANopen user manual rev 1.0, 11-17): dial message 280h / 380h + ID:
# byte 0 direction and ticks since the last one, bytes 1-2 the count, byte 3 the top count (8 as shipped), sent on a change; 400h + ID = the two LED
# rings (16 bits each); analog inputs 480h + ID, 500 = 5 V. Keys and LEDs as on the others.
r = Rig(); v = r.v; kp = ps.PyNode('keypad'); r.bus.add(kp); last = {}; kp.on_rx = lambda f: last.__setitem__(f.id, bytes(f.data)); D0 = v.kp0 + 20
for sub, val in [(1, NODE), (4, 8), (0, 1)]: r.W(0x3000, sub, val)
for d_, off_ in ((0, 0), (1, 4)):
    for sub, val in [(3, off_), (0, 1)]: r.W(0x3200 + d_, sub, val)
r.W(0x0000, 3, 1)
def dial(d_, n, top=8, step=1): kp.send((0x280 if d_ == 0 else 0x380) + NODE, bytes([step & 127 | (128 if step < 0 else 0)]) + struct.pack('<H', n) + bytes([top, 0, 0, 0, 0])); r.run(400)
got = []
for d_, n, top in ((0, 1, 8), (0, 5, 8), (1, 8, 8), (1, 300, 0), (0, 4, 8)): dial(d_, n, top); got.append((r.var(D0), r.var(D0 + 1)))
check('keypad dials: the count of each dial reaches the board\'s logic', got == [(1, 0), (5, 0), (5, 8), (5, 300), (4, 300)], got)
dial(1, 2); ring = last.get(0x400 + NODE, b'')
check('keypad dials: the LED ring of each dial shows its count (half of 16, a quarter of 16 from LED 5 on); no brightness number in that message', ring == bytes([0xFF, 0, 0xF0, 0, 0, 0, 0, 0]), ring.hex())
kp.send(0x480 + NODE, struct.pack('<4H', 500, 200, 0, 100)); r.run(50); got = [round(r.var(D0 + 2 + i), 2) for i in range(4)]
check('keypad analog inputs: volts', got == [5.0, 2.0, 0.0, 1.0], got)
kp.send(0x700 + NODE, bytes([0])); r.run(50); got = (r.var(D0), r.var(D0 + 1)); check('keypad with dials restarts: its counts start at 0 again, here too', got == (0, 0), got)
# key 2 lights red while "always on"; key switched off in the settings: its LED goes out. Frames that are not the keypad's own: no key.
for sub, val in [(1, MOMENTARY), (2, 1), (7, v.TRUE), (0, 1)]: r.W(0x3100 + 1, sub, val)
output(r, 0, v.kp_btn(0, 1)); r.run(400); led = [last[0x200 + NODE][0]]; r.W(0x3100 + 1, 0, 0); r.run(400); led.append(last[0x200 + NODE][0]); r.W(0x3100 + 1, 0, 1)
check('keypad key switched off in the settings: its LED goes out', led == [2, 0], led)
r.W(0x0000, 3, 0); got = []
for fr in (ps.Frame(0x180 + NODE, bytes([2, 0, 0, 0, 0]), ide=1), ps.Frame(0x180 + NODE, b''), ps.Frame(0x180 + NODE, bytes([2, 0, 0, 0, 0]))): kp.q.append(fr); r.run(60); got.append(r.pin(0))
check('keypad: a 29-bit message with the same number and an empty one press no key; the real one does', got == [0, 0, 1], got)
# lost-keypad time-out 1 s: a keypad set to send a heartbeat (object 1017h) is there, even with no key pressed; without one a held key is let go
for sub, val in [(3, 1000), (2, 1)]: r.W(0x3000, sub, val)
held = []
for _ in range(25): kp.send(0x700 + NODE, bytes([5])); r.run(100); held.append(r.pin(0))
r.run(1500)
check('keypad time-out 1 s: a held key stays on while the keypad sends its heartbeat, and is let go 1 s after the last one', all(held) and r.pin(0) == 0, (sum(held), r.pin(0)))

# ====================================================================== F12 output protection
print('--- F12 output protection')
OFF_, ON_, OC_, FAULT_ = range(4)                           # ProfetState
def amps(r, o, a): r.b.set_load(o, r.b.vbat / a if a else 0)
def on_spans(smp, i=0):
    """[(start, end)] ms of each high span of channel i."""
    e = edges(smp, i); spans = []; st = 0 if smp[0][1][i] else None
    for t, l in e:
        if l: st = t
        elif st is not None: spans.append((st, t)); st = None
    if st is not None: spans.append((st, None))
    return spans
r = Rig(); v = r.v
switch(r, 0); switch(r, 1)
output(r, 0, v.can(0), limit=5.0, inrush=10.0, inrush_ms=300, reset_mode=1, reset_ms=1000, reset_limit=3)
# inrush: 8 A for the first 200 ms (above the 5 A limit, below the 10 A inrush limit), then 4 A: no trip
amps(r, 0, 8.0); r.sw(0, 1); r.run(200); amps(r, 0, 4.0); r.run(800)
check('inrush window: 8 A for 200 ms with limit 5 A / inrush 10 A for 300 ms does not trip; 4 A after it runs on', r.pin(0) == 1 and r.b.L.sim_out_state(0) == ON_, r.b.L.sim_out_state(0))
r.sw(0, 0); r.run(100)
# a load stuck at 8 A: trips when the inrush window ends, retries every 1000 ms, latches Fault after the 3rd trip (reset limit 3)
amps(r, 0, 8.0); r.sw(0, 1); s_ = r.sample([0], 5000, vars=[v.can(0)]); sp = on_spans(s_)
t0_ = edges(s_, 1)[0][0]; sp = [(round(a - t0_), round(b - t0_) if b else None) for a, b in sp]
check('stuck 8 A load (limit 5 A, inrush 10 A / 300 ms, factory trip time 50 ms, retry 1000 ms after each trip, reset limit 3): 3 on spans of 350 ms (-4..+6), 1000 ms apart (+0..6), then Fault',
      len(sp) == 3 and sp[0][0] <= 4 and all(b is not None and 346 <= b - a <= 356 for a, b in sp)
      and all(1000 <= sp[i + 1][0] - sp[i][1] <= 1006 for i in range(2)) and r.b.L.sim_out_state(0) == FAULT_, sp)
info['retry_spans_ms'] = sp
info['note_reset_limit'] = 'reset limit 3 = 3 trips in all (first try + 2 retries); MoTeC "Number of Retries 3" = 3 retries after the first trip'
r.sw(0, 0); r.run(200); r.sw(0, 1); r.run(200); still = r.b.L.sim_out_state(0)
check('Fault stays latched when the input is cycled (no master retry set: needs a power cycle)', still == FAULT_ and r.pin(0) == 0, still)
# P3 master retry (MoTeC Master Retry; Link: until a setting changes): 0x7F00 sub 6 = var index, 0 = off (factory)
check('P3 factory default: master retry off (0x7F00 sub 6 = 0)', r.tool.read(r.base, 0x7F00, 6) == 0, r.tool.read(r.base, 0x7F00, 6))
r.W(0x7F00, 6, v.can(1)); amps(r, 0, 4.0); r.run(100); still2 = r.b.L.sim_out_state(0)
r.sw(1, 1); r.run(20); back = (r.pin(0), r.b.L.sim_out_state(0)); r.sw(1, 0); r.run(400)
check('P3: setting the master retry var does not clear by itself; its rising edge (CAN switch) clears the latched Fault and the output comes back with a good load within 20 ms',
      still2 == FAULT_ and back == (1, ON_) and r.pin(0) == 1, (still2, back))
# held high: one clear per rising edge, a shorted load is not retried again and again
r.W(0x1000, 5, 0); amps(r, 0, 8.0); r.run(600); latched = r.b.L.sim_out_state(0)
r.sw(1, 1); s_ = r.sample([0], 2000); held = len(on_spans(s_)); st_held = r.b.L.sim_out_state(0)
r.sw(1, 0); r.run(50); r.sw(1, 1); s_ = r.sample([0], 1000); again = len(on_spans(s_)); r.sw(1, 0); r.run(50)
check('P3: with a shorted load (reset mode None) holding the master retry var high gives exactly one more try (Fault again after it, no more tries for 2 s); a new press gives one more',
      latched == FAULT_ and held == 1 and st_held == FAULT_ and again == 1 and r.b.L.sim_out_state(0) == FAULT_, (latched, held, st_held, again))
# Overcurrent (waiting for its retry) is cleared too, and every output is cleared at once
output(r, 1, v.can(0), limit=5.0, inrush=10.0, inrush_ms=100, reset_mode=0); amps(r, 1, 8.0); r.run(400)
r.W(0x1000, 5, 1); r.W(0x1000, 6, 5000); r.sw(1, 1); r.run(500); r.sw(1, 0); r.run(50); st_wait = (r.b.L.sim_out_state(0), r.b.L.sim_out_state(1))
amps(r, 0, 4.0); amps(r, 1, 4.0); r.sw(1, 1); r.run(10); both = (r.b.L.sim_out_state(0), r.b.L.sim_out_state(1), r.pin(0), r.pin(1)); r.sw(1, 0); r.run(50)
check('P3: one rising edge clears every output: OUT1 in Overcurrent (5 s retry wait) and OUT2 in Fault both come back within 10 ms',
      st_wait == (OC_, FAULT_) and both == (ON_, ON_, 1, 1), (st_wait, both))
# the trip count starts again: a stuck load gets its full set of tries after a master retry
output(r, 2, v.can(0), limit=5.0, inrush=10.0, inrush_ms=100, reset_mode=1, reset_ms=300, reset_limit=3); amps(r, 2, 8.0)
s_ = r.sample([2], 2000); first = len(on_spans(s_)); st1 = r.b.L.sim_out_state(2)
r.sw(1, 1); s_ = r.sample([2], 2000); again = len(on_spans(s_)); r.sw(1, 0); r.run(50)
check('P3: after a master retry the trip count starts again: a stuck 8 A load (Count mode, reset limit 3) gets 3 tries, Fault, master retry, 3 more tries, Fault',
      (first, st1, again, r.b.L.sim_out_state(2)) == (3, FAULT_, 3, FAULT_), (first, st1, again))
check('F12 (P3 part): no CAN overruns / time-outs, no fatal error', r.ok_bus())
# input cycled between trips resets the count (MoTeC: "count reset when the condition goes false then true")
r = Rig(); v = r.v; switch(r, 0)
output(r, 0, v.can(0), limit=5.0, inrush=10.0, inrush_ms=300, reset_mode=1, reset_ms=1000, reset_limit=3)
amps(r, 0, 8.0); r.sw(0, 1); r.run(1800); r.sw(0, 0); r.run(200)        # 2 trips, then the driver switches it off
r.sw(0, 1); s_ = r.sample([0], 4000, vars=[v.can(0)]); n = len(on_spans(s_))
check('switching the input off between trips resets the trip count: 3 more tries before Fault (not 1)', n == 3 and r.b.L.sim_out_state(0) == FAULT_, n)
# endless retry: keeps trying, comes back by itself when the fault goes
r.sw(0, 0); r = Rig(); v = r.v; switch(r, 0)
output(r, 0, v.can(0), limit=5.0, inrush=10.0, inrush_ms=100, reset_mode=2, reset_ms=500)
amps(r, 0, 8.0); r.sw(0, 1); s_ = r.sample([0], 3000); n = len(on_spans(s_)); amps(r, 0, 3.0); r.run(1500)
check('endless retry (reset time 500 ms): 5 or more tries in 3 s with an 8 A load, never Fault; on again by itself once the load is 3 A',
      n >= 5 and r.pin(0) == 1 and r.b.L.sim_out_state(0) == ON_, (n, r.b.L.sim_out_state(0)))
# shorted driver (IS pin at its clamp, PROFET fault signal): seen as a very high current -> overcurrent path (retries, then Fault)
r = Rig(); v = r.v; switch(r, 0)
output(r, 0, v.can(0), limit=5.0, inrush=10.0, inrush_ms=100, reset_mode=1, reset_ms=300, reset_limit=2)
r.b.set_load(0, r.b.vbat / 2.0, fault=1); r.sw(0, 1); s_ = r.sample([0], 1500); sp = on_spans(s_)
check('driver fault (IS at its clamp, about 15 A read): cut at once (no inrush allowance above 10 A), retried per the reset settings with IN low 300 ms between tries '
      '(>= the PROFET de-latch time tDELAY(CR) 100 ms max, BTS7008-2EPA P_8.6.1.6, so each try starts with the PROFET counter reset), then Fault',
      len(sp) == 2 and all(b is not None and b - a <= 4 for a, b in sp) and 100 <= sp[1][0] - sp[0][1] and r.b.L.sim_out_state(0) == FAULT_, sp)
dflt = [r.tool.read(r.base, 0x1000 + o, 6) for o in range(1, 8)]
check('factory reset time 1000 ms (OUT2-8 here, 0x1000 + o sub 6) >= the PROFET de-latch time tDELAY(CR) 100 ms max: firmware retries are real retries',
      dflt == [1000] * 7, dflt)
# P1 (Link Trip Time, MoTeC filtered load): custom block 0x7D00 + o sub 0, factory 50 ms (core/param_defs.h DEFAULT_OUT_TRIP_TIME)
r = Rig(); v = r.v
for k in range(4): switch(r, k)
dflt = [r.tool.read(r.base, 0x7D00 + o, 0) for o in range(8)]
check('P1 factory default: trip time 50 ms on every output (0x7D00 + o sub 0)', dflt == [50] * 8, dflt)
output(r, 0, v.can(0), limit=5.0, inrush=10.0, inrush_ms=100, reset_mode=0)                  # factory trip time 50 ms
amps(r, 0, 3.0); r.sw(0, 1); r.run(500); amps(r, 0, 8.0); r.run(20); amps(r, 0, 3.0); r.run(200); spike_ok = r.pin(0) == 1
check('P1: a 20 ms spike to 8 A on a 5 A output (trip time 50 ms, after the inrush window) is ridden through', spike_ok, r.b.L.sim_out_state(0))
for _ in range(5): amps(r, 0, 8.0); r.run(40); amps(r, 0, 3.0); r.run(10)
check('P1: five 40 ms spikes 10 ms apart do not add up to a trip (the trip-time clock restarts each time the current is back under the limit)',
      r.pin(0) == 1 and r.b.L.sim_out_state(0) == ON_, r.b.L.sim_out_state(0))
amps(r, 0, 8.0); s_ = r.sample([0], 120); e = edges(s_)
check('P1: 8 A held on a 5 A output trips 50 ms (+0..6: first sample, 1 ms clock, IN low one cycle later) after the step, then Fault (reset mode None)',
      len(e) == 1 and 50 <= e[0][0] <= 56 and r.b.L.sim_out_state(0) == FAULT_, e)
info['trip_50ms_at'] = e
output(r, 1, v.can(1), limit=5.0, inrush=10.0, inrush_ms=100, reset_mode=0, trip_ms=1000)
amps(r, 1, 3.0); r.sw(1, 1); r.run(500); amps(r, 1, 12.0); s_ = r.sample([1], 50); e = edges(s_)
check('P1: above the inrush limit (12 A on a 5 A / 10 A output, trip time 1000 ms) it trips at once (within 4 ms)', len(e) == 1 and e[0][0] <= 4, e)
output(r, 2, v.can(2), limit=5.0, inrush=10.0, inrush_ms=100, reset_mode=0, trip_ms=0)
amps(r, 2, 3.0); r.sw(2, 1); r.run(500); amps(r, 2, 6.0); s_ = r.sample([2], 50); e = edges(s_)
check('P1: trip time 0 = stock behaviour: 6 A on a 5 A output trips on the first sample (within 4 ms)', len(e) == 1 and e[0][0] <= 4, e)
output(r, 3, v.can(3), limit=5.0, inrush=10.0, inrush_ms=100, reset_mode=0, trip_ms=1000)
amps(r, 3, 3.0); r.sw(3, 1); r.run(500); amps(r, 3, 8.0); s_ = r.sample([3], 1100); e = edges(s_)
check('P1: trip time 1000 ms: 8 A held trips 1000 ms (+0..6) after the step', len(e) == 1 and 1000 <= e[0][0] <= 1006, e)
check('F12 (P1 part): no CAN overruns / time-outs, no fatal error', r.ok_bus())
# A flasher's on phase can be shorter than the inrush window + trip time: each flash started both again and an overload, or a dead short, went on for good
for what, on_, off_, kw, load in [('strobe 80 ms on / 80 off, inrush window 100 ms, 8 A on a 5 A output', 80, 80, dict(inrush=10.0, inrush_ms=100, trip_ms=50), 8.0),
                                  ('350 ms on / off, trip time 400 ms, 8 A on a 5 A output', 350, 350, dict(inrush=10.0, inrush_ms=0, trip_ms=400), 8.0),
                                  ('strobe 80 ms on / 80 off, dead short, inrush limit 50 A (above what board A can measure)', 80, 80, dict(inrush=50.0, inrush_ms=100, trip_ms=50), None)]:
    r = Rig(); v = r.v; switch(r, 0); flasher(r, 0, v.can(0), on_, off_); output(r, 0, v.fl(0), limit=5.0, reset_mode=0, **kw); amps(r, 0, load) if load else r.b.set_load(0, .05, fault=1)
    r.sw(0, 1); r.run(4000); check(f'overload on a flashing output is cut within 4 s: {what}', r.b.L.sim_out_state(0) == FAULT_, r.b.L.sim_out_state(0))
r = Rig(); v = r.v; switch(r, 0); output(r, 0, v.can(0), limit=5.0, inrush=10.0, inrush_ms=100, trip_ms=50, reset_mode=0)
for k in range(40): amps(r, 0, 8.0); r.sw(0, 1); r.run(90); amps(r, 0, 3.0); r.run(60); r.sw(0, 0); r.run(150)
check('a good lamp or motor switched 40 times, 90 ms of inrush each time, 60 ms at 3 A: never cut', r.b.L.sim_out_state(0) != FAULT_, r.b.L.sim_out_state(0))
# PROFET fault while the trip time runs: IS at the ADC full scale is a hard overcurrent (functions/profet.h PROFET_IS_FULL_SCALE)
r = Rig(); v = r.v; switch(r, 0); switch(r, 1)
output(r, 0, v.can(0), limit=5.0, inrush=50.0, inrush_ms=100, reset_mode=0, trip_ms=1000)   # factory-like 50 A inrush limit: above the 15.0 A full-scale reading of board A (3.3 V x 5450 / 1.2k)
amps(r, 0, 3.0); r.sw(0, 1); r.run(500); r.b.set_load(0, r.b.vbat / 3.0, fault=1); s_ = r.sample([0], 50); e = edges(s_)
# trip = two device loops of about 2.1 ms: 2.0-4.4 ms over 40 start phases (2027-01-01), read here on a 1 ms grid
check('PROFET fault after the inrush window (IS at full scale = 15.0 A read, inrush limit 50 A, trip time 1000 ms): cut at once (within 5 ms), not after the trip time',
      len(e) == 1 and e[0][0] <= 5 and r.b.L.sim_out_state(0) == FAULT_, e)
output(r, 1, v.can(1), limit=5.0, inrush=50.0, inrush_ms=100, reset_mode=0, trip_ms=1000)
r.b.set_load(1, r.b.vbat / 3.0, fault=1); r.sw(1, 1); s_ = r.sample([1], 300, vars=[v.can(1)]); e = lag(s_, 0, 1)
check('PROFET fault from switch-on with the inrush limit (50 A) above the full-scale reading: no firmware cut inside the 100 ms inrush window (the PROFET protects itself), cut at its end (100-106 ms) without the trip time',
      e is not None and [l for _, l in e] == [1, 0] and e[0][0] <= 4 and 100 <= e[1][0] <= 106, e)
check('F12 (PROFET fault part): no CAN overruns / time-outs, no fatal error', r.ok_bus())
# Rail-to-rail IS buffer (TLV9004, ADR-2026-11-20-is-buffer): the top of the IS chain is the PDZ3.3B zener node, not the
# ADC full scale. At the fault current (IIS(FAULT) 4.4 mA min) only about 0.4 mA reaches the zener, so the top can sit
# near 2.7 V (pdmsim.py IS_CLAMP_LOW, an estimate) or reach VDDA. The hard-overcurrent rule must fire at both ends, for a
# PROFET fault and for a real current above the measurable range, and must not fire for a reading that is still a real
# number (functions/profet.h PROFET_IS_FULL_SCALE, 75 % of the ADC range = 2.475 V at VDDA 3.3 V = 11.2 A on board A).
r = Rig(); v = r.v
for k in range(4): switch(r, k)
fs = {}
for o, clamp in ((0, ps.IS_CLAMP_LOW), (1, ps.IS_CLAMP)):
    r.b.set_is_clamp(o, clamp)
    output(r, o, v.can(o), limit=5.0, inrush=50.0, inrush_ms=100, reset_mode=0, trip_ms=1000)
    amps(r, o, 3.0); r.sw(o, 1); r.run(500); r.b.set_load(o, r.b.vbat / 3.0, fault=1); s_ = r.sample([o], 50); fs[clamp] = (edges(s_), r.b.L.sim_out_state(o))
    r.b.set_load(o, 0)
check('full scale, rail-to-rail buffer: a PROFET fault after the inrush window is cut at once (within 4 ms) whether the IS chain tops out at 2.7 V (zener knee, 12.3 A read) or at VDDA (3.3 V, 15.0 A read); inrush limit 50 A, trip time 1000 ms',
      all(len(e) == 1 and e[0][0] <= 4 and st == FAULT_ for e, st in fs.values()), fs)
info['full_scale_fault_by_clamp'] = {str(k): v_ for k, v_ in fs.items()}
r.b.set_is_clamp(2, ps.IS_CLAMP_LOW)
output(r, 2, v.can(2), limit=5.0, inrush=50.0, inrush_ms=100, reset_mode=0, trip_ms=1000)
amps(r, 2, 3.0); r.sw(2, 1); r.run(500); amps(r, 2, 20.0); s_ = r.sample([2], 50); e = edges(s_)
check('full scale: a real 20 A on a 5 A output after the inrush window (IS 4.4 V unclamped, reads the 2.7 V chain top = 12.3 A, below the 50 A inrush limit) is a hard overcurrent: cut at once (within 4 ms), not after the 1000 ms trip time',
      len(e) == 1 and e[0][0] <= 4 and r.b.L.sim_out_state(2) == FAULT_, e)
output(r, 3, v.can(3), limit=5.0, inrush=50.0, inrush_ms=100, reset_mode=0, trip_ms=1000)
amps(r, 3, 3.0); r.sw(3, 1); r.run(500); amps(r, 3, 10.0); s_ = r.sample([3], 1100); e = edges(s_)
check('below full scale: 10 A on a 5 A output after the inrush window (2.2 V on IS, a real reading under the 75 % threshold) waits the trip time: cut 1000 ms (+0..6) after the step, not at once',
      len(e) == 1 and 1000 <= e[0][0] <= 1006, e)
check('F12 (full scale, rail-to-rail): no CAN overruns / time-outs, no fatal error', r.ok_bus())
# a limit above what the board can measure (the setting goes to 100 A, a board A output reads 12-15 A at most): the reading never gets there
r = Rig(); v = r.v; switch(r, 0); switch(r, 1); got_ = []
for o in range(2): r.b.set_is_clamp(o, ps.IS_CLAMP_LOW if o else ps.IS_CLAMP); output(r, o, v.can(o), limit=100.0, inrush=100.0, inrush_ms=100, reset_mode=0, trip_ms=0)
for o in range(2): amps(r, o, 9.0); r.sw(o, 1); r.run(1000); got_ += [r.pin(o)]; r.b.set_load(o, r.b.vbat / (40.0 if o else 9.0), fault=1 - o); s_ = r.sample([o], 1000); e = edges(s_); got_ += [len(e) == 1 and e[0][0] <= 4, r.b.L.sim_out_state(o)]; r.sw(o, 0)
output(r, 2, v.can(0), limit=100.0, inrush=100.0, inrush_ms=100, reset_mode=0); output(r, 3, v.FALSE, limit=100.0, inrush=100.0, primary=2); amps(r, 2, 6.0); amps(r, 3, 6.0)
r.sw(0, 1); r.run(1000); got_ += [(r.pin(2), r.pin(3))]; amps(r, 3, 40.0); r.run(20); got_ += [(r.pin(2), r.pin(3))]
check('full scale: with the limit at 100 A, above the measurable range, a PROFET fault and a real 40 A are still cut at once after the inrush window, in a pair too; 9 A runs',
      got_ == [1, True, FAULT_] * 2 + [(1, 1), (0, 0)], got_)
# lamp cold-filament inrush inside the inrush window: about 10 x the hot current for tens of ms, read at full scale, must not trip
r = Rig(); v = r.v; switch(r, 0); switch(r, 1)
lamp = {}
for o, clamp in ((0, ps.IS_CLAMP_LOW), (1, ps.IS_CLAMP)):
    r.b.set_is_clamp(o, clamp)
    output(r, o, v.can(o), limit=7.5, inrush=50.0, inrush_ms=100, reset_mode=0)      # factory limits 7.5 A / 50 A (w3a), factory trip time 50 ms
    amps(r, o, 45.0); r.sw(o, 1)
    for _ in range(50):                                                            # wait for the switch-on (CAN frame period)
        if r.pin(o): break
        r.run(1)
    s_ = r.sample([o], 30); amps(r, o, 15.0); s_ += r.sample([o], 40); amps(r, o, 4.6); s_ += r.sample([o], 300)
    lamp[clamp] = (s_[0][1][0], edges(s_), r.b.L.sim_out_state(o), round(r.b.L.sim_out_current(o), 2))
check('lamp inrush inside the inrush window (55 W H4: 45 A for 30 ms, 15 A for 40 ms, then 4.6 A; full-scale reading at both chain tops 2.7 / 3.3 V; limit 7.5 A, inrush 50 A / 100 ms): no trip, stays ON',
      all(s0 and not e and st == ON_ and 4.5 <= a <= 4.7 for s0, e, st, a in lamp.values()), lamp)
check('F12 (lamp inrush): no CAN overruns / time-outs, no fatal error', r.ok_bus())
# P2 open load / undercurrent (ECUMaster PMU Min current -> UNDERCURRENT, output keeps running): 0x7D00 + o sub 1 A, sub 2 ms
r = Rig(); v = r.v; switch(r, 0); switch(r, 1)
dflt = [(r.tool.read(r.base, 0x7D00 + o, 1), r.tool.read(r.base, 0x7D00 + o, 2)) for o in range(8)]
check('P2 factory default: off on every output (min current 0 A), flag time 500 ms', dflt == [(0, 500)] * 8, dflt)
output(r, 0, v.can(0), limit=5.0, min_a=0.5)                                 # lamp: min 0.5 A, factory 500 ms
output(r, 1, v.uc(0), limit=5.0)                                             # lamp-out warning light = OUT1's flag
output(r, 2, v.can(0), limit=5.0)                                            # min current off (factory): no flag
amps(r, 0, 0); amps(r, 1, 1.0); amps(r, 2, 0); r.sw(0, 0); r.run(1000); off_flag = (r.var(v.uc(0)), r.pin(1))
check('P2: no flag while the output is off (open load, 1 s)', off_flag == (0, 0), off_flag)
r.sw(0, 1); s_ = r.sample([0, 1], 700, vars=[v.can(0), v.uc(0)]); e = lag(s_, 3, 2)
check('P2: open load (no current, min 0.5 A): the flag sets 500 ms (+0..6) after the output switched on; the output keeps running; a warning-light output driven by the flag var comes on with it',
      e is not None and len(e) == 1 and 499 <= e[0][0] <= 506 and all(lv[0] for t, lv in s_[10:])
      and len(edges(s_, 1)) == 1 and 0 <= edges(s_, 1)[0][0] - edges(s_, 3)[0][0] <= 6, (e, edges(s_, 1)))
check('P2: an output with min current 0 (factory) never flags (open load, on 700 ms)', r.var(v.uc(2)) == 0 and r.pin(2) == 1, r.var(v.uc(2)))
before = r.var(v.uc(0)); amps(r, 0, 2.0); s_ = r.sample([1], 20, vars=[v.uc(0)]); t_clear = next((t for t, lv in s_ if lv[1] == 0), None)
check('P2: the flag clears as soon as the current is back (2 A, within 4 ms), and the warning light goes off',
      before == 1 and t_clear is not None and t_clear <= 4 and not any(lv[1] for t, lv in s_ if t > t_clear) and r.pin(1) == 0, (before, t_clear))
amps(r, 0, 0.3); s_ = r.sample([1], 300, vars=[v.uc(0)]); amps(r, 0, 2.0); s_ += r.sample([1], 400, vars=[v.uc(0)])
check('P2: a 300 ms dip to 0.3 A (below the 0.5 A minimum, above the 0.2 A noise floor) does not set the flag (time 500 ms)', not any(lv[1] for t, lv in s_), edges(s_, 1))
amps(r, 0, 0.3); r.run(600); on_ = r.var(v.uc(0)); r.sw(0, 0); s_ = r.sample([0], 1400, vars=[v.uc(0)]); off_ = edges(s_, 1)
check('P2: 0.3 A for 600 ms sets the flag; switching the output off clears it 1 s later (held through the off phase of a flasher)',
      on_ == 1 and len(off_) == 1 and off_[0][1] == 0 and 990 <= off_[0][0] <= 1030, (on_, off_))
# A blown turn-signal bulb (found 2026-12-27): the flasher gives 350 ms on / 350 ms off, the flag time is the lamp preset's 500 ms, so
# a count that starts again at every flash never gets there. On-time below the minimum adds up over flashes instead.
rf = Rig(); vf = rf.v; flasher(rf, 0, vf.TRUE, 350, 350); output(rf, 0, vf.fl0, limit=10.0, min_a=0.5, min_ms=500); output(rf, 1, vf.fl0, limit=10.0, min_a=0.5, min_ms=500)
amps(rf, 0, 3.8); amps(rf, 1, 3.8); rf.run(3000); s_ = rf.sample([0], 2000, vars=[vf.uc(0), vf.uc(1)]); good = any(lv[1] or lv[2] for t_, lv in s_)
amps(rf, 0, 0); s_ = rf.sample([0], 4000, vars=[vf.uc(0), vf.uc(1)]); up = edges(s_, 1); other = any(lv[2] for t_, lv in s_)
check('P2 flashing lamp, 350 ms on / off, 500 ms flag time: no flag with both lamps good; the blown one is flagged within 1.5 s, steady from then on, only its own flag',
      not good and len(up) == 1 and up[0][1] == 1 and up[0][0] - s_[0][0] <= 1500 and not other, (good, up, other))
amps(rf, 0, 3.8); s_ = rf.sample([0], 1000, vars=[vf.uc(0)]); dn = edges(s_, 1)
check('P2 flashing lamp: a new bulb clears the flag at the next flash (within 0.4 s)', len(dn) == 1 and dn[0][1] == 0 and dn[0][0] - s_[0][0] <= 400, dn)
r.W(0x7D00, 2, 100); r.sw(0, 1); s_ = r.sample([0], 300, vars=[v.can(0), v.uc(0)]); e = lag(s_, 2, 1)
check('P2: flag time 100 ms (0x7D00 sub 2): the flag sets 100 ms (+0..6) after switch-on', e is not None and len(e) == 1 and 100 <= e[0][0] <= 106, e)
check('F12 (P2 part): no CAN overruns / time-outs, no fatal error', r.ok_bus())
# The PC tool and the ECU see the flags without any setup: cyclic msg 3 (100 ms) bytes 6 / 7 bits 4-7 = open load OUT1-4 / OUT5-8,
# byte 4 bits 2-7 = lowest CAN input whose time-out has run out (1-32, 0 = none). The stock bits beside them must not move.
def status(r): m = ps.Status(r.base); [m.feed(f) for f in r.rx[-400:]]; return m
r = Rig(); v = r.v; seen = {}
for o in range(8): switch(r, o); output(r, o, v.can(o), limit=5.0, min_a=0.5, min_ms=100); amps(r, o, 2.0)
flasher(r, 0, v.TRUE, 5000, 5000)                                            # stock flasher bit beside OUT1's flag (byte 6 bit 0)
for o in range(8): r.sw(o, 1)
r.run(400); none_ = status(r).open_load()
for o in range(8):
    amps(r, o, 0); r.run(350); seen[o] = status(r).open_load(); amps(r, o, 2.0); r.run(150)
while not r.var(v.fl0): r.run(10)                                            # the flasher's first ON time depends on the clock at power-up
r.run(250); m = status(r)
check('P2 on CAN: msg 3 carries one open-load bit per output, only that output\'s bit; all 0 with every load present and after the load is back',
      none_ == 0 and seen == {o: 1 << o for o in range(8)} and m.open_load() == 0, (none_, seen, m.open_load()))
check('P2 on CAN: the stock flasher bit (byte 6 bits 0-3) and the thermal flags (byte 7 bits 0-2) beside the flags are unchanged',
      m.m[3][6] == 1 and m.m[3][7] == 0 and [m.out_state(o) for o in range(8)] == [1] * 8, (m.m[3].hex()))
check('F12 (P2 on CAN): no CAN overruns / time-outs, no fatal error', r.ok_bus())
r = Rig(); v = r.v; output(r, 0, v.TRUE, limit=5.0, inrush=10.0, reset_mode=0, trip_ms=50); output(r, 7, v.fault(0)); amps(r, 0, 9.0); r.run(2500); lamp = [r.pin(7)]
r.W(0x1000, 0, 0); r.run(50); lamp.append(r.pin(7)); amps(r, 0, 2.0); r.W(0x1000, 0, 1); r.run(50); lamp += [r.pin(7), r.pin(0)]
check('an output in Fault that is switched off in the settings: a warning lamp on its fault goes out too; switched on again it works', lamp == [1, 0, 0, 1], lamp)
# PWM outputs read their current only in a window of each pulse, and keep the last reading outside it.
stuck = []
for f_, d_ in ((100, 20), (100, 80), (400, 10), (400, 50)):
    for how in ('auto retry', 'master retry'):
        r = Rig(); v = r.v; switch(r, 0); switch(r, 1); output(r, 0, v.can(0), limit=5.0, inrush=10.0, inrush_ms=100, reset_mode=2 if how == 'auto retry' else 0, reset_ms=300, trip_ms=50)
        pwm(r, 0, duty=d_, freq=f_); r.W(0x7F00, 6, v.can(1)); amps(r, 0, 40.0); r.sw(0, 1); cut = any([(r.run(10), r.b.L.sim_out_state(0) != 1)[1] for _ in range(70)])   # a retry may be on at any one moment
        amps(r, 0, 3.0); r.sw(1, 1); r.run(1000)
        if not cut or r.b.L.sim_out_state(0) != 1 or abs(r.var(v.cur(0)) - 3.0) > 0.3: stuck.append((f_, d_, how, cut, r.b.L.sim_out_state(0), round(r.var(v.cur(0)), 1)))
check('a shorted PWM output comes back once the short is repaired (100 Hz 20 / 80 %, 400 Hz 10 / 50 %; auto and master retry): a retry never trips on the reading from before', stuck == [], stuck)
wrong = []
for f_, d_, a_, want in ((400, 2, 3.0, 0), (400, 10, 3.0, 0), (100, 5, 3.0, 0), (100, 50, 0, 1), (400, 10, 0, 1)):
    r = Rig(); v = r.v; switch(r, 0); output(r, 0, v.can(0), limit=5.0, min_a=0.5, min_ms=500); pwm(r, 0, duty=d_, freq=f_); amps(r, 0, a_); r.sw(0, 1); r.run(1500)
    if r.var(v.uc(0)) != want: wrong.append((f_, d_, a_, r.var(v.uc(0))))
check('open-load flag under PWM: a good load is not flagged when the pulse is too short to measure (400 Hz, 2 %); a missing load is, from 400 Hz 10 %', wrong == [], wrong)
r = Rig(); v = r.v; r.run(1200)
canin(r, 4, SW_ID, 0, timeout_ms=300); canin(r, 31, VAL_ID, 0, timeout_ms=300)   # inputs 5 and 32 (the highest), both heard every 10 ms
canin(r, 1, 0x4F7, 0)                                                        # input 2: never heard, no time-out set: never reported
r.run(600); quiet = status(r).lost_canin()
keep = dict(r.frames)
del r.frames[VAL_ID]; r.run(250); early = status(r).lost_canin(); r.run(250); hi = status(r).lost_canin()
r.frames.clear(); r.run(500); both = status(r).lost_canin()
r.frames.update(keep); r.run(200); back = status(r).lost_canin()
r.frames.clear(); r.run(500); r.W(0x1300 + 4, 0, 0); r.run(150); off5 = status(r).lost_canin()   # input 5 switched off: 32 is next
r.W(0x1300 + 31, 1, 0); r.run(150); none2 = status(r).lost_canin()           # its time-out switched off: nothing to report
check('CAN input time-out on CAN: msg 3 byte 4 names the lowest CAN input whose message stopped (32, then 5 when both stop), 0 before the time-out, when heard again, '
      'and for an input without a time-out or switched off', (quiet, early, hi, both, back, off5, none2) == (0, 0, 32, 5, 0, 32, 0), (quiet, early, hi, both, back, off5, none2))
check('CAN input time-out on CAN: the stock wiper bits (byte 4 bits 0-1) stay 0', status(r).m[3][4] == 0, status(r).m[3].hex())
check('F12 (CAN input time-out part): no CAN overruns / time-outs, no fatal error', r.ok_bus())

# ====================================================================== F13 output pairing (two channels as one load)
print('--- F13 output pairing')
r = Rig(); v = r.v; switch(r, 0)
output(r, 0, v.can(0), limit=12.0, inrush=20.0); output(r, 1, v.FALSE, limit=12.0, inrush=20.0, primary=0)   # OUT2 follows OUT1
amps(r, 0, 4.0); amps(r, 1, 4.0); r.run(100); off_ = (r.pin(0), r.pin(1))
r.sw(0, 1); r.run(100); on_ = (r.pin(0), r.pin(1)); total = r.b.L.sim_out_current(0)
# PWM set while the pair is on (stock aligned the follower's timer only at its off -> on edge), then off and on again
pwm(r, 0, duty=40, freq=100); r.run(100); smp = r.sample([0, 1], 50, step=0.05)
e0, e1 = edges(smp, 0), edges(smp, 1); live_ = round(e1[0][0] - e0[0][0], 2) if e0 and e1 else None
r.sw(0, 0); r.run(50); r.sw(0, 1); r.run(100)
smp = r.sample([0, 1], 50, step=0.05); pd = (duty_freq(smp, 0), duty_freq(smp, 1))
e0, e1 = edges(smp, 0), edges(smp, 1); in_step = len(e0) == len(e1) > 4 and all(l0 == l1 and abs(t0 - t1) <= 0.11 for (t0, l0), (t1, l1) in zip(e0, e1))
r.sw(0, 0); r.run(100); off2 = (r.pin(0), r.pin(1))
check('pairing: OUT2 (primary = OUT1) switches with OUT1, both pins together; OUT1 reports the sum of both currents (4 + 4 A); PWM 40 % on both, edges within 0.1 ms',
      off_ == (0, 0) and on_ == (1, 1) and 7.4 <= total <= 8.6 and pd[0] == pd[1] and abs(pd[0][0] - 40) <= 1.5 and in_step and off2 == (0, 0), (on_, total, pd, edges(smp, 0)[:3], edges(smp, 1)[:3]))
check('pairing: PWM switched on while the pair is on: both pins in step at once (out of step each chip would carry the whole current)', live_ is not None and abs(live_) <= 0.11, live_)
# One wire of a pair comes off: the other chip gets everything, and the limit (two outputs' worth) does not see it. A 7.5 A output
# reaches the board material's limit at 13.6 A (tools/verify_failure_points.py), a 31 A one at 44.6 A.
def pair(a0, a1, ms, duty=None):
    r = Rig(); switch(r, 0); output(r, 0, r.v.can(0), limit=15.0, inrush=40.0, inrush_ms=100, reset_mode=0, trip_ms=50); output(r, 1, r.v.FALSE, limit=15.0, inrush=40.0, primary=0)
    if duty: pwm(r, 0, duty=duty, freq=100)
    amps(r, 0, a0); amps(r, 1, a1); r.sw(0, 1); r.run(ms); return r.b.L.sim_out_state(0), r.pin(0), r.pin(1)
odd = [(x, y, d, got) for x, y, d, want in ((7, 7, None, 1), (8.4, 5.6, None, 1), (14, 0, None, FAULT_), (0, 14, None, FAULT_), (0, 14, 50, FAULT_), (9, 0, None, 1), (8, 8, None, FAULT_), (8, 8, 50, FAULT_), (7, 7, 50, 1))
       for got in [pair(x, y, 1000, d)] if got != (want, int(want == 1), int(want == 1))]
check('pairing, limit 15 A: 7 + 7 and 8.4 + 5.6 A run; 14 A through one chip alone (the other wire off) is cut, also under PWM; 9 A through one runs; 8 + 8 A is cut, also under PWM', odd == [], odd)
# A third output set to the same first one: only two can share a limit. The stock firmware lets it follow with nobody watching its current.
r = Rig(); switch(r, 0); output(r, 0, r.v.can(0), limit=15.0, inrush=40.0, inrush_ms=100, reset_mode=0, trip_ms=50)
for o in (1, 2): output(r, o, r.v.FALSE, limit=15.0, inrush=40.0, primary=0)
for o in range(3): amps(r, o, 3.0)
r.sw(0, 1); r.run(300); three = [r.pin(o) for o in range(3)]
amps(r, 1, 20.0); r.run(1000); big2 = [r.pin(o) for o in range(3)]
amps(r, 1, 3.0); amps(r, 2, 20.0); r.b.L.sim_out_state(0); r.sw(0, 0); r.run(100); r.W(0x1000, 0, 0); r.run(50); r.W(0x1000, 0, 1); r.run(50); r.sw(0, 1); r.run(1000); big3 = [r.pin(o) for o in range(3)]
check('pairing: a third output that names the same first one stays off; 20 A through the second is cut, through the third nothing flows', three == [1, 1, 0] and big2 == [0, 0, 0] and big3 == [1, 1, 0], (three, big2, big3))
# PWM left on in the second output's own settings, which count for nothing in a pair: its current must still be seen
r = Rig(); switch(r, 0); output(r, 0, r.v.can(0), limit=15.0, inrush=40.0, inrush_ms=100, reset_mode=0, trip_ms=50); output(r, 1, r.v.FALSE, limit=15.0, inrush=40.0, primary=0); pwm(r, 1, duty=50, freq=100)
amps(r, 0, 4.0); amps(r, 1, 4.0); r.sw(0, 1); r.run(500); sum_ = r.b.L.sim_out_current(0); amps(r, 1, 20.0); r.run(500)
check('pairing: PWM left on in the second output\'s own settings: the sum (4 + 4 A) still counts both, and 20 A through the second is cut', 7.4 <= sum_ <= 8.6 and (r.pin(0), r.pin(1)) == (0, 0), (sum_, r.pin(0), r.pin(1)))
# The second output had a short and is switched off in the settings: the first one goes on alone, the old reading of the second must not trip it
r = Rig(); switch(r, 0); output(r, 1, r.v.can(0), limit=15.0, inrush=40.0, inrush_ms=1000, reset_mode=0); r.b.set_load(1, 1.0, fault=1); r.sw(0, 1); r.run(300); r.W(0x1001, 0, 0); r.run(50); r.b.set_load(1, 0); r.sw(0, 0); r.run(50)
output(r, 0, r.v.can(0), limit=15.0, inrush=40.0, inrush_ms=100, reset_mode=0); r.W(0x1001, 17, 0); amps(r, 0, 5.0); r.sw(0, 1); r.run(1000)
check('pairing: the second output, switched off in the settings with a short on it, does not hold the first one off', r.pin(0) == 1, r.b.L.sim_out_state(0))
check('F13: no CAN overruns / time-outs, no fatal error', r.ok_bus())

# ====================================================================== F14 analog input as a switch / rotary, digital input frequency + duty
print('--- F14 analog switch, rotary switch, input PWM / frequency')
r = Rig(); v = r.v
for sub, val in [(1, 1), (4, 2000), (5, 1), (7, 250.0), (8, 1000.0), (9, 4.0), (0, 1)]: r.W(0x2200, sub, val)   # switch > 2000 mV; rotary 5 positions, 1 V steps from 0.25 V
output(r, 0, v.an_sw()); got = []
for volts in (0.1, 1.9, 2.1, 3.3, 4.6):
    r.b.set_analog(volts); r.run(40); got.append((volts, r.pin(0), int(r.var(v.an_rot()))))
check('analog input as a switch (on above 2000 mV) and as a 5-position rotary switch (positions 0-4 at 0.25 V + 1 V steps)',
      [g[1] for g in got] == [0, 0, 1, 1, 1] and [g[2] for g in got] == [0, 1, 1, 3, 4], got)
for sub, val in [(5, 1), (0, 1)]: r.W(0x1200 + 1, sub, val)    # IN_2 measures PWM (e.g. a 50 Hz 25 % signal from another module)
r.run(100)
for _ in range(25):
    r.b.set_input(1, '12v'); r.run(5); r.b.set_input(1, 'gnd'); r.run(15)
dd, ff = r.var(v.di_duty(1)), r.var(v.di_freq(1))
check('digital input PWM measurement: 50 Hz, 25 % signal on IN_2 reads about 50 Hz and 25 %', abs(ff - 50) <= 1 and abs(dd - 25) <= 1.5, (round(dd, 1), round(ff, 1)))
def sent(hi, lo, n):
    for _ in range(n): r.b.set_input(1, '12v'); r.run(hi); r.b.set_input(1, 'gnd'); r.run(lo)
def meas(): return v_(v.di(1)), round(v_(v.di_duty(1)), 1), round(v_(v.di_freq(1)), 1)
v_ = r.var; got = {}; r.run(200); got['wire goes to ground'] = (meas(), (0, 0, 0))
r.b.set_input(1, '12v'); r.run(1000); got['stays high'] = (meas(), (0, 100, 0)); r.b.set_input(1, 'gnd'); r.run(5000)
sent(200, 300, 4); got['2 Hz, 40 %, after 5 s of nothing'] = (meas(), (1, 40, 2)); r.run(1700); got['gone, 2 s'] = (meas(), (0, 0, 0))
r.W(0x1201, 2, 1); r.run(50); sent(5, 15, 10); got['inverted, 50 Hz'] = (meas(), (1, 75, 50)); r.run(200); got['inverted, to ground'] = (meas(), (0, 100, 0)); r.W(0x1201, 2, 0)
check('digital input PWM: a signal that stops reads 0 Hz and 0 or 100 %, one that comes back reads right again, also slow and inverted', all(abs(a - b) <= 1.5 for g, w in got.values() for a, b in zip(g, w)), got)
check('F14: no CAN overruns / time-outs, no fatal error', r.ok_bus())

# Settings of an input changed while the switch on it stands still (2027-01-02): the value must be right at once, not after the switch moves.
r = Rig(); v = r.v; bad = []
def now_(what, var, want): r.run(60); got_ = r.var(var); got_ == want or bad.append((what, got_, want))
for sub, val in [(1, MOMENTARY), (2, 0), (3, 20), (5, 0), (0, 1)]: r.W(0x1200 + 1, sub, val)
r.b.set_input(1, '12v'); now_('wire on', v.di(1), 1)
r.W(0x1201, 2, 1); now_('wire on, invert switched on', v.di(1), 0); r.W(0x1201, 2, 0); now_('invert off again', v.di(1), 1)
r.W(0x1201, 0, 0); now_('input off', v.di(1), 0); r.W(0x1201, 0, 1); now_('input on again', v.di(1), 1)
r.b.set_input(1, 'gnd'); r.run(60); r.W(0x1201, 1, LATCHING); r.b.set_input(1, '12v'); r.run(60); r.b.set_input(1, 'gnd'); now_('pressed once, latching', v.di(1), 1)
r.W(0x1201, 1, MOMENTARY); now_('wire off, latching changed to momentary', v.di(1), 0)
switch(r, 0, LATCHING); r.sw(0, 1); r.run(60); r.sw(0, 0); now_('CAN switch pressed once, latching', v.can(0), 1); r.W(0x1300, 13, MOMENTARY); now_('CAN switch off, changed to momentary', v.can(0), 0)
vi(r, 0, v.can(1), AND, v.TRUE, op1=AND, v2=v.TRUE, mode=LATCHING); switch(r, 1); r.sw(1, 1); r.run(60); r.sw(1, 0); now_('logic pressed once, latching', v.vi(0), 1); r.W(0x1400, 9, MOMENTARY); now_('logic off, changed to momentary', v.vi(0), 0)
for sub, val in [(1, 1), (2, MOMENTARY), (4, 2000), (5, 1), (7, 250.0), (8, 1000.0), (9, 4.0), (0, 1)]: r.W(0x2200, sub, val)
r.b.set_analog(3.0); now_('analog switch on', v.an_sw(), 1); r.W(0x2200, 0, 0); now_('analog input off: its switch', v.an_sw(), 0); now_('analog input off: its rotary', v.an_rot(), 0); now_('analog input off: mV', v.an_mv(), 0)
r.W(0x2200, 0, 1); now_('analog input on again', v.an_sw(), 1)
check('settings of an input changed while its switch stands still: on / off, invert, latching, analog switch; the value follows at once', not bad, bad)

# Grayhill keypads (20 keys and 6 keys): keys 180h + ID in bytes 0-2; LEDs 200h + ID, three per key in a row; brightness 300h + ID (keys, back light).
r = Rig(); v = r.v; kp = ps.PyNode('keypad'); r.bus.add(kp); last = {}; kp.on_rx = lambda f: last.__setitem__(f.id, bytes(f.data)); got = []
for model, k_ in ((24, 19), (20, 5)):
    for sub, val in [(1, NODE), (4, model), (5, 40), (6, 10), (9, 50), (10, 20), (8, v.can(0)), (0, 1)]: r.W(0x3000, sub, val)
    for sub, val in [(1, MOMENTARY), (2, 5), (7, v.kp_btn(0, k_)), (6, 2), (11, v.can(1)), (0, 1)]: r.W(0x3100 + k_, sub, val)
    output(r, 0, v.kp_btn(0, k_)); switch(r, 0); switch(r, 1); r.run(300)
    def leds(): r.run(300); return int.from_bytes(last[0x200 + NODE], 'little') >> (3 * k_)
    got.append((r.pin(0), leds(), last[0x300 + NODE][:2])); kp.send(0x180 + NODE, (1 << k_).to_bytes(8, 'little')); got.append((lambda l: (r.pin(0), l))(leds()))
    r.sw(0, 1); r.sw(1, 1); got.append((leds(), last[0x300 + NODE][:2])); kp.send(0x180 + NODE, bytes(8)); r.sw(0, 0); r.sw(1, 0); r.run(60); got.append(r.pin(0))
want = [(0, 0, bytes([50, 40])), (1, 5), (2, bytes([20, 10])), 0]
check('Grayhill keypads, 20 and 6 keys: the last key works, its three LEDs follow its value and its fault, dimmed and full brightness', got == want * 2, got)

# Blink keypads by their number of keys: the last key, and its LED in its place (12 keys: PKP-2600-SI CANopen manual rev 1.0, 11: the three colours
# one after the other, R12 = bit 11, G12 = 23, B12 = 35; the others: whole bytes per colour, as on the 15-key one's manual)
r = Rig(); v = r.v; kp = ps.PyNode('keypad'); r.bus.add(kp); last = {}; kp.on_rx = lambda f: last.__setitem__(f.id, bytes(f.data)); got = {}
for model, n in ((6, 12), (7, 15), (5, 10), (4, 8), (1, 4), (0, 2)):
    k_ = n - 1; w = n if n == 12 else 8 * ((n + 7) // 8)
    for sub, val in [(1, NODE), (4, model), (0, 1)]: r.W(0x3000, sub, val)
    for sub, val in [(1, MOMENTARY), (2, 5), (7, v.kp_btn(0, k_)), (6, 0), (0, 1)]: r.W(0x3100 + k_, sub, val)
    output(r, 0, v.kp_btn(0, k_)); r.run(300); off_ = (r.pin(0), int.from_bytes(last[0x200 + NODE], 'little'))
    kp.send(0x180 + NODE, (1 << k_).to_bytes(8, 'little')); r.run(300); on_ = (r.pin(0), int.from_bytes(last[0x200 + NODE], 'little'))
    kp.send(0x180 + NODE, (1 << (k_ + 1)).to_bytes(8, 'little')); r.run(60); other = r.pin(0); r.W(0x3100 + k_, 0, 0)
    got[n] = off_ == (0, 0) and on_ == (1, 1 << k_ | 1 << (2 * w + k_)) and other == 0 or (off_, on_, other)
check('Blink keypads with 2 to 15 keys: the last key works, and its LED (violet = red and blue) is the right one', all(x is True for x in got.values()), got)

# A key that blinks green while its output is on, and is red while that has tripped or a second signal is on: plain red then, no green left in it
r = Rig(); v = r.v; kp = ps.PyNode('keypad'); r.bus.add(kp); last = {}; kp.on_rx = lambda f: last.__setitem__(f.id, bytes(f.data)); got = []
for k in range(3): switch(r, k)
for sub, val in [(1, NODE), (4, 3), (0, 1)]: r.W(0x3000, sub, val)
for sub, val in [(7, v.can(0)), (2, 0), (12, 1), (17, 2), (8, v.can(1)), (3, 1), (11, v.can(2)), (6, 1), (0, 1)]: r.W(0x3100, sub, val)
for on_ in ((1, 0, 0), (1, 0, 1), (1, 1, 0), (0, 0, 0)):
    for k in range(3): r.sw(k, on_[k])
    r.run(300); got.append((int.from_bytes(last[0x200 + NODE], 'little'), int.from_bytes(last[0x300 + NODE], 'little')))
check('a key that blinks: another colour that takes its place is plain', got == [(0, 1 << 8), (1, 0), (1, 0), (0, 0)], got)

# A remote frame (ID and length, no data: a question for that message) leaves the chip's data registers as the last message left them.
r = Rig(); v = r.v; r.ecu.timers.clear(); r.ecu.q.clear(); canin(r, 0, 0x4F5, 0, length=8, op=GT, operand=5.0); r.W(0x0000, 3, 0); got = []
for fr in (ps.Frame(0x4F5, bytes([2] * 8)), ps.Frame(0x123, bytes([99] * 8)), ps.Frame(0x4F5, bytes(8), ide=2)): r.ecu.q.append(fr); r.run(50); got.append(r.var(v.canval(0)))
was = r.tool.read(r.base, 0x0000, 2); r.ecu.q.append(ps.Frame(0x124, bytes([2, 0, 0, 2, 1, 0, 0, 0]))); r.run(20); r.ecu.q.append(ps.Frame(r.base + 1, bytes(8), ide=2)); r.run(50)
check('remote frames: a CAN input does not read the bytes of the message before it, and no setting changes', got == [2, 2, 2] and was == 0 and r.tool.read(r.base, 0x0000, 2) == 0, (got, was, r.tool.read(r.base, 0x0000, 2)))

# The message filter with every CAN input in use, 11-bit and 29-bit IDs mixed, and two inputs on one message
r = Rig(); v = r.v; r.W(0x0000, 3, 1); ids_ = [0x18FEF000 + k if k % 3 == 1 else 0x600 + k for k in range(31)] + [0x600]
for k, i_ in enumerate(ids_): canin(r, k, i_, 8 if k == 31 else 0, length=8, op=GT, operand=-1.0, ext=int(i_ > 0x7FF))
r.run(50); n0 = r.b.counters()['rx_filtered']
for k, i_ in enumerate(ids_[:31]): r.ecu.q.append(ps.Frame(i_, bytes([k + 1, 77] + [0] * 6), ide=int(i_ > 0x7FF))); r.run(5)
got = [r.var(v.canval(k)) for k in range(32)]; n1 = r.b.counters()['rx_filtered']; r.ecu.q.append(ps.Frame(0x7F1, bytes(8))); r.run(10)
check('the message filter with all 32 CAN inputs in use: each hears its own message, others are not let in', got == list(range(1, 32)) + [77] and r.b.counters()['rx_filtered'] > n1, (got, n0, n1, r.b.counters()['rx_filtered']))

# Every kind of block switched off in the settings while its value is on: the value goes to 0 (an output on it would stay on for good).
r = Rig(); v = r.v; kp = ps.PyNode('keypad'); r.bus.add(kp); switch(r, 0); value(r, 8, 0); r.sw(0, 1); r.val16(0, 7); bad = []
vi(r, 0, v.can(0), AND, v.TRUE, op1=AND, v2=v.TRUE); cond(r, 0, v.canval(8), GT, 5); timer(r, 0, v.can(0), 0, 0); flasher(r, 0, v.can(0), 5000, 20); math(r, 0, 2, v.canval(8), const=3.0)
for sub, val in [(1, v.can(0)), (2, 0), (3, 0), (4, 0), (5, 9), (6, 1), (7, 0), (8, 0), (9, 1), (10, 0), (0, 1)]: r.W(0x1600, sub, val)
r.sw(0, 0); r.run(60); r.sw(0, 1)
for sub, val in [(1, NODE), (4, 8), (0, 1)]: r.W(0x3000, sub, val)
for sub, val in [(1, MOMENTARY), (0, 1)]: r.W(0x3100, sub, val)
r.W(0x3200, 0, 1); kp.send(0x180 + NODE, bytes([1, 0, 0, 0, 0])); kp.send(0x280 + NODE, bytes([1, 3, 0, 8, 0, 0, 0, 0])); kp.send(0x480 + NODE, struct.pack('<4H', 400, 0, 0, 0))
r.run(300); kinds = {'CAN input 1': (0x1300, [v.can(0)]), 'CAN input 9 (number)': (0x1308, [v.can(8), v.canval(8)]), 'virtual input': (0x1400, [v.vi(0)]), 'condition': (0x1500, [v.cond(0)]), 'timer': (0x1A00, [v.tm(0)]),
    'flasher': (0x1700, [v.fl(0)]), 'math': (0x1C00, [v.math(0)]), 'counter': (0x1600, [v.cnt(0)]), 'keypad dial': (0x3200, [v.kp0 + 20]), 'keypad key': (0x3100, [v.kp_btn(0, 0)]), 'keypad': (0x3000, [v.kp_btn(0, 0), v.kp0 + 20, v.kp0 + 22])}
for what, (ix, vs) in kinds.items():
    on_ = [r.var(x) for x in vs]; r.W(ix, 0, 0); r.run(60); off_ = [r.var(x) for x in vs]; r.W(ix, 0, 1); r.run(60)
    if what == 'keypad dial' or what == 'keypad key': kp.send(0x180 + NODE, bytes([0, 0, 0, 0, 0])); kp.send(0x180 + NODE, bytes([1, 0, 0, 0, 0])); kp.send(0x280 + NODE, bytes([1, 3, 0, 8, 0, 0, 0, 0])); r.run(60)
    if not all(on_) or any(off_): bad.append((what, 'on', on_, 'switched off', off_))
check('every kind of block switched off in the settings while it is on: its value goes to 0', not bad, bad)

# ====================================================================== F15 sleep on ignition off (force-sleep input)
print('--- F15 sleep on an input')
r = Rig(); v = r.v; switch(r, 0)
r.W(0x0000, 8, v.can(0)); r.run(200); awake = not r.b.flags()['asleep']
r.run(3200); r.sw(0, 1); r.run(300)
check('force-sleep input (0x0000 sub 8 = a CAN bit, e.g. ignition off from the ECU): board stays awake while 0, sleeps once it is 1', awake and r.b.flags()['asleep'], r.b.flags())

# Auto sleep (0x0000 sub 2): 30 s after the last of: an output on, a CAN frame, a USB cable. Each of the three alone keeps it awake.
def auto(before, hold, after=lambda r: None):
    """Seconds from the end of `hold` (run for 40 s) until the board sleeps; None = it fell asleep during it, 99 = never (in 45 s)"""
    r = Rig(); r.W(0x0000, 2, 1); before(r); r.ecu.timers.clear(); r.ecu.q.clear(); r.run(20)
    for _ in range(40):
        hold(r); r.run(1000)
        if r.b.flags()['asleep']: return None
    after(r); t0 = r.bus.now
    while not r.b.flags()['asleep'] and r.bus.now < t0 + 45_000_000: r.run(100)
    return round((r.bus.now - t0) / 1e6, 1) if r.b.flags()['asleep'] else 99
def lamp(r): switch(r, 0); output(r, 0, r.v.can(0), limit=5.0, inrush=10.0, inrush_ms=100, reset_mode=0); amps(r, 0, 2.0); r.sw(0, 1); r.run(200)
def mains(r): r.W(0x1300, 0, 0); output(r, 0, r.v.TRUE, limit=5.0, inrush=10.0, inrush_ms=100, reset_mode=0); amps(r, 0, 2.0); r.run(200)
a = {'an output on': auto(mains, lambda r: None, lambda r: r.b.L.sim_set_usb(0) or r.W(0x1000, 1, 0)), 'CAN frames': auto(lambda r: None, lambda r: r.ecu.q.append(ps.Frame(0x7A, bytes(8), src='ecu'))), 'a USB cable': auto(lambda r: r.b.L.sim_set_usb(1), lambda r: None, lambda r: r.b.L.sim_set_usb(0))}
check('auto sleep: an output that is on, CAN frames or a USB cable each keep the board awake by themselves; it sleeps 30 s after the last of them', all(x is not None and 28.9 <= x <= 31 for x in a.values()), a)
r = Rig(); r.W(0x0000, 3, 1); r.W(0x0000, 2, 1); r.ecu.timers.clear(); r.ecu.q.clear(); r.ecu.every(100_000, lambda t: r.ecu.send(0x555, bytes(8))); r.run(45_000)
check('auto sleep with the CAN filter on: messages meant for others keep the board awake too (it would start again every 30 s with the key on)', not r.b.flags()['asleep'], r.b.flags())
def blown(r): mains(r); amps(r, 0, 9.0); r.run(1000); assert r.b.L.sim_out_state(0) == FAULT_; r.W(0x1000, 1, 0)
check('auto sleep: an output that tripped for good is off: it does not keep the board awake (it would empty the car battery)', (t_ := auto(blown, lambda r: None)) is None, t_)

# The wrong thing chosen there ("always on", or a switch the wrong way round) and saved: the board fell asleep in the instant it started, each time, also
# with a USB cable in it, and could never be set right again. Now it stays up 3 s after a start, silent but for answers to the PC tool, longer
# while that talks to it, and as long as a USB cable is in.
def set_wrong():
    r = Rig(); r.W(0x0000, 8, r.v.TRUE); saved = r.tool.burn(r.base); r.run(3500); return saved and r.b.flags()['asleep'], r.b.fram(), r.base
was, fram, base_ = set_wrong()
def restart(usb):
    bus = ps.Bus(); t = ps.Tool(bus); ecu = ps.PyNode('ecu'); b = ps.Board(ps.BOARD_A, 'A1', SO, fram=fram); rx = []; bus.add(t, ecu, b); bus.watch.append(lambda f: f.src == 'A1' and rx.append(f.id))
    if usb: t = ps.UsbTool(bus, b); bus.add(t)
    return bus, t, b, rx
bus, t, b, rx = restart(False); bus.run_for(700); rx.clear(); bus.run_for(1300); up = not b.flags()['asleep']; quiet = list(rx); bus.run_for(2500); back = b.flags()['asleep']
check('always-asleep setting saved: after a start the board is up 3 s, without a word on CAN after the first instant (it would keep the others awake), then asleep', was and up and not quiet and back, (was, up, [hex(i) for i in quiet], back))
bus, t, b, rx = restart(False); bus.run_for(1500); ok_ = []
for _ in range(6): ok_.append(t.read(base_, 0x0000, 8) == 1); bus.run_for(900)
ok_.append(t.write(base_, 0x0000, 8, 0) is not None and t.burn(base_)); bus.run_for(5000)
check('always-asleep setting saved: the PC tool on CAN reaches it after a start, it stays up while the tool talks, and can be set right', all(ok_) and not b.flags()['asleep'] and len(rx) > 50, (ok_, b.flags()['asleep'], len(rx)))
bus, t, b, rx = restart(True); bus.run_for(20000); up = not b.flags()['asleep']; ok_ = t.write(base_, 0x0000, 8, 0) is not None and t.burn(base_)
check('always-asleep setting saved: with a USB cable in it stays up, and can be set right', up and ok_, (up, ok_))
# The same trap with "mute CAN": without its status messages the PC tool takes the board for switched off and sends it nothing, on USB too
r = Rig(); r.W(0x0000, 7, r.v.TRUE); saved = r.tool.burn(r.base); fram = r.b.fram(); base_ = r.base; n_ = []
bus, t, b, rx = restart(False); bus.run_for(4000); rx.clear(); bus.run_for(1000); n_.append(len(rx)); t.read(base_, 0x0000, 7); rx.clear(); bus.run_for(1000); n_.append(len(rx)); bus.run_for(3000); rx.clear(); bus.run_for(1000); n_.append(len(rx))
bus, t, b, rx = restart(True); usb_ = []; t.watch.append(lambda f: usb_.append(f.id)); bus.run_for(4000); usb_.clear(); bus.run_for(1000); n_.append(len(usb_))
check('"mute CAN" always on: silent, but the status comes back with a USB cable in, and for 3 s after a word from the PC tool', saved and n_[0] == n_[2] == 0 and n_[1] > 50 and n_[3] > 50, n_)

# ====================================================================== F16 tach-style output: frequency follows a CAN value
print('--- F16 tach output (frequency from a CAN value)')
# Vendors: Link "Tacho" aux output (multiplier 1 = 1 pulse per ignition event, 50 % duty), Haltech tachometer output
# (pulses per engine cycle = cylinders), Adaptronic (4 cyl = 2 pulses / rev, 8 cyl = 4); sources in docs/feature-parity.md.
# Here the ECU sends RPM on CAN and the PDM makes a 50 % square wave of RPM x pulses per rev / 60 Hz on a PROFET output.
TACH = 0x7C00   # custom block 0x7C00 + output (core/param_defs.h OUTPUT_FREQ_PARAMS): sub 0 on, 1 input var, 2 factor
                # (Hz per input unit = pulses per rev / 60 for RPM), 3 minimum Hz (below: no pulses, output low), 4 maximum Hz
def tach(r, o, ppr, fmin=None, fmax=None, var=None):
    r.W(TACH + o, 1, r.v.canval(8) if var is None else var); r.W(TACH + o, 2, float(ppr / 60.0))
    if fmin is not None: r.W(TACH + o, 3, fmin)
    if fmax is not None: r.W(TACH + o, 4, fmax)
    r.W(TACH + o, 0, 1)
def wave(r, outs, ms):
    """Edges of the output pins over the next ms: one [(t_ms, level)] list per output (sim pin log, exact to 1 us)."""
    r.b.watch(*[r.b.model['outputs'][o][0] for o in outs]); r.run(ms); e = r.b.edges()
    return [[(t / 1000.0, l) for t, i, l in e if i == k] for k in range(len(outs))]
def periods(ed):
    """[(rise t_ms, period ms, high ms)] for each full period (rise to rise) in an edge list."""
    rises = [t for t, l in ed if l == 1]; out = []
    for a, b in zip(rises, rises[1:]):
        f = [t for t, l in ed if l == 0 and a < t < b]
        out.append((a, round(b - a, 4), round(f[0] - a, 4) if f else None))
    return out
def hz(ed):
    """(frequency Hz, duty %) over the full periods of an edge list, or (None, None) with under 2 periods."""
    p = periods(ed)
    if len(p) < 2 or any(x[2] is None for x in p): return None, None
    return round(1000.0 * len(p) / sum(x[1] for x in p), 2), round(100.0 * sum(x[2] for x in p) / sum(x[1] for x in p), 2)
def near(f, want, pct): return f is not None and abs(f - want) <= want * pct / 100.0
r = Rig(); v = r.v; value(r, 8, 0)                         # RPM: bytes 0-1 of 0x4F1, unsigned, x1 (ECU stand-in, every 10 ms)
for o in (0, 1): output(r, o, v.TRUE); pwm(r, o, duty=50, freq=100)
present = r.tool.read(r.base, TACH, 0) is not None
dflt = tuple(r.tool.read(r.base, TACH, s) for s in range(5)) if present else None
check('tach params 0x7C00 + output: defaults off, input 0, factor 1.0 Hz per unit, minimum 16 Hz, maximum 1000 Hz',
      dflt == (0, 0, ps.f32(1.0), 16, 1000), dflt if present else 'no param block 0x7C00 in this firmware')
refused = present and all(r.tool.write(r.base, TACH, s, val) is None for s, val in [(3, 15), (4, 1001), (2, ps.f32(-1.0))])
check('tach params refuse a minimum below 16 Hz (16-bit timer at 1 MHz: 65536 counts = 15.3 Hz), a maximum above 1000 Hz, a negative factor',
      refused)
got4 = {}; got8 = {}
if present:
    tach(r, 0, 2); tach(r, 1, 4)                           # OUT1: 4-cylinder tach (2 pulses / rev); OUT2: 8-cylinder (4 pulses / rev)
    for rpm in (600, 3000, 6000, 7500, 9000):
        r.val16(0, rpm); r.run(80); w = wave(r, [0, 1], 320)
        got4[rpm] = hz(w[0]); got8[rpm] = hz(w[1])
ok4 = present and all(near(got4[x][0], x * 2 / 60, 0.2) and abs(got4[x][1] - 50) <= 0.5 for x in got4)
ok8 = present and all(near(got8[x][0], min(x * 4 / 60, 1000), 0.2) and abs(got8[x][1] - 50) <= 0.5 for x in got8)
check('tach 4 cylinder (2 pulses / rev, 50 % duty) from CAN RPM: 600 -> 20 Hz, 3000 -> 100, 6000 -> 200, 7500 -> 250, 9000 -> 300 Hz (within 0.2 %, duty 50 +-0.5 %)',
      ok4, got4)
check('tach 8 cylinder (4 pulses / rev) on a second output at the same time, own timer: 600 -> 40 Hz ... 7500 -> 500, 9000 -> 600 Hz (above the 400 Hz fixed-frequency limit)',
      ok8, got8)
info['tach_4cyl_hz_duty'] = got4; info['tach_8cyl_hz_duty'] = got8
# engine stopped / below the minimum: no pulses, output low (a gauge reads 0); pulses come back with RPM
off = None
if present:
    seq = []
    for rpm in (0, 400, 600):                              # 0 Hz, 13.3 Hz (below 16), 20 Hz
        r.val16(0, rpm); r.run(80); w = wave(r, [0], 300)[0]; seq.append((rpm, len(w), r.pin(0), hz(w)[0]))
    off = seq
check('tach below its minimum (16 Hz): RPM 0 and 400 (13.3 Hz) give no pulses and a low output; 600 RPM gives 20 Hz again',
      off is not None and off[0][1:3] == (0, 0) and off[1][1:3] == (0, 0) and near(off[2][3], 20, 0.2), off)
# clamp at the maximum
clamp = None
if present:
    r.W(TACH, 4, 250); r.val16(0, 9000); r.run(80); clamp = hz(wave(r, [0], 100)[0]); r.W(TACH, 4, 1000)
check('tach maximum (sub 4 = 250 Hz): 9000 RPM (300 Hz) is held at 250 Hz', clamp is not None and near(clamp[0], 250, 0.2), clamp)
# step response: 3000 -> 6000 RPM (100 -> 200 Hz). Budget: ECU frame period 10 ms + one 2 ms logic cycle + the running
# 10 ms period (the timer takes a new period at its next update event) + 1 ms = 23 ms; no runt or missed pulse
step = None
if present:
    r.val16(0, 3000); r.run(100); t_set = r.bus.now / 1000.0; r.val16(0, 6000); w = wave(r, [0], 60)[0]
    p = periods(w); first = next((a for a, per, hi in p if abs(per - 5.0) <= 0.05), None)
    step = (round(first - t_set, 2) if first else None, sorted(set(round(per, 3) for a, per, hi in p)),
            all(hi is not None and abs(hi / per - 0.5) <= 0.01 for a, per, hi in p))
check('tach step 3000 -> 6000 RPM: first 200 Hz period starts within 23 ms of the new CAN value; every period is 10 or 5 ms, all 50 % (no runt, no missed pulse)',
      step is not None and step[0] is not None and step[0] <= 23 and set(step[1]) <= {10.0, 5.0} and step[2], step)
info['tach_step_latency_ms'] = step[0] if step else None
# ramp 1000 -> 7000 RPM in 600 ms (ECU value every 10 ms): frequency tracks, every period between the ramp's end
# periods and never longer than the one before (no missed pulse), each high time 50 % of its period
ramp = None
if present:
    r.val16(0, 1000); r.run(100); r.b.watch(r.b.model['outputs'][0][0]); r.b.edges()
    for k in range(61): r.val16(0, 1000 + 100 * k); r.run(10)
    w = [(t / 1000.0, l) for t, i, l in r.b.edges()]; p = periods(w)
    pers = [per for a, per, hi in p] or [0.0]
    ramp = dict(n=len(p), longest=max(pers), shortest=min(pers),
                grew=[(round(p[i][0]), pers[i], pers[i + 1]) for i in range(len(pers) - 1) if pers[i + 1] > pers[i] + 0.002],
                duty_bad=[(round(a), per, hi) for a, per, hi in p if hi is None or abs(hi / per - 0.5) > 0.01], steps=len(set(pers)))
check('tach ramp 1000 -> 7000 RPM in 600 ms (CAN value every 10 ms): periods stay within 30 .. 4.29 ms, never grow (no missed pulse), all 50 %, 30 or more frequency steps',
      ramp is not None and ramp['longest'] <= 30.0 * 1.001 and ramp['shortest'] >= 60000 / 7000 / 2 * 0.999 and not ramp['grew'] and not ramp['duty_bad'] and ramp['steps'] >= 30, ramp)
info['tach_ramp'] = ramp
# steady state: period spread at 6000 RPM over 1 s (timer-driven edges; jitter = spread of rise-to-rise times)
jit = None
if present:
    r.val16(0, 6000); r.run(100); p = periods(wave(r, [0], 1000)[0]); pers = [per for a, per, hi in p] or [0.0]
    jit = (len(p), round((max(pers) - min(pers)) * 1000, 1))
check('tach steady 6000 RPM (200 Hz) for 1 s: 199 or more periods, rise-to-rise spread under 2 us', jit is not None and jit[0] >= 199 and jit[1] < 2, jit)
info['tach_jitter_us'] = jit
# off again (sub 0 = 0): back to the fixed 100 Hz of the stock PWM settings
back = None
if present:
    r.W(TACH, 0, 0); r.run(100); back = hz(wave(r, [0], 100)[0])
check('tach off (sub 0 = 0): the output is back on its fixed PWM frequency (100 Hz, 50 %)', back is not None and near(back[0], 100, 0.2) and abs(back[1] - 50) <= 0.5, back)
check('F16: no CAN overruns / time-outs, no fatal error', r.ok_bus())
# paired output follows the tach frequency of its primary (custom: the follower copies the primary's timer period)
r = Rig(); v = r.v; value(r, 8, 0); pair = None
output(r, 0, v.TRUE); pwm(r, 0, duty=50, freq=100); output(r, 2, v.FALSE, primary=0)
if present:
    tach(r, 0, 2); r.val16(0, 4500); r.run(100); w = wave(r, [0, 2], 200); pair = (hz(w[0]), hz(w[1]))
check('tach on a paired output (OUT3 follows OUT1): both pins 150 Hz at 4500 RPM, 50 %', pair is not None and all(x[0] is not None and near(x[0], 150, 0.2) and abs(x[1] - 50) <= 0.5 for x in pair), pair)
# A fixed PWM frequency below 16 Hz (a settings file, or the Advanced screen: the field takes 0-400). Most timers are 16-bit
# (RM0390: TIM3/4/9-14), 10 Hz at 1 MHz needs 99999 counts: stock keeps the low 16 bits and a 50 % output just stays on.
r = Rig(); v = r.v
for o in (1, 2): output(r, o, v.TRUE); pwm(r, o, duty=50, freq=10)                       # OUT2 on TIM4 (16-bit), OUT3 on TIM5 (32-bit)
r.run(300); w = wave(r, [1, 2], 600); low_ = [hz(x) for x in w]
check('a fixed PWM frequency of 10 Hz runs at the lowest the timers can do, 16 Hz, at the right 50 % (stock: fully on)', all(x[0] is not None and near(x[0], 16, 0.2) and abs(x[1] - 50) <= 0.5 for x in low_), low_)

# MCU safety (core/safety.h): the independent watchdog runs in every rig above; none of these features may trip it
wr, gap, nb = ps.watchdog_summary(); info['longest_refresh_gap_ms'] = gap
check(f'MCU safety: no watchdog reset in any S3 scenario ({nb} boards: PWM / soft start, flashers, wipers, keypads, tables, trip times, retries); '
      f'longest refresh gap {gap:.1f} ms <= half the 1.0 s shortest run timeout', wr == [] and 0 < gap <= ps.SAFETY_WDG_MIN_MS / 2, (wr, gap))

# ====================================================================== summary
cnt = {t: sum(1 for x in res if x[1] == t) for t in ('PASS', 'FAIL', 'XFAIL', 'XPASS')}
print(f"\nS3: {cnt['PASS']} of {cnt['PASS'] + cnt['FAIL']} checks passed, {cnt['XFAIL']} expected failures (gaps with a proposal), {cnt['XPASS']} unexpected passes")
print(json.dumps(info))
json.dump(dict(checks=res, info=info), open('/tmp/s3_results.json', 'w'), indent=1)
sys.exit(1 if cnt['FAIL'] or cnt['XPASS'] else 0)
