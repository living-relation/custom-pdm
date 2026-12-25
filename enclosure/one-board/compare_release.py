"""Compare a finished one-board run with a filed release: every part number's shape and every placement.
Without --expect any difference fails (proves a PC rebuilds a released revision unchanged). With --expect PN[,PN] exactly those part
numbers must differ and nothing else (a new revision changes only what its rev log names).
Shapes: solids, faces, volume, area and box of the whole part and of every solid, sorted; tolerance 1e-4 relative, 0.002 mm on boxes.

usage: $CAD_PY compare_release.py <released run folder from run_from_release.py>/F1 <run>/F1 [--expect PN,PN]"""
import json, os, sys
from build123d import import_step

A, B = sys.argv[1:3]
want = set(sys.argv[4].split(",")) if len(sys.argv) > 4 and sys.argv[3] == "--expect" else set()
ma, mb = (json.load(open(os.path.join(d, "meta.json"))) for d in (A, B))
pa, pb = ma["placements"], mb["placements"]
bad = []
if set(pa) != set(pb): bad.append(("items", sorted(set(pa) ^ set(pb))))


def key(m): return [round(v, 3) + 0.0 for v in m[:12]]


for n in sorted(set(pa) & set(pb)):
    a, b = sorted(map(key, pa[n]["m"])), sorted(map(key, pb[n]["m"]))
    if pa[n]["pn"] != pb[n]["pn"] or len(a) != len(b) or any(abs(x - y) > 0.002 for p, q in zip(a, b) for x, y in zip(p, q)): bad.append(("placement", n))


def shape(d, pn):
    s = import_step(os.path.join(d, "xref", "Parts", pn + ".stp")); rows = []
    for q in s.solids(): b = q.bounding_box(); rows.append((round(b.min.X, 2), round(b.min.Y, 2), round(b.min.Z, 2), q.volume, q.area, *b.min, *b.max, len(q.faces())))
    return sorted(rows)


pns = sorted({p["pn"] for p in pa.values()} & {p["pn"] for p in pb.values()}); diff = {}
for pn in pns:
    a, b = shape(A, pn), shape(B, pn); why = None
    if len(a) != len(b): why = f"solids {len(a)} -> {len(b)}"
    else:
        for p, q in zip(a, b):
            if p[-1] != q[-1]: why = f"faces {p[-1]} -> {q[-1]}"
            elif any(abs(x - y) > 1e-4 * max(abs(x), 1) for x, y in zip(p[3:5], q[3:5])): why = f"volume {p[3]:.3f} -> {q[3]:.3f}, area {p[4]:.3f} -> {q[4]:.3f}"
            elif any(abs(x - y) > 0.002 for x, y in zip(p[5:11], q[5:11])): why = "box moved"
            if why: break
    if why: diff[pn] = why; print("DIFFERENT", pn, why, flush=True)
if set(diff) != want: bad.append(("shapes: changed", sorted(diff), "expected", sorted(want)))
print(f"compared {len(pns)} part numbers, {len(pa)} items, {sum(len(p['m']) for p in pa.values())} components;", "OK" if not bad else f"FAIL {bad}")
sys.exit(1 if bad else 0)
