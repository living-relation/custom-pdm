"""run the drawing template's own step / row / leader-free checks on a spec without drawing it"""
import os, sys, json, runpy, collections
D = os.environ["HANDBUILT_CAD"] + "/drawing"; sys.path[:0] = [D, os.environ["HANDBUILT_CAD"] + "/tools", os.environ["HANDBUILT_CAD"]]
import asm, explode as EX, steps as ST, bomcheck as BC, fasteners as FA
def chk(spec, *a, **k):
    it = spec["items"]; v = EX.views(spec); pr = EX.check(it, v) + EX.need_view(it, v)
    n = {i["item"]: i["pn"] + " | " + i["desc"][:50] for i in it}
    print("rows", len(it)); BC.check(spec["pn"], it)
    for p in pr: print("EXPLODE", p["view"], p["item"], n.get(p["item"]), {k: x for k, x in p.items() if k not in ("view", "item")})
    for p in ST.check(spec["stage_sheets"])[1]: print("STEP", p["step"], p["problem"], [n[i] for i in p["items"]])
    rs = collections.defaultdict(list)
    for st in (s for g in spec["stage_sheets"] for s in g):
        c = collections.Counter([q[0] for q in st.get("custom", [])] + [q[0] for q in st.get("again", []) if q[0] in st.get("balloon_base", [])])
        for i, q in c.items(): rs[i].append((st["no"], q))
    for i, l in sorted(rs.items()):
        if len(l) > 1: print("ROWSTEPS", i, n[i], next(x.get("qty") for x in it if x["item"] == i), l)
    print("TREE", EX.bom_rows(it, spec.get("file")))
    sys.stdout.flush(); os._exit(0)
asm.make_assembly = chk
sys.argv = sys.argv[1:]; sys.path.insert(0, os.path.dirname(sys.argv[0])); runpy.run_path(sys.argv[0], run_name="__main__")
