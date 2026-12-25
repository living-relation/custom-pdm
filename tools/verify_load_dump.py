"""UNsuppressed load dump (ISO 16750-2 test A) on the +12 V feed: does the fitted input TVS D2 (SM8S24CA) survive it and
hold the switches under 35 V? verify_spice.py covers test B (suppressed, 35 V) and the ISO 7637-2 pulses.

When it happens: the battery is cut off (kill switch, broken cable) while the alternator charges it. An alternator with
avalanche rectifier diodes limits itself to about 35 V (test B); an older one without them does not (test A).

usage (repo root): python tools/verify_load_dump.py [--json out.json]     pure python + numpy; exit 1 on a FAIL.

Pulse: ISO 16750-2 test A, 12 V system: peak Us 79 .. 101 V, Ri 0.5 .. 4 Ohm, td 40 .. 400 ms (to 10 %), tr 5 ms, one pulse.
  The 101 V / 0.5 Ohm / 400 ms corner is a very large alternator. Ri from the standard's formula
  Ri = 10 * Unom * Nact / (0.8 * Irated * 12000): 70 A alternator 2.5 Ohm, 120 A 1.5 Ohm, 200 A 0.9 Ohm (Unom 14 V, Nact 12000).
TVS: VBR 26.7 .. 29.5 V, slope (38.9 - 29.5) V / 170 A (Vishay doc 98229). Junction temperature: transient thermal impedance
  taken from the maker's rectangular-pulse rating (doc 98647 fig. 1: 6.6 kW 1 ms, 5.2 kW 10 ms, 1.9 kW 100 ms, each = 150 K
  rise), extrapolated past 100 ms with the 10-100 ms slope: ASSUMED; start 85 C: ASSUMED; limit 175 C.
Three D2 share one feed (boards A1, A2 and B, and also the one-board). Sharing: equal parts, and one part 1 V lower than the
  others (they come from one reel; the full 2.8 V VBR range across three parts is not credible, but at worst one part acts
  alone: the 'alone' column).
"""
import argparse
import json
import math

import numpy as np

VBR, RD = (26.7, 29.5), (38.9 - 29.5) / 170.0
RATING = [(1e-3, 6600.0), (10e-3, 5200.0), (100e-3, 1900.0)]
TJ0, TJ_MAX, VS_MAX, UA = 85.0, 175.0, 35.0, 13.5


def zth(t):
    """Transient thermal impedance K/W from the rectangular-pulse power rating (150 K rise)."""
    s01 = math.log(5200 / 6600) / math.log(10)
    s12 = math.log(1900 / 5200) / math.log(10)
    pts = [(1e-4, 6600 * 0.1 ** s01)] + RATING + [(10.0, 1900 * 100 ** s12)]
    return 150 / np.exp(np.interp(np.log(np.maximum(t, 1e-4)), [math.log(a) for a, _ in pts], [math.log(b) for _, b in pts]))


def pulse(us, ri, td, vbrs):
    """-> peak VS, and for the TVS with the lowest VBR: peak A, J, peak junction C."""
    dt, tr, tau = 2e-4, 5e-3, td / math.log(10)
    t = np.arange(dt, td * 1.5, dt)
    src = np.where(t < tr, UA + (us - UA) * t / tr, UA + (us - UA) * np.exp(-(t - tr) / tau))
    lo, hi = np.zeros_like(t), src.copy()
    for _ in range(50):                      # node voltage by bisection: TVS currents = source current
        m = (lo + hi) / 2
        over = sum(np.maximum(m - b, 0) / RD for b in vbrs) > (src - m) / ri
        hi, lo = np.where(over, m, hi), np.where(over, lo, m)
    i = np.maximum(hi - min(vbrs), 0) / RD
    p = i * hi
    n = 2 * len(t)
    dz = np.diff(np.concatenate([[0], zth(t)]))
    rise = np.fft.irfft(np.fft.rfft(p, n) * np.fft.rfft(dz, n), n)[:len(t)]
    return float(hi.max()), float(i.max()), float(p.sum() * dt), TJ0 + float(rise.max())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    a = ap.parse_args()
    # self check: a flat pulse at the maker's rating must give the 150 K rise the rating stands for
    t = np.arange(1e-4, 0.1001, 1e-4)
    assert abs(1900 * zth(t)[-1] - 150) < 1 and abs(5200 * zth(np.array([10e-3]))[0] - 150) < 1
    rows, bad = [], 0
    for us, ri, td, what in ((101, 2.5, 0.4, "70 A alternator, worst pulse"), (101, 1.5, 0.4, "120 A alternator, worst pulse"),
                             (101, 0.9, 0.4, "200 A alternator, worst pulse"), (79, 0.5, 0.4, "standard's lowest Ri, low peak"),
                             (101, 0.5, 0.4, "standard's worst corner")):
        lo, hi = VBR
        vs = pulse(us, ri, td, [hi] * 3)[0]
        even, uneven, alone = (pulse(us, ri, td, v) for v in ([lo] * 3, [lo, lo + 1, lo + 1], [lo]))
        vs1 = pulse(us, ri, td, [hi])[0]
        realistic = ri >= 0.9
        ok = vs <= VS_MAX and uneven[3] <= TJ_MAX
        verdict = "PASS" if ok and alone[3] <= TJ_MAX and vs1 <= VS_MAX else "PASS (three D2 needed)" if ok else \
            "FAIL" if realistic else "WARN"
        bad += verdict == "FAIL"
        rows.append(dict(case=what, us=us, ri=ri, td=td, verdict=verdict, vs_peak=round(vs, 1), vs_peak_alone=round(vs1, 1),
                         tj_even=round(even[3]), tj_uneven=round(uneven[3]), tj_alone=round(alone[3]), j_alone=round(alone[2])))
        r = rows[-1]
        print(f"{verdict:24s} {what:32s} {us} V {ri} Ohm {td * 1e3:.0f} ms: switches see {r['vs_peak']} V (limit {VS_MAX:g}); D2 "
              f"junction {r['tj_even']} C shared evenly, {r['tj_uneven']} C with one part 1 V low, {r['tj_alone']} C "
              f"and {r['vs_peak_alone']} V if one acts alone (limit {TJ_MAX:g})")
    if a.json:
        json.dump(rows, open(a.json, "w"), indent=1)
    print("RESULT", "FAIL" if bad else "PASS")
    return bad and 1


if __name__ == "__main__":
    raise SystemExit(main())
