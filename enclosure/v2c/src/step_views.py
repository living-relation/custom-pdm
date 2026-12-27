"""Install-step views for the enclosure drawings, on top of handbuilt-cad's drawing/asm.py (the plugin is never edited).

A storyboard (storyboard_v2c.py) lists the build steps in the order the box really goes together. Each
step names only the pieces it fits, the straight line each one goes in along, and what is left out of the view. This module turns
that into the engine's step views and holds the storyboard to the rules (cad-drawing skill steps 1 and 3, DRAWING-RULES 24, 25):
  - every instance (each screw, each wire) is fitted in exactly one step;
  - a step shows everything fitted before it, in its place; what a view leaves out is printed under its title ("NOT SHOWN: ...");
  - fitted parts are thin lines, the parts of the step are heavy lines with balloons;
  - dotted lines run along the screw / plug axes and stop where a part hides them (the engine draws them centre to centre, through solid);
  - a driver can reach every screw past all that is fitted by then (tool_access).
Boards: board_shape draws each board defeatured (Dan 2026-12-27): a plain plate with its builder holes, the threaded power terminals
and the plug sockets, so nothing looks bolted to a bare board and no small component is drawn."""
import hashlib, os, pickle
import numpy as np
from build123d import Compound, Face, Location, Plane, Solid, Vector
from scipy.spatial import cKDTree

THIN = "thin"          # line style of parts already fitted (0.18; the step's own parts keep 'vis' 0.50)
MED = "med"            # 0.30: the new parts of a `fine` step (ribbons, many wires), where 0.50 runs together
TOL = 0.06             # mm: a drawn line this close to a line of the step's own parts is theirs


WIRE_PAD = 1.4         # mm: holes at least this wide stay on the drawn board (wire pads, mounting and terminal holes); vias and slots go


def plain_board(bare):
    """the bare PCB as a plain plate for the drawings (Dan 2026-12-27: defeature): its real outline and thickness, only the holes a
    builder uses (wire pads, mounting and terminal holes, >= WIRE_PAD wide); no vias, no slots. The real board model is not changed."""
    top = max(bare.faces(), key=lambda f: f.area); n = top.normal_at(top.center())
    box = bare.bounding_box(); t = abs(n.X) * box.size.X + abs(n.Y) * box.size.Y + abs(n.Z) * box.size.Z
    keep = [w for w in top.inner_wires() if min(sorted(tuple(w.bounding_box().size))[1:]) >= WIRE_PAD]
    plate = Solid.extrude(Face(top.outer_wire(), keep), Vector(n) * -t)
    assert plate.is_valid and abs(plate.volume - bare.volume) < 0.05 * bare.volume, "plain board: the plate does not match the bare PCB"
    return plate


def board_shape(step, terminals, sockets=()):
    """plain PCB plate (plain_board of the largest solid) + the power terminals + the sockets that cables plug into, of a board STEP.
    terminals: {(x, y, z size): count}, checked; sockets: size tuples taken when present."""
    sols = step.solids(); bare = max(sols, key=lambda s: s.volume); keep = [plain_board(bare)]
    size = lambda s: tuple(round(v, 1) for v in tuple(s.bounding_box().size))
    for want, n in terminals.items():
        got = [s for s in sols if s is not bare and size(s) == want]
        assert len(got) == n, f"power terminals {want}: {len(got)} in the board STEP, {n} expected"
        keep += got
    keep += [s for s in sols if s is not bare and any(max(abs(a - b) for a, b in zip(size(s), k)) < 0.15 for k in sockets)]
    return Compound(keep)


class Piece:
    """one thing a builder picks up: item name of the build (nm), its index there, BOM item number, placed shape"""
    def __init__(p, key, nm, no, shape):
        p.key, p.nm, p.no, p.shape = key, nm, no, shape
        b = shape.bounding_box(); p.lo, p.hi = np.array(tuple(b.min)), np.array(tuple(b.max)); p.c = (p.lo + p.hi) / 2


def pieces(inst, no, wires=()):
    """{key: Piece} of every placed instance; `wires` = {item name: its STEP with one labelled child per wire} splits a harness"""
    out = {}
    for nm, shapes in inst.items():
        if nm in wires:
            for ch, loc in wires[nm]:
                out[ch.label] = Piece(ch.label, nm, no(nm), ch.moved(loc))
            continue
        for i, s in enumerate(shapes): out[f"{nm}#{i}"] = Piece(f"{nm}#{i}", nm, no(nm), s)
    return out


def placed(meta, shape_of, no, loc):
    """{key: Piece} of a run's meta.json: every instance of every item, the harness wire by wire, the OUT1-4 wires one by one.
    shape_of(part number) -> its shape; no(item name) -> BOM item number; loc(4x4 row-major list) -> Location"""
    inst, wires = {}, {}
    for n, p in meta["placements"].items():
        s = shape_of(p["pn"]); at = [loc(m) for m in p["m"]]
        if n.startswith("harness-"): wires[n] = [(c, at[0]) for c in s.children]; inst[n] = []
        else: inst[n] = [q.moved(a) for a in at for q in (s.solids() if n.startswith("wires-") else [s])]
    return pieces(inst, no, wires)


def _axis_line(p, vec):
    """from the final far end of a fastener (or the seat of a part) to the same point where the part is drawn"""
    v = np.array(vec, float); a = p.c.copy(); k = int(np.argmax(np.abs(v)))
    a[k] = p.lo[k] if v[k] > 0 else p.hi[k]
    return [a, a + v]


class Storyboard:
    """steps = list of dicts (storyboard_v2c.py): no, title, text, base, fit = [(selector, vec, line, path)], again = [the same] (parts fitted
    earlier that this step moves as a group), hide = {words: selector}, only = selector (bench step: shows nothing else) with `where` words,
    clip = ((x0, y0, z0), (x1, y1, z1)) with `clipped` words, view, sheet. selector: Piece -> bool. line: 'axis', None or 3-D polylines."""

    def __init__(s, pcs, steps):
        s.P = pcs; s.steps = steps; done = {}
        for st in steps:
            st["new"] = []
            if "base" in st:
                for p in pcs.values():
                    if st["base"](p): done[p.key] = 0
            for sel, vec, line, *_ in st.get("fit", []):
                got = [p for p in pcs.values() if sel(p)]; assert got, f"step {st['no']}: a group matches no part"
                for p in got:
                    assert p.key not in done, f"{p.key} is fitted twice: steps {done[p.key]} and {st['no']}"
                    done[p.key] = st["no"]; st["new"].append((p, vec, line))
        left = [k for k in pcs if k not in done]; assert not left, f"never fitted: {left}"
        s.at = done; s.order = {0: -1, **{st["no"]: i for i, st in enumerate(steps)}}

    def before(s, st): return [p for p in s.P.values() if s.order[s.at[p.key]] < s.order[st["no"]]]

    def view_of(s, st):
        """(fitted shapes, [(item, shape, vec)] of the step, lines, words) of one step"""
        earlier = s.before(st); again = [(p, v, ln) for sel, v, ln, *_ in st.get("again", []) for p in earlier if sel(p)]
        moved = {p.key for p, _, _ in again}; hidden, words = set(), []
        if st.get("only"):
            hidden = {p.key for p in earlier if not st["only"](p) and p.key not in moved}; words.append(st["where"])
        for w, sel in st.get("hide", {}).items():
            got = {p.key for p in earlier if sel(p) and p.key not in moved}; assert got, f"step {st['no']}: nothing to hide for {w!r}"
            hidden |= got; words.append(w)
        fitted = [p for p in earlier if p.key not in hidden and p.key not in moved]
        assert len(fitted) + len(hidden) + len(moved) == len(earlier), st["no"]
        shapes = [p.shape for p in fitted]
        if st.get("clip"):
            lo, hi = map(np.array, st["clip"]); box = Solid.make_box(*(hi - lo), Plane(origin=tuple(lo))); shapes = []
            for p in fitted:
                if (p.lo >= hi).any() or (p.hi <= lo).any(): continue
                if (p.lo >= lo).all() and (p.hi <= hi).all(): shapes.append(p.shape); continue
                for q in p.shape.solids():
                    b = q.bounding_box(); a, c = np.array(tuple(b.min)), np.array(tuple(b.max))
                    if (a >= hi).any() or (c <= lo).any(): continue
                    r = q if (a >= lo).all() and (c <= hi).all() else q & box
                    if r is not None: shapes += list(r.solids()) if hasattr(r, "solids") else [x for y in r for x in y.solids()]
        lines = []
        for p, v, ln in st["new"] + again:
            if ln == "axis": lines.append(_axis_line(p, v))
        for ln in {id(l): l for _, _, l in st["new"] + again if isinstance(l, list)}.values(): lines += [[np.array(q, float) for q in pl] for pl in ln]
        text = st["text"] + ("" if not words else " (NOT SHOWN: " + ", ".join(words) + ")") + (f" ({st['clipped']})" if st.get("clip") else "")
        st["_book"] = dict(fitted=sorted({p.nm for p in fitted}), hidden=words, new=sorted({p.nm for p, _, _ in st["new"]}), again=sorted({p.nm for p, _, _ in again}))
        st["_in"] = {p.no for p in fitted} | {p.no for p, _, _ in again}; st["_out"] = {p.no for p in earlier} - st["_in"] - {p.no for p, _, _ in st["new"]}
        return shapes, [(p.no, p.shape, tuple(v)) for p, v, _ in st["new"]], [(p.no, p.shape, tuple(v)) for p, v, _ in again], lines, text

    def engine_steps(s):
        """the engine's stage_sheets: one inner list per sheet"""
        sheets = {}
        for st in s.steps:
            fitted, new, again, lines, text = s.view_of(st)
            # drawn where they end up (lift 0): wires of a harness, one row fitted bit by bit, and more copies of a row an earlier step began. The engine's lists hold
            # whole rows, so for it they are parts in place (`base`), not a row pulled apart (DRAWING-RULES 25a); they keep their heavy lines and their number
            seen = {p.no for p in s.before(st)}; laid = {p.no for p, v, _ in st["new"] if not any(v) and (p.nm.startswith("harness-") or p.no in seen)}
            put = [q for q in new if q[0] in laid and not any(q[2])]; new = [q for q in new if not (q[0] in laid and not any(q[2]))]
            again = again + put; st["_in"] |= laid
            # a wire set is ONE parts-list row (qty 1): its wires lifted together go to the engine as one piece, so its count of copies fitted matches the row
            sets = {p.no for p, _, _ in st["new"] if p.nm.startswith("wires-")}; one = {}
            for q in new:
                if q[0] in sets: one.setdefault((q[0], q[2]), []).append(q[1])
            new = [q for q in new if q[0] not in sets] + [(i, sh[0] if len(sh) == 1 else Compound(sh), v) for (i, v), sh in one.items()]
            e = dict(no=st["no"], title=st["title"], subtitle=text, base=sorted(st["_in"]), balloon_base=[], custom=new, fitted=fitted, again=again, lines=lines)
            if st.get("only"): e["hide"] = "rest"                              # the engine's own step check (DRAWING-RULES 31a) works on item numbers; view_of has checked every piece
            elif st["_out"]: e["hide"] = sorted(st["_out"])
            if st.get("fine"): e["fine"] = True
            if st.get("tips"): e["tips"] = [(next(p.no for p, _, _ in st["new"] if sel(p)), band) for sel, band in st["tips"]]
            if st.get("balloon"): e["balloon_base"] = sorted({p.no for p in s.before(st) if st["balloon"](p) and any(g[0](p) for g in st["again"])})
            if laid: e["balloon_base"] = sorted({*e["balloon_base"], *laid})
            if st.get("view"): e["view"] = st["view"]
            sheets.setdefault(st["sheet"], []).append(e)
        return [sheets[k] for k in sorted(sheets)]

    def tool_access(s, tools, reach=120.0):
        """[(screw key, step, blocking part, its step)]: the tool path (a cylinder `reach` long, off the head along the screw) against every
        part in place when that screw goes in. tools: {key: (axis from tip to head, tool diameter)}"""
        from OCP.BRepExtrema import BRepExtrema_DistShapeShape as D
        bad = []
        for key, (ax, dia) in tools.items():
            p = s.P[key]; st = s.steps[s.order[s.at[key]]]; k = int(np.argmax(np.abs(ax))); o = p.c.copy(); o[k] = p.hi[k] if ax[k] > 0 else p.lo[k]
            cyl = Solid.make_cylinder(dia / 2, reach, Plane(origin=tuple(o + ax * 0.05), z_dir=tuple(ax))); b = cyl.bounding_box()
            lo, hi = np.array(tuple(b.min)), np.array(tuple(b.max)); place = {}
            for i, g in enumerate(st.get("fit", [])):
                for q in s.P.values():
                    if g[0](q): place[q.key] = i                          # order inside the step: the groups of `fit`, first to last
            for q in s.P.values():
                a, b_ = s.order[s.at[q.key]], s.order[s.at[key]]
                if q is p or a > b_ or (a == b_ and place[q.key] > place[key]) or (a < b_ and st.get("only") and not st["only"](q)): continue
                if (q.lo > hi).any() or (q.hi < lo).any(): continue
                d = D(cyl.wrapped, q.shape.wrapped); d.Perform()
                if d.Value() < 1e-3: bad.append((key, s.at[key], q.key, s.at[q.key]))
        return bad


def _runs(poly, tree, step=0.4):
    """split a projected polyline into [(is the step's own, points)]"""
    pts = [poly[0]]
    for a, b in zip(poly[:-1], poly[1:]):
        n = max(1, int(np.ceil(np.linalg.norm(b - a) / step))); pts += [a + (b - a) * t for t in np.linspace(0, 1, n + 1)[1:]]
    pts = np.array(pts)
    if len(pts) < 2: return []
    own = tree.query((pts[:-1] + pts[1:]) / 2)[0] < TOL if tree is not None else np.zeros(len(pts) - 1, bool)
    out, i = [], 0
    for j in range(1, len(own) + 1):
        if j == len(own) or own[j] != own[i]: out.append((bool(own[i]), pts[i:j + 1])); i = j
    return out


def _tips(st, moving):
    """what the balloons may point at. A step with `tips` = [(selector, (from, to))], mm from the top of the part, shows several parts that go in as one
    unit: their balloons all point at the same unit, the one nearest the viewer, each only at its own bare stretch. Every other part: all of it"""
    if not st.get("tips"): return moving
    import dwg
    cam = np.array(dwg.VIEWDIR["iso"][0], float); mid = lambda s: np.array(tuple(s.bounding_box().center())); own = {n for n, _ in st["tips"]}
    at = max((mid(m) for n, m in moving if n == st["tips"][0][0]), key=lambda c: c @ cam); out = [q for q in moving if q[0] not in own]
    for n, (lo, hi) in st["tips"]:
        m = min((s for k, s in moving if k == n), key=lambda s: np.hypot(*(mid(s) - at)[:2])); b = m.bounding_box(); assert np.hypot(*(mid(m) - at)[:2]) < 0.1, "tips: the parts are not one unit"
        out.append((n, m & Solid.make_box(b.size.X + 2, b.size.Y + 2, hi - lo, Plane(origin=(b.min.X - 1, b.min.Y - 1, b.max.Z + lo)))))
    return out


def install(asm, cache=None):
    """teach this process's asm module the two things the step sheets need: `fitted` parts (thin lines) and dotted lines that
    stop at a solid. Only inside add_stage_sheets; every other view of the engine is untouched. cache = folder for finished views."""
    if cache: os.makedirs(cache, exist_ok=True)
    Base, shapes0, sheets0, cur = asm.View, asm.exploded_shapes, asm.add_stage_sheets, {}
    import dwg
    dwg.STY.setdefault(MED, (0.30, None)); dwg.DXF_LAYER.setdefault(MED, ("VISIBLE", "CONTINUOUS", 7))
    (x, y, z), up = dwg.VIEWDIR["iso"]; dwg.VIEWDIR["under"] = ((x, y, -z), up)      # the engine's trimetric, seen from below

    class StepView(Base):
        def __init__(s, shape, view, scale, **k):
            own = [m for _, m in cur["moving"]]; f = cur["file"]; s.fine = cur["fine"]      # kept per view: the engine makes every view of a sheet before it draws the first
            if f and os.path.exists(f):
                d = pickle.load(open(f, "rb")); super().__init__(None, view, scale, polys=(d["vis"], [], d["basis"], d["tan"])); s.parts, s.dots, s.stats = d["parts"], d["dots"], d.get("stats", {}); return
            super().__init__(shape, view, scale, **k)
            vis, hid, _, tan = asm.project(Compound(own), view, True, 0.01 / max(scale, 0.2), return_tangent=True)
            pts = [q for p in vis + hid + tan for q in (np.linspace(a, b, max(2, int(np.linalg.norm(b - a) / 0.05) + 1)) for a, b in zip(p[:-1], p[1:]))]
            tree = cKDTree(np.vstack(pts)) if pts else None
            s.parts = [r for p in s.vis for r in _runs(np.asarray(p), tree)]
            occ = asm.Occluder(cur["drawn"]); s.dots = []
            for pl in cur["lines"]:
                q = np.vstack([np.linspace(a, b, max(2, int(np.linalg.norm(np.subtract(b, a)) / 0.5) + 1)) for a, b in zip(pl[:-1], pl[1:])])
                see = [not occ.hidden(x, s.c) for x in q]; i = None
                for j, v in enumerate(see + [False]):
                    if v and i is None: i = j
                    if not v and i is not None:
                        if j - i > 3: s.dots.append(np.array([s.uv(x) for x in q[i:j]]))
                        i = None
            if f: pickle.dump(dict(vis=s.vis, tan=s.tan, basis=(s.c, s.r, s.u), parts=s.parts, dots=s.dots, stats=s.stats), open(f, "wb"))

        def draw(s, sh, *a, **k):
            if s.stats.get("covered_unchecked"): sh.covered_unchecked.append(dict(view=str(s.view), **s.stats["covered_unchecked"]))      # the engine's own report of lines it could not check
            for mine, p in sorted(s.parts, key=lambda q: q[0]): sh.pl([s.uv2pg(q) for q in p], (MED if s.fine else "vis") if mine else THIN)
            for p in s.tan: sh.pl([s.uv2pg(q) for q in p], "tan")
            for p in s.dots: sh.pl([s.uv2pg(q) for q in p], "expl")

    def exploded_shapes(items, st, ctx=()):
        shs, moving, _ = shapes0(items, dict(st, base=[]), ctx)                 # the fitted parts are drawn from `fitted`, piece by piece
        _, group, _ = shapes0(items, dict(custom=st.get("again", [])), ())
        shs = st.get("fitted", []) + [m for _, m in group] + shs
        key = hashlib.sha256(repr((st["no"], st.get("view"), [(i, v) for i, _, v in st["custom"] + st.get("again", [])], [[tuple(map(float, q)) for q in l] for l in st["lines"]],
                                   [tuple(round(x, 3) for x in (*s.bounding_box().min, *s.bounding_box().max, s.volume, len(s.faces()))) for s in shs])).encode()).hexdigest()[:20]
        cur.update(fine=bool(st.get("fine")), moving=moving + group, lines=st["lines"], drawn=shs, file=os.path.join(cache, f"step-{st['no']}-{key}.pkl") if cache else None)
        return shs, _tips(st, moving) + [g for g in group if g[0] in st.get("balloon_base", ())], []                       # no centre-to-centre lines: StepView draws the checked ones

    def smooth(groups):
        """the engine draws the threads of a step's new parts plain (DRAWING-RULES 16b); it does not know `fitted` and `again`, so they get the same here"""
        import threads, time; t0 = time.time()
        flat = [s for g in groups for st in g for s in st.get("fitted", []) + [q[1] for q in st.get("again", [])]]
        got = iter(threads.swapped(dict(context=flat))[0]["context"] if flat else [])
        out = [[dict(st, **({"fitted": [next(got) for _ in st["fitted"]]} if "fitted" in st else {}), **({"again": [(q[0], next(got), *q[2:]) for q in st["again"]]} if "again" in st else {})) for st in g] for g in groups]
        assert next(got, None) is None; print(f"fitted parts: {len(flat)} shapes, threads drawn plain, {time.time() - t0:.0f} s", flush=True); return out

    def add_stage_sheets(sheets, items, groups, *a, **k):
        asm.View, asm.exploded_shapes = StepView, exploded_shapes
        try: return sheets0(sheets, items, smooth(groups), *a, **k)
        finally: asm.View, asm.exploded_shapes = Base, shapes0
    asm.add_stage_sheets = add_stage_sheets
    return StepView, exploded_shapes
