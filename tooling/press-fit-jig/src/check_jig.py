"""Fit checks of CPDM-JIG-100 against the real boards (KiCad STEP exports of both boards, all parts):
1 nest vs every board solid (bottom-side leads, pads, the board itself): no overlap;
2 cap + ball vs every board solid with the cap on J1 and on J2 at the stop: no overlap;
3 tallest board part vs the crosshead and the screw end; 4 nest vs the rod feet in both positions; 5 nest on the base;
6 every press-fit pin over a support hole with boss material all round; 7 board contact length on the left and top stops.
Writes <RUN_DIR>/checks.json. Usage: RUN_DIR=<run> BOARD_STEPS=<dir with pcb-a.step, pcb-b.step> $CAD_PY check_jig.py"""
import os, sys, json, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from build123d import import_step, Location
import jig_params as P
import build_jig as B

RUN = os.environ["RUN_DIR"]; BS = os.environ["BOARD_STEPS"]
res = {"fails": [], "notes": []}


from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.GProp import GProp_GProps
from OCP.BRepGProp import BRepGProp


def overlap(a, b):
    op = BRepAlgoAPI_Common(a.wrapped, b.wrapped); op.Build()
    if not op.IsDone():
        return -1.0
    g = GProp_GProps(); BRepGProp.VolumeProperties_s(op.Shape(), g)
    return abs(g.Mass())


def bb_hit(b1, b2, m=0.0):
    return not (b1.max.X < b2.min.X - m or b2.max.X < b1.min.X - m or b1.max.Y < b2.min.Y - m or b2.max.Y < b1.min.Y - m
                or b1.max.Z < b2.min.Z - m or b2.max.Z < b1.min.Z - m)


nest = B.nest()
for t in P.TERM:                      # the two aluminium support blocks in their pockets (nest frame)
    nest = nest + B.block().moved(Location((*P.term_pq(t), 0)))
nbb = nest.bounding_box()
for brd in ("A", "B"):
    shp = import_step(os.path.join(BS, f"board-{brd}.step"))     # enclosure/v2c/src/export_boards.ps1 -Out <BOARD_STEPS>
    sols = shp.solids()
    pcb = max(sols, key=lambda s: s.bounding_box().size.X * s.bounding_box().size.Y)
    pb = pcb.bounding_box()
    mv = Location((-P.X0, P.Y0, P.ZS - pb.min.Z))
    sols = [s.moved(mv) for s in sols]; pcb = pcb.moved(mv); pb = pcb.bounding_box()
    r = dict(n_solids=len(sols), pcb_p=[round(pb.min.X, 3), round(pb.max.X, 3)], pcb_q=[round(pb.min.Y, 3), round(pb.max.Y, 3)],
             pcb_t=round(pb.size.Z, 3))
    if abs(pb.min.X) > 0.05 or abs(pb.max.Y) > 0.05 or abs(pb.max.X - P.BOARD_W[brd]) > 0.05:
        res["fails"].append(f"{brd}: board frame off {r}")
    # 1 nest vs board
    hits = []
    for i, s in enumerate(sols):
        if bb_hit(s.bounding_box(), nbb):
            v = overlap(s, nest)
            if v != 0.0 and abs(v) > 1e-4:
                sb = s.bounding_box(); hits.append(dict(i=i, vol=round(v, 4), p=round(sb.center().X, 1), q=round(sb.center().Y, 1), zmin=round(sb.min.Z - P.ZS, 2)))
    r["nest_overlaps"] = hits
    if hits: res["fails"].append(f"{brd}: nest overlaps {len(hits)} board solids")
    # 7 edge-stop contact (presfit-edge 2026-12-01): the lid-screw notches (tools/pcb_presfit_edge.py) cut the top edge
    #   and the top corners; the board must still bear on the left and the top stop along most of each edge
    sl = 0.05
    for side, slab, full, need in (("top", B.box(-1, P.BOARD_W[brd] + 1, -sl, 0.01, P.ZS - 1, P.ZS + 3), P.BOARD_W[brd], 0.6),
                                   ("left", B.box(-0.01, sl, -P.BOARD_H - 1, 1, P.ZS - 1, P.ZS + 3), P.BOARD_H, 0.9)):
        cl = overlap(pcb, slab) / (sl * pb.size.Z)
        r[f"stop_{side}_contact_mm"] = round(cl, 2)
        if cl < need * full: res["fails"].append(f"{brd}: {side} stop contact {cl:.1f} of {full} mm (< {need:.0%})")
    r["below_board"] = [dict(i=i, p=[round(sb.min.X, 1), round(sb.max.X, 1)], q=[round(sb.min.Y, 1), round(sb.max.Y, 1)], zmin=round(sb.min.Z - P.ZS, 2))
                        for i, sb in ((i, s.bounding_box()) for i, s in enumerate(sols)) if sb.min.Z < P.ZS - 0.05]
    # lowest point below the board (leads) and tallest part above it
    r["lowest_below_board"] = round(min(s.bounding_box().min.Z for s in sols) - P.ZS, 2)
    top = P.ZS + pb.size.Z
    r["tallest_above_board"] = round(max(s.bounding_box().max.Z for s in sols) - top, 2)
    if r["lowest_below_board"] < -(P.ZS - P.SLAB) + 0.5:
        res["fails"].append(f"{brd}: a lead reaches the relief floor")
    if P.ZS + pb.size.Z + r["tallest_above_board"] > P.CROSS_Z0 - 5:
        res["fails"].append(f"{brd}: tallest part {r['tallest_above_board']} hits the crosshead")
    # 2 cap + ball at the stop on each terminal
    for t in P.TERM:
        pt, qt = P.term_pq(t)
        cap = B.cap().moved(Location((pt, qt, B.Z_CAP))); ball = B.ball().moved(Location((pt, qt, B.Z_BALL)))
        ch = []
        for i, s in enumerate(sols):
            for nm, sh in (("cap", cap), ("ball", ball)):
                if bb_hit(s.bounding_box(), sh.bounding_box()):
                    v = overlap(s, sh)
                    if abs(v) > 1e-4: ch.append(dict(part=nm, i=i, vol=round(v, 4)))
        r[f"cap_{t}_overlaps"] = ch
        if ch: res["fails"].append(f"{brd}: cap on {t} overlaps {len(ch)} solids")
        # nearest solid edge to the cap axis below the cap bottom (plan clearance of anything taller than the cap bottom)
        zc = B.Z_CAP
        near = [math.hypot(max(sb.min.X - pt, 0, pt - sb.max.X), max(sb.min.Y - qt, 0, qt - sb.max.Y))
                for sb in (s.bounding_box() for s in sols) if sb.max.Z > zc and sb.size.X < 50
                and math.hypot(sb.center().X - pt, sb.center().Y - qt) > 1.0]          # the terminal itself is checked by overlap
        r[f"cap_{t}_nearest_tall_mm"] = round(min(near), 2) if near else None
    res[brd] = r
# 4/5 nest vs rod feet and base, both positions
pq0, pq1 = P.NEST_P, P.NEST_Q
for t in P.TERM:
    pt, qt = P.term_pq(t)
    X = (pq0[0] - pt, pq0[1] - pt); Y = (pq1[0] - qt, pq1[1] - qt)
    for rx in P.ROD_X:
        dx = max(X[0] - rx, 0, rx - X[1]); dy = max(Y[0], 0, -Y[1])
        cl = math.hypot(dx, dy) - P.NUT_R_M12
        res.setdefault("rod_clear", {})[f"{t}@{rx}"] = round(cl, 2)
        if cl < 2.0: res["fails"].append(f"nest at {t} within {cl:.2f} of the rod foot at X={rx}")
    if X[0] < P.BASE_X[0] or X[1] > P.BASE_X[1] or Y[0] < P.BASE_Y[0] or Y[1] > P.BASE_Y[1]:
        res["fails"].append(f"nest at {t} overhangs the base")
    res.setdefault("nest_extent", {})[t] = dict(X=[round(v, 2) for v in X], Y=[round(v, 2) for v in Y])
# 6 support under every pin
for t in P.TERM:
    pt, qt = P.term_pq(t)
    for du in P.PIN_DU:
        for dv in P.PIN_DV:
            m = P.BOSS_HALF - max(abs(du), abs(dv)) - P.SUPPORT_HOLE / 2
            if m < 2.0: res["fails"].append(f"{t} pin {du},{dv}: boss rim {m:.2f}")
res["boss_rim_min"] = round(P.BOSS_HALF - 3.81 - P.SUPPORT_HOLE / 2, 2)
res["cap_bottom_above_board_top"] = round(B.Z_CAP - (P.ZS + P.T_PCB), 2)
res["wall_top_below_board_top"] = round(P.T_PCB - P.WALL_UP, 2)
res["ok"] = not res["fails"]
json.dump(res, open(os.path.join(RUN, "checks.json"), "w"), indent=1)
print(json.dumps(res, indent=1)[:6000])
