"""Board edge clearance for the Wurth 7461084 REDCUBE press-fit terminals (board A and board B; KiCad 9 python).

usage: python tools/pcb_presfit_edge.py <board.kicad_pcb> [--check]

Why (Dan H2 2026-12-01 'widen boards a touch'; BACKLOG 2026-11-30 press-jig finding): the Wurth 7461084 data sheet
(rev 001.003, 2025-06-18, press-fit process notes) says "The press-fit plated through-holes must be at least 3 mm away
from the other components or the edge of the PCB"; the REDCUBE PRESS-FIT design guide (o120138v410, Processing) says
the same of the "press-fit via". Neither gives a figure: the distance is read as written, from the HOLE (its wall),
not its centre. The wall is taken at the drilled diameter before plating, dia 1.60 (data sheet: "dia 1,475 +-0,05
(dia 1,60 -0,03)"), the larger of the two, so the laminate around the hole keeps 3 mm. Edge = the Edge.Cuts line
centre (the router path).

What: the Edge.Cuts rectangle grows outward on each side where a press-fit hole (footprints *7461084*: A J1, J2;
B J1, J3) is closer than CLEAR, by the smallest STEP multiple that clears it. Nothing else moves (footprints, pads,
tracks, vias, mounting holes keep their KiCad coordinates: the enclosure and the press jig key on them). Pour and
rule-area corners that sat on or within NEAR of a moved edge (or outside it) move with it, so pours that ran to the
old edge run to the new one. Pours are refilled. Idempotent: a board that already clears is left as it is.
--check: report only, exit 1 if a hole is closer than CLEAR.
"""
import math
import sys

import pcbnew

CLEAR = 3.0        # mm, Wurth 7461084 data sheet / REDCUBE design guide, hole wall to board edge
DRILL_D = 1.60     # mm, drilled hole before plating (data sheet), used for the hole wall if larger than the pad drill
STEP = 0.05        # mm, outline moves in 0.05 mm steps (rounded up)
NEAR = 1.0         # mm, zone corners this close to a moved edge (or beyond it) move with it
TAG = "7461084"
mm, MM = pcbnew.ToMM, pcbnew.FromMM


def edge_rect(b):
    es = [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
    if len(es) != 1 or es[0].GetShape() != pcbnew.SHAPE_T_RECT:
        raise SystemExit(f"expected one Edge.Cuts rectangle, found {len(es)} item(s): {[e.GetShapeStr() for e in es]}")
    return es[0]


def holes(b):
    out = []
    for fp in b.GetFootprints():
        if TAG in str(fp.GetFPID().GetLibItemName()):
            for p in fp.Pads():
                if p.HasHole():
                    r = max(mm(p.GetDrillSize().x), DRILL_D) / 2
                    out.append((fp.GetReference(), mm(p.GetPosition().x), mm(p.GetPosition().y), r))
    if not out:
        raise SystemExit(f"no {TAG} press-fit pads found")
    return out


def margins(hs, L, T, R, B):
    """smallest hole-wall-to-edge distance per side (mm)"""
    return dict(L=min(x - r - L for _, x, _, r in hs), T=min(y - r - T for _, _, y, r in hs),
                R=min(R - x - r for _, x, _, r in hs), B=min(B - y - r for _, _, y, r in hs))


def grow(m):
    need = CLEAR - m
    return 0.0 if need <= 1e-6 else math.ceil(round(need / STEP, 6)) * STEP


def main(path, check=False):
    b = pcbnew.LoadBoard(path)
    e = edge_rect(b)
    s, t = e.GetStart(), e.GetEnd()
    L, R = sorted((mm(s.x), mm(t.x))); T, B = sorted((mm(s.y), mm(t.y)))
    hs = holes(b)
    m = margins(hs, L, T, R, B)
    g = {k: grow(v) for k, v in m.items()}
    refs = sorted({h[0] for h in hs})
    print(f"{path}: outline {R - L:.3f} x {B - T:.3f} mm; press-fit {', '.join(refs)}: hole wall (dia {2 * hs[0][3]:.2f}) "
          f"to edge L {m['L']:.3f} T {m['T']:.3f} R {m['R']:.3f} B {m['B']:.3f} mm (need {CLEAR})")
    if check:
        return 1 if any(g.values()) else 0
    if not any(g.values()):
        print("  clear already: nothing changed")
        return 0
    nL, nT, nR, nB = L - g["L"], T - g["T"], R + g["R"], B + g["B"]
    e.SetStart(pcbnew.VECTOR2I(MM(nL), MM(nT)))
    e.SetEnd(pcbnew.VECTOR2I(MM(nR), MM(nB)))
    moved = 0
    for z in b.Zones():
        o = z.Outline()
        for i in range(o.TotalVertices()):
            v = o.CVertex(i); x, y = mm(v.x), mm(v.y); x2, y2 = x, y
            if g["L"] and x < L + NEAR: x2 = x - g["L"]
            if g["R"] and x > R - NEAR: x2 = x + g["R"]
            if g["T"] and y < T + NEAR: y2 = y - g["T"]
            if g["B"] and y > B - NEAR: y2 = y + g["B"]
            if (x2, y2) != (x, y):
                o.SetVertex(i, pcbnew.VECTOR2I(MM(x2), MM(y2))); moved += 1
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(path)
    m2 = margins(hs, nL, nT, nR, nB)
    print(f"  grown: left {g['L']:.2f}, top {g['T']:.2f}, right {g['R']:.2f}, bottom {g['B']:.2f} mm -> outline "
          f"{nR - nL:.3f} x {nB - nT:.3f} mm, corner ({nL:.3f}, {nT:.3f}); {moved} zone corners moved; pours refilled")
    print(f"  hole wall to edge now L {m2['L']:.3f} T {m2['T']:.3f} R {m2['R']:.3f} B {m2['B']:.3f} mm")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], "--check" in sys.argv[2:]))
