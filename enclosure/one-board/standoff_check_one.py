"""Check the one-board enclosure's 8 standoffs with a built-in stud (Dan N3 b, 2026-12-24) on a finished run. FAILS (exit 1) when
1) a hex can touch anything at ANY turn (it stops where the thread stops): a cylinder over the hex corners, full body height, against
   every other part and every part on the board (0.5 there); only the parts it clamps (PCB below, deck / carrier above) may touch, on its end faces;
2) the only solid overlap is not the stud in its own sink post (thread drawn at nominal diameter in a tap-drill hole);
3) the stud gives less than 1.5 D of thread in the post, or runs past the tap;
4) a nut driver cannot reach it from above when it is fitted (drawing step 5: only the sink group, the board, T5-T8 lugs are in).
usage: $CAD_PY standoff_check_one.py <run>/F1   -> <run>/F1/standoffs.json
"""
import json
import math
import os
import sys

from build123d import Plane, Solid, import_brep
from OCP.BRepExtrema import BRepExtrema_DistShapeShape

OUT = sys.argv[1]
meta = json.load(open(os.path.join(OUT, "meta.json")))
B = {n: import_brep(os.path.join(OUT, "brep", n.replace(" ", "_") + ".brep")) for n in meta["placements"]}
ZB, ZT, TAP = meta["Z_BOT"], meta["Z_TOP"], 6.5
GRIP = 6.0            # the driver holds the top 6 mm of the hex
DRIVER_OD = 9.25      # 5.5 mm socket, largest outside diameter I allow for (ASSUMED; the free diameter is printed)
KINDS = {"standoffs-M3x25-MF": (5.0, 25.0, 6, "input-deck"), "standoffs-M3x8-MF-carrier": (5.5, 8.0, 2, "carrier-")}
IN_BEFORE = ("heat-sink", "gap-pads", "tie-points", "fans-", "fan-lead-gland", "board-", "ring-lugs-T5-8", "screws_ISO4762-M4x6",
             "screws_ISO4762-M3x8_board", "screws_ISO4762-M3x16_fan", "screws_ISO7380")
PART_GAP = 0.5        # hex corner at any turn to any part on the board: the bare-metal rule of lugcheck_v2c.py (the M6 terminals are live +12 V)
fails, rows = [], []
# the board is one item of many solids: the bare PCB (largest footprint) and one or more per part; only the parts count here
SOL = [(o, o.bounding_box()) for n, o0 in B.items() if n.startswith("board-") for o in o0.solids()]
PCB = max(SOL, key=lambda k: k[1].size.X * k[1].size.Y)[0]
PARTS = [(o, q) for o, q in SOL if o is not PCB and q.max.Z > ZT + 0.02]


def dist(a, b):
    d = BRepExtrema_DistShapeShape(a.wrapped, b.wrapped)
    d.Perform()
    return d.Value()


def vol(x):
    return 0.0 if not x else sum(s.volume for s in x.solids())


for nm, (af, L, qty, above) in KINDS.items():
    sol = B[nm].solids()
    if len(sol) != qty:
        fails.append(f"{nm}: {len(sol)} solids, {qty} wanted")
    for s in sol:
        b = s.bounding_box()
        x, y = (b.min.X + b.max.X) / 2, (b.min.Y + b.max.Y) / 2
        thread = ZB - b.min.Z
        at = f"{nm} ({x:.2f}, {y:.2f})"
        if abs(b.max.Z - ZT - L) > 1e-3:
            fails.append(f"{at}: top at {b.max.Z:.3f}, not {ZT + L:.3f}")
        if not 4.5 <= thread <= TAP:
            fails.append(f"{at}: {thread:.2f} thread in the post")
        swept = Solid.make_cylinder(af / math.sqrt(3), L - 0.02, Plane(origin=(x, y, ZT + 0.01)))
        gap, near = min((dist(swept, o), n) for n, o in B.items() if n != nm and not n.startswith(("board-", above, "screws_ISO4762-M3")))
        close = [(o, q) for o, q in PARTS if q.min.X < x + 15 and q.max.X > x - 15 and q.min.Y < y + 15 and q.max.Y > y - 15]
        comp, cq = min(((dist(swept, o), q) for o, q in close), key=lambda k: k[0])
        part = f"part at ({cq.center().X:.1f}, {cq.center().Y:.1f}), {cq.max.Z - ZT:.1f} high"
        deck = vol(swept.intersect(next(o for n, o in B.items() if n.startswith(above))))
        if gap < 0.2 or comp < PART_GAP or deck > 1e-3:
            fails.append(f"{at}: hex at any turn: {gap:.2f} to {near}, {comp:.2f} to {part}, into {above} {deck:.3f} mm3")
        over = {n: round(vol(s.intersect(o)), 2) for n, o in B.items() if n != nm and dist(s, o) < 1e-4}
        over = {n: v for n, v in over.items() if v > 1e-3}
        want = math.pi / 4 * (9 - 6.25) * thread
        extra = {n: v for n, v in over.items() if n != "heat-sink" and not n.startswith("screws_ISO4762-M3")}
        if extra or not 0.8 * want < over.get("heat-sink", 0) <= want * 1.01:
            fails.append(f"{at}: overlaps {over}, wanted only the stud in the sink, {want:.1f} mm3")
        # nut driver from above on the top GRIP of the hex: free radius to all that is in the box by then
        z0 = b.max.Z - GRIP
        room = Solid.make_cylinder(12.0, 120.0, Plane(origin=(x, y, z0)))
        axis = Solid.make_cylinder(0.05, 120.0, Plane(origin=(x, y, z0)))
        free, fn = 12.0, "nothing within dia 24"
        for n, o in B.items():
            if n.startswith(IN_BEFORE):
                for so in o.solids():
                    q = so.bounding_box()
                    if q.max.Z <= z0 or q.min.X > x + 12 or q.max.X < x - 12 or q.min.Y > y + 12 or q.max.Y < y - 12:
                        continue
                    c = so.intersect(room)
                    for piece in (c.solids() if c else []):
                        if dist(axis, piece) + 0.05 < free:
                            free, fn = dist(axis, piece) + 0.05, n
        if 2 * free < DRIVER_OD:
            fails.append(f"{at}: driver room dia {2 * free:.1f} ({fn}), {DRIVER_OD} wanted")
        rows.append(dict(item=nm, at=[round(x, 3), round(y, 3)], thread_in_post=round(thread, 3), tap_left=round(TAP - thread, 3), hex_any_turn_gap=round(gap, 3),
                         nearest=near, board_part_gap=round(comp, 3), board_part=part, overlaps=over, driver_free_dia=round(2 * free, 2), driver_limit=fn))
        print(rows[-1])
json.dump(dict(rows=rows, fails=fails), open(os.path.join(OUT, "standoffs.json"), "w"), indent=1)
for f in fails:
    print("FAIL", f)
print("standoffs", len(rows), "fails:", len(fails))
sys.exit(1 if fails else 0)
