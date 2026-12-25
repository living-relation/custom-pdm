"""Voltage drop, heat and self-heating of a flat copper bar, from its own part STEP: current flow solved on the bar's outline (2-D, the bar is
one thickness), so notches and holes count with their real shape. Same load and copper as docs/heat-analysis.md section 3: 150 A in at board
B's post, 30 A off there, 60 A at A1, 60 A at A2; C110 at 80 C, rho 2.13e-8 ohm m; and a car draw of 100 A in the same shares; and the
upper bound of the full current over the whole length. Contacts: rings of 10 mm about the M6 holes.
Temperature: rise of the hottest spot over the terminals, all heat leaving through the terminals only (no air, no radiation: worst case).
usage: $CAD_PY bar_drop_v2c.py <Parts folder> [<Parts folder> ...]   compares CPDM-ENC-105 (GND) and -104 (BATT+) of each"""
import os, sys
import numpy as np
from build123d import import_step
from matplotlib.path import Path
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

RHO, K, H = 2.13e-8, 385.0, 0.2          # ohm m; W/m K; grid mm
LOADS = {"150 A feed": (150, 60, 60), "100 A car": (100, 40, 40), "150 A over the full length": (150, 0, 150)}   # in, off at A1, off at A2


def outline(f):
    s = import_step(f).solids()[0]; b = s.bounding_box(); t = b.max.Z - b.min.Z
    top = max((q for q in s.faces() if q.geom_type.name == "PLANE" and abs(q.normal_at().Z) > 0.99), key=lambda q: q.center().Z)
    loops = []
    for w in [top.outer_wire()] + list(top.inner_wires()):
        n = max(24, int(w.length / 0.1)); loops.append(np.array([(p.X, p.Y) for p in (w @ (i / n) for i in range(n + 1))]))
    holes = [(lambda c: (c[0], c[1]))(l[:-1].mean(0)) for l in loops[1:] if abs(np.ptp(l[:, 0]) - 6.6) < 0.05]
    return loops, sorted(holes), t


def solve(f):
    loops, holes, t = outline(f); lo, hi = loops[0].min(0), loops[0].max(0); assert len(holes) == 3, holes
    X, Y = np.meshgrid(np.arange(lo[0] + H / 2, hi[0], H), np.arange(lo[1] + H / 2, hi[1], H)); pt = np.c_[X.ravel(), Y.ravel()]
    ins = Path(loops[0]).contains_points(pt)
    for l in loops[1:]: ins &= ~Path(l).contains_points(pt)
    M = ins.reshape(X.shape); idx = -np.ones(X.shape, int); idx[M] = np.arange(M.sum()); N = int(M.sum()); I, J = [], []
    for a, b in ((idx[:, :-1], idx[:, 1:]), (idx[:-1], idx[1:])): k = (a >= 0) & (b >= 0); I.append(a[k]); J.append(b[k])
    I, J = np.concatenate(I), np.concatenate(J); P = pt[M.ravel()]
    ring = [np.nonzero(np.hypot(*(P - h).T) < 5.0)[0] for h in holes]              # each contact ring is one voltage
    m = np.arange(N); 
    for r, q in enumerate(ring): m[q] = N + r
    a, b = m[I], m[J]; k = a != b; a, b = a[k], b[k]; n = N + 3; one = np.ones(len(a))
    L = coo_matrix((np.r_[one, one, -one, -one], (np.r_[a, b, a, b], np.r_[a, b, b, a])), (n, n)).tocsr(); live = np.unique(np.r_[a, b])
    out = {}; g = t * 1e-3 / RHO; gk = t * 1e-3 * K                                 # sheet conductances: S, W/K
    for name, (i0, i1, i2) in LOADS.items():
        q = np.zeros(n); q[N] = i0 - (i0 - i1 - i2); q[N + 1] = -i1; q[N + 2] = -i2; fr = live[live != N + 2]
        V = np.zeros(n); V[fr] = spsolve((L * g)[fr][:, fr], q[fr]); d = V[a] - V[b]; W = g * d ** 2
        heat = np.bincount(a, W / 2, n) + np.bincount(b, W / 2, n); fr = live[live < N]; T = np.zeros(n); T[fr] = spsolve((L * gk)[fr][:, fr], heat[fr])
        cur = np.zeros(n); np.maximum.at(cur, a, np.abs(d) * g / (H * t)); np.maximum.at(cur, b, np.abs(d) * g / (H * t))
        out[name] = dict(mV=1e3 * (V[N] - V[N + 2]), W=W.sum(), dT=T.max(), J=np.percentile(cur[:N][cur[:N] > 0], 99.9))
    return out, M.sum() * H * H


if __name__ == "__main__":
    for pn in ("CPDM-ENC-105", "CPDM-ENC-104"):
        for d in sys.argv[1:]:
            r, area = solve(os.path.join(d, pn + ".stp"))
            for k, v in r.items(): print(f"{pn} {os.path.normpath(d).split(os.sep)[-5:-2]} {k:28s} drop {v['mV']:6.3f} mV  heat {v['W']:.3f} W  hottest spot {v['dT']:.2f} K over the terminals  peak {v['J']:.1f} A/mm2")
