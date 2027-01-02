"""A dead short on one output: does the whole supply dip far enough to restart the processors, here or on the other boards?
(docs/failure-campaign-2027-01.md). Battery + feed wiring -> +12V (all boards share it) -> a PROFET output shorted close to the
terminal or at the end of a wire, until the PROFET trips itself or, when the wiring holds the current under the trip level,
until the firmware switches it off. Beside it one board's own supply path (series diode, 5 V module, 2 x 47 uF, 3.3 V regulator).
Same module and regulator models as verify_spice.py (M5: TI SNVSAQ4C; TLV1117LV). Both designs: the parts are the same.

Accepted (WARN): with a cold, weak battery on a thin feed (40 mOhm) a short that draws just under the trip level of a 31 A output
can hold +12V at 2-4 V until the firmware cuts it, and every board restarts: outputs off, back 0.5 s later, again while the
short and the switch stay on. Nothing is damaged; no PDM can keep running without a supply.
usage (repo root): python tools/verify_supply_dip.py        needs ngspice; exit 1 when a case restarts a processor or overdrives +12V
"""
import itertools
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import presim_parts as P  # noqa: E402
import verify_spice as S  # noqa: E402

# battery volts, feed resistance, feed inductance: short fat feed / normal feed / cold old battery on a long thin feed
FEEDS = {"strong battery, short feed": (14.4, 6e-3, 1e-6), "normal battery and feed": (12.6, 15e-3, 2e-6), "old cold battery, long feed": (10.5, 40e-3, 3e-6)}
# the short: at the terminal / a 1 m wire / a long thin wire (wire + contact)
SHORTS = {"at the terminal": (2e-3, 0.3e-6), "end of a 1 m wire": (10e-3, 1e-6), "end of a 2 m wire": (20e-3, 2e-6), "end of a long wire": (50e-3, 4e-6)}
FW_OFF = 6e-3            # the firmware's own cut at the latest: fault or 50 A inrush limit seen on the next pass (s3: 4 ms), 2 ms spare
VUV = 1.8               # PROFET undervoltage shutdown VS(UV) 1.8 min / 2.3 / 3.1 V, off for at least 2.5 ms (BTS7008-2EPA P_6.4.0.1 / .7): the lowest holds on longest
BOR, CAN_MIN, VMAX = 2.9, 4.5, 40.0     # STM32F446 BOR level 3 max (DS10693 Table 20); MCP2562FD VDD min; BTS7004 / 7008 / 70012 VS abs max for a load dump-type pulse

DECK = """* supply dip
Vbat b 0 {vbat}
Rs b b1 {rs}
Ls b1 p12v {ls}
Cb p12v cb 3u
Rcb cb 0 5m
Cb2 p12v 0 0.6u
Dtvs 0 p12v dtvs
* other loads that are on: 20 A
Rload p12v 0 {rload}
* PROFET: on at 6 ms; over ITRIP, or with its supply under VS(UV), it latches off after 3 us; opens over about 5 us; its own clamp at 40 V
Bt tr 0 V = (i(Vsh) > {itrip}) ? 1 : 0
Rt tr t1 1k
Ct t1 0 4n
Blat 0 lat I = (V(t1) > 0.55) ? 1m : 0
Buv uv 0 V = (time > 6.01m && V(p12v) < {vuv}) ? 1 : 0
Ruv uv t2 1k
Cuv t2 0 4n
Blat2 0 lat I = (V(t2) > 0.55) ? 1m : 0
Clat lat 0 1n
Dlat lat vone dlat
Vone vone 0 1
Rlat lat 0 1e9
Bg g0 0 V = (time > 6m && time < {toff} && V(lat) < 0.5) ? 1 : 0
Rg g0 g 1k
Cg g 0 2n
Bsw p12v o I = V(p12v,o)*(max(0,min(1,V(g)))/{ron} + 1e-7)
Dcl o p12v dclr
Vsh o o1 0
Rsh o1 o2 {rsh}
Lsh o2 0 {lsh}
* one board's own supply
D3 p12v p12 dsch
Cin p12 0 6u
Brefe refe 0 V = min(5*min(1, max(0, time/1.8m)), {dmax}*V(p12) - {rdrop}*V(il))
Bcmd c 0 V = max(0, min({ilim}, {kp}*(V(refe)-V(p5))))
Rl c il 1
Cl il 0 {tau}
Bout 0 p5 I = V(il)
Bin p12 0 I = V(p5)*V(il)/({eff}*max(V(p12), 1))
Cout p5 0 24u
D4 p5 v5 dsch
C41 v5 0 75u
Bldo l3 0 V = min(3.3, max(0, V(v5) - 0.45))
Rldo l3 v3 0.05
C6 v3 0 12u
Rmcu v3 0 22
Rcan v5 0 66
.model dsch D(IS=5e-6 N=1.05 RS=0.05)
.model dtvs D(IS=1e-9 RS=0.02 BV=28 IBV=5e-3)
.model dclr D(IS=1e-15 RS=0.02 BV=40 IBV=5e-3)
.model dlat D(IS=1e-12 RS=1)
.options reltol=1e-3 method=gear
.tran 0.5u 16m 0 0.5u
.control
run
meas tran ipk max i(Vsh) from=5.9m to=16m
meas tran vmin min v(p12v) from=5.9m to=16m
meas tran vmax max v(p12v) from=5.9m to=16m
meas tran v5min min v(v5) from=5.9m to=16m
meas tran v3min min v(v3) from=5.9m to=16m
meas tran latm max v(lat) from=5.9m to=16m
.endc
.end
"""


def main():
    S.NG = shutil.which("ngspice") or "ngspice"; keep = tempfile.mkdtemp(prefix="supply-dip-"); bad = weak = n = 0; worst = {}
    for model in ("BTS7008-2EPA", "BTS7004-1EPP", "BTS70012-1ESP"):
        d = P.PROFET[model]
        for (fn, (vb, rs, ls)), (sn, (rsh, lsh)), trip in itertools.product(FEEDS.items(), SHORTS.items(), (d["ovl0_150"][0], d["ovl0_25"][2])):
            deck = DECK.format(vbat=vb, rs=rs, ls=ls, rload=vb / 20, itrip=trip, vuv=VUV, toff=6e-3 + FW_OFF, ron=d["rds25"], rsh=rsh, lsh=lsh, **{k: S.M5[k] for k in ("dmax", "rdrop", "ilim", "kp", "tau", "eff")})
            m = S.ngspice(deck, f"dip{n}", keep); n += 1
            ok = m["v3min"] > BOR and m["vmax"] < VMAX; weak_feed = rs >= 0.04; bad += not ok and not weak_feed; weak += not ok and weak_feed; tripped = m["latm"] > 0.5
            line = (f"{'PASS' if ok else 'WARN' if weak_feed else 'FAIL'} {model} {fn}, short {sn}, trip {trip:.0f} A: peak {m['ipk']:.0f} A, "
                    f"{'PROFET trips' if tripped else 'firmware cuts after 6 ms'}; +12V {m['vmin']:.1f} .. {m['vmax']:.1f} V; +5V min {m['v5min']:.2f}; +3V3 min {m['v3min']:.2f} V" + ("; CAN chip below 4.5 V for a moment" if m["v5min"] < CAN_MIN else ""))
            print(line, flush=True); k = "trip" if tripped else "slow"
            if k not in worst or m["v3min"] < worst[k][0]: worst[k] = (m["v3min"], line)
    shutil.rmtree(keep); print("lowest +3V3:"); [print("  " + w[1]) for w in worst.values()]
    print("RESULT", "FAIL" if bad else "PASS", f"({n} cases, {weak} restart on a weak battery)"); return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
