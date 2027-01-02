"""Single-fault sweep: every small part open, then shorted, every connector contact open, neighbouring contacts touching,
each supply and ground stud off. What breaks, what switches on by itself, what drops out, what can burn?
(docs/failure-campaign-2027-01.md). Boards A, B and the one-board, each with its input boards, from the real schematics.

Method: the netlist (kicad-cli) is turned into a DC circuit for ngspice once per fault; resistors, diodes and zeners as
fitted, capacitors open (or 10 mOhm when shorted), chips as the small models below. Cases: every switch input at 14.4 V
or at ground; every output told to be on, then off. Output switches are decided from their own IN - GND pin voltage.

usage (repo root): python tools/verify_single_faults.py [--board A|B|ONE.1|ONE.2|ONE.3] [--jobs 4] [--list]
  Exit 1 on any bad result that is not in known(). Needs kicad-cli 10 (KICAD_CLI10) and ngspice.
  Two weak spots found with it were fixed on the boards (Dan U2 a, ADR-2027-01-01-board-change-u2) and fail here if they come
  back: no 5.1 V diode on the input board's +3V3, or a capacitor on +12 V that is not one of the crack-safe types (CRACK_SAFE).
Limits and models, sources:
  STM32F446 DS10693 Table 13: FT pin max VDD + 4.0 V, other pins and VDD max 4.0 V; FT pins have no diode to VDD.
  Infineon BTS7008-2EPA / BTS7004-1EPP / BTS70012-1ESP: VDI(TH) 0.8 / 1.3 / 2.0 V, VDI max 7 V; IIS(FAULT) 5.5 mA typ; loss
    of GND turns the switch off. TLV1117LV33: body diode output to input, cannot sink. LMZM23601: source only.
  Supply draw: MCU + CAN + sensor 50 mA awake (docs/board-faults-2026-12.md: 40-60 mA).
"""
import argparse
import concurrent.futures as cf
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cap_safe  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCH = {"A": "hardware/board-a/DingoPDM.kicad_sch", "B": "hardware/board-b-max/dingoPDM-Max.kicad_sch",
       "ONE": "hardware/one-board/one-board.kicad_sch", "IN": "hardware/input-board/input-board.kicad_sch"}
VBAT = 14.4
PROFET = {"BTS7008-2EPA": dict(gnd="1", chans=[("2", "12"), ("6", "10")], den=["3", "5"], isp="4", vs="15"),
          "BTS7004-1EPP": dict(gnd="1", chans=[("2", "8")], den=["3"], isp="4", vs="15"),
          "BTS70012-1ESP": dict(gnd="4", chans=[("5", "13")], den=["6"], isp="7", vs="25")}
# Capacitors allowed on +12 V ahead of any fuse: types that open, or keep a second capacitor in series, when the board bends (list and sources: cap_safe.py)
CRACK_SAFE = set(cap_safe.SAFE_MPNS)
TTA = {"20", "21"}                                              # U4 PA4 / PA5: 4.0 V max, the other I/O pins are FT


MPN = {}                                                       # (board key, ref) -> maker part number in the schematic


def ohms(t):
    m = re.match(r"\s*([\d.]+)\s*([kKmMrR]?)", t)
    return float(m.group(1)) * {"k": 1e3, "m": 1e6}.get(m.group(2).lower(), 1.0)


def netlist(key, tmp):
    out = os.path.join(tmp, key + ".net")
    subprocess.run([os.environ.get("KICAD_CLI10", "kicad-cli"), "sch", "export", "netlist", "-o", out, os.path.join(ROOT, SCH[key])],
                   check=True, capture_output=True)
    t = open(out, encoding="utf-8").read(); comps, pins = {}, {}
    for m in re.finditer(r'\(comp\s*\(ref "([^"]+)"\)\s*\(value "([^"]*)"\)(.*?)(?=\(comp\s*\(ref|\(libparts)', t, re.S):
        mpn = re.search(r'\(field\s*\(name "MPN"\)\s*"([^"]*)"\)', m.group(3))
        comps[m.group(1)] = (m.group(2), "dnp" in m.group(3)); MPN[key, m.group(1)] = mpn.group(1) if mpn else ""
    for b in re.split(r"\(net\s*\(code\s+", t)[1:]:
        name = re.search(r'\(name\s+"([^"]*)"\)', b).group(1)
        for ref, pin in re.findall(r'\(node\s*\(ref\s+"([^"]+)"\)\s*\(pin\s+"([^"]+)"\)', b):
            pins.setdefault(ref, {})[pin] = name
    return comps, pins


class Circuit:
    """parts: ref -> (kind, value, {pin: node}); ICs by value. The input board's parts get the prefix of its main board."""
    def __init__(self, key, tmp):
        key, _, sec = key.partition(".")                          # ONE.1 = the one-board's section 1 (A1), .2 = A2, .3 = B
        comps, pins = netlist(key, tmp); inc, inp = netlist("IN", tmp); self.shared = []
        if sec:
            mine = lambda ref: re.sub(r"\D", "", ref)[:1] == sec and len(re.sub(r"\D", "", ref)) == 4
            own = {n for ref in pins if mine(ref) for n in pins[ref].values()}
            self.shared = sorted({n for ref in pins if not mine(ref) for n in pins[ref].values() if n in own})
            comps = {k: v for k, v in comps.items() if mine(k)}
        self.key, self.parts, self.contacts, self.ids = key, {}, [], {}
        for r, (v, dnp) in comps.items():
            if not dnp and r in pins: self.parts[r] = (v, {p: n for p, n in pins[r].items()})
        self.heads = [r for r, (v, _) in self.parts.items() if v.startswith("INPUT")]
        for h in self.heads:                                     # one input board per main-board header, cable pin to pin
            for r, (v, dnp) in inc.items():
                if not dnp and r in inp and r[0] in "RCD": self.parts[f"{h}>{r}"] = (v, {p: f"{h}>{n}" for p, n in inp[r].items()})
            for p in range(1, 13): self.contacts.append((f"{h} contact {p}", f"{h}.{p}", pins[h][str(p)], f"{h}>" + inp["J1"][str(p)]))
        self.wires = []                                          # (node, kind) driven from outside
        for h in self.heads:
            self.wires += [(f"{h}>" + inp["J2"][str(p)], "sw") for p in range(1, 9)] + [(f"{h}>" + inp["J2"]["9"], "an")]
        for r, (v, _) in comps.items():
            if v.startswith("WIRE PADS"):
                self.wires += [(n, "sw") for p, n in pins[r].items() if "INPUT" in n]
        self.pads = {r: pins[r] for r, (v, _) in comps.items() if v.startswith("WIRE PADS")}
        self.j2 = {h: {p: f"{h}>" + n for p, n in inp["J2"].items()} for h in self.heads}
        self.rails = sorted({n for _, pp in self.parts.values() for n in pp.values() if re.search(r"(^|[^>/\w]|_)\+3V3$", n)})

    def node(self, name):
        if name in ("0",): return "0"
        return self.ids.setdefault(name, f"n{len(self.ids)}")

    def faults(self):
        f = [("none", "")]
        for r in self.parts:
            b = r.split(">")[-1]
            if b[0] in "RCD" and len(set(self.parts[r][1].values())) > 1: f += [("open", r), ("short", r)]
            if b.startswith("FB"): f += [("open", r)]
        f += [("contact", c[0]) for c in self.contacts]
        for h in self.heads:
            f += [("touch", f"{h}.{a}|{h}.{a + 1}") for a in range(1, 12)] + [("wire-touch", f"{h}.{a}|{h}.{a + 1}") for a in range(1, 12)]
        for r, pp in self.pads.items():
            ks = sorted(pp, key=int); f += [("pad-touch", f"{r}.{a}|{r}.{b}") for a, b in zip(ks, ks[1:])]
        return f + [("gnd-lost", ""), ("12v-lost", "")]

    def deck(self, fault, high, on, outs_on, asleep=False):
        fs = fault if isinstance(fault, list) else [fault]; N = self.node; d = [f"* {fault}", ".options reltol=1e-3 gmin=1e-11 itl1=2000 itl2=2000 rshunt=1e9"]
        k = 0
        def res(a, b, r):
            nonlocal k; k += 1
            if N(a) != N(b): d.append(f"R{k} {N(a)} {N(b)} {r:g}")
        def dio(a, b, m):
            nonlocal k; k += 1
            if N(a) != N(b): d.append(f"D{k} {N(a)} {N(b)} {m}")
        d += [".model SCH D(IS=2e-7 N=1.05 RS=4)", ".model PWR D(IS=1e-6 N=1.05 RS=0.05)", ".model SI D(IS=1e-14 N=1 RS=1)",
              ".model Z33 D(IS=1e-14 RS=2 BV=3.4 IBV=5e-3 NBV=8)", ".model Z51 D(IS=1e-14 RS=2 BV=5.1 IBV=5e-3 NBV=2)",
              ".model TVS D(IS=1e-12 RS=0.01 BV=27 IBV=5e-3)"]
        d.append(f"VB vb 0 {VBAT}")
        d.append(f"RFEED vb {N('+12V')} {1e9 if ('12v-lost', '') in fs else 1e-3}"); d.append(f"RGND {N('GND')} 0 {1e9 if ('gnd-lost', '') in fs else 1e-3}")
        probes, burn = [], {}
        for r, (v, pp) in self.parts.items():
            b = r.split(">")[-1]; op, sh = ("open", r) in fs, ("short", r) in fs
            nets = list(dict.fromkeys(pp.values()))
            if b[0] == "J" or b.startswith(("JP", "SW", "T", "H", "G", "Y")): continue
            if sh:
                for x in nets[1:]: res(nets[0], x, 0.01)
                burn[r] = (nets[0], nets[1]); continue
            if op: continue
            if b.startswith("FB"): res(pp["1"], pp["2"], 0.05)
            elif b[0] == "R": res(pp["1"], pp["2"], ohms(v))
            elif b[0] == "C": pass
            elif b[0] == "D":
                if v == "BAT54S": dio(pp["1"], pp["3"], "SCH"); dio(pp["3"], pp["2"], "SCH")
                elif v in ("3.3V", "5.1V"): dio(pp["2"], pp["1"], "Z33" if v == "3.3V" else "Z51")
                elif "SM8S" in v: dio(pp["2"], pp["1"], "TVS")
                elif v in ("Schottky", "PMEG2010AEH"): dio(pp["2"], pp["1"], "PWR")
                elif v == "BYG23M": dio(pp["A"], pp["K"], "PWR")
            elif v.startswith("LMZM"):
                k += 1; d.append(f"B{k} {N('_' + r)} {N(pp['1'])} V=max(0,min(5, V({N(pp['3'])},{N(pp['1'])})-0.4))"); dio("_" + r, "_o" + r, "PWR")
                k += 1; d.append(f"R{k} {N('_o' + r)} {N(pp['6'])} 0.05"); d.append(f"R9{k} {N(pp['6'])} {N(pp['1'])} 1e5")
            elif v.startswith("TLV1117"):
                k += 1; d.append(f"B{k} {N('_' + r)} {N(pp['1'])} V=max(0,min(3.33, V({N(pp['3'])},{N(pp['1'])})-0.1))"); dio("_" + r, "_o" + r, "PWR")
                res("_o" + r, pp["2"], 0.05); dio(pp["2"], pp["3"], "SI")
            elif v.startswith("STM32"):
                g, vdd = pp["12"], pp["1"]; k += 1
                d.append(f"B{k} {N(vdd)} {N(g)} I={(1e-3 if asleep else 45e-3)}*min(1,max(0,V({N(vdd)},{N(g)})/2))")
                for p, n in pp.items():
                    if "PF_IN" in n or "PF_DEN" in n or "PF_DSEL" in n:
                        k += 1; d.append(f"B{k} {N('_' + r + p)} {N(g)} V={'V(%s,%s)' % (N(vdd), N(g)) if on else '0'}"); res("_" + r + p, n, 30)
                    elif n not in (g, vdd): dio(g, n, "SI"); res(n, g, 1e8)
                    if n not in (g, vdd): probes.append((f"{r}.{p}", n, g, vdd, 4.0 if p in TTA else None))
            elif v.startswith("TLV9004"):
                g, vp = pp["11"], pp["4"]
                for a, m, o in (("3", "2", "1"), ("5", "6", "7"), ("10", "9", "8"), ("12", "13", "14")):
                    dio(pp[a], vp, "SI"); dio(g, pp[a], "SI"); k += 1
                    d.append(f"B{k} {N('_' + r + o)} {N(g)} V=max(0,min(V({N(pp[a])},{N(g)}),V({N(vp)},{N(g)})))"); res("_" + r + o, pp[o], 10)
            elif v.startswith("MCP2562"): res(pp["3"], pp["2"], 1e3); res(pp["5"], pp["2"], 33e3)
            elif v in PROFET:
                P = PROFET[v]; g = pp[P["gnd"]]
                for ip in [c[0] for c in P["chans"]] + P["den"]:
                    res(pp[ip], g, 200e3); dio(g, pp[ip], "SI")
                res(pp[P["vs"]], g, 1e4)                          # supply current into the GND pin (about 1.4 mA)
                for ip, o in P["chans"]:
                    res(pp[o], "0", 5.0)
                    if (r, o) in outs_on: res(pp[P["vs"]], pp[o], 0.01)
                k += 1; isv = f"V({N(pp[P['vs']])},{N(pp[P['isp']])})"
                d.append(f"B{k} {N(pp[P['vs']])} {N(pp[P['isp']])} I={5.5e-3 if on else 1e-7}*max(0,min(1,{isv}))")
        for name, _, a, b in self.contacts: res(a, b, 1e9 if ("contact", name) in fs else 0.01)
        for kind, what in [f for f in fs if f[0] in ("touch", "wire-touch", "pad-touch")]:
            x, y = (z.rsplit(".", 1) for z in what.split("|"))
            src = {c[1]: c[2] for c in self.contacts} if kind == "touch" else None
            a, b = ((src[".".join(x)], src[".".join(y)]) if src else (self.j2[x[0]][x[1]], self.j2[y[0]][y[1]]) if kind == "wire-touch" else (self.pads[x[0]][x[1]], self.pads[y[0]][y[1]]))
            res(a, b, 0.01); burn[what] = (a, b)
        for i, (n, kd) in enumerate(self.wires):
            if kd == "sw": d.append(f"RW{i} {N(n)} {'vb' if high else '0'} 0.1")
            else: d.append(f"VW{i} w{i} 0 {5 if high else 0}\nRW{i} {N(n)} w{i} 10")
        pr = []
        for n in {x for p in probes for x in p[1:4]} | {x for b in burn.values() for x in b} | {"+12V"} | set(self.rails): pr.append(n)
        for r, (v, pp) in self.parts.items():
            if v in PROFET or r.split(">")[-1][0] == "R": pr += list(pp.values())
        pr = list(dict.fromkeys(pr))
        for n in pr: res(n, "0", 1e10)
        d += [".control", "op"] + [f"print v({N(n)})" for n in pr] + [f"print @r{i}[i]" for i in []] + [".endc", ".end"]
        return "\n".join(d), pr, probes, burn

    def solve(self, fault, high, on):
        outs = set()
        for _ in range(4):
            deck, pr, probes, burn = self.deck(fault, high, on, outs)
            out = subprocess.run(["ngspice", "-b"], input=deck, capture_output=True, text=True).stdout
            val = dict(re.findall(r"^v\((n\d+)\) = (\S+)", out, re.M)); V = lambda n: float(val[self.node(n)])
            if not val: return None
            new = set()
            for r, (v, pp) in self.parts.items():
                if v in PROFET:
                    P = PROFET[v]; g = V(pp[P["gnd"]])
                    for ip, o in P["chans"]:
                        if V(pp[ip]) - g > 1.3 and V(pp[P["vs"]]) - g > 3.0: new.add((r, o))
            if new == outs: break
            outs = new
        return outs, V, probes, burn


def judge(c, fault):
    """-> list of (class, text) for one fault."""
    found = []
    for high in (True, False):
        for on in (True, False):
            r = c.solve(fault, high, on)
            if r is None: found.append(("NO ANSWER", "ngspice did not converge")); continue
            outs, V, probes, burn = r; n_all = sum(len(PROFET[v]["chans"]) for v, _ in c.parts.values() if v in PROFET)
            where = f"inputs {'14.4 V' if high else 'ground'}"
            for rail in c.rails:
                v = V(rail) - V("GND")
                if v > 4.0: found.append(("DAMAGE", f"{rail} {v:.1f} V (max 4.0)"))
            for name, n, g, vdd, lim in probes:
                v = V(n) - V(g); top = lim or V(vdd) - V(g) + 4.0
                if v > top + 0.05: found.append(("DAMAGE", f"chip pin {name} {v:.1f} V (max {top:.1f})"))
            if not on and outs: found.append(("TURNS ON", f"{len(outs)} of {n_all} outputs on by themselves, {where}"))
            if on and len(outs) < n_all: found.append(("DROPS", f"{n_all - len(outs)} of {n_all} outputs off"))
            for r, (v, pp) in c.parts.items():                       # steady heat in every resistor: 1206 1/4 W, 0805 1/8 W, 0603 1/10 W
                if r.split(">")[-1][0] != "R" or any(f[0] in ("open", "short") and f[1] == r for f in (fault if isinstance(fault, list) else [fault])): continue
                w = (V(pp["1"]) - V(pp["2"])) ** 2 / ohms(v); top = 0.25 if "1/4W" in v else 0.1 if ">" in r else 0.125
                if w > 2 * top: found.append(("COOKS", f"resistor {r} {w:.1f} W (rated {top:g}), no fuse stops it"))
            for what, (a, b) in burn.items():
                i = abs(V(a) - V(b)) / 0.01
                if i > 20 and any(n.endswith(("+12V", "+12P")) for n in (a, b)): found.append(("BURNS", f"{i:.0f} A or more from the feed: only the main fuse stops it"))
    return list(dict.fromkeys(found))


def job(a):
    key, tmp, faults = a; c = Circuit(key, tmp)
    return [(f, judge(c, f)) for f in faults]


def known(c, f, js):
    """Why a bad result is already understood and accepted or reported (docs/failure-campaign-2027-01.md), else None = new."""
    kind, what = f; v = c.parts.get(what, ("",))[0]; part = what.split(">")[-1]; cl = {x[0] for x in js}
    if "TURNS ON" in cl or "NO ANSWER" in cl: return None
    if kind == "short" and part[0] == "C" and cl & {"BURNS", "COOKS"} and ">" not in what and MPN.get((c.key, what)) in CRACK_SAFE:
        return "capacitor on +12 V, crack-safe type: a bent board opens it, it does not short"
    if kind == "short" and v.startswith("SM8S24"): return "surge diode fails short by design: the main fuse blows"
    if kind == "short" and part[0] == "R" and "DAMAGE" in cl: return "a shorted chip resistor: not how they fail (they go open)"
    if kind == "open" and v == "BAT54S": return "clamp diode off the board: its one input pin sees 12 V"
    return None


BAD = {"DAMAGE", "TURNS ON", "BURNS", "COOKS", "NO ANSWER"}


def sweep(key, tmp, fl, n):
    dirs = [tempfile.mkdtemp(dir=tmp) for _ in range(n)]; out = []
    with cf.ProcessPoolExecutor(n) as ex:
        for r in ex.map(job, [(key, dirs[i], fl[i::n]) for i in range(n)]): out += r
    return out


def pairs(key, tmp, n, limit=None):
    """Two faults at once: a hidden one (alone it changes nothing a driver or the PC tool could notice, so it waits) and any
    second one that alone is harmless or only drops outputs. New damage, heat or an output that turns on by itself counts."""
    c = Circuit(key, tmp); one = sweep(key, tmp, c.faults(), n); hidden = [f for f, j in one if not j and f[0] != "none"]
    tame = [f for f, j in one if not {x[0] for x in j} & BAD and f[0] != "none"]; h = set(hidden); done = set(); todo = []
    for a in hidden:
        for b in tame:
            k = frozenset((a, b))
            if a == b or a[1] == b[1] or k in done: continue
            done.add(k); todo.append([a, b])
    todo = todo[::max(1, len(todo) // limit)] if limit else todo; rows = sweep(key, tmp, todo, n); groups = {}
    for f, j in rows:
        for cl, t in j:
            if cl in BAD: groups.setdefault((cl, pair_why(c, f, cl, t) or "NEW, NOT UNDERSTOOD"), []).append((" + ".join(" ".join(x).strip() for x in f), t))
    print(f"== {key}: {len(hidden)} hidden faults, {len(todo)} pairs x 4 cases"); new = 0
    for (cl, w), x in sorted(groups.items()):
        names = sorted({n for n, _ in x}); new += len(names) * w.startswith("NEW"); print(f"  {len(names):5d} {cl}, {w}: " + "; ".join(f"{n} -> {t}" for n, t in sorted(x)[:None if w.startswith("NEW") else 3]))
    return new


def pair_why(c, f, cl, t):
    """Why two faults together are accepted (docs/failure-campaign-2027-01.md section 6), else None = new."""
    m = re.match(r"chip pin \S+ ([\d.]+) V \(max ([\d.]+)\)", t)
    if cl != "DAMAGE" or not m: return None
    if float(m[2]) < 5.2 and float(m[1]) < 5.6:                   # chip supply (max - 4.0) under 1.2 V: it does not run, all outputs are off
        return "the board is dead already (no 3.3 V) and an input pin sits about 1 V over its unpowered limit, 2 mA at most"
    if any(k == "open" and w.split(">")[-1][0] == "D" and c.parts.get(w, ("",))[0] in ("5.1V", "3.3V", "BAT54S") for k, w in f):
        return "a protection diode is off the board and the very fault it guards against comes too"
    return None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--board", choices=["A", "B", "ONE.1", "ONE.2", "ONE.3"]); ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--list", action="store_true"); ap.add_argument("--only"); ap.add_argument("--pairs", action="store_true"); ap.add_argument("--limit", type=int)
    a = ap.parse_args(); new = 0
    for key in [a.board] if a.board else ["A", "B", "ONE.1", "ONE.2", "ONE.3"]:
        with tempfile.TemporaryDirectory() as tmp:
            if a.pairs: new += pairs(key, tmp, max(1, a.jobs), a.limit); continue
            c = Circuit(key, tmp); fl = c.faults()
            if a.only: fl = [f for f in fl if f[0] == "none" or a.only in f[0] + " " + f[1]]
            n = max(1, a.jobs); rows = []
            dirs = [tempfile.mkdtemp(dir=tmp) for _ in range(n)]
            with cf.ProcessPoolExecutor(n) as ex:
                for r in ex.map(job, [(key, dirs[i], fl[i::n]) for i in range(n)]): rows += r
            cnt = {}
            for f, j in rows:
                for cl in {x[0] for x in j} or {"ok"}: cnt[cl] = cnt.get(cl, 0) + 1
            print(f"== {key}: {len(fl)} faults x 4 cases: {cnt}" + (f"  (nets shared with the other sections: {c.shared})" if c.shared else ""))
            why = {}
            for f, j in rows:
                if {x[0] for x in j} & {"DAMAGE", "TURNS ON", "BURNS", "COOKS", "NO ANSWER"}:
                    w = known(c, f, j) or "NEW, NOT UNDERSTOOD"; why.setdefault(w, []).append(" ".join(f).strip()); new += w.startswith("NEW")
            for w, x in sorted(why.items()): print(f"  {len(x):3d}  {w}: " + ", ".join(sorted(x)))
            for f, j in rows:
                if a.list or a.only:
                    v = c.parts.get(f[1], ("",))[0]; print(f"  {f[0]:10s} {f[1]:22s} {v:10s} " + " | ".join(f"{k}: {t}" for k, t in j[:5]))
    print(f"RESULT {'FAIL: ' + str(new) + ' fault(s) not in known()' if new else 'PASS'}")
    return 1 if new else 0


if __name__ == "__main__":
    sys.exit(main())
