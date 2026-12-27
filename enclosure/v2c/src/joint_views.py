"""The joints sheet of the enclosure drawings: one real top view of the built box (lid, input boards, deck and wires off) that carries every
cutting line, and straight below each cut its section (DRAWING-RULES 46; Dan 2026-12-25: "the section views come from no actual views anywhere"):
  A-A  one M4 joint: screw, ring lug, threaded power terminal, board
  B-B  one M6 joint: screw, copper bar, threaded power terminal, board
  C-C  one standoff: male-female standoff with its own stud, heat-shrink sleeve, board, heat sink boss
Cuts are capped solids; screws and the standoff are not cut. install() draws the sheet when the engine reaches its step sheets; the plugin is never edited."""
import numpy as np
from build123d import Compound, Location, Plane, Solid, Vector
from step_views import MED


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


def joint(dwg, sh, parent, letter, parts, screw, at, half, z, scale, ytop, labels, caption, over=False):
    """one section on the plane y = at[1], straight below `parent` (a top view), and its cutting line there. parts = [(shape, lining angle, gap)];
    labels = [(words, model point, side, height above the section's foot on the page)], each 4 or more above or below its point, so the leader leaves the part at an angle (DRAWING-RULES 108a); over = the
    cutting line's letters stand over the arrow heads, where the place under the line is taken"""
    lo, hi = Vector(at[0] - half[0], at[1] - half[1], z[0]), Vector(at[0] + half[0], at[1] + half[1], z[1])
    box = Solid.make_box(*(hi - lo), Plane(origin=lo)); local = [(solids(s & box), a, g) for s, a, g in parts]
    assert all(q for q, _, _ in local), f"section {letter}: a part is not in the box"
    back = Solid.make_box(hi.X - lo.X, hi.Y - at[1] - 0.01, hi.Z - lo.Z, Plane(origin=(lo.X, at[1] + 0.01, lo.Z))); cut = []      # 0.01 off the axis: the maker models have their seams exactly there
    for q, a, g in local:                                                     # the screw's own room is taken out of the threads it sits in
        h = [s for p in q for s in solids(p & back)]; h = [s for p in h for s in (solids(p - screw) if p.distance_to(screw) < 1e-3 else [p])]
        assert h and all(s.is_valid for s in h), f"section {letter}: a cut part is not a sound solid: {[(round(s.volume, 2), s.is_valid) for s in h]}"
        cut.append((h, a, g))
    sec = dwg.View(Compound([s for h, _, _ in cut for s in h] + [screw]), "front", scale); px, py = parent.P((at[0], at[1], 0))
    sec.place(px, ytop - sec.h / 2); sec.place(2 * px - sec.P((at[0], at[1], z[0]))[0], ytop - sec.h / 2); sec.draw(sh)      # the cut's middle right under its place in the top view
    assert abs(sec.P((at[0], at[1], z[0]))[0] - px) < 0.05, f"section {letter} is not in line with its view"
    for h, a, g in cut:                                                       # section_view refuses a cut that is not a closed solid
        for s in h: hatch(sh, sec, dwg.section_view(s, "front", (at[0], at[1] + 0.02, 0), scale, letter).hatches, a, g)
    w = half[0] * parent.scale + 1
    sh.line((px - w, py), (px + w, py), "cut")
    for q in (px - w, px + w):                                                # looking to y+: arrows point up the page
        sh.line((q, py), (q, py + 5), "dim"); sh.arrow((q, py + 6), (q, py)); sh.txt(q, py + (8 if over else -2.8), letter, h=3.2, bold=True)
    for words, pt, side, yp in labels:
        dwg.leader(sh, sec.P(pt), ((sec.bbox()[2] + 8) if side > 0 else (sec.bbox()[0] - 8), yp + sec.bbox()[1]), words, h=2.2, side=side)
    sh.txt(px, sec.bbox()[1] - 4.5, f"SECTION {letter}-{letter}: {caption}\nSCALE {scale:g}:1", h=2.8, bold=True, va="top")
    assert sec.bbox()[1] - 14.5 > 24, f"section {letter}: no room left above the title strip"
    return sec


def partial(sh, v, y0):
    """draw a top view down to the model height y0 only, with a break line there (a partial view)"""
    from shapely.geometry import LineString, box
    lim = v.P((0, y0, 0))[1]; x0, _, x1, y1 = v.bbox(); keep = box(x0 - 1, lim, x1 + 1, y1 + 1)
    for p in v.vis:
        q = np.array([v.uv2pg(k) for k in p])
        if len(q) < 2 or q[:, 1].max() < lim: continue
        if q[:, 1].min() >= lim: sh.pl(q, "thin"); continue
        g = LineString(q).intersection(keep)
        for l in getattr(g, "geoms", [g]):
            if l.geom_type == "LineString": sh.pl(np.array(l.coords), "thin")
    n = 90; s = np.linspace(0, 1, n); sh.pl(np.column_stack([x0 - 3 + s * (x1 - x0 + 6), lim + 0.7 * np.sin(s * 71) + 0.4 * np.sin(s * 167)]), "vis")      # freehand break line


def draw(dwg, sh, book, inst, no, j6, j4, js, words):
    """book = step_views.Storyboard of the drawing, inst = {item name: [placed shapes]}, no(item name) = BOM number, j6 / j4 / js = thread in use of
    the three joints, words = what the top view leaves out"""
    import storyboard_v2c as SB
    st = next(v for v in book.steps if v["key"] == "bars"); on = [p for p in book.P.values() if book.order[book.at[p.key]] <= book.order[st["no"]]]
    on = [p for p in on if not SB.flexible(p) and not p.nm.startswith("gh-housings")]
    v = dwg.View(Compound([p.shape for p in on]), "top", 1.0); v.place(36 + v.w / 2, 256 - v.h / 2); y0 = -97.0; partial(sh, v, y0)
    sh.txt(dwg.PW / 2, 266, f"THE THREE KINDS OF JOINTS: TOP VIEW AFTER STEP {st['no']}, REAR HALF. NOT SHOWN: {words}", h=3.2, bold=True, va="top")
    boards = [(n, q.solids()) for n in inst if n.startswith("board-") for q in inst[n]]; pcbs = {n: max(q, key=lambda s: s.volume) for n, q in boards}
    term = [s for n, q in boards for s in q if s is not pcbs[n]]
    def board_at(x, y): return next((n, s) for n, s in pcbs.items() for b in [s.bounding_box()] if b.min.X < x < b.max.X and b.min.Y < y < b.max.Y)      # the board a joint stands on
    S6, S4, ST, SL = "screws_ISO4762-M6x14", "screws_ISO4762-M4x6", "standoffs-M3x25-MF", "standoff-sleeves-M3x25"; top = v.P((0, y0, 0))[1] - 9
    scr = near(inst[S4], 106.2, -33.0, 1.5)[0]; c = scr.bounding_box().center(); t = near([Compound(term)], c.X, c.Y, 1.0)[0]; tz = t.bounding_box(); bn, pcb = board_at(c.X, c.Y)
    lug = [s for s in inst["ring-lugs-T5-8"] if abs(s.bounding_box().center().Y - c.Y) < 6][0]; lz = lug.bounding_box()
    joint(dwg, sh, v, "A", [(lug, 45, 0.9), (t, -45, 1.1), (pcb, 45, 0.9)], scr, (c.X, c.Y), (7, 6.0), (2.0, 16), 2.0, top,
          [(f"M4 x 6 SCREW ({no(S4)})", (c.X - 2, c.Y - 2.5, lz.min.Z + 4), -1, 25.5), (f"RING LUG ({no('ring-lugs-T5-8')})", (c.X - 3.4, c.Y, lz.min.Z + 0.5), -1, 21),
           (f"THREADED M4 POWER TERMINAL\nWURTH 74650074R, ON THE BOARD:\n{j4:.1f} OF THREAD IN USE", (c.X - 3.0, c.Y, tz.max.Z - 1.2), -1, 13.5), (f"BOARD ({no(bn)})", (c.X - 6, c.Y, pcb.bounding_box().center().Z), -1, -1.6)], "M4 JOINT")
    scr = near(inst[S6], 200.9, -60.5, 1.5)[0]; c = scr.bounding_box().center(); t = near([Compound(term)], c.X, c.Y, 1.0)[0]
    bar = inst["copper-bar-BATT"][0]; bz = bar.bounding_box(); tz = t.bounding_box(); bn, pcb = board_at(c.X, c.Y)
    joint(dwg, sh, v, "B", [(bar, 45, 1.5), (t, -45, 1.1), (pcb, 45, 0.7)], scr, (c.X, c.Y), (12, 7.0), (2.0, 32), 2.0, top,
          [(f"M6 x 14 SCREW ({no(S6)})", (c.X - 4, c.Y - 3, bz.max.Z + 4), -1, 57), (f"COPPER BAR ({no('copper-bar-BATT')})", (c.X - 9, c.Y, bz.center().Z), -1, 45),
           (f"THREADED M6\nPOWER TERMINAL\nWURTH 7461084,\nPRESS-FIT IN THE\nBOARD: {j6:.1f} OF\nTHREAD IN USE", (c.X - 4.2, c.Y, tz.max.Z - 7), -1, 26), (f"BOARD ({no(bn)})", (c.X - 9, c.Y, pcb.bounding_box().center().Z), -1, 0)], "M6 JOINT")
    so = near(inst[ST], 252.3, -54.86, 1.5)[0]; c = so.bounding_box().center(); q = so.bounding_box(); bn, pcb = board_at(c.X, c.Y); slv = near(inst[SL], c.X, c.Y, 1.5)[0]; sink = inst["heat-sink"][0]; zb = pcb.bounding_box()
    joint(dwg, sh, v, "C", [(slv, 45, 0.5), (pcb, 45, 0.9), (sink, -45, 1.5)], so, (c.X, c.Y), (8.5, 7.0), (-7.0, q.max.Z), 2.0, top,
          [(f"MALE-FEMALE STANDOFF ({no(ST)}),\nONE PIECE WITH ITS STUD", (c.X + 2.4, c.Y - 1, q.max.Z - 3), 1, 75), (f"HEAT-SHRINK SLEEVE ({no(SL)})", (c.X + 3.1, c.Y, zb.max.Z + 10), 1, 50), (f"BOARD ({no(bn)})", (c.X + 6, c.Y, zb.center().Z), 1, 30),
           (f"STUD OF THE STANDOFF: {js:.1f} OF THREAD\nIN THE HEAT SINK BOSS", (c.X + 1.4, c.Y, 1.0), 1, 21), (f"HEAT SINK ({no('heat-sink')}) WITH ITS RAISED BOSS", (c.X + 6, c.Y, -3.0), 1, 3)], "STANDOFF", over=True)


def sleeve_view(dwg, sh, inst, no, at, scale):
    """one long standoff with its heat-shrink sleeve from the side, enlarged, beside the step that fits them; the sleeve is cut away on the right half, so
    it reads as a thin sleeve over the hex and not as a hex part of its own. at = the middle of the view on the page"""
    ST, SL = "standoffs-M3x25-MF", "standoff-sleeves-M3x25"; so = inst[ST][0].solids()[0]; c = so.bounding_box().center(); q = so.bounding_box(); slv = near(inst[SL], c.X, c.Y, 1.5)[0]; b = slv.bounding_box()
    quarter = lambda y: Solid.make_box(9, 9, b.size.Z + 2, Plane(origin=(c.X, y, b.min.Z - 1))); keep, = solids(slv - quarter(c.Y - 9)); wall, = solids(slv & quarter(c.Y + 0.01))
    v = dwg.View(Compound([so, keep]), "front", scale); v.place(*at); k = len(sh.items); v.draw(sh)
    sh.items[k:] = [(*i[:2], MED, *i[3:]) if i[0] == "pl" and i[2] == "vis" else i for i in sh.items[k:]]      # the usual 0.5 line would fill the thin wall
    hatch(sh, v, dwg.section_view(wall, "front", (c.X, c.Y + 0.02, 0), scale, "SLEEVE").hatches, 45, 0.5)
    x = v.bbox()[2] + 7
    for words, pt in ((f"BARE HEX OF THE\nSTANDOFF ({no(ST)})", (c.X + 1.4, c.Y, q.max.Z - 3)), (f"HEAT-SHRINK SLEEVE ({no(SL)}),\nTHIN, OVER THE HEX", (b.max.X, c.Y, b.center().Z)), ("STUD, PART OF THE STANDOFF", (c.X + 1.4, c.Y, q.min.Z + 3))):
        dwg.leader(sh, v.P(pt), (x, v.P(pt)[1] + 6), words, h=2.2, side=1)      # the words 6 above the part, so the leader leaves it at an angle (DRAWING-RULES 108a)
    sh.txt(x + 1, v.P((c.X, c.Y, q.min.Z))[1] + 1, f"ONE STANDOFF WITH ITS SLEEVE ON,\nSLEEVE CUT AWAY ON ONE SIDE, SCALE {scale:g}:1", h=2.6, bold=True, ha="left", va="top")


JOINTS = "joints"
SLEEVE_AT, SLEEVE_SCALE = (226.0, 80.0), 2.0      # page place of the enlarged standoff: the free corner under the step view


def group(no_):
    """the engine's step entry that stands for the joints sheet: it gives the sheet its place and number"""
    return [dict(no=no_, title="JOINTS", subtitle="", base=[], custom=[], hide="rest", key=JOINTS)]


def install(asm, book, inst, no, j6, j4, js, words):
    import dwg
    nxt = asm.add_stage_sheets

    def add_stage_sheets(sheets, items, groups, ctx, info, nsheets, *a, **k):
        assert groups[-1][0].get("key") == JOINTS; first = len(sheets); nxt(sheets, items, groups[:-1], ctx, info, nsheets, *a, **k)
        n = next(v["no"] for v in book.steps if v["key"] == "standoffs"); i = next(i for i, g in enumerate(groups) if any(s["no"] == n for s in g))
        sleeve_view(dwg, sheets[first + i], inst, no, SLEEVE_AT, SLEEVE_SCALE)
        sh = asm.Sheet(); draw(dwg, sh, book, inst, no, j6, j4, js, words)
        asm.frame(sh, dict(info, scale="1:1"), len(sheets) + 1, nsheets); sheets.append(sh)
    asm.add_stage_sheets = add_stage_sheets
