#!/usr/bin/env python3
"""s10: random settings, random switches, loads and shorts, held against plain safety rules, pin by pin (every edge, 1 us).

The other suites know what a given setting should do. This one only knows what must never happen, whatever is set:
  R1  an output is on only while its trigger is true (a second output of a pair: the first one's), and never when switched off in the settings
  R2  a load over the limit is cut: after the inrush window + the trip time; also a short, also in a pair, also with a limit that is too high to measure
  R3  an output that should be on, with a healthy load, is on
  R4  over the critical temperature only the outputs chosen to stay on are on
  R5  an overload on a PWM output is seen, whatever its frequency
  R6  soft start: no pulse longer than the ramp allows, and a change of the settings or of the dimmer is followed, during the ramp and after it
  R7  sleep: with everything off and quiet the board falls asleep and stays asleep, whatever the switches are wired to; no switch feeds +3V3
      meanwhile; a wake-up switch that moves wakes it, any other does not
Settings are also changed one at a time while everything runs.
usage: python3 firmware/sim/s10_rules.py <sim out dir> [--rounds n] [--seed n]     (exit 1 on any broken rule)
"""
import os, sys, random, struct, pdmsim as ps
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
        def draw(o): return dict(en=int(R(8) > 0), src=rnd.choice(trig + trig + [0, 1]), lim=rnd.choice([rated[o], rnd.uniform(1.5, rated[o]), rnd.uniform(rated[o], 100), 100.0]),
                     inr=rnd.choice([rnd.uniform(5, 50), 100.0]), inms=rnd.choice([0, R(300), 100]), mode=R(3), rms=rnd.choice([0, R(30), 300, 1000]), tries=R(5),
                     pwm=int(R(3) == 0), soft=R(2), ramp=rnd.choice([0, R(400)]), duty=rnd.choice([0, 100, R(101), 50]), hz=rnd.choice([0, 1, R(401), 100, 400]),
                     pair=rnd.choice([-1, -1, -1, R(N), o - 1 if o else -1]), trip=rnd.choice([0, 0, R(400)]))
        SUB = dict(en=0, src=1, lim=2, inr=3, inms=4, mode=5, rms=6, tries=7, pwm=8, soft=9, duty=12, hz=13, ramp=14, pair=17)
        def put(o, k):
            v = C[o][k]
            if k == 'trip': W(0x7D00 + o, 0, v)
            else: W(0x1000 + o, SUB[k], float(v) if k in ('lim', 'inr') else v & 0xFFFFFFFF)
        for o in range(N):                                                            # settings: everything legal, the odd as well as the usual
            C.append(draw(o)); W(0x1000 + o, 0, 0); W(0x1000 + o, 10, 0); W(0x7C00 + o, 0, 0); [put(o, k) for k in C[o] if k != 'en']
        keep = R(256); W(0x7F00, 3, keep)
        def pairs():                                                                  # which pairs are real: an output that follows nobody, and only one follower each
            lead, has = list(range(N)), {}
            for o, c in enumerate(C):
                p = c['pair']
                if p >= 0 and p != o and C[p]['pair'] == -1 and p not in has: lead[o] = p; has[p] = o
            return lead, has
        group = lambda o: {x for x in range(N) if lead[x] == lead[o]}
        lead, has = pairs()
        for o in rnd.sample(range(N), N): W(0x1000 + o, 0, C[o]['en'])
        amps = [rnd.choice([0, 1.2, min(C[lead[o]]['lim'], rated[o]) * .6]) for o in range(N)]; fault = [0] * N; hot = False
        on = [int(C[lead[o]]['en'] and C[o]['en'] and C[lead[o]]['src'] == 1) for o in range(N)]
        for o in range(N): b.set_load(o, b.vbat / amps[o] if amps[o] else 0)
        bus.run_for(30); b.edges(); lev = [b.level(p) for p in pins]; spoiled = set(); bits = 0
        since = {o: None for o in range(N)}                                           # when this output's load went over its limit
        for step in range(8):
            spoiled |= {o for o in range(N) if on[o] and sum(amps[g] for g in group(o)) > .9 * min(C[lead[o]]['lim'], C[lead[o]]['inr'])}     # may have tripped for good before the change
            a = R(7)
            if a < 2: bits = R(16); ecu.q.append(ps.Frame(0x4F0, bytes([bits]) + b'\0' * 7, src='ecu'))
            elif a == 2:
                o = R(N)
                if R(2): fault[o] = 1; spoiled |= group(o)
                else: amps[o] = rnd.uniform(1.4, 3) * max(C[lead[o]]['lim'], rated[o]); spoiled |= group(o)
                b.set_load(o, b.vbat / max(amps[o], .5), fault[o])
            elif a == 3: hot = not hot; b.set_temp(120 if hot else 25)
            else:                                                                     # one setting changed while everything runs
                o = R(N); k = rnd.choice(list(C[o])); C[o][k] = draw(o)[k]; before = group(o); old_pairs = list(lead); put(o, k); lead, has = pairs()
                for x in range(N):
                    if lead[x] != old_pairs[x] and {x, lead[x], old_pairs[x]} & spoiled: spoiled |= {x, lead[x], old_pairs[x]}
                if k in ('lim', 'inr', 'pair') or k == 'src': changed = group(o) | before; spoiled |= {x for x in changed if sum(amps[y] for y in group(x)) > .9 * min(C[lead[x]]['lim'], C[lead[x]]['inr'])}
            bus.run_for(12);
            if a == 3: bus.run_for(2200 if not hot else 800)        # the sensor is read every 250 ms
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
                if not group(o) & spoiled and not hot and duty >= 2 and total <= .9 * c['lim'] and (len(grp) == 1 or max(amps[g] for g in grp) * 1.5 <= .9 * c['lim']) and total <= .9 * c['inr'] and dur >= 400:
                    seen['R3'] += 1; ramp = c['ramp'] if c['pwm'] and c['soft'] else 0
                    if high[o] < (dur - 60 - ramp) * 1000 * duty / 100 * .8 - 3000: broken['R3'].append(where(o))
                if (short or total > 1.3 * c['lim'] or any(amps[g] > 1.3 * 2.7 * ps.KILIS[model['outputs'][g][5]] / ps.RSENSE and C[g]['en'] for g in grp)) and (on_us := duty * 1e4 / max(16, c['hz'] or 100) if duty < 100 else 1e9) >= 600 and (duty == 100 or (c['rms'] >= 300 and c['hz'])):   # a retry after a few ms looks like a PWM pause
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

def soft_start(model, name):
    bus = ps.Bus(); tool = ps.Tool(bus); ecu = ps.PyNode('ecu'); b = ps.Board(model, name, SO); base = model['base'][1]; bus.add(tool, ecu, b); bus.run_for(1200); pin = model['outputs'][0][0]; b.watch(pin); RAMP = 400; bad = []
    def W(s, v, i=0x1000): assert tool.write(base, i, s, ps.f32(v) if isinstance(v, float) else v) is not None, (hex(i), s, v)
    def high(ms): b.edges(); l = b.level(pin); t = bus.now; h = 0; bus.run_for(ms); e = b.edges() + [(bus.now, 0, None)]; out = []; [(out.append((x - t, l)), t := x, l := y) for x, _, y in e]; return round(100 * sum(d for d, v in out if v) / (ms * 1000)), [d for d, v in out if v]
    for s, v in {3: 0, 4: 0x4F0, 5: 0, 6: 8, 7: 1.0, 8: 0.0, 9: 0, 10: 0, 11: 0, 12: 0.0, 13: 0, 1: 0, 0: 1}.items(): W(s, v, 0x1300)
    dim = b.var_canin(0) + 1; duty = lambda v: ecu.q.append(ps.Frame(0x4F0, bytes([v]) + b'\0' * 7, src='ecu')); b.set_load(0, b.vbat / 2)
    for s, v in {1: 1, 2: 7.0, 3: 30.0, 4: 100, 8: 1, 9: 1, 10: 0, 11: dim, 12: 60, 13: 100, 14: RAMP, 15: 1, 16: 0, 17: 0xFFFFFFFF}.items(): W(s, v)
    for k in range(40):                                                               # each time at another moment of the PWM period
        W(0, 0); bus.run_for(450 + k * 1.3); W(0, 1); _, pulses = high(40); bad += [(k, p) for p in pulses if p > 10_000 * .6 * 55 / RAMP + 200]
    check(f'{name} R6 soft start: the first 40 ms hold no pulse longer than the ramp allows (40 starts)', not bad, (len(bad), bad[:4]))
    bus.run_for(600); a = [high(300)[0]]; W(12, 90); bus.run_for(30); a.append(high(300)[0]); W(12, 20); bus.run_for(30); a.append(high(300)[0])
    check(f'{name} R6 soft start: a new fixed duty is followed while the output is on', all(abs(x - y) <= 2 for x, y in zip(a, (60, 90, 20))), a)
    W(0, 0); W(9, 0); W(0, 1); bus.run_for(50); W(9, 1); bus.run_for(30); a = [high(300)[0]]; bus.run_for(500); a.append(high(300)[0]); check(f'{name} R6 soft start switched on in the settings while the output is on: it stays on', all(abs(x - 20) <= 2 for x in a), a)
    W(0, 0); duty(1); W(10, 1); bus.run_for(50); W(0, 1); bus.run_for(50); duty(80); bus.run_for(RAMP); a = high(300)[0]; check(f'{name} R6 soft start: a dimmer turned up during the ramp is followed by its end', abs(a - 80) <= 2, a)

LATE = 10_000 if int(os.environ.get('SIM_CLOCK_START_MS', 0)) > 1 << 31 else 0   # s7: 'never on since the start' counts again from the roll-over (once in 49.7 days)
def asleep(model, name, rounds):
    R = rnd.randrange; base = model['base'][1]; ni = len(model['inputs']); bad = []; n = 0
    lvl = lambda wire, dip, pull: 1 if wire == '12v' else 0 if wire == 'gnd' else 1 if dip == 'up' else 0 if dip == 'down' else {0: None, 1: 1, 2: 0}[pull]
    for k in range(rounds):
        bus = ps.Bus(); tool = ps.Tool(bus); b = ps.Board(model, name, SO); bus.add(b, tool); bus.run_for(1200); mask = R(1 << ni) & R(1 << ni); pull = [R(3) for _ in range(ni)]; dip = [rnd.choice(['up', 'down', 'off']) if kind != 'direct' else 'off' for _, kind in model['inputs']]
        wire = [rnd.choice(['open', 'gnd', '12v']) for _ in range(ni)]; [b.set_input(i, wire[i], dip[i]) for i in range(ni)]
        for i in range(ni): tool.write(base, 0x1200 + i, 4, pull[i])
        tool.write(base, ps.TEMP_INDEX, ps.WAKE_SUB, mask); mask = tool.read(base, ps.TEMP_INDEX, ps.WAKE_SUB); tool.write(base, 0x0000, 2, 1); bus.run_for(31500 + LATE); hist = [dict(mask=mask, wire=list(wire), dip=dip, pull=pull)]; n += 1
        if not b.flags()['asleep'] or b.flags()['wake_edge']: bad.append(('not asleep', k, b.flags(), hist)); continue
        for _ in range(8):
            bus.run_for(5000)
            if b.flags()['wake_edge'] or not b.flags()['asleep'] or b.inputs_into_3v3(): bad.append(('woke by itself, or feeds 3V3', k, b.inputs_into_3v3(), hist)); break
            i = R(ni); new = rnd.choice(['open', 'gnd', '12v']); was, now = lvl(wire[i], dip[i], pull[i]), lvl(new, dip[i], pull[i]); held = wire[i] == '12v'; wire[i] = new; b.set_input(i, new); hist.append((i, new)); bus.run_for(50); woke = b.flags()['wake_edge']
            if None in (was, now) or (held and now != was): break                     # a pin with nothing on it, or a switch let go from battery level: no promise
            if was and new == '12v' and mask >> i & 1 and not held: break             # battery level on a switch-to-ground wire that may wake: no edge, known limit (BACKLOG 2027-01-02)
            if woke != bool(mask >> i & 1 and was != now): bad.append(('wake', k, i, was, now, woke, hist)); break
            if woke: break
    check(f'{name} R7 asleep with random switches, pulls and wake-up inputs: stays asleep, feeds nothing, wakes by its wake-up switches only ({n} boards)', not bad, (len(bad), bad[:2]))

def let_go(model, name):
    """A wake-up switch at battery level when the board falls asleep is held low (+3V3). Let go, it must wake the board again: after the next look (2 s), with and without the 10k pull-up"""
    base = model['base'][1]; bad = []; n = 0
    for i in range(len(model['inputs'])):
        for dip, pull in (('up', 1), ('up', 2), ('down', 2), ('off', 1)):
            bus = ps.Bus(); tool = ps.Tool(bus); b = ps.Board(model, name, SO); bus.add(b, tool); bus.run_for(1200)
            dip = dip if model['inputs'][i][1] != 'direct' else 'off'
            for k in range(len(model['inputs'])): b.set_input(k, '12v' if k == i else 'gnd', dip if k == i else 'off')
            tool.write(base, 0x1200 + i, 4, pull); tool.write(base, ps.TEMP_INDEX, ps.WAKE_SUB, 1 << i)
            if tool.read(base, ps.TEMP_INDEX, ps.WAKE_SUB) != 1 << i: continue          # an input that cannot wake
            high = dip == 'up' or dip == 'off' and pull == 1; n += 1
            tool.write(base, 0x0000, 2, 1); bus.run_for(36500 + LATE); f = [b.flags()['asleep'], not b.flags()['wake_edge']]
            b.set_input(i, 'open'); bus.run_for(6000); f += [not b.flags()['wake_edge'], not b.inputs_into_3v3()]
            b.set_input(i, 'gnd' if high else '12v'); bus.run_for(50); f.append(bool(b.flags()['wake_edge']))
            if not all(f): bad.append((i, dip, pull, f))
    check(f'{name} R7 a wake-up switch that had battery level on it when the board fell asleep wakes it again once let go ({n} cases)', n > 8 and not bad, (len(bad), bad[:4]))

run(ps.BOARD_A, 'A1'); run(ps.BOARD_B, 'B')
in_step(ps.BOARD_A, 'A1'); in_step(ps.BOARD_B, 'B')
soft_start(ps.BOARD_A, 'A1'); soft_start(ps.BOARD_B, 'B')
asleep(ps.BOARD_A, 'A1', ROUNDS); asleep(ps.BOARD_B, 'B', ROUNDS)
let_go(ps.BOARD_A, 'A1'); let_go(ps.BOARD_B, 'B')
print(f'{sum(res)} of {len(res)} PASS (seed {seed})'); sys.exit(0 if all(res) else 1)
