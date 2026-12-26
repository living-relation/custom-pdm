"""Check the 8 male-female standoffs and the small-head screw of an enclosure (Dan N3 b, 2026-12-24; both boxes since 2026-12-25) on a finished run. FAILS (exit 1) when
1) a hex can touch anything at ANY turn (it stops where the thread stops): a cylinder over the hex corners, full body height, against
   every other part; only the parts it clamps (PCB below, deck / carrier above) may touch, on its end faces;
1b) bare hex comes nearer than 0.8 to a part on the board (IEC 60664-1 degree 3, damp dirt; the M6 terminals are live +12 V). The 6 long
   ones wear an insulating sleeve (N4): there the bare top is measured, and the sleeve itself must not touch anything;
   the FOOT: the round seat of the hex (its size across flats) and the board's bare copper ring, on the board, 0.8 too. This takes the
   sleeve end as tight on the end chamfer; loose, the way under it is about 0.74 (docs/enclosure-v2c.md 7e). REPORTED, no
   fail: a corner under a sleeve that is cut short of the board (docs/enclosure-v2c.md 7e: trim it flush);
1c) the small-head screw at board B H1: head and ring 0.8 from board parts and copper bars, thread, key access from above;
2) the only solid overlap is not the stud in its own heat sink boss (thread drawn at nominal diameter in a tap-drill hole);
3) the stud gives less than 1.5 D of thread in the boss, or runs past the tap;
4) a nut driver cannot reach it from above when it is fitted (only the sink group, the boards, the hub and the T5-T8 lugs are in).
usage: $CAD_PY standoff_check_v2c.py F1 | <run>/F1   -> <run>/F1/standoffs.json
"""
import json
import math
import os
import sys

from build123d import Plane, Solid, import_brep
from OCP.BRepExtrema import BRepExtrema_DistShapeShape

OUT = sys.argv[1] if os.path.isdir(sys.argv[1]) else os.path.join(os.environ["RUN_DIR"], sys.argv[1])
meta = json.load(open(os.path.join(OUT, "meta.json")))
B = {n: import_brep(os.path.join(OUT, "brep", n.replace(" ", "_") + ".brep")) for n in meta["placements"]}
ZB, ZT, TAP = meta["Z_BOT"], meta["Z_TOP"], 6.5
GRIP = 6.0            # the driver holds the top 6 mm of the hex
DRIVER_OD = 9.25      # 5.5 mm socket, largest outside diameter I allow for (ASSUMED; the free diameter is printed)
KINDS = {"standoffs-M3x25-MF": (5.0, 25.0, 6, "input-deck"), "standoffs-M3x8-MF-carrier": (5.5, 8.0, 2, "carrier-")}
IN_BEFORE = ("heat-sink", "gap-pads", "tie-points", "fans-", "fan-lead-gland", "board-", "ring-lugs-T5-8", "screws_ISO4762-M4x6",
             "screws_ISO4762-M3x8_board", "screws_ISO4762-M3x16_fan", "screws_ISO7380")
PART_GAP = 0.8        # bare hex corner at any turn to any part on the board
SLEEVE, SLV_L, SLV_W, SLV_GAP = "standoff-sleeves-M3x25", 19.0, 0.30, 0.1   # on standoffs-M3x25-MF; wall = the maker's nominal, full
RING_D = {"A1 H1": 4.6, "A2 H1": 4.6, "B H1": 4.6}   # bare copper ring (no solder mask) at the holes beside the +12 V terminals, PR 225; 5.7 at every other hole
RING_AT = {"A1 H1": (118.216, -54.864), "A2 H1": (192.606, -54.864), "B H1": None}
SMALL = "screws_SNSS-M3x8_board"
fails, rows = [], []
# a board is one item of many solids: the bare PCB (its largest footprint) and one or more per part; only the parts count here (the 3-board box has three boards)
PARTS = []
for n, o0 in B.items():
    if n.startswith("board-"):
        sol_ = [(o, o.bounding_box()) for o in o0.solids()]
        PCB = max(sol_, key=lambda k: k[1].size.X * k[1].size.Y)[0]
        PARTS += [(o, q) for o, q in sol_ if o is not PCB and q.max.Z > ZT + 0.02]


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
            fails.append(f"{at}: {thread:.2f} thread in the boss")
        swept = Solid.make_cylinder(af / math.sqrt(3), L - 0.02, Plane(origin=(x, y, ZT + 0.01)))
        gap, near = min((dist(swept, o), n) for n, o in B.items() if n not in (nm, SLEEVE) and not n.startswith(("board-", above, "screws_ISO4762-M3")))
        close = [(o, q) for o, q in PARTS if q.min.X < x + 15 and q.max.X > x - 15 and q.min.Y < y + 15 and q.max.Y > y - 15]
        R, sleeved = af / math.sqrt(3), nm == "standoffs-M3x25-MF"
        ring = lambda r, z, h: Solid.make_cylinder(r, h, Plane(origin=(x, y, z)))
        bare = ring(R, ZT + SLV_L, L - SLV_L - 0.01) if sleeved else swept
        comp, cq = min(((dist(bare, o), q) for o, q in close), key=lambda k: k[0])
        hole = next((k for k, v in RING_AT.items() if v and math.dist(v, (x, y)) < 0.01), None)
        seat = max(af / 2 if sleeved else R, RING_D.get(hole, 5.7) / 2)
        foot = min(dist(ring(seat, ZT, 0.01), o) for o, q in close)
        short = min(dist(ring(R, ZT + 0.3, 0.01), o) for o, q in close)
        if hole and foot < PART_GAP:
            fails.append(f"{at}: foot {foot:.2f} from a part")
        slv = None
        if sleeved:
            sc = ring(R + SLV_W, ZT + 0.01, SLV_L - 0.01)
            slv = min([dist(sc, o) for o, q in close] + [dist(sc, o) for n, o in B.items() if n not in (nm, SLEEVE) and not n.startswith("board-")])
            if slv < SLV_GAP:
                fails.append(f"{at}: sleeve {slv:.2f} from a part")
            if not any(abs(q.min.Z - ZT) < 1e-3 and abs(q.max.Z - ZT - SLV_L) < 1e-3 and abs(q.center().X - x) < 1e-3 and abs(q.center().Y - y) < 1e-3
                       for q in (o.bounding_box() for o in B[SLEEVE].solids())):
                fails.append(f"{at}: no sleeve on it")
        part = f"part at ({cq.center().X:.1f}, {cq.center().Y:.1f}), {cq.max.Z - ZT:.1f} high"
        deck = vol(swept.intersect(next(o for n, o in B.items() if n.startswith(above))))
        if gap < 0.2 or comp < PART_GAP or deck > 1e-3:
            fails.append(f"{at}: hex at any turn: {gap:.2f} to {near}, bare {comp:.2f} to {part}, into {above} {deck:.3f} mm3")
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
        rows.append(dict(item=nm, at=[round(x, 3), round(y, 3)], thread_in_boss=round(thread, 3), tap_left=round(TAP - thread, 3), hex_any_turn_gap=round(gap, 3),
                         nearest=near, bare_gap=round(comp, 3), board_part=part, sleeve_gap=None if slv is None else round(slv, 3), foot_gap=round(foot, 3), corner_if_sleeve_short=round(short, 3), overlaps=over, driver_free_dia=round(2 * free, 2), driver_limit=fn))
        print(rows[-1])
json.dump(dict(rows=rows, fails=fails), open(os.path.join(OUT, "standoffs.json"), "w"), indent=1)
for f in fails:
    print("FAIL", f)
# ---- the small-head screw at board B H1 ----
sb = B[SMALL].solids()
if len(sb) != 1:
    fails.append(f"{SMALL}: {len(sb)} solids")
s = sb[0]; b = s.bounding_box(); x, y = b.center().X, b.center().Y
head = Solid.make_cylinder(b.size.X / 2, b.max.Z - ZT, Plane(origin=(x, y, ZT)))
rg = Solid.make_cylinder(RING_D["B H1"] / 2, 0.01, Plane(origin=(x, y, ZT)))
near = [o for o, q in PARTS if q.min.X < x + 15 and q.max.X > x - 15 and q.min.Y < y + 15 and q.max.Y > y - 15]
hg, rgap = min(dist(head, o) for o in near), min(dist(rg, o) for o in near)
others = min((round(dist(head, o), 3), n) for n, o in B.items() if n != SMALL and not n.startswith("board-"))
key = Solid.make_cylinder(2.25, 120.0, Plane(origin=(x, y, b.max.Z + 0.05)))
block = [n for n, o in B.items() if n != SMALL and n.startswith(IN_BEFORE) and dist(key, o) < 0.05]
over = {n: round(vol(s.intersect(o)), 2) for n, o in B.items() if n != SMALL and dist(s, o) < 1e-4}
over = {n: v for n, v in over.items() if v > 1e-3}
small = dict(at=[round(x, 3), round(y, 3)], head_dia=round(b.size.X, 2), head_gap=round(hg, 3), ring_gap=round(rgap, 3), nearest_other=others, thread_in_boss=round(ZB - b.min.Z, 3), overlaps=over, key_blocked_by=block)
print(small)
if min(hg, rgap) < PART_GAP or others[0] < 0.5 or not 4.5 <= ZB - b.min.Z <= TAP or block or set(over) != {"heat-sink"}:
    fails.append(f"small-head screw: {small}")
rows.append(dict(item=SMALL, **small))
print("standoffs", len(rows) - 1, "+ small-head screw, fails:", len(fails))
sys.exit(1 if fails else 0)
