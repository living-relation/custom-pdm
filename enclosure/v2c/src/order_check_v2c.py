"""Can the enclosure be put together in the order of storyboard_v2c.py? (2026-12-24: the released lid could not be lowered over the copper
posts and nothing noticed, because every other check looks at the finished box only.) For every step, in order:
  1) every rigid piece is moved along its way in, 1 mm at a time, against everything already fitted. A hit is an overlap of more than
     VOL mm3 beyond what the two parts share when seated (threads, press fits). The lid moves with its connectors on it.
  2) wires bend, so meeting one is not a hit where the step has somebody holding the wires aside (hold); the lid goes on blind (strict),
     so there a wire in the way is a hit too, except in the connector it plugs into.
  3) a driver as wide as the screw head, 120 long (the 13 mm socket for the copper posts), reaches every screw past all that is fitted by then.
  4) on its way down the lid keeps P["lid_gap"] (1.0) to the ground bar, the input deck and the riser carrier (LID_FREE: parts we can shape
     inside the box; the copper posts and the board edges come closer, docs/enclosure-v2c.md 7g).
FAILS (exit 1) on any hit, blocked tool or too small lid gap. Also prints the smallest gap between the lid and the copper on the way down.
Known answers: a build with gnd_relief 0 (= released one-board rev A, 3-board rev F) must FAIL at the lid step, lid against copper-bar-GND, 24 to
9 mm above the seat; a build with deck_x0 / deck_x1 62 / 262 and carrier_trim 0 (= one-board rev B) must FAIL on the lid gap to all three; run them after any change here. Run it on a build, not on run_from_release.py's folder: the SR Fasteners bodies in a
release have modelled threads, which "hit" their nut when they are slid in instead of turned.
usage: $CAD_PY order_check_v2c.py F1 [RUN_DIR] [--steps 9,19]   -> <run>/<VAR>/order_check.json"""
import json, os, sys, time
import numpy as np
from build123d import Location, import_step
from OCP.BRepExtrema import BRepExtrema_DistShapeShape, BRepExtrema_ShapeProximity
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.gp import gp_Trsf, gp_Vec
from OCP.TopLoc import TopLoc_Location
from screwtool_twin import row as screw_row
import step_views as SV, storyboard_v2c as SB

VAR = sys.argv[1]; args = [a for a in sys.argv[2:] if not a.startswith("--")]
only = {int(x) for x in sys.argv[sys.argv.index("--steps") + 1].split(",")} if "--steps" in sys.argv else None
if only: args = [a for a in args if a != sys.argv[sys.argv.index("--steps") + 1]]
OUT = os.path.join(args[0] if args else os.environ["RUN_DIR"], VAR)
LID_FREE = ("copper-bar-GND", "input-deck", "carrier-")   # the lid gap is a limit for these
VOL, STEP, SOCKET = 0.5, 1.0, 16.5                        # mm3; mm; outside diameter of a thin-wall 13 mm socket


def at(m):
    t = gp_Trsf(); t.SetValues(*m[:12]); return Location(TopLoc_Location(t))


def load(out):
    """(meta, {key: Piece}) of a finished run: every instance of every part, wires one by one"""
    meta = json.load(open(os.path.join(out, "meta.json"))); PD = os.path.join(out, "xref", "Parts"); shp = {}
    def shape(pn):
        if pn not in shp: shp[pn] = import_step(os.path.join(PD, pn + ".stp"))
        return shp[pn]
    return meta, SV.placed(meta, shape, lambda n: 0, at)


def shifted(w, v):
    t = gp_Trsf(); t.SetTranslation(gp_Vec(*map(float, v))); return w.Moved(TopLoc_Location(t))


def touches(a, b):
    """do the surface meshes of a and b cross? A shape without a mesh would read as "no", so that stops the run."""
    p = BRepExtrema_ShapeProximity(0.0); assert p.LoadShape1(a) and p.LoadShape2(b), "a part has no surface mesh: the touch test would be blind"
    p.Perform(); return p.IsDone() and p.OverlapSubShapes1().Size() > 0


def common(a, b):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    c = BRepAlgoAPI_Common(a, b)
    if not c.IsDone(): return float("inf")                # never read a failed boolean as clear
    g = GProp_GProps(); BRepGProp.VolumeProperties_s(c.Shape(), g); return abs(g.Mass())


class Parts:
    """the solids of one piece with their boxes: a board is hundreds of small solids, and only the few near a pair matter"""
    def __init__(s, p):
        s.w = [q.wrapped for q in p.shape.solids()]; b = [q.bounding_box() for q in p.shape.solids()]
        s.lo = np.array([tuple(x.min) for x in b]); s.hi = np.array([tuple(x.max) for x in b])
        BRepMesh_IncrementalMesh(p.shape.wrapped, 0.05, False, 0.3, True)          # last: bounding_box() deletes the mesh


def overlap(a, b, v, seated, stop):
    """largest overlap in mm3 (beyond the seated one) of any solid of a, moved by v, with any solid of b; stops at the first over `stop`"""
    near = (a.lo[:, None] + v < b.hi[None]).all(2) & (a.hi[:, None] + v > b.lo[None]).all(2); best = 0.0
    for i, j in zip(*np.nonzero(near)):
        m = shifted(a.w[i], v)
        if not touches(m, b.w[j]): continue
        k = (id(a), i, id(b), j)
        if k not in seated: seated[k] = common(a.w[i], b.w[j]) if (a.lo[i] < b.hi[j]).all() and (a.hi[i] > b.lo[j]).all() else 0.0
        best = max(best, common(m, b.w[j]) - seated[k])
        if best > stop: break
    return best


def points(path):
    out = [np.array(path[0], float)]
    for a, b in zip(path[:-1], path[1:]):
        a, b = np.array(a, float), np.array(b, float); n = max(1, int(np.ceil(np.linalg.norm(b - a) / STEP))); out += [a + (b - a) * i / n for i in range(1, n + 1)]
    return out


def main():
    t0 = time.time(); meta, P = load(OUT); book = SV.Storyboard(P, SB.steps(meta["placements"])); seated = {}
    Q = {k: Parts(p) for k, p in P.items()}
    res = dict(variant=VAR, steps=[], hits=[], blocked_tools=[], aside=[], lid_gap={}); print("pieces", len(P), "steps", len(book.steps), f"{time.time() - t0:.0f} s", flush=True)
    for st in book.steps:
        if only and st["no"] not in only: continue
        earlier = book.before(st)
        if st.get("only"): earlier = [p for p in earlier if st["only"](p)]
        groups = [([p for p in book.before(st) if g[0](p)], g, True) for g in st.get("again", [])] + [([p for p in P.values() if g[0](p)], g, False) for g in st.get("fit", [])]
        held = {p.key: np.array(g[1], float) for ps, g, again in groups if again and len(g) > 3 and g[3] == [] for p in ps}
        n = 0; pend = {p.key for ps, g, again in groups if not again for p in ps}; done = [p for p in earlier]
        for ps, g, again in groups:
            mine = {p.key for p in ps}; vec, way = g[1], (g[3] if len(g) > 3 else None)
            pts = [np.array(vec, float)] if way == [] else points([vec] + (way or []) + [(0, 0, 0)]) if any(vec) or way else [np.zeros(3)]
            pts = [v for v in pts if way == [] or np.abs(v).max() > 1e-9]          # the seated place itself is clearance_v2c.py's job
            rest = [q for q in done if q.key not in mine and q.key not in pend]
            for p in ps:
                if SB.flexible(p): continue
                n += 1; lo = np.min(pts, axis=0) + p.lo if pts else p.lo; hi = np.max(pts, axis=0) + p.hi if pts else p.hi
                for q in rest:
                    if q.key in held: continue                                    # a held group is tried on its own line
                    if (q.lo > hi).any() or (q.hi < lo).any(): continue
                    flex = SB.flexible(q)
                    if flex and p.nm.startswith(("vendor-X", "usbc-")): continue
                    first = worst = None; count = 0; lim = max([VOL] + [x[2] for x in st.get("allow", []) if p.nm.startswith(x[0]) and q.nm.startswith(x[1])])
                    for v in pts:
                        if (q.lo > p.hi + v).any() or (q.hi < p.lo + v).any(): continue
                        c = overlap(Q[p.key], Q[q.key], v, seated, lim)
                        if c > lim:
                            first = first if first is not None else [round(float(x), 2) for x in v]; worst = max(worst or 0, c); count += 1; last = v
                            if flex: break
                    if first is None: continue
                    row = dict(step=st["no"], part=p.key, meets=q.key, first_at=first, last_at=[round(float(x), 2) for x in last], places=count, over_mm3=round(worst, 2))
                    if flex and st.get("hold") and not st.get("strict"): res["aside"].append(row)
                    else: res["hits"].append(row); print("HIT", row, flush=True)
            if st.get("strict") and again:                                        # how close the lid comes to the copper, the deck and the carrier on its way
                for q in rest:
                    if not q.nm.startswith(("copper-",) + LID_FREE): continue
                    best = (9e9, None); lid = next(p for p in ps if p.nm == "lid")
                    for v in pts:
                        if (q.lo > lid.hi + v + 5).any() or (q.hi < lid.lo + v - 5).any(): continue
                        d = BRepExtrema_DistShapeShape(shifted(lid.shape.wrapped, v), q.shape.wrapped); d.Perform(); best = min(best, (round(d.Value(), 3), [round(float(x), 2) for x in v]))
                    d = BRepExtrema_DistShapeShape(lid.shape.wrapped, q.shape.wrapped); d.Perform(); res["lid_gap"][q.key] = dict(way_down=best[0], at=best[1], seated=round(d.Value(), 3))
            if not again: done += ps; pend -= mine
        res["steps"].append(dict(no=st["no"], title=st["title"], moved=n)); print(f"step {st['no']:2d} {st['title'][:60]:60s} moved {n:3d}  {time.time() - t0:.0f} s", flush=True)
    # 3) tools
    fam = {"4762": "SHCS ISO 4762", "7380": "Button ISO 7380-1"}; tools = {}
    for s in meta["screws"]:
        ax = np.array(s["axis"], float); o = np.array(s["at"], float)
        same = [p for p in P.values() if p.nm.startswith("screws_") and not p.nm.startswith("screws_M6_stud") and np.linalg.norm(np.cross(p.c - o, ax)) < 0.2 and abs(np.dot(p.c - o, ax)) < s["L"]]
        assert len(same) == 1, (s, [p.key for p in same]); r = screw_row(fam[s.get("fam", "4762")], s["size"]); tools[same[0].key] = (ax, float(r["dk_max"]))
    for p in P.values():
        if p.nm.startswith("copper-boss"): tools[p.key] = (np.array([0, 0, 1.0]), SOCKET)
    for key, no, q, qno in book.tool_access(tools):
        if only and no not in only: continue
        row = dict(step=no, tool_for=key, blocked_by=q, fitted_in=qno); st = book.steps[book.order[no]]
        if SB.flexible(P[q]) and st.get("hold"): res["aside"].append(row)
        else: res["blocked_tools"].append(row); print("TOOL", row, flush=True)
    json.dump(res, open(os.path.join(OUT, "order_check.json"), "w"), indent=1)
    print("lid to copper, deck, carrier:", json.dumps(res["lid_gap"])); print("wires held aside:", len(res["aside"]), sorted({(r["step"], r.get("meets") or r.get("blocked_by")) for r in res["aside"]}))
    want = meta["P"].get("lid_gap", 1.0); tight = {k: g for k, g in res["lid_gap"].items() if k.startswith(LID_FREE) and g["way_down"] < want - 0.005}
    for k, g in tight.items(): print("LID GAP", k, g, "under", want, flush=True)
    res["lid_gap_under"] = sorted(tight); json.dump(res, open(os.path.join(OUT, "order_check.json"), "w"), indent=1)
    bad = len(res["hits"]) + len(res["blocked_tools"]) + len(tight); print(f"assembly order: {sum(s['moved'] for s in res['steps'])} rigid pieces moved in {len(res['steps'])} steps, {len(tools)} tools; hits {len(res['hits'])}, blocked tools {len(res['blocked_tools'])}; {time.time() - t0:.0f} s"); print("fails:", bad)
    return 1 if bad else 0


if __name__ == "__main__": sys.exit(main())
