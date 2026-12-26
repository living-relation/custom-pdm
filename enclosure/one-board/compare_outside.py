"""Prove that the one-board enclosure copy differs from the 3-board enclosure in the main boards only (Dan
2026-12-18: nothing on the outside or the look changes; both have the same male-female standoffs since rev H / rev D). Reads two finished runs of the same source: the 3-board run and the one-board run (meta.json, brep/,
xref/Parts). For every item but those: same part number, same placements, same colour, and the same shape (solids,
volume, area, bounding box; for the outside parts also the volume of the symmetric difference). FAILS (exit 1) on any difference.

usage: $CAD_PY compare_outside.py <3-board run>/F1 <one-board run>/F1   -> <one-board run>/F1/compare_outside.json
"""
import json
import os
import sys

from build123d import Compound, import_brep

A, B = sys.argv[1:3]
BOARDS_A, BOARDS_B = {"board-A1", "board-A2", "board-B"}, {"board-ONE"}
# parts inside the box that are meant to differ (same part number, place and colour); one that does NOT differ is a failure too. None since the
# lid fix went into both enclosures (rev G / rev C): deck, GND bar and carrier are the same parts in both. A lid that changed in BOTH is not seen
# here: compare the 3-board run with the released one (compare_release.py).
CHANGED = set()
# what can be seen or touched from outside (the rest is inside the lid; it is compared too)
OUTSIDE = ("lid", "heat-sink", "fans-", "vendor-X", "vendor-plug", "usb", "panel-", "fan-lead-gland", "copper-boss", "screws_ISO4762-M3x12_feet",
           "screws_ISO4762-M4x12_lid", "screws_ISO4762-M6x10")
ma, mb = (json.load(open(os.path.join(d, "meta.json"))) for d in (A, B))
pa, pb = ma["placements"], mb["placements"]
fails, rows = [], []
if set(pa) - set(pb) != BOARDS_A or set(pb) - set(pa) != BOARDS_B:
    fails.append(f"items differ beyond the boards: only 3-board {sorted(set(pa) - set(pb))}, only one-board {sorted(set(pb) - set(pa))}")


def geom(s):
    so = s.solids()
    b = s.bounding_box()
    return [len(so), sum(x.volume for x in so), sum(x.area for x in so), b.min.X, b.min.Y, b.min.Z, b.max.X, b.max.Y, b.max.Z]


for n in sorted(set(pa) & set(pb)):
    if pa[n] != pb[n]:
        fails.append(f"{n}: part number or placement differs")
    if ma["colors"][n] != mb["colors"][n]:
        fails.append(f"{n}: colour differs")
    f = n.replace(" ", "_") + ".brep"
    a, b = (import_brep(os.path.join(d, "brep", f)) for d in (A, B))
    ga, gb = geom(a), geom(b)
    d = max(abs(x - y) for x, y in zip(ga[3:], gb[3:]))
    dv, da = abs(ga[1] - gb[1]), abs(ga[2] - gb[2])
    out = n.startswith(OUTSIDE)
    row = dict(item=n, outside=out, solids=ga[0], bbox_diff_mm=round(d, 6), volume_diff_mm3=round(dv, 4), area_diff_mm2=round(da, 4))
    if n in CHANGED:
        if ga[0] != gb[0] or d > 1e-4 or dv < 1:      # same outline box, notches only
            fails.append(f"{n}: not the expected change {ga} {gb}")
        row["expected_change"] = True
    elif ga[0] != gb[0] or d > 1e-4 or dv > 1e-6 * max(1, ga[1]) or da > 1e-6 * max(1, ga[2]):
        fails.append(f"{n}: shape differs {ga} {gb}")
    if out and n in ("lid", "heat-sink") or n.startswith("heat-sink-foot"):
        row["sym_diff_mm3"] = round(sum(s.volume for s in (a.cut(b).solids() if a.cut(b) else [])) + sum(s.volume for s in (b.cut(a).solids() if b.cut(a) else [])), 4)
        if row["sym_diff_mm3"] > 0.01:
            fails.append(f"{n}: symmetric difference {row['sym_diff_mm3']} mm3")
    rows.append(row)
for k in ("lid_bbox", "sink_bbox", "footprint", "overall_no_plugs", "screws", "m6_joint"):
    if ma[k] != mb[k]:
        fails.append(f"meta {k}: {ma[k]} vs {mb[k]}"[:300])
json.dump(dict(three_board=A, one_board=B, items=rows, fails=fails), open(os.path.join(B, "compare_outside.json"), "w"), indent=1)
print(f"compared {len(rows)} items ({sum(r['outside'] for r in rows)} seen from outside); boards swapped {sorted(BOARDS_A)} -> {sorted(BOARDS_B)}")
rows = [r for r in rows if not r.get("expected_change")]
print("changed on purpose:", sorted(CHANGED))
print("largest difference of the rest: box", max(r["bbox_diff_mm"] for r in rows), "mm, volume", max(r["volume_diff_mm3"] for r in rows), "mm3, area", max(r["area_diff_mm2"] for r in rows), "mm2")
for f in fails:
    print("FAIL", f)
print("fails:", len(fails))
sys.exit(1 if fails else 0)
