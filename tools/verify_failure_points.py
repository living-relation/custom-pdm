"""How far past normal does each board go before something breaks? Supply voltage, whole-board current, one output alone
(docs/failure-campaign-2027-01.md). The other checks ask "is it fine at the rating?"; this one looks for the point where it stops.

usage (repo root, KiCad 9 python with numpy + scipy): python tools/verify_failure_points.py [--supply] [--heat A|B] [--json F]
  no option = supply only. --heat: about 10 min per board (the copper + chip heat models of thermal_a.py / thermal_board_b.py,
  bisected on current). One-board: same circuits, copper and parts; its box heat is within 2.3 K (docs/one-board-plan.md).
Exit 1 when a failure point lies inside what the board is sold for (MUST_V, 1.0 x rating).
Supply limits, sources: Infineon PROFET +2 12V VS absolute maximum 28 V (35 V load dump, 400 ms); TI LMZM23601 VIN 36 V operating,
  40 V absolute; Yageo / TDK capacitors on +12 V 50 V; UNI-ROYAL 0805 1/8 W to 70 C, falling to 0 at 155 C; +3V3 draw awake 40 mA
  or more (docs/board-faults-2026-12.md); D2 SM8S24CA VBR 26.7-29.5 V at 25 C, +0.1 %/K, 15 K/W to air on its copper (ASSUMED).
"""
import argparse
import json
import os
import sys
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
AIR = 90.0                                                       # C, air in the lid at 150 A, fans on
MUST_V = 18.0                                                    # V the boards must take for good; 24 V jump start is short, see the doc


def tvs_tj(v, vbr=26.7, rth=15.0, rd=(38.9 - 29.5) / 170, t0=AIR):
    """Steady junction temperature of the weakest D2 at a stiff supply v: the breakdown voltage rises as it heats, so it settles."""
    lo, hi = t0, 1000.0
    for _ in range(60):
        t = (lo + hi) / 2; i = max(0.0, v - vbr * (1 + 1e-3 * (t - 25))) / rd
        lo, hi = (t, hi) if t0 + rth * v * i > t else (lo, t)
    return lo


def rail_3v3(v, n=10, draw=0.040):
    """+3V3 with n switch inputs at v and the board drawing `draw`: above 3.3 V the regulator cannot take current back."""
    return max(3.3, v - 0.3 - draw * 4700 / n)


def supply():
    def first(f): return next((v / 10 for v in range(120, 600) if f(v / 10)), None)
    r_w = 0.125 * (155 - AIR) / 85
    pts = [("+3V3 over 4.0 V, all ten inputs of a board at 12 V, lowest draw (40 mA; at 45 mA: 25.5 V)", first(lambda v: rail_3v3(v) > 4.0)),
           ("input resistor 4.7k over its rating in 90 C air", first(lambda v: (v - 3.6) ** 2 / 4700 > r_w)),
           ("output chips over their absolute maximum (28 V)", first(lambda v: v > 28)),
           ("surge diode D2 over 175 C, held steady, weakest part", first(lambda v: tvs_tj(v) > 175)),
           ("5 V module over its operating range (36 V)", first(lambda v: v - 0.4 > 36)),
           ("capacitors on +12 V over 50 V", first(lambda v: v > 50))]
    print("== Supply held steady, going up: first failure at")
    for n, v in sorted(pts, key=lambda x: x[1]): print(f"  {v:5.1f} V  {n}")
    return [(n, v) for n, v in pts]


def backfeed(t_air=85.0):
    """Main fuse out (or the feed lug loose) while an output wire gets 12 V from somewhere else: the whole PDM and every load that is
    on hangs on that one chip's body diode. No logic can stop a diode. Infineon BTS7004-1EPP / BTS7008-2EPA: VDS(DIODE) 0.7 V max at
    150 C (P_7.5.20.13), RthJA 33.7 / 31.8 K/W on a 2s2p board (P_4.4.0.3)."""
    out = [(n, (150 - t_air) / rth / 0.7) for n, rth in (("board B output", 33.7), ("board A output", 31.8))]
    print(f"== 12 V put on an output wire from outside while the main feed is off: most current the chip takes back for good ({t_air:.0f} C air)")
    for n, i in out: print(f"  {i:5.1f} A  {n}")
    return out


def heat(which, log=print):
    import pcbnew
    import thermal_a as TA
    import thermal_board_b as TB
    VC = TB.VC
    a = types.SimpleNamespace(res=0.4, cu_res=0.2, feed_res=0.3, kpad=3.0, htop=3.0, hbot=TB.K_AIR / 4e-3 + 1.0, air="fans",
                              no_bar=False, dt_bar=TB.DT_A1, p5v=TB.P_5V, rsys=None, plots=None)
    mod = TA if which == "A" else TB
    if which == "A": TB.R_SYS.update(TA.R_SYS_A)
    TB.set_assumptions(a)
    path = TA.PCB if which == "A" else os.path.join(ROOT, "hardware/board-b-max/dingoPDM-Max.kicad_pcb")
    board = pcbnew.LoadBoard(path); th, diel = VC.stackup(path); th, _, _ = VC.copper_order.apply(th, which, None, None)
    T = TB.Thermal(board, th, diel, a.res, **(dict(peds=TA.PED_A) if which == "A" else {}))
    outs = [f"PF_OUT{i}" for i in range(1, 9)]
    nom = {o: 7.5 for o in outs} if which == "A" else {o: (31.0 if o in TB.HI else 15.0) * 150 / 184 for o in outs}

    def at(cur):
        mod.case_currents = (lambda n: dict(this=cur, other_a={o: 0.0 for o in outs}, I_B=0.0, b_scale=0.0)) if which == "A" else \
            (lambda n: (cur, 0.0))
        r = mod.run_case(board, th, diel, "x", a, T)
        over = [f"chip {r['hottest_chip']} {r['tj_max']} C"] * (not r["pass"]["tj"]) + \
            [f"board {r['laminate_max']} C at {r['laminate_at']} {r['laminate_layer']}"] * (not r["pass"]["laminate"]) + \
            [f"{k} {v['t']} C" for k, v in r.get("parts", {}).items() if k in TB.PART_LIMITS and v["t"] > TB.PART_LIMITS[k]]
        return over, r

    def edge(make, lo, hi, tol):
        why = None
        if at(make(lo))[0]: return lo, at(make(lo))[0]
        while hi - lo > tol:
            m = (lo + hi) / 2; over, _ = at(make(m))
            if over: hi, why = m, over
            else: lo = m
        return lo, why

    rows = []
    for air in ("fans", "nofan"):
        a.air = air
        k, why = edge(lambda k: {o: v * k for o, v in nom.items()}, 0.3, 3.0, 0.03)
        rows.append((f"every output together, {air}", k, k * sum(nom.values()), why))
        log(f"  {which} every output together, {air:5s}: {k:.2f} x normal = {k * sum(nom.values()):.0f} A, then {why}", flush=True)
    a.air = "fans"
    for o in outs if which == "A" else ["PF_OUT1", "PF_OUT2", "PF_OUT3", "PF_OUT4", "PF_OUT5", "PF_OUT6", "PF_OUT7", "PF_OUT8"]:
        n = 7.5 if which == "A" else (31.0 if o in TB.HI else 15.0)
        i, why = edge(lambda i: {x: (i if x == o else 0.0) for x in outs}, n, n * 5, 0.5)
        rows.append((f"{o} alone, fans", i / n, i, why)); log(f"  {which} {o} alone: {i:.1f} A = {i / n:.2f} x rating, then {why}", flush=True)
    return rows


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--supply", action="store_true"); ap.add_argument("--heat", choices=["A", "B"]); ap.add_argument("--json")
    a = ap.parse_args(); out, bad = {}, []
    if a.supply or not a.heat:
        out["backfeed"] = backfeed()          # a limit of use, no part of MUST_V
        out["supply"] = supply(); bad += [n for n, v in out["supply"] if v < MUST_V]
    if a.heat:
        print(f"== Board {a.heat}: current going up, cabin air 60 C, until a part passes its limit (chip 150 C, board 130 C, MCU 105 C, memory 125 C)")
        out[a.heat] = heat(a.heat); bad += [r[0] for r in out[a.heat] if "fan" in r[0] and "nofan" not in r[0] and r[1] < 1.0]
    if a.json: json.dump(out, open(a.json, "w"), indent=1, default=str)
    print("RESULT", "FAIL: inside the normal range: " + "; ".join(bad) if bad else "PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
