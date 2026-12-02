"""Board edge clearance for the Wurth 7461084 REDCUBE press-fit terminals (board A and board B; KiCad 9 python).

usage: python tools/pcb_presfit_edge.py <board.kicad_pcb> [--check]

Why (Dan H2 2026-12-01 'widen boards a touch'; BACKLOG 2026-11-30 press-jig finding): the Wurth 7461084 data sheet
(rev 001.003, 2025-06-18, press-fit process notes) says "The press-fit plated through-holes must be at least 3 mm away
from the other components or the edge of the PCB"; the REDCUBE PRESS-FIT design guide (o120138v410, Processing) says
the same of the "press-fit via". Neither gives a figure: the distance is read as written, from the HOLE (its wall),
not its centre. The wall is taken at the drilled diameter before plating, dia 1.60 (data sheet: "dia 1,475 +-0,05
(dia 1,60 -0,03)"), the larger of the two, so the laminate around the hole keeps 3 mm. Edge = the Edge.Cuts line
centre (the router path).

What:
1. Grow: the outline rectangle grows outward on each side where a press-fit hole (footprints *7461084*: A J1, J2;
   B J1, J3) is closer than CLEAR, by the smallest STEP multiple that clears it (A and B: left 0.25, top 1.55).
   Pour and rule-area corners that sat on or within NEAR of a moved edge (or outside it) move with it.
2. Notch (coordinator, option A, 2026-12-01; Dan: no enclosure change): the top growth ran into the 5 north lid-screw
   bosses of the lid CPDM-ENC-102 (dia 9, enclosure/v2c/src/build_v2c.py LID_SCREWS at world y LY1 - 5.0). Each boss
   that reaches into a board gets an arc notch of radius NOTCH_R (= 9 / 2 + 0.5) round its centre. Board A is fitted
   at A1 and A2, so its one outline carries the notches of both places (4); board B gets 2.
Nothing else moves (footprints, pads, tracks, vias, mounting holes keep their KiCad coordinates: the enclosure and the
press jig key on them). Copper other than pour inside a notch stops the stage (exit 2). Pours follow the outline
(the fill is clipped to Edge.Cuts) and are refilled; pour corners just inside the notched top edge go out to the edge
line, so no thin strip of a lower-priority pour ends in a sliver at a notch (snap_top). Every press-fit hole wall must keep CLEAR to every outline
item, notches included, or the stage stops. Idempotent: a board whose outline already matches is left as it is.
--check: report only, exit 1 if a hole is closer than CLEAR or the outline is not the wanted one.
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
RECT = getattr(pcbnew, "SHAPE_T_RECTANGLE", None) or getattr(pcbnew, "SHAPE_T_RECT")

# --- lid-screw bosses (enclosure/v2c/src/build_v2c.py, revD): world frame of the enclosure ---
# boards: world (X0 + xk + 37.846, -(yk + 33.274)); X0 B 0, A1 111.39 + 2.0, A2 A1 + 72.39 + 2.0 (gap_boards 2.0)
# north lid screws: X = LX0 + 30 + i (LX1 - LX0 - 60) / 4, i = 0..4, Y = LY1 - 5.0; LX0 = -10, LX1 = X0_A2 + 72.39 + 10, LY1 = 10
# lid boss dia 9 round each screw (clearance_v2c F1, presfit-edge 2026-12-01)
GAP_BOARDS, EDGE_CLEAR = 2.0, 10.0
X0W = {"B": 0.0}; X0W["A1"] = 111.39 + GAP_BOARDS; X0W["A2"] = X0W["A1"] + 72.39 + GAP_BOARDS
_LX0, _LX1 = -EDGE_CLEAR, X0W["A2"] + 72.39 + EDGE_CLEAR
LID_N = [(_LX0 + 30 + i * (_LX1 - _LX0 - 60) / 4, EDGE_CLEAR - 5.0) for i in range(5)]
BOSS_D = 9.0
NOTCH_R = BOSS_D / 2 + 0.5     # 5.0
PLACES = {"A": ("A1", "A2"), "B": ("B",)}


def to_kicad(place, X, Y):
    return X - X0W[place] - 37.846, -Y - 33.274


def edge_items(b):
    return [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]


def outline_bbox(es):
    if len(es) == 1 and es[0].GetShape() == RECT:
        s, t = es[0].GetStart(), es[0].GetEnd()
        xs, ys = (mm(s.x), mm(t.x)), (mm(s.y), mm(t.y))
    else:
        bad = [e.GetShapeStr() for e in es if e.GetShape() not in (pcbnew.SHAPE_T_SEGMENT, pcbnew.SHAPE_T_ARC)]
        if not es or bad:
            raise SystemExit(f"expected one Edge.Cuts rectangle or a segment / arc outline, found {bad or 'nothing'}")
        pts = [p for e in es for p in (e.GetStart(), e.GetEnd())]
        xs, ys = [mm(p.x) for p in pts], [mm(p.y) for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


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


def board_kind(hs):
    refs = sorted({h[0] for h in hs})
    if refs == ["J1", "J2"]:
        return "A"
    if refs == ["J1", "J3"]:
        return "B"
    raise SystemExit(f"unknown board: press-fit refs {refs}")


def margins(hs, L, T, R, B):
    """smallest hole-wall-to-edge distance per side (mm)"""
    return dict(L=min(x - r - L for _, x, _, r in hs), T=min(y - r - T for _, _, y, r in hs),
                R=min(R - x - r for _, x, _, r in hs), B=min(B - y - r for _, _, y, r in hs))


def grow(m):
    need = CLEAR - m
    return 0.0 if need <= 1e-6 else math.ceil(round(need / STEP, 6)) * STEP


def notches(kind, L, T, R, B):
    """notch circles (place, X, cx, cy) whose disc reaches inside the board rectangle"""
    out = []
    for place in PLACES[kind]:
        for X, Y in LID_N:
            cx, cy = to_kicad(place, X, Y)
            nx, ny = min(max(cx, L), R), min(max(cy, T), B)
            if math.hypot(cx - nx, cy - ny) < NOTCH_R - 1e-6:
                if L < cx < R and T < cy < B:
                    raise SystemExit(f"notch centre ({cx:.3f}, {cy:.3f}) inside the board")
                out.append((place, X, cx, cy))
    for i in range(len(out)):
        for j in range(i + 1, len(out)):
            if math.dist(out[i][2:], out[j][2:]) < 2 * NOTCH_R:
                raise SystemExit("notches overlap")
    return out


def seg_circle(p, q, c, r):
    """params t in (0, 1) where segment p-q crosses circle (c, r) (tangents ignored)"""
    dx, dy = q[0] - p[0], q[1] - p[1]; fx, fy = p[0] - c[0], p[1] - c[1]
    a, bq, cc = dx * dx + dy * dy, 2 * (fx * dx + fy * dy), fx * fx + fy * fy - r * r
    disc = bq * bq - 4 * a * cc
    if disc <= 1e-12:
        return []
    s = math.sqrt(disc)
    return [t for t in ((-bq - s) / (2 * a), (-bq + s) / (2 * a)) if 1e-9 < t < 1 - 1e-9]


def want_outline(L, T, R, B, ns):
    """outline = rectangle minus the notch discs: list of ('seg', p, q) / ('arc', p, mid, q), mm"""
    C = [(L, B), (L, T), (R, T), (R, B)]                 # start at the bottom-left corner (never notched: notches are on top)
    inside = lambda pt: [k for k, n in enumerate(ns) if math.dist(pt, n[2:]) < NOTCH_R - 1e-9]
    if inside(C[0]):
        raise SystemExit("bottom-left corner inside a notch")
    ev = []                                               # perimeter walk: corners and crossings in order
    for i in range(4):
        p, q = C[i], C[(i + 1) % 4]
        ev.append(("corner", p, None))
        xs = sorted((t, k) for k, n in enumerate(ns) for t in seg_circle(p, q, n[2:], NOTCH_R))
        for t, k in xs:
            ev.append(("x", (p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])), k))
    ev.append(("corner", C[0], None))
    out, cur, cut, entry = [], C[0], None, None
    for kind, pt, k in ev[1:]:
        if cut is None:
            if kind == "x":
                out.append(("seg", cur, pt)); cut, entry = k, pt
            else:
                out.append(("seg", cur, pt)); cur = pt
        elif kind == "x":
            if k != cut:
                raise SystemExit("notch crossings interleave")
            cx, cy = ns[k][2:]
            a1, a2 = math.atan2(entry[1] - cy, entry[0] - cx), math.atan2(pt[1] - cy, pt[0] - cx)
            mids = [(a1 + a2) / 2, (a1 + a2) / 2 + math.pi]
            cand = [(cx + NOTCH_R * math.cos(a), cy + NOTCH_R * math.sin(a)) for a in mids]
            mid = [m for m in cand if L < m[0] < R and T < m[1] < B]
            if len(mid) != 1:
                raise SystemExit("notch arc mid not found")
            out.append(("arc", entry, mid[0], pt)); cut, cur = None, pt
    if cut is not None:
        raise SystemExit("outline walk ended inside a notch")
    return [o for o in out if not (o[0] == "seg" and math.dist(o[1], o[2]) < 1e-6)]


def canon(items):
    r = lambda p: (round(p[0], 3) + 0.0, round(p[1], 3) + 0.0)
    out = []
    for it in items:
        ends = sorted((r(it[1]), r(it[-1])))
        out.append((it[0], *ends, r(it[2]) if it[0] == "arc" else None))
    return sorted(out, key=str)


def have_outline(es):
    out = []
    for e in es:
        p = lambda v: (mm(v.x), mm(v.y))
        if e.GetShape() == pcbnew.SHAPE_T_SEGMENT:
            out.append(("seg", p(e.GetStart()), p(e.GetEnd())))
        elif e.GetShape() == pcbnew.SHAPE_T_ARC:
            out.append(("arc", p(e.GetStart()), p(e.GetArcMid()), p(e.GetEnd())))
        else:
            out.append(("other", (0, 0), (0, 0)))
    return out


def dist_to_item(pt, it):
    if it[0] == "seg":
        (ax, ay), (bx, by) = it[1], it[2]
        dx, dy = bx - ax, by - ay
        t = max(0.0, min(1.0, ((pt[0] - ax) * dx + (pt[1] - ay) * dy) / (dx * dx + dy * dy)))
        return math.hypot(pt[0] - ax - t * dx, pt[1] - ay - t * dy)
    a, m, b = it[1], it[2], it[3]                         # arc through a, m, b: sample (fine enough: 0.01 deg)
    cx, cy, r = circle3(a, m, b)
    t0, tm, t1 = (math.atan2(p[1] - cy, p[0] - cx) for p in (a, m, b))
    span = (t1 - t0) % (2 * math.pi); sm = (tm - t0) % (2 * math.pi)
    if sm > span:
        span -= 2 * math.pi
    n = 20000
    return min(math.hypot(pt[0] - cx - r * math.cos(t0 + span * i / n), pt[1] - cy - r * math.sin(t0 + span * i / n))
               for i in range(n + 1))


def circle3(a, b, c):
    ax, ay = a; bx, by = b; cx, cy = c
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d
    uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d
    return ux, uy, math.hypot(ax - ux, ay - uy)


def hole_clear(hs, items):
    """per hole: wall-to-outline distance (mm); returns sorted list (d, ref, x, y)"""
    return sorted((min(dist_to_item((x, y), it) for it in items) - r, ref, x, y) for ref, x, y, r in hs)


def copper_in_notches(b, ns, L, T, R, B):
    """items on copper layers (not zones) whose bounding box reaches into a notch disc inside the board"""
    hits = []
    def test(what, bb, layers_ok=True):
        if not layers_ok:
            return
        x0, y0, x1, y1 = mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())
        for place, X, cx, cy in ns:
            nx, ny = min(max(cx, x0), x1), min(max(cy, y0), y1)
            if math.hypot(cx - nx, cy - ny) < NOTCH_R and x1 > L and y1 > T:
                hits.append(f"{what} near notch {place} X {X:.2f}")
    cu = pcbnew.LSET.AllCuMask()
    for t in b.GetTracks():
        test(f"{t.GetClass()} {t.GetNetname()}", t.GetBoundingBox())
    for fp in b.GetFootprints():
        for p in fp.Pads():
            test(f"pad {fp.GetReference()}.{p.GetNumber()}", p.GetBoundingBox())
        for g in fp.GraphicalItems():
            test(f"fp graphic {fp.GetReference()} {g.GetLayerName()}", g.GetBoundingBox(), cu.Contains(g.GetLayer()))
    for d in b.GetDrawings():
        if d.GetLayer() != pcbnew.Edge_Cuts:
            test(f"drawing {d.GetClass()} {d.GetLayerName()}", d.GetBoundingBox(), cu.Contains(d.GetLayer()))
    return hits


def other_in_notches(b, ns, L, T):
    """non-copper items (silk, fab, courtyard) reaching into a notch: info only"""
    out = []
    for fp in b.GetFootprints():
        items = list(fp.GraphicalItems()) + [fp.Reference(), fp.Value()]
        for g in items:
            if not g.IsVisible() if hasattr(g, "IsVisible") else False:
                continue
            bb = g.GetBoundingBox()
            x0, y0, x1, y1 = mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())
            for place, X, cx, cy in ns:
                nx, ny = min(max(cx, x0), x1), min(max(cy, y0), y1)
                if math.hypot(cx - nx, cy - ny) < NOTCH_R and y1 > T:
                    out.append(f"{fp.GetReference()} {g.GetLayerName()} near notch {place} X {X:.2f}")
    return sorted(set(out))


def snap_top(b, T, ns, dry=False):
    """zone corners just inside a notched top edge (within NEAR) go out to the edge line: a lower-priority pour left as a
    thin strip between such a zone and the edge ends in a copper sliver at a notch (board A: the priority-6 GND zone
    round J2, corner (-24.64, -34.42) next to the A1 notch at x -21.151; kicad-cli 10 refill DRC, 2026-12-01)"""
    if not ns:
        return 0
    n = 0
    for z in b.Zones():
        if z.GetIsRuleArea():
            continue
        o = z.Outline()
        for i in range(o.TotalVertices()):
            v = o.CVertex(i)
            if T + 1e-6 < mm(v.y) < T + NEAR:
                n += 1
                if not dry:
                    o.SetVertex(i, pcbnew.VECTOR2I(v.x, MM(T)))
    return n


def build(b, want, width, es):
    """outline items in place: reuse the existing Edge.Cuts items (no BOARD.Remove() in the normal path), add the rest"""
    V = lambda p: pcbnew.VECTOR2I(MM(p[0]), MM(p[1]))
    extra = es[len(want):]
    for i, it in enumerate(want):
        if i < len(es):
            s = es[i]
        else:
            s = pcbnew.PCB_SHAPE(b); s.SetLayer(pcbnew.Edge_Cuts); b.Add(s)
        s.SetWidth(width)
        if it[0] == "seg":
            s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(V(it[1])); s.SetEnd(V(it[2]))
        else:
            s.SetShape(pcbnew.SHAPE_T_ARC); s.SetArcGeometry(V(it[1]), V(it[2]), V(it[3]))
    return extra


def main(path, check=False):
    b = pcbnew.LoadBoard(path)
    es = edge_items(b)
    L, T, R, B = outline_bbox(es)
    is_rect = len(es) == 1 and es[0].GetShape() == RECT
    hs = holes(b)
    kind = board_kind(hs)
    m = margins(hs, L, T, R, B)
    g = {k: grow(v) for k, v in m.items()}
    print(f"{path}: board {kind}, outline {R - L:.3f} x {B - T:.3f} mm ({'rectangle' if is_rect else f'{len(es)} items'}); "
          f"press-fit hole wall (dia {2 * hs[0][3]:.2f}) to the bbox edge L {m['L']:.3f} T {m['T']:.3f} "
          f"R {m['R']:.3f} B {m['B']:.3f} mm (need {CLEAR})")
    if any(g.values()) and not is_rect:
        raise SystemExit("outline is already notched but still has to grow: rebuild the board from the generator")
    nL, nT, nR, nB = L - g["L"], T - g["T"], R + g["R"], B + g["B"]
    ns = notches(kind, nL, nT, nR, nB)
    want = want_outline(nL, nT, nR, nB, ns)
    clr = hole_clear(hs, want)
    for place, X, cx, cy in ns:
        print(f"  notch r {NOTCH_R:.2f} at {place} lid screw world X {X:.3f}: KiCad centre ({cx:.3f}, {cy:.3f})")
    print(f"  closest press-fit hole wall to the outline: {clr[0][0]:.3f} mm ({clr[0][1]} pad at {clr[0][2]:.3f}, {clr[0][3]:.3f})")
    arcs = [it for it in want if it[0] == "arc"]
    if arcs:
        ca = hole_clear(hs, arcs)[0]
        print(f"  closest press-fit hole wall to a notch: {ca[0]:.3f} mm ({ca[1]} pad at {ca[2]:.3f}, {ca[3]:.3f})")
    if clr[0][0] < CLEAR - 1e-6:
        print(f"  FAIL: hole wall closer than {CLEAR} mm to the outline"); return 1
    same = (not any(g.values())) and canon(have_outline(es)) == canon(want) and not snap_top(b, nT, ns, dry=True)
    if check:
        print("  outline as wanted" if same else "  outline differs from the wanted one")
        return 0 if same else 1
    if same:
        print("  outline already as wanted: nothing changed")
        return 0
    hits = copper_in_notches(b, ns, nL, nT, nR, nB)
    if hits:
        print("  STOP: copper other than pour inside a notch:"); [print("   ", h) for h in hits]
        return 2
    for o in other_in_notches(b, ns, nL, nT):
        print(f"  info: non-copper item reaches into a notch (cut off by the router): {o}")
    width = es[0].GetWidth()
    moved = 0
    if any(g.values()):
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
    snapped = snap_top(b, nT, ns)
    extra = build(b, want, width, es)
    if extra:
        for e in extra:
            b.Remove(e)          # collected first, removed once, saved and reloaded below before anything else
        b.Save(path)
        b = pcbnew.LoadBoard(path)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(path)
    print(f"  grown: left {g['L']:.2f}, top {g['T']:.2f}, right {g['R']:.2f}, bottom {g['B']:.2f} mm -> outline "
          f"{nR - nL:.3f} x {nB - nT:.3f} mm, corner ({nL:.3f}, {nT:.3f}); {len(ns)} notches; {moved} zone corners moved, {snapped} snapped to the top edge; "
          f"{len(want)} outline items; pours refilled")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], "--check" in sys.argv[2:]))
