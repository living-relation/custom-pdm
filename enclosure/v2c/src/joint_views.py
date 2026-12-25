"""Detail views of the enclosure drawings, drawn from the placed model parts on the free half of the BOM sheet:
  A-A  one M6 joint: screw, copper bar, threaded power terminal, board
  B-B  one M4 joint: screw, ring lug, threaded power terminal, board
       (why: a lug that looks bolted to the bare board, Dan 2026-12-25)
  the ground bar from above with the lid's screw posts passing its notches (why the notches are there)
Each section sits straight below the small top view that carries its cutting line (DRAWING-RULES 46). Cuts are capped solids; screws are
not cut. install() adds the views when handbuilt-cad draws its step sheets; the plugin is never edited."""
import numpy as np
from build123d import Compound, Location, Plane, Solid, Vector


def solids(r):
    """the solids of a boolean result: a shape, a list of shapes or nothing"""
    return [] if r is None else list(r.solids()) if hasattr(r, "solids") else [s for q in r for s in q.solids()]


def near(shapes, x, y, r):
    """the solids of these placed shapes whose middle is within r of (x, y)"""
    out = [s for q in shapes for s in q.solids() if np.hypot(s.bounding_box().center().X - x, s.bounding_box().center().Y - y) < r]
    assert out, f"no part near {x}, {y}"
    return out


def hatch(sh, view, loops, angle, gap):
    """section lining at its own angle for each part, so touching parts stay apart to the eye"""
    from shapely import affinity
    from shapely.geometry import LineString, Polygon
    for lp in loops:
        pg = Polygon([view.uv2pg(q) for q in lp[0]], [[view.uv2pg(q) for q in h] for h in lp[1:]]).buffer(0)
        x0, y0, x1, y1 = pg.bounds; c = ((x0 + x1) / 2, (y0 + y1) / 2); R = np.hypot(x1 - x0, y1 - y0)
        for o in np.arange(-R, R, gap):
            g = affinity.rotate(LineString([(c[0] - R, c[1] + o), (c[0] + R, c[1] + o)]), angle, origin=c).intersection(pg)
            for l in getattr(g, "geoms", [g]):
                if l.geom_type == "LineString" and l.length > 0.2: sh.pl(np.array(l.coords), "thin")


def joint(dwg, sh, letter, parts, screw, at, half, z, scale, x, ytop, labels, caption):
    """one joint: top view with its cutting line, the section below it. parts = [(shape, lining angle, gap)], cut on the plane y = at[1];
    labels = [(words, model point, side, page height)]"""
    lo, hi = Vector(at[0] - half[0], at[1] - half[1], z[0]), Vector(at[0] + half[0], at[1] + half[1], z[1])
    box = Solid.make_box(*(hi - lo), Plane(origin=lo)); local = [(solids(s & box), a, g) for s, a, g in parts]
    local = [(q, a, g) for q, a, g in local if q]; assert len(local) == len(parts), f"section {letter}: a part is not in the box"
    top = dwg.View(Compound([s for q, _, _ in local for s in q] + [screw]), "top", scale)
    top.place(x, ytop - top.h / 2); top.draw(sh)
    back = Solid.make_box(hi.X - lo.X, hi.Y - at[1] - 0.01, hi.Z - lo.Z, Plane(origin=(lo.X, at[1] + 0.01, lo.Z))); cut = []      # 0.01 off the axis: the maker models have their seams exactly there
    for q, a, g in local:                                                     # the screw's own room is taken out of the threads it sits in
        h = [s for p in q for s in solids(p & back)]; h = [s for p in h for s in (solids(p - screw) if p.distance_to(screw) < 1e-3 else [p])]
        assert h and all(s.is_valid for s in h), f"section {letter}: a cut part is not a sound solid: {[(round(s.volume, 2), s.is_valid) for s in h]}"
        cut.append((h, a, g))
    sec = dwg.View(Compound([s for h, _, _ in cut for s in h] + [screw]), "front", scale)
    sec.place(x, top.bbox()[1] - 9 - sec.h / 2); sec.draw(sh)
    for h, a, g in cut:                                                       # section_view refuses a cut that is not a closed solid
        for s in h: hatch(sh, sec, dwg.section_view(s, "front", (at[0], at[1] + 0.02, 0), scale, letter).hatches, a, g)
    y = top.P((at[0], at[1], 0))[1]; x0, _, x1, _ = top.bbox()
    sh.line((x0 - 5, y), (x1 + 5, y), "cut")
    for q in (x0 - 5, x1 + 5):                                                # looking to y+: arrows point up the page
        sh.line((q, y), (q, y + 5), "dim"); sh.arrow((q, y + 6), (q, y)); sh.txt(q, y - 2.6, letter, h=3.0, bold=True)
    for words, pt, side, yp in labels:
        dwg.leader(sh, sec.P(pt), ((sec.bbox()[2] + 9) if side > 0 else (sec.bbox()[0] - 9), yp + sec.bbox()[1]), words, h=2.2, side=side)
    sh.txt(x, sec.bbox()[1] - 3, f"SECTION {letter}-{letter}: {caption}   SCALE {scale:g}:1", h=2.6, bold=True, va="top")
    assert sec.bbox()[1] - 7 > 24, f"section {letter}: no room left above the title strip"
    return top, sec


def draw(dwg, sh, inst, no, j6, j4):
    """inst = {item name: [placed shapes]} of the drawing script, no(item name) = BOM number, j6 / j4 = thread in use of the two joints"""
    boards = [(n, q.solids()) for n in inst if n.startswith("board-") for q in inst[n]]; pcbs = {n: max(q, key=lambda s: s.volume) for n, q in boards}
    term = [s for n, q in boards for s in q if s is not pcbs[n]]
    def board_at(x, y): return next((n, s) for n, s in pcbs.items() for b in [s.bounding_box()] if b.min.X < x < b.max.X and b.min.Y < y < b.max.Y)      # the board a joint stands on
    S6, S4 = "screws_ISO4762-M6x14", "screws_ISO4762-M4x6"
    top = min([138.0] + [t[1] - 4 for t in sh.tables])                        # 4 under the parts list, however long it is; the engine's layout check does not look at views over a table
    sa = 2.0 if top > 131 else 1.5                                            # the M6 joint: 100 high at 2:1, 79 at 1.5:1; both are the engine's standard scales
    x, y = 200.9, -60.5; scr = near(inst[S6], x, y, 1.5)[0]; c = scr.bounding_box().center(); t = near([Compound(term)], c.X, c.Y, 1.0)[0]
    bar = inst["copper-bar-BATT"][0]; bz = bar.bounding_box(); tz = t.bounding_box(); bn, pcb = board_at(c.X, c.Y)
    joint(dwg, sh, "A", [(bar, 45, 1.5), (t, -45, 1.1), (pcb, 45, 0.7)], scr, (c.X, c.Y), (14, 7.0), (2.0, 32), sa, 112, top,
          [(f"M6 x 14 SCREW ({no(S6)})", (c.X - 4, c.Y - 3, bz.max.Z + 4), -1, 27 * sa), (f"COPPER BAR BATT+ ({no('copper-bar-BATT')})", (c.X - 9, c.Y, bz.center().Z), -1, 21.5 * sa),
           (f"THREADED M6 POWER TERMINAL\nWURTH 7461084, PRESS-FIT IN\nTHE BOARD: {j6:.1f} OF THREAD IN USE", (c.X - 4.2, c.Y, tz.max.Z - 7), -1, 13 * sa), (f"BOARD ({no(bn)})", (max(c.X - 12, pcb.bounding_box().min.X + 1), c.Y, pcb.bounding_box().center().Z), -1, 4 * sa)], "M6 JOINT")
    scr = near(inst[S4], 106.2, -33.0, 1.5)[0]; c = scr.bounding_box().center(); t = near([Compound(term)], c.X, c.Y, 1.0)[0]; tz = t.bounding_box(); bn, pcb = board_at(c.X, c.Y)
    lug = [s for s in inst["ring-lugs-T5-8"] if abs(s.bounding_box().center().Y - c.Y) < 6][0]; lz = lug.bounding_box()
    joint(dwg, sh, "B", [(lug, 45, 0.9), (t, -45, 1.1), (pcb, 45, 0.9)], scr, (c.X, c.Y), (9, 6.0), (2.0, 16), 3.0, 187, top,
          [(f"M4 x 6 SCREW ({no(S4)})", (c.X + 2, c.Y - 2.5, lz.min.Z + 4), 1, 36), (f"RING LUG ({no('ring-lugs-T5-8')})", (c.X + 3.4, c.Y, lz.min.Z + 0.5), 1, 26),
           (f"THREADED M4 POWER TERMINAL\nWURTH 74650074R, ON THE BOARD:\n{j4:.1f} OF THREAD IN USE", (c.X + 3.0, c.Y, tz.max.Z - 1.2), 1, 15), (f"BOARD ({no(bn)})", (min(c.X + 8, pcb.bounding_box().max.X - 1), c.Y, pcb.bounding_box().center().Z), 1, 4)], "M4 JOINT")


def lid_at_bar(dwg, sh, inst, no, x, y, up=16.0, shift=1.4):
    """the ground bar from above (1:2) and one notch (2:1) with the lid's screw post at the bar's height while the lid comes down: `up`
    above its seat, `shift` to the fan side. (x, y) = lower left corner of the pair"""
    bar = inst["copper-bar-GND"][0]; b = bar.bounding_box(); zm = b.center().Z; edge = b.max.Y
    lid = inst["lid"][0].moved(Location((shift, 0, up))); posts = []
    slab = Solid.make_box(b.size.X, b.size.Y + 12, 0.02, Plane(origin=(b.min.X, b.min.Y - 1, zm)))
    for s in solids(lid & slab):
        for f in s.faces():
            c = f.center()
            if abs(f.normal_at().Z) > 0.99 and c.Z > zm + 0.01: posts += [np.array([tuple(w.position_at(k)) for k in np.linspace(0, 1, 1441)]) for w in [f.outer_wire(), *f.inner_wires()]]
    assert posts, "the lid's posts are not at the bar's height"
    v = dwg.View(bar, "top", 0.5); v.place(x + v.w / 2, y + 14); v.draw(sh)
    notch = sorted({round(e.arc_center.X, 1) for e in bar.edges() if e.geom_type.name == "CIRCLE" and abs(e.radius - 5.5) < 0.01 and e.arc_center.Y > b.center().Y})
    assert len(notch) == 8, notch          # two arc centres per notch, 1.4 apart
    cx = (notch[2] + notch[3]) / 2; w, d = 22, 8.0
    piece = solids(bar & Solid.make_box(w, d, b.size.Z, Plane(origin=(cx - w / 2, edge - d, b.min.Z))))
    n = dwg.View(Compound(piece), "top", 2.0); n.place(x + v.w + 14 + n.w / 2, y + 14); n.draw(sh)
    for q in posts:                                                           # the lid: only the post at this notch, up to 4 past the bar
        k = (abs(q[:, 0] - cx) < w / 2) & (q[:, 1] < edge + 4); q = q[k]
        if len(q) > 3:
            for run in np.split(q, np.where(np.linalg.norm(np.diff(q, axis=0), axis=1) > 0.5)[0] + 1):
                if len(run) > 3: sh.pl([n.P(p) for p in run], "ctr")
    at = v.P((cx, edge, zm)); sh.circle(at, 5.5, "detail"); sh.txt(at[0] + 7.5, at[1] + 3.5, "C", h=3.0, bold=True)
    sh.pl([n.P((cx - 5.6, edge, zm)), n.P((cx + 5.6, edge, zm))], "hid")
    dwg.leader(sh, n.P((cx - 4.8, edge, zm)), (n.bbox()[0] + 6, n.bbox()[3] + 7), "EDGE WITHOUT THE NOTCH", h=2.2, side=-1)
    dwg.leader(sh, n.P((cx + 4.3, edge + 2.4, zm)), (n.cx + 13, n.bbox()[3] + 10), "LID SCREW POST", h=2.2, side=1)
    y0 = min(v.bbox()[1], n.bbox()[1]) - 3
    sh.txt(v.cx, y0, f"GROUND BAR ({no('copper-bar-GND')}) FROM ABOVE   SCALE 1:2", h=2.6, bold=True, va="top")
    sh.txt(n.cx, y0, "DETAIL C   SCALE 2:1", h=2.6, bold=True, va="top")
    sh.txt(x + (v.w + 14 + n.w) / 2, y0 - 6, "FOUR NOTCHES 12.4 x 3.0 IN THE BAR LET THE LID'S SCREW POSTS PASS WHEN THE LID GOES ON (1.0 GAP)", h=2.2, va="top")


def install(asm, inst, no, j6, j4):
    import dwg
    nxt = asm.add_stage_sheets

    def add_stage_sheets(sheets, *a, **k):
        sh = sheets[1]; draw(dwg, sh, inst, no, j6, j4)
        lid_at_bar(dwg, sh, inst, no, 238, 36 if min(t[1] for t in sh.tables) > 130 else 219)      # a long parts list pushes the joint views down: this pair then goes in the free corner above the size views
        return nxt(sheets, *a, **k)
    asm.add_stage_sheets = add_stage_sheets
