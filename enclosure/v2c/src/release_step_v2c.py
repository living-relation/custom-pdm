"""The release STEP of an enclosure: one AP242 assembly STEP + Parts/<PN>.stp (handbuilt-cad CAD-RULES 21 / 23), from Fusion's export.

    $CAD_PY release_step_v2c.py <fusion export.step> <REL folder> <out folder>        (WSL, handbuilt-cad CAD venv)

Fusion's scripted export is one AP214 file with every body in it, so it is converted (publish-to-models skill, step 4):
  tree and placements   from Fusion's export
  part files            the build's own checked part files (REL/Parts, bought parts = the maker's CAD), saved again as AP242
  SR Fasteners screws   the bodies in Fusion's export (CAD-RULES 22), one file per SR part number. They are files, not bodies inside the
                        assembly STEP: release_structure.py does not know SR's part numbers and reports inside bodies as embedded parts
handbuilt-cad tools/step_release.py sets the AP242 schema; its own assembly writer is not used (no placements, repeats or
subassemblies). OCC's multi-file writer keeps a nested assembly inline, so the subassembly stands in the top file as one product and
gets its own file, whose references are its sibling part files (same way as build_v2c.py).
Afterwards: fusion_step_check.py <out>/<assembly>.step <REL> proves the result against the build."""
import sys, os, re, glob, json, shutil, tempfile
sys.path.insert(0, os.path.join(os.environ.get("CAD_HOME", os.path.expanduser("~/projects/handbuilt-cad")), "tools"))
import step_release
from OCP.BRep import BRep_Builder
from OCP.TopoDS import TopoDS_Compound
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_AsIs
from OCP.STEPCAFControl import STEPCAFControl_Reader, STEPCAFControl_Writer
from OCP.TCollection import TCollection_ExtendedString as XS
from OCP.TDataStd import TDataStd_Name
from OCP.TDF import TDF_Label
from OCP.TDocStd import TDocStd_Document
from OCP.XCAFDoc import XCAFDoc_DocumentTool, XCAFDoc_ShapeTool as ST
from OCP.collections import Sequence_TDF_Label as Labels
PROD = re.compile(r"PRODUCT\s*\(\s*'([^']*)',\s*'([^']*)',\s*'([^']*)'")


def die(msg): raise SystemExit("release_step_v2c: " + msg)
def text(path): return open(path, encoding="latin-1", newline="").read()
def descs(path):
    """part number -> description, from a STEP file's PRODUCT entities (long strings are wrapped over lines)"""
    return {re.sub(r"[\r\n]", "", n or i): re.sub(r"[\r\n]", "", d) for i, n, d in PROD.findall(text(path))}


def name(lab):
    a = TDataStd_Name(); return a.Get().ToExtString() if lab.FindAttribute(TDataStd_Name.GetID_s(), a) else ""


def read(path):
    """(document, its one root label)"""
    doc = TDocStd_Document(XS("XmlXCAF")); r = STEPCAFControl_Reader(); r.SetNameMode(True); r.SetColorMode(True)
    if r.ReadFile(path) != IFSelect_RetDone or not r.Transfer(doc): die(f"cannot read {path}")
    free = Labels(); XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()).GetFreeShapes(free)
    if free.Length() != 1: die(f"{path}: {free.Length()} roots, expected 1")
    return doc, free.Value(1)


def write(doc, path, multi=None):
    step_release.use_ap242(); w = STEPCAFControl_Writer(); w.SetNameMode(True); w.SetColorMode(True)
    ok = w.Transfer(doc, STEPControl_AsIs) if multi is None else w.Transfer(doc, STEPControl_AsIs, multi)
    if not ok or w.Write(path) != IFSelect_RetDone: die(f"cannot write {path}")


def finish(path, desc):
    """product id = name = part number, with its description; the file must say AP242"""
    t = PROD.sub(lambda m: "PRODUCT('{0}','{0}','{1}'".format(re.sub(r"[\r\n]", "", m[2] or m[1]), desc.get(re.sub(r"[\r\n]", "", m[2] or m[1]), "")), text(path))
    if "AP242" not in t.split("DATA;", 1)[0]: die(f"{path}: not AP242")
    open(path, "w", encoding="latin-1", newline="").write(t)


def children(lab):
    """[(part label, placement)] of an assembly label"""
    comps = Labels(); ST.GetComponents_s(lab, comps); out = []
    for i in range(1, comps.Length() + 1):
        ref = TDF_Label(); ST.GetReferredShape_s(comps.Value(i), ref); out.append((ref, ST.GetLocation_s(comps.Value(i))))
    return out


def assembly(folder, fname, root, kids, multi):
    """an assembly file whose components are all external references. The part files OCC writes beside it are thrown away (it puts
    most of the session into each), so a small box stands in for every part here"""
    doc = TDocStd_Document(XS("XmlXCAF")); st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()); a = st.NewShape(); TDataStd_Name.Set_s(a, XS(root)); lab = {}
    for pn, loc in kids:
        if pn not in lab:
            c = TopoDS_Compound(); b = BRep_Builder(); b.MakeCompound(c); b.Add(c, BRepPrimAPI_MakeBox(1.0 + len(lab), 1.0, 1.0).Solid())
            lab[pn] = st.AddShape(c, False); TDataStd_Name.Set_s(lab[pn], XS(pn))
        st.AddComponent(a, lab[pn], loc)
    st.UpdateAssemblies(); cwd = os.getcwd()
    with tempfile.TemporaryDirectory() as tmp:
        os.makedirs(os.path.join(tmp, "Parts")); os.chdir(tmp)
        try: write(doc, fname, multi)
        finally: os.chdir(cwd)
        shutil.copyfile(os.path.join(tmp, fname), os.path.join(folder, fname))
    t = text(os.path.join(folder, fname))
    for pn in lab:
        if f"'{multi}{pn}.stp'" not in t: die(f"{fname}: no reference to {multi}{pn}.stp")


def main():
    exp, rel, out = (os.path.abspath(p) for p in sys.argv[1:4]); parts = os.path.join(out, "Parts")
    if os.path.exists(out) and os.listdir(out): die(f"{out} is not empty")
    os.makedirs(parts); meta = json.load(open(os.path.join(rel, "check", "meta.json"))); sr = meta["sr_fasteners"]; apn = meta["assembly"]["name"]
    asm = glob.glob(os.path.join(rel, "*-assembly.step"))
    if len(asm) != 1: die(f"{rel}: {len(asm)} *-assembly.step files, expected 1")
    doc, root = read(exp); fdesc = descs(exp); done = {}; kids = {apn: []}

    def part(ref):
        """write Parts/<PN>.stp once per part number"""
        pn = name(ref)
        if pn in done:
            if done[pn] != ref.Tag(): die(f"{pn}: two different products in Fusion's export")
            return pn
        done[pn] = ref.Tag(); dst = os.path.join(parts, pn + ".stp")
        if pn in sr:
            d = TDocStd_Document(XS("XmlXCAF")); st = XCAFDoc_DocumentTool.ShapeTool_s(d.Main())
            l_ = st.AddShape(ST.GetShape_s(ref), False); TDataStd_Name.Set_s(l_, XS(pn)); write(d, dst); finish(dst, {pn: fdesc.get(pn, "")})
        else:
            src = os.path.join(rel, "Parts", pn + ".stp")
            if not os.path.isfile(src): die(f"{pn}: in Fusion's export, not in {rel}/Parts")
            write(read(src)[0], dst); finish(dst, descs(src))
        return pn
    for ref, loc in children(root):
        pn = name(ref)
        if pn in meta["subassemblies"]:
            if pn not in kids: kids[pn] = [(part(r), l) for r, l in children(ref)]
            kids[apn].append((pn, loc))
        else: kids[apn].append((part(ref), loc))
    for spn in meta["subassemblies"]:
        assembly(parts, spn + ".stp", spn, kids[spn], ""); finish(os.path.join(parts, spn + ".stp"), {**fdesc, **descs(os.path.join(rel, "Parts", spn + ".stp"))})
    top = os.path.basename(asm[0]); assembly(out, top, apn, kids[apn], "Parts/"); finish(os.path.join(out, top), {**fdesc, **descs(asm[0])})
    print(f"{top}: {len(kids[apn])} components, {len(os.listdir(parts))} files in Parts, {sum(1 for p in done if p in sr)} of them SR Fasteners")


if __name__ == "__main__": main()
