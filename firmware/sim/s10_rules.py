#!/usr/bin/env python3
"""s10: random settings, random switches, loads and shorts, held against plain safety rules, pin by pin (every edge, 1 us).

The other suites know what a given setting should do. This one only knows what must never happen, whatever is set:
  R1  an output is on only while its trigger is true (a second output of a pair: the first one's), and never when switched off in the settings
  R2  a load over the limit is cut: after the inrush window + the trip time; also a short, also in a pair, also with a limit that is too high to measure
  R3  an output that should be on, with a healthy load, is on
  R4  over the critical temperature only the outputs chosen to stay on are on
  R5  an overload on a PWM output is seen, whatever its frequency
usage: python3 firmware/sim/s10_rules.py <sim out dir> [--rounds n] [--seed n]     (exit 1 on any broken rule)
"""
import sys, random, struct, pdmsim as ps
def opt(name, d): return int(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else d
SO = sys.argv[1]; ROUNDS = opt('--rounds', 40); seed = opt('--seed', 1); rnd = random.Random(seed); res = []
def check(name, ok, info=''): res.append(ok); print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else f' : {info}'), flush=True)
toF = lambda u: struct.unpack('<f', struct.pack('<I', u))[0]
RATED = {'BTS7008-2EPA': 7.5, 'BTS7004-1EPP': 15.0, 'BTS70012-1ESP': 31.0}

def run(model, name):
    bus = ps.Bus(); tool = ps.Tool(bus); ecu = ps.PyNode('ecu'); b = ps.Board(model, name, SO); base = model['base'][1]
    bus.add(tool, ecu, b); bus.run_for(1200); R = rnd.randrange; N = len(model['outputs']); pins = [o[0] for o in model['outputs']]; rated = [RATED[o[5]] for o in model['outputs']]
    can0 = b.var_canin(0); trig = [can0 + 2 * k for k in range(4)]; L = b.counters()['var_map']; broken = {k: [] for k in ('R1', 'R2', 'R3', 'R4')}; seen = dict.fromkeys(broken, 0)
    def W(i, s, v):
        if tool.write(base, i, s, ps.f32(v) if isinstance(v, float) else v) is None: raise RuntimeError((hex(i), s, v))
    for k in range(4):
        for s, v in {3: 0, 4: 0x4F0, 5: k, 6: 1, 7: 1.0, 8: 0.0, 9: 0, 10: 0, 11: 0, 12: 1.0, 13: 0, 1: 0, 0: 1}.items(): W(0x1300 + k, s, v)
    W(0x1800, 0, 0); b.watch(*pins); lev = [b.level(p) for p in pins]
    for rnd_no in range(ROUNDS):
        ecu.q.append(ps.Frame(0x4F0, b'\0' * 8, src='ecu')); b.set_temp(25); bus.run_for(60)
        for o in range(N): b.set_load(o, 0)
        C = []
        for o in range(N):                                                            # settings: everything legal, the odd as well as the usual
            c = dict(en=int(R(8) > 0), src=rnd.choice(trig + trig + [0, 1]), lim=rnd.choice([rated[o], rnd.uniform(1.5, rated[o]), rnd.uniform(rated[o], 100), 100.0]),
                     inr=rnd.choice([rnd.uniform(5, 50), 100.0]), inms=rnd.choice([0, R(300), 100]), mode=R(3), rms=rnd.choice([0, R(30), 300, 1000]), tries=R(5),
                     pwm=int(R(3) == 0), soft=R(2), ramp=rnd.choice([0, R(400)]), duty=rnd.choice([0, 100, R(101), 50]), hz=rnd.choice([0, 1, R(401), 100, 400]),
                     pair=rnd.choice([-1, -1, -1, R(N), o - 1 if o else -1]), trip=rnd.choice([0, 0, R(400)]))
            W(0x1000 + o, 0, 0)
            for s, v in {1: c['src'], 2: float(c['lim']), 3: float(c['inr']), 4: c['inms'], 5: c['mode'], 6: c['rms'], 7: c['tries'], 8: c['pwm'], 9: c['soft'], 10: 0, 12: c['duty'],
                         13: c['hz'], 14: c['ramp'], 17: c['pair'] & 0xFFFFFFFF}.items(): W(0x1000 + o, s, v)
            W(0x7D00 + o, 0, c['trip']); W(0x7C00 + o, 0, 0); C.append(c)
        keep = R(256); W(0x7F00, 3, keep)
        lead = list(range(N)); has = {}                                               # which pairs are real: an output that follows nobody, and only one follower each
        for o, c in enumerate(C):
            p = c['pair']
            if p >= 0 and p != o and C[p]['pair'] == -1 and p not in has: lead[o] = p; has[p] = o
        for o in rnd.sample(range(N), N): W(0x1000 + o, 0, C[o]['en'])
        amps = [rnd.choice([0, 1.2, min(C[lead[o]]['lim'], rated[o]) * .6]) for o in range(N)]; fault = [0] * N; hot = False
        on = [int(C[lead[o]]['en'] and C[o]['en'] and C[lead[o]]['src'] == 1) for o in range(N)]
        for o in range(N): b.set_load(o, b.vbat / amps[o] if amps[o] else 0)
        bus.run_for(30); b.edges(); lev = [b.level(p) for p in pins]; spoiled = set(); bits = 0
        since = {o: None for o in range(N)}                                           # when this output's load went over its limit
        for step in range(8):
            a = R(5)
            if a < 3: bits = R(16); ecu.q.append(ps.Frame(0x4F0, bytes([bits]) + b'\0' * 7, src='ecu'))
            elif a == 3:
                o = R(N)
                if R(2): fault[o] = 1; spoiled.add(lead[o])
                else: amps[o] = rnd.uniform(1.4, 3) * max(C[lead[o]]['lim'], rated[o]); spoiled.add(lead[o])
                b.set_load(o, b.vbat / max(amps[o], .5), fault[o])
            else: hot = not hot; b.set_temp(120 if hot else 25)
            t0 = bus.now; old = list(on); bus.run_for(12); settle = bus.now
            if a == 4: bus.run_for(2200 if not hot else 800); settle = bus.now        # the sensor is read every 250 ms
            vals = {v: b.L.sim_var(v) for v in trig + [0, 1]}
            want = [bool(C[o]['en'] and C[lead[o]]['en'] and vals[C[lead[o]]['src']] and not (hot and not keep >> lead[o] & 1)) for o in range(N)]; on = want
            b.edges(); lev = [b.level(p) for p in pins]; start = [bus.now if l else None for l in lev]; high = [0] * N; t1 = bus.now; last = [t1] * N; longest = [0] * N; lv = list(lev); fall = [None] * N
            dur = rnd.choice([120, 400, 1500]); bus.run_for(dur); end = bus.now
            for t, i, l in b.edges() + [(end, i, None) for i in range(N)]:            # time on, and the longest stretch on (PWM gaps and off times under 80 ms count as on)
                if lv[i]: high[i] += t - last[i]; longest[i] = max(longest[i], t - (start[i] if start[i] is not None else t))
                if l is None: continue
                if l and not lv[i]:
                    if not C[lead[i]]['pwm'] or C[lead[i]]['duty'] == 100 or fall[i] is None or t - fall[i] > 80_000: start[i] = t
                if not l and lv[i]: fall[i] = t
                lv[i] = l; last[i] = t
            where = lambda o: dict(round=rnd_no, step=step, out=o + 1, follows=lead[o] + 1, want=want[o], high_ms=round(high[o] / 1000, 1), stretch_ms=round(longest[o] / 1000, 1), of_ms=dur, amps=round(amps[o], 1),
                                   fault=fault[o], hot=hot, keep=keep, set={k: (round(v, 1) if isinstance(v, float) else v) for k, v in C[lead[o]].items()})
            for o in range(N):
                c = C[lead[o]]; mate = has.get(lead[o], None); grp = [lead[o]] + ([mate] if mate is not None else [])
                if not want[o]:
                    seen['R4' if hot else 'R1'] += 1
                    if high[o]: broken['R4' if hot and C[o]['en'] and c['en'] and vals[c['src']] else 'R1'].append(where(o))
                    continue
                total = sum(amps[g] for g in grp if C[g]['en']); short = any(fault[g] and C[g]['en'] for g in grp)
                duty = c['duty'] if c['pwm'] else 100
                if lead[o] not in spoiled and not hot and duty >= 2 and total <= .9 * c['lim'] and (len(grp) == 1 or max(amps[g] for g in grp) * 1.5 <= .9 * c['lim']) and total <= .9 * c['inr'] and dur >= 400:
                    seen['R3'] += 1; ramp = c['ramp'] if c['pwm'] and c['soft'] else 0
                    if high[o] < (dur - 60 - ramp) * 1000 * duty / 100 * .8 - 3000: broken['R3'].append(where(o))
                if (short or total > 1.3 * c['lim'] or any(amps[g] > 1.3 * 2.7 * ps.KILIS[model['outputs'][g][5]] / ps.RSENSE and C[g]['en'] for g in grp)) and (on_us := duty * 1e4 / max(16, c['hz'] or 100) if duty < 100 else 1e9) >= 600 and (duty == 100 or c['rms'] >= 300):   # a retry after a few ms looks like a PWM pause
                    seen['R2'] += 1; slow = 0 if duty == 100 else 20 * 100 / (duty * 2 / 3) + c['soft'] * c['ramp']    # a PWM pulse is measured in its last part only, and needs 0.2 ms to be measured at all
                    if longest[o] > (c['inms'] + c['trip'] + 100 + slow) * 1000: broken['R2'].append(where(o))
    f = b.flags(); tag = name
    for k, what in (('R1', 'an output is on only while its trigger is true, and never when switched off'), ('R2', 'a load over the limit or a short is cut after the inrush window and the trip time'),
                    ('R3', 'an output that should be on, with a healthy load, is on'), ('R4', 'over the critical temperature only the outputs chosen to stay on are on')):
        check(f'{tag} {k} {what} ({seen[k]} looks)', seen[k] > 5 and not broken[k], f'{len(broken[k])} times, first: ' + '\n     '.join(map(str, broken[k][:3])))
    check(f'{tag} no reset, no crash', not f['fatal'] and not b.resets, (f, b.resets[:2]))

def in_step(model, name):
    """A PWM output's current can only be read inside its pulse. Main loop and PWM run from one crystal: if they stay in step, every reading may fall in the pause"""
    bus = ps.Bus(); tool = ps.Tool(bus); b = ps.Board(model, name, SO); base = model['base'][1]; bus.add(tool, b); bus.run_for(1200); worst = []; lim = RATED[model['outputs'][0][5]]
    for hz in (50, 100, 200, 250, 333, 400):
        for duty in (10, 16, 25, 50, 75, 95):
            if duty * 1e4 / hz < 600: continue
            for phase in range(5):
                tool.write(base, 0x1000, 0, 0); b.set_load(0, b.vbat / (lim * .5))
                for s, v in {1: 1, 2: ps.f32(lim), 3: ps.f32(100.0), 4: 0, 5: 0, 8: 1, 9: 0, 10: 0, 12: duty, 13: hz, 17: 0xFFFFFFFF, 0: 1}.items(): tool.write(base, 0x1000, s, v)
                bus.run_for(50 + phase * 1.7); ran = b.L.sim_out_state(0) == 1; b.set_load(0, b.vbat / (lim * 1.4)); t0 = bus.now
                while b.L.sim_out_state(0) == 1 and bus.now < t0 + 1_000_000: bus.run_for(1)
                worst.append(((bus.now - t0) / 1000 if ran else 9999, hz, duty))
    worst.sort(reverse=True); check(f'{name} R5 an overload on a PWM output is seen within 0.4 s, at every frequency and pulse from 0.6 ms on ({len(worst)} starts)', worst[0][0] < 400, worst[:4])

run(ps.BOARD_A, 'A1'); run(ps.BOARD_B, 'B')
in_step(ps.BOARD_A, 'A1'); in_step(ps.BOARD_B, 'B')
print(f'{sum(res)} of {len(res)} PASS (seed {seed})'); sys.exit(0 if all(res) else 1)
