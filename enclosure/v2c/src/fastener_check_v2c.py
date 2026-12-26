"""Does every fastener hold something, and is every screw hole whole? Measured on the finished parts (BREPs), not on the build's constants.

Why: the input deck CPDM-ENC-103 went out up to 3-board rev G / one-board rev C with two of its six standoffs standing in an open window, three
holes at or through a window edge, and six M3 screws in plain 4.0 bores with no insert in the parts list (Dan 2026-12-25: "These standoffs screw
into nothing. There's a screw hole though the edge of this mounting plate"). The older checks look for parts that touch too much, never for
parts that touch nothing, so they all passed.

FAILS (exit 1) when
1) a fastener end that must hold has no threaded mate on its axis, or less thread in it than the minimum of MIN_TURNS / MATES;
2) the bearing ring under a screw head, or the end faces a standoff clamps against, are not backed by solid material all the way round
   (all of it on a printed part, 95 % on metal and bought parts);
3) a heat-set insert is not in a bore of its maker's size, depth and wall;
4) a screw or insert hole in a made part is cut open, or has less material round it than its rule in WALL (cross-sections through the hole);
5) a round hole up to dia 12 in a made part has no fastener on it and no purpose in PURPOSE.
usage: $CAD_PY fastener_check_v2c.py F1 [RUN_DIR]  -> <run>/<VAR>/fasteners.json (+ the table in fasteners.md)"""
import csv, json, math, os, re, sys
from build123d import GeomType, Vector, import_brep
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.GeomAbs import GeomAbs_Circle
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
from OCP.TopAbs import TopAbs_EDGE, TopAbs_IN, TopAbs_ON
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

VAR = sys.argv[1]; RUN = sys.argv[2] if len(sys.argv) > 2 else os.environ["RUN_DIR"]
OUT = os.path.join(RUN, VAR); meta = json.load(open(os.path.join(OUT, "meta.json"))); PL = meta["placements"]; PARTS = meta["parts"]
HERE = os.path.dirname(os.path.abspath(__file__))
HEAD = {(r["family"], r["size"]): float(r["dk_max"]) for r in csv.DictReader(open(os.path.join(HERE, "screw_dimensions.csv"))) if re.fullmatch(r"[\d.]+", r["dk_max"] or "")}

# ---- minimums, each with its source ----
# thread cut in our own parts: 1.5 x D (handbuilt-cad tools/cnc_check.py CNC-THREAD-DEPTH, aluminium; used for the copper parts too)
MIN_TURNS = 1.5
# threaded parts with their own figure: part number -> (usable thread length in mm or None = as modelled, least engagement in mm, source)
MATES = {
    "7461084": (9.0, 9.0, "Wurth 7461084 data sheet: M6, 9.0 thread; all of it is used (ADR-2026-12-23-m6-depth)"),
    "74650074R": (2.5, 2.5, "Wurth 74650074R data sheet: Tl 2.5; all of it is used"),
    "CPDM-ENC-106": (None, 6.0, "1.0 x D: stud 6.0 and lug screw 8.0 share the copper post (ADR-2026-12-23-m6-depth)"),
    "RX-M4x8.1": (8.1, 4.0, "ruthex RX-M4x8.1: 8.1 long; least 1.0 x D in brass (ASSUMED)"),
    "RX-M3x5.7": (5.7, 3.0, "ruthex RX-M3x5.7: 5.7 long; least 1.0 x D in brass (ASSUMED)"),
    "24294": (8.0, 3.0, "Keystone 24294: female M3 x 8.0; least 1.0 x D in stainless (ASSUMED)"),
    "005.13.908": (5.0, 3.0, "Ettinger 005.13.908: female M3 x 5.0; least 1.0 x D in stainless (ASSUMED)"),
    "94868A164": (8.0, 2.4, "McMaster 94868A164: threaded through; least 0.8 x D (ASSUMED, rev D)"),
    "94868A178": (6.3, 3.0, "McMaster 94868A178: 6.3 thread at each end; least 1.0 x D in stainless (ASSUMED)"),
}
NO_BORE = {"74650074R"}                                             # the maker's STEP is a solid block: its thread sits on the block's axis
TERMINAL = {(10.0, 10.0): "7461084", (7.0, 7.0): "74650074R"}     # threaded terminals inside the board STEPs, by footprint
# taps in the heat sink that end above the drilled depth: (item prefix of the fastener) -> tap depth from the part's face
TAP = {"screws_ISO4762-M3x8_board": meta["board_boss"]["tap"], "screws_SNSS": meta["board_boss"]["tap"], "standoffs-": meta["board_boss"]["tap"], "standoff-studs": meta["board_boss"]["tap"],
       "screws_ISO7380-M3x6_tie": meta["tie_mounts"]["tap"], "screws_ISO4762-M2.5x12_hub": meta["hub"]["tap"], "screws_ISO4762-M3x12_feet": 4.5}
# heat-set inserts: (bore, least bore depth = length + 1, least wall round the bore), ruthex RX data sheet of 2022-08-15 (d3, L + 1 mm min, W min)
INSERT = {"RX-M4x8.1": (5.6, 9.1, 2.1), "RX-M3x5.7": (4.0, 6.7, 1.6)}; INS_SRC = "ruthex RX data sheet 2022-08-15"
# least material round a hole, edge to edge (mm). metal / G10: handbuilt-cad docs/CNC-MACHINING-RULES.md wall floors (Xometry guide 2025-04-16);
# threads: the same floor, measured from the thread's outside diameter; printed PA12: 1.0 x the hole
# (ASSUMED: no maker of MJF PA12 publishes a hole-to-edge figure); counterbores and pass-throughs in printed parts: 1.5 (min wall, rev C)
WALL = {"metal": 0.762, "G10": 1.52, "printed": 1.5}; PRINT_HOLE = 1.0
# walls below the rule that are known and cannot grow inside the box: (part, role) -> (least accepted, why). Printed on every run.
KNOWN = {("CPDM-ENC-102", "insert bore"): (1.70, "lid screw posts are dia 9: the maker asks 2.1 of wall, there is 1.70. A thicker post meets the board edge (0.50 away, one-board 0.25 at one post); a smaller insert means smaller lid screws and new holes in the heat sink")}
# holes that hold no fastener of this box: (part, diameter) -> what they are for
PURPOSE = {("CPDM-ENC-112", 6.6): "M6 bolt through the foot into the car", ("CPDM-ENC-113", 6.6): "M6 bolt through the foot into the car",
           ("CPDM-ENC-101-F1", 6.6): "M6 bolt of the foot, on through the plate", ("CPDM-ENC-101-F1", 2.5): "4th fan screw hole: the fan's lead clip covers it, so the wall is drilled for the fan in any position"}
FREE_HEAD = {"screws_ISO4762-M6x10": "clamps the car's battery / ground ring lug, which is not part of this box"}


def load(n): return import_brep(os.path.join(OUT, "brep", n.replace(" ", "_") + ".brep"))


class Sol:
    """one solid of an item: its box, its hollow cylinders and a fast inside test"""
    def __init__(s, item, pn, sh):
        s.item, s.pn, s.sh = item, pn, sh; b = sh.bounding_box(); s.lo, s.hi = b.min, b.max; s._cyl = s._cls = None
        s.name = pn if not item.startswith("board-") else TERMINAL.get((round(b.size.X, 1), round(b.size.Y, 1)), "") if b.size.Z > 3 else ""

    def near(s, p, r=0.0): return all(getattr(s.lo, k) - r <= getattr(p, k) <= getattr(s.hi, k) + r for k in "XYZ")

    def inside(s, p):
        if not s.near(p): return False
        if s._cls is None: s._cls = BRepClass3d_SolidClassifier(s.sh.wrapped)
        s._cls.Perform(gp_Pnt(p.X, p.Y, p.Z), 1e-4); return s._cls.State() in (TopAbs_IN, TopAbs_ON)

    @property
    def cyl(s):
        """[(radius, point on the axis, axis, face)] of the hollow round faces"""
        if s._cyl is None:
            s._cyl = []
            for f in s.sh.faces():
                if f.geom_type != GeomType.CYLINDER: continue
                c = BRepAdaptor_Surface(f.wrapped).Cylinder(); g = c.Axis(); p, d = Vector(g.Location()), Vector(g.Direction())
                q = f.position_at(0.5, 0.5); v = q - p; v = v - d * v.dot(d)
                if v.length > 1e-6 and f.normal_at(q).dot(v) < 0: s._cyl.append((c.Radius(), p, d, f))
        return s._cyl


SOL = [Sol(n, p["pn"], q) for n, p in PL.items() for q in load(n).solids()]


def span(f, o, u):
    """(lowest, highest) place of a face along the axis o + t u"""
    t = [(v.center() - o).dot(u) for v in f.vertices()] or [0.0]
    t += [(e.position_at(k) - o).dot(u) for e in f.edges() for k in (0.0, 0.25, 0.5, 0.75)]
    return min(t), max(t)


def coax(o, u, a, b, own, rmax=8.0):
    """[(solid, diameter, from, to)]: hollow cylinders on the axis o + t u of all other solids that meet a..b"""
    out = []; m, h = o + u * ((a + b) / 2), abs(b - a) / 2 + 1
    for s in SOL:
        if s is own or not s.near(m, h): continue
        got = {}
        for r, p, d, f in s.cyl:
            w = p - o
            if r > rmax or abs(abs(d.dot(u)) - 1) > 1e-4 or (w - u * w.dot(u)).length > 0.06: continue
            x, y = span(f, o, u)
            if y > a - 1e-6 and x < b + 1e-6: k = round(2 * r, 2); g = got.setdefault(k, [x, y]); g[0], g[1] = min(g[0], x), max(g[1], y)
        out += [(s, k, *v) for k, v in got.items()]
    return out


def frame(m): return Vector(m[3], m[7], m[11]), Vector(m[2], m[6], m[10])


def ring(o, u, t, r0, r1, own, side, depth=0.04):
    """share of the ring r0..r1 at the place t on the axis that has solid material just behind it (side = -1 below, +1 above) and the parts that give it"""
    x = Vector(1, 0, 0) if abs(u.X) < 0.9 else Vector(0, 1, 0); x = (x - u * x.dot(u)).normalized(); y = u.cross(x); n = hit = 0; who = {}
    c = o + u * (t + side * depth); near = [s for s in SOL if s is not own and s.near(c, r1 + 0.1)]
    for r in (r0, (r0 + r1) / 2, r1):
        for i in range(72):
            p = c + x * (r * math.cos(i * math.pi / 36)) + y * (r * math.sin(i * math.pi / 36)); n += 1
            for s in near:
                if s.inside(p): hit += 1; who[s.pn] = who.get(s.pn, 0) + 1; break
    return hit / n, max(who, key=who.get) if who else None


rows, holes, fails = [], [], []
USED = []                                                            # axes of all fasteners: (point, direction, from, to, name)


def mate(row, o, u, a, b, d, own, what, least=None):
    """find the thread that the male thread a..b (diameter d) goes into and hold it to its minimum"""
    best = None; got = coax(o, u, a, b, own)
    for s in SOL:                                                    # maker terminals drawn without a bore
        if s.item.startswith("board-") and s.name in NO_BORE and s.near(o + u * a, 3.0):
            c = (s.lo + s.hi) * 0.5 - o
            if (c - u * c.dot(u)).length < 0.3: f_ = [(q - o).dot(u) for q in (s.lo, s.hi)]; got.append((s, d, min(f_), max(f_)))
    for s, D, x, y in got:
        made = PARTS[s.pn]["kind"].startswith("made"); name = s.name if s.item.startswith("board-") else s.pn
        if not (0.78 * d <= D <= (0.9 if made else 1.02) * d) or (not made and name not in MATES): continue
        f_ = [(q - o).dot(u) for q in (s.lo, s.hi)]; f0, f1 = min(f_), max(f_)
        if not made: x, y = (f0 if x - f0 < 1.0 else x), (f1 if f1 - y < 1.0 else y)      # a maker's thread length counts from the face, over the entry chamfer
        x0, y0 = max(a, x), min(b, y)
        if y0 - x0 <= 0.05: continue
        if made and name not in MATES:
            lim = MIN_TURNS * d; src = "1.5 x D (CNC-THREAD-DEPTH)"; tap = next((v for k, v in TAP.items() if row["item"].startswith(k)), None) if s.pn.startswith("CPDM-ENC-101") else None
            use = min(y0 - x0, tap) if tap else y0 - x0
        else: L_, lim, src = MATES[name]; use = min(y0 - x0, L_ or 99.0)
        if least: lim, src = least
        if best is None or use > best["engaged"]: best = dict(mate=name, thread=f"M{d:g}", engaged=round(use, 2), least=round(lim, 2), source=src, ok=use >= lim - 0.011)
    if best is None: best = dict(mate=None, thread=f"M{d:g}", engaged=0.0, least=round(MIN_TURNS * d, 2), source="nothing with this thread on its axis", ok=False)
    best["end"] = what; row["ends"].append(best)
    if not best["ok"]: fails.append(f"{row['name']}: {what}: {best['engaged']} mm of thread in {best['mate'] or 'NOTHING'}, {best['least']} wanted ({best['source']})")


def seat(row, o, u, t, r0, r1, own, side, what):
    share, who = ring(o, u, t, r0, r1, own, side)
    if share < 0.5: s2, w2 = ring(o, u, t, r0, r1, own, side, 0.2); share, who = (s2, w2) if w2 and PARTS[w2]["kind"] == "board" else (share, who)   # the board STEPs leave out copper and mask (0.14)
    row["seats"].append(dict(what=what, on=who, share=round(share, 3)))
    if share < (0.999 if who is None or "PA12" in PARTS[who]["material"] else 0.95): fails.append(f"{row['name']}: {what} rests on {who or 'NOTHING'} over {100 * share:.0f} % of its ring")


def clear_r(o, u, t, d, own, side):
    """radius of the hole the shank passes at the bearing plane t (0.55 x d when nothing round is found)"""
    r = [D / 2 for s, D, x, y in coax(o, u, t - 0.5, t + 0.5, own) if D >= 0.9 * d and (x < t - 0.05 if side < 0 else y > t + 0.05)]
    return max([q for q in r if q < d] or [0.55 * d])


for it, p in PL.items():
    fam = None; m_ = re.match(r"screws_ISO(4762|7380)-M([\d.]+)x([\d.]+)", it)
    if not (m_ or it.startswith(("screws_", "standoffs-", "standoff-studs", "heat-set-inserts", "fan-lead-gland"))): continue
    own_all = [s for s in SOL if s.item == it]
    for i, m in enumerate(p["m"]):
        o, u = frame(m); own = min(own_all, key=lambda s: ((s.lo + s.hi) * 0.5 - o).length); at = [round(v, 2) for v in o]
        row = dict(item=it, pn=p["pn"], name=f"{it}#{i} at ({at[0]:g}, {at[1]:g}, {at[2]:g})", at=at, ends=[], seats=[]); rows.append(row)
        lo = min((v.center() - o).dot(u) for v in own.sh.vertices()); hi = max((v.center() - o).dot(u) for v in own.sh.vertices())
        if m_ or it.startswith("screws_SNSS"):
            d, L = (float(m_[2]), float(m_[3])) if m_ else (3.0, 8.0)
            dk = HEAD[("SHCS ISO 4762" if m_[1] == "4762" else "Button ISO 7380-1", f"M{m_[2]}")] if m_ else 4.5
            mate(row, o, u, -L, 0, d, own, "thread"); r0 = clear_r(o, u, 0, d, own, -1)
            if it not in FREE_HEAD: seat(row, o, u, 0, min(r0 + 0.1, dk / 2 - 0.35), dk / 2 - 0.2, own, -1, "head"); USED.append((o, u, -L, 0, it, d))
        elif it.startswith("screws_M6_stud"):
            mid = (lo + hi) / 2; mate(row, o, u, lo, mid, 6.0, own, "lower end"); mate(row, o, u, mid, hi, 6.0, own, "upper end"); USED.append((o, u, lo, hi, it, 6.0))
        elif it.startswith("standoff-studs"):
            s_ = (lo + hi) / 2 - 0.0; mate(row, o, u, lo, s_, 3.0, own, "lower end"); mate(row, o, u, s_, hi, 3.0, own, "upper end"); USED.append((o, u, lo, hi, it, 3.0))
        elif it.startswith("standoffs-"):
            ff = "-FF" in it; af = {"24294": 5.0, "005.13.908": 5.5}.get(p["pn"], 4.5); bot = lo if ff else 0.0
            if not ff: mate(row, o, u, lo, 0.0, 3.0, own, "stud")
            for t, side, what in ((bot, -1, "foot"), (hi, 1, "top")):
                r0 = clear_r(o, u, t, 3.0, own, side); seat(row, o, u, t, min(r0 + 0.1, af / 2 - 0.35), af / 2 - 0.2, own, side, what)
            USED.append((o, u, lo, hi, it, 3.0))
        elif it.startswith("fan-lead-gland"):
            body = [s for s in own_all]; lo = min((v.center() - o).dot(u) for s in body for v in s.sh.vertices())
            mate(row, o, u, lo, lo + 4.85, 6.0, None, "thread", (4.85, "McMaster 8183K5: all of its 4.85 thread (seals a lead, carries no load)")); USED.append((o, u, lo, lo + 4.85, it, 6.0))
        else:                                                        # heat-set insert
            (D0, dep, wall), src = INSERT[p["pn"]], INS_SRC; got = [(s, D, x, y) for s, D, x, y in coax(o, u, lo, hi, own) if abs(D - D0) < 0.06 and PARTS[s.pn]["kind"].startswith("made")]
            USED.append((o, u, lo, hi, it, D0))
            if not got: fails.append(f"{row['name']}: no {D0} bore round it"); row["ends"].append(dict(end="bore", mate=None, thread=f"dia {D0}", engaged=0.0, least=dep, source=src, ok=False)); continue
            s, D, x, y = got[0]; ok = y - x >= dep - 0.02 and x <= lo + 0.6 and y >= hi - 0.6 and min(y, hi) - max(x, lo) >= hi - lo - 0.02
            row["ends"].append(dict(end="bore", mate=s.pn, thread=f"dia {D:g} bore", engaged=round(y - x, 2), least=dep, source=src, ok=ok))
            if not ok: fails.append(f"{row['name']}: bore {y - x:.2f} deep in {s.pn}, insert at {lo:.2f}..{hi:.2f}, bore at {x:.2f}..{y:.2f}")

# ---- the holes of every made part, measured on cross-sections ----
def slice_(s, c, d, r):
    """cross-section of the solid at c, normal d: (share of the hole's own circle that is there, distance from the axis to the nearest other edge)"""
    sec = BRepAlgoAPI_Section(s.sh.wrapped, gp_Pln(gp_Pnt(*c), gp_Dir(*d)), False); sec.Build(); ex = TopExp_Explorer(sec.Shape(), TopAbs_EDGE)
    v = BRepBuilderAPI_MakeVertex(gp_Pnt(*c)).Vertex(); own, near = 0.0, 99.0
    while ex.More():
        e = TopoDS.Edge(ex.Current()); ex.Next(); k = BRepAdaptor_Curve(e)
        if k.GetType() == GeomAbs_Circle and (Vector(k.Circle().Location()) - c).length < 0.03 and abs(k.Circle().Radius() - r) < 0.02: own += abs(k.LastParameter() - k.FirstParameter()) / (2 * math.pi); continue
        near = min(near, BRepExtrema_DistShapeShape(v, e).Value())
    return own, near


for s in SOL:
    pt_ = PARTS[s.pn]
    if not pt_["kind"].startswith("made"): continue
    seen = []; stuff = "printed" if "PA12" in pt_["material"] else "G10" if "G10" in pt_["material"] else "metal"
    for r, pt, d, f in s.cyl:
        if r > 6.0: continue
        a, b = span(f, pt, d)
        k = next((q for q in seen if abs(q[0] - r) < 0.01 and abs(abs(q[2].dot(d)) - 1) < 1e-4 and ((q[1] - pt) - d * (q[1] - pt).dot(d)).length < 0.02), None)
        if k:                                                        # another piece of the same hole: same frame, wider span
            z = [(pt + d * w - k[1]).dot(k[2]) for w in (a, b)]; k[3], k[4] = min(k[3], *z), max(k[4], *z)
        else: seen.append([r, pt, d, a, b])
    for r, pt, d, a, b in seen:
        c = pt + d * ((a + b) / 2); cand = []
        for o, u, x, y, n, dn in USED:
            if abs(abs(u.dot(d)) - 1) > 1e-3 or ((c - o) - u * (c - o).dot(u)).length > 0.06: continue
            m = (c - o).dot(u); lap = min(y, m + (b - a) / 2) - max(x, m - (b - a) / 2)
            if lap > -3.0: cand.append((abs(2 * r - dn) < 0.06 and n.startswith("heat-set"), lap, n, dn, m + max(-(b - a) / 2, x - m), m + min((b - a) / 2, y - m), o, u))
        if cand and max(cand, key=lambda k: k[:2])[1] > 0.3: k = max(cand, key=lambda k: k[:2]); at_ = [k[6] + k[7] * (k[4] + (k[5] - k[4]) * q) for q in (0.12, 0.5, 0.88)]      # only where the fastener is in it
        else: at_ = [pt + d * (a + (b - a) * q) for q in (0.12, 0.5, 0.88)]
        lev = [slice_(s, q, d, r) for q in at_]; own, near = min(q[0] for q in lev), min(q[1] for q in lev); whole = own > 0.98
        if not cand:
            if not whole: continue                                   # a rounded corner or a slot end, no screw on it
            why = PURPOSE.get((s.pn, round(2 * r, 2))); holes.append(dict(part=s.pn, dia=round(2 * r, 2), at=[round(v, 2) for v in c], fastener=None, purpose=why))
            if why is None: fails.append(f"{s.pn}: hole dia {2 * r:g} at ({c.X:.1f}, {c.Y:.1f}, {c.Z:.1f}) holds nothing and has no purpose")
            continue
        who, dn = max(cand, key=lambda k: k[:2])[2:4]; pocket = 2 * r > 1.35 * dn and not who.startswith("heat-set"); left = near - r
        if who.startswith("heat-set") and abs(2 * r - dn) < 0.06: role, lim = "insert bore", next(v[2] for v in INSERT.values() if abs(v[0] - dn) < 0.01)
        elif pocket: role, lim = "counterbore or pass-through", WALL[stuff]
        elif 2 * r < 0.9 * dn: role, lim = "thread", WALL[stuff] + dn / 2 - r
        else: role, lim = "clearance hole", PRINT_HOLE * 2 * r if stuff == "printed" else WALL[stuff]
        ok = (whole and left >= lim - 0.011) or (pocket and not whole)          # a notch a standoff passes through may be open; the seat under a head is checked above
        known = KNOWN.get((s.pn, role))
        if not ok and known and whole and left >= known[0] - 0.011: ok = True
        else: known = None
        holes.append(dict(part=s.pn, dia=round(2 * r, 2), at=[round(v, 2) for v in c], fastener=who, known=known[1] if known else None, role=role, whole=whole, arc=round(own, 3), material=round(left, 2), least=round(lim, 2), ok=ok))
        if not ok: fails.append(f"{s.pn}: {role} dia {2 * r:g} at ({c.X:.2f}, {c.Y:.2f}, {c.Z:.2f}) for {who}: " + ("" if whole else f"cut open ({100 * own:.0f} % of its wall left), ") + f"{left:.2f} mm to the nearest edge, {lim:.2f} wanted")

json.dump(dict(variant=VAR, fasteners=rows, holes=holes, fails=fails), open(os.path.join(OUT, "fasteners.json"), "w"), indent=1)
T = {}
for w in rows:
    for e in w["ends"]:
        k = (w["pn"], w["item"], e["end"], e["mate"], e["thread"], e["engaged"], e["least"], e["source"], e["ok"]); T[k] = T.get(k, 0) + 1
with open(os.path.join(OUT, "fasteners.md"), "w", encoding="utf-8", newline="\n") as fh:
    fh.write("| Fastener | Qty | Where | Goes into | Thread | Engaged (mm) | Least (mm) | Source of the least | |\n|---|---|---|---|---|---|---|---|---|\n")
    for (pn, it, end, mt, th, en, le, src, ok), n in T.items(): fh.write(f"| {pn} | {n} | {it}, {end} | {mt or '**nothing**'} | {th} | {en:g} | {le:g} | {src} | {'ok' if ok else '**FAIL**'} |\n")
print(open(os.path.join(OUT, "fasteners.md"), encoding="utf-8").read())
for h in sorted((h for h in holes if h.get("material") is not None and h["whole"]), key=lambda h: h["material"] - h["least"])[:14]: print("hole", h)
for h in holes:
    if h["fastener"] is None or not h["whole"]: print("open / spare", h)
for (pn, role), (lo_, why) in KNOWN.items():
    n = [h for h in holes if h.get("known") == why]
    if n: print(f"KNOWN {pn} {role}: {len(n)} at {min(h['material'] for h in n):.2f}, rule {n[0]['least']:.2f}: {why}")
for f in fails: print("FAIL", f)
print("fasteners", len(rows), "holes", len(holes), "fails", len(fails))
sys.exit(1 if fails else 0)
