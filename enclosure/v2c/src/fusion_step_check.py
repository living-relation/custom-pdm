"""Fusion's exported assembly STEP against the build's own assembly STEP (read-only; run in the CAD venv, not in Fusion):
    python fusion_step_check.py <fusion export.step> <REL folder> [out.json]
REL holds the build's assembly STEP (*-assembly.step), Parts/ and check/meta.json. compare_tree in fusion_v2c.py checks the open
Fusion design; this checks the FILE Fusion wrote:
  tree    the same (depth, part number, count) in both files; SR Fasteners screws are matched by meta.json "sr_fasteners"
  place   every occurrence's centre of volume in the assembly frame within 0.02 mm (SR screws: 0.6 mm along or across, their head
          and thread shapes differ from the build's plain screw bodies)
  shape   per part number: solids, volume and area within 0.1 %, principal moments of inertia within 0.2 % (SR screws: only listed)
Exit 0 = the same, apart from the screw bodies."""
import sys, os, json, glob, math
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.IFSelect import IFSelect_RetDone
from OCP.TDocStd import TDocStd_Document
from OCP.TCollection import TCollection_ExtendedString
from OCP.XCAFDoc import XCAFDoc_DocumentTool, XCAFDoc_ShapeTool
from OCP.TDF import TDF_Label
from OCP.collections import Sequence_TDF_Label as TDF_LabelSequence
from OCP.TDataStd import TDataStd_Name
from OCP.TopLoc import TopLoc_Location
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_SOLID
from OCP.GProp import GProp_GProps
from OCP.BRepGProp import BRepGProp
from OCP.gp import gp_Pnt
ST = XCAFDoc_ShapeTool


def name(lab):
    a = TDataStd_Name()
    return a.Get().ToExtString() if lab.FindAttribute(TDataStd_Name.GetID_s(), a) else ""


def props(shape):
    v, s = GProp_GProps(), GProp_GProps(); n = 0
    ex = TopExp_Explorer(shape, TopAbs_SOLID)
    while ex.More():
        BRepGProp.VolumeProperties_s(ex.Current(), v); n += 1; ex.Next()
    BRepGProp.SurfaceProperties_s(shape, s)
    pm = v.PrincipalProperties().Moments() if n else (0, 0, 0)
    return dict(solids=n, volume=v.Mass(), area=s.Mass(), com=v.CentreOfMass(), inertia=sorted(pm))


def read(path):
    """[(depth, name, world centre)], {name: props}; a node is a leaf when it has no components"""
    doc = TDocStd_Document(TCollection_ExtendedString("x")); r = STEPCAFControl_Reader(); r.SetNameMode(True)
    if r.ReadFile(os.path.abspath(path)) != IFSelect_RetDone or not r.Transfer(doc): raise SystemExit(f"cannot read {path}")
    tool = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()); free = TDF_LabelSequence(); tool.GetFreeShapes(free)
    if free.Length() != 1: raise SystemExit(f"{path}: {free.Length()} roots, expected 1")
    rows, parts = [], {}

    def walk(lab, d, loc):
        comps = TDF_LabelSequence(); ST.GetComponents_s(lab, comps)
        for i in range(1, comps.Length() + 1):
            c = comps.Value(i); ref = TDF_Label(); ST.GetReferredShape_s(c, ref)
            l2 = loc.Multiplied(ST.GetLocation_s(c)); n = name(ref)
            if ST.IsAssembly_s(ref): rows.append((d, n, None)); walk(ref, d + 1, l2); continue
            if n not in parts: parts[n] = props(ST.GetShape_s(ref))
            elif parts[n].get("lab") not in (None, ref.Tag()): parts[n]["dup"] = True
            parts[n]["lab"] = ref.Tag(); p = parts[n]["com"].Transformed(l2.Transformation()); rows.append((d, n, (p.X(), p.Y(), p.Z())))
    root = free.Value(1); walk(root, 1, TopLoc_Location())
    return name(root), rows, parts


def main():
    exp, rel = sys.argv[1], sys.argv[2]; asm = glob.glob(os.path.join(rel, "*-assembly.step"))
    if len(asm) != 1: raise SystemExit(f"{rel}: {len(asm)} *-assembly.step files, expected 1")
    sr = json.load(open(os.path.join(rel, "check", "meta.json")))["sr_fasteners"]
    ra, A, PA = read(exp); rb, B, PB = read(asm[0]); probs = []
    names = {n for _, n, _ in A}
    print("fusion root", ra, "rows", len(A), "| build root", rb, "rows", len(B))
    print("only in fusion", sorted(names - {n for _, n, _ in B})); print("only in build", sorted({n for _, n, _ in B} - names))
    cnt = lambda R: {k: sum(1 for d, n, _ in R if (d, n) == k) for k in {(d, n) for d, n, _ in R}}
    ca, cb = cnt(A), cnt(B)
    for k in sorted(set(ca) | set(cb)):
        if ca.get(k, 0) != cb.get(k, 0): probs.append(f"tree: depth {k[0]} {k[1]}: build x{cb.get(k, 0)}, Fusion x{ca.get(k, 0)}")
    worst = dict(part=0.0, screw=0.0)
    for k in sorted(set(ca) & set(cb)):
        free = [p for d, n, p in A if (d, n) == k and p]
        for q in [p for d, n, p in B if (d, n) == k and p]:
            if not free: break
            p = min(free, key=lambda p: math.dist(p, q)); free.remove(p); e = math.dist(p, q); kind = "screw" if k[1] in sr else "part"
            worst[kind] = max(worst[kind], e)
            if e > (0.6 if kind == "screw" else 0.02): probs.append(f"place: {k[1]} {e:.3f} mm off near {[round(v, 2) for v in q]}")
    screws = {}
    for n in sorted(set(PA) & set(PB)):
        a, b = PA[n], PB[n]; rel_ = lambda x, y: abs(x - y) / max(abs(y), 1e-9)
        dv, ds = rel_(a["volume"], b["volume"]), rel_(a["area"], b["area"]); di = max(rel_(x, y) for x, y in zip(a["inertia"], b["inertia"]))
        if n in sr: screws[n] = f"volume {a['volume']:.1f} vs {b['volume']:.1f}"; continue
        if a["solids"] != b["solids"] or dv > 0.001 or ds > 0.001 or di > 0.002:
            probs.append(f"shape: {n}: solids {a['solids']}/{b['solids']}, volume {dv * 100:.3f} %, area {ds * 100:.3f} %, inertia {di * 100:.3f} %")
    print("compared shapes", len(set(PA) & set(PB)) - len(screws), "| worst place error mm", {k: round(v, 4) for k, v in worst.items()}); print("screw bodies", screws)
    print("problems", len(probs)); [print("  ", p) for p in probs]
    if len(sys.argv) > 3: json.dump(dict(problems=probs, worst=worst, screws=screws, rows=[len(A), len(B)]), open(sys.argv[3], "w"), indent=1)
    return 1 if probs else 0


if __name__ == "__main__": sys.exit(main())
