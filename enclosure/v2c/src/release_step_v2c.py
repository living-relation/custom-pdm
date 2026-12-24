"""The release STEP of an enclosure: one AP242 assembly STEP + Parts/<PN>.stp (handbuilt-cad CAD-RULES 21 / 23), from Fusion's export.

    $CAD_PY release_step_v2c.py <fusion export.step> <REL folder> <out folder>        (WSL, handbuilt-cad CAD venv)

Fusion's scripted export is one AP214 file with every body in it, so it is converted (publish-to-models skill, step 4):
  tree and placements   from Fusion's export
  part files            the build's own checked part files (REL/Parts, bought parts = the maker's CAD), saved again as AP242
  SR Fasteners screws   the bodies in Fusion's export (CAD-RULES 22), inside the assembly / subassembly STEP, never files in Parts
                        (.claude/rules/cad.md). OCC's multi-file writer can only make every part external, so embed() swaps each screw's
                        file reference for its solid. Product name = the SR part number; the product id adds "(SR Fastener)", because
                        handbuilt-cad's release_structure.py takes an inside body for an embedded part when its id does not say so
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


ENT = re.compile(r"#(\d+)\s*=\s*((?:'[^']*'|[^;'])*);"); STR = re.compile(r"'[^']*'"); REF = re.compile(r"#(\d+)")
def refs(body): return {int(n) for n in REF.findall(STR.sub("''", body))}
def renumber(body, f): return "".join(s if s.startswith("'") else REF.sub(lambda m: f"#{f(int(m[1]))}", s) for s in re.split(r"('[^']*')", body))
def kind(body): return body.split("(", 1)[0].strip()


def embed(path, ref_prefix, screws):
    """in an assembly file made by assembly(): drop the external reference of each screw and put its solid (screws: SR part number ->
    its own STEP file) in the screw's shape representation instead"""
    head, data = text(path).split("DATA;", 1); E = {int(n): b for n, b in ENT.findall(data)}
    for pn, src in screws.items():
        one = lambda what, hits: hits[0] if len(hits) == 1 else die(f"{os.path.basename(path)}: {pn}: {len(hits)} x {what}")
        ref = f"{ref_prefix}{pn}.stp"
        starts = lambda k, s: [n for n, b in E.items() if kind(b) == k and STR.findall(b)[:1] == [f"'{s}'"]]
        # 1) the reference: the document, its product, everything that points at them, then what only they used
        dead = {one("document", starts("DOCUMENT_FILE", ref)), one("document product", starts("PRODUCT", ref + "-Doc"))}
        def grow():
            while True:
                more = {n for n, b in E.items() if n not in dead and kind(b) != "PRODUCT_RELATED_PRODUCT_CATEGORY" and refs(b) & dead}
                if not more: return
                dead.update(more)
        grow(); eq = one("equivalence", [n for n in dead if kind(E[n]) == "DOCUMENT_PRODUCT_EQUIVALENCE"])
        dead |= {n for n in refs(E[eq]) if kind(E[n]) == "DOCUMENT"}; grow()
        while True:
            used = set().union(*(refs(b) for n, b in E.items() if n not in dead)); more = set().union(*(refs(E[n]) for n in dead)) - used - dead
            if not more: break
            dead |= more
        part = one("product", starts("PRODUCT", pn))
        if part in dead: die(f"{pn}: its own product hangs on the file reference")
        for n in dead: del E[n]
        for n, b in E.items():                                       # the list of document products: the only survivor that named one
            if kind(b) == "PRODUCT_RELATED_PRODUCT_CATEGORY" and refs(b) & dead:
                i = b.rindex("(#"); keep = [int(x) for x in REF.findall(b[i:]) if int(x) not in dead]; E[n] = b[:i] + "(" + ",".join(f"#{k}" for k in keep) + "))"
        # 2) the solid, renumbered, into the screw's own (empty) shape representation: product <- formation <- definition <- shape <- representation
        up = lambda k, n: one(k, [m for m, b in E.items() if kind(b) == k and n in refs(b)])
        sdr = up("SHAPE_DEFINITION_REPRESENTATION", up("PRODUCT_DEFINITION_SHAPE", up("PRODUCT_DEFINITION", up("PRODUCT_DEFINITION_FORMATION", part))))
        rep = one("representation", [n for n in refs(E[sdr]) if kind(E[n]) == "SHAPE_REPRESENTATION"])
        S = {int(n): b for n, b in ENT.findall(text(src).split("DATA;", 1)[1])}
        solid = one("solid", [n for n, b in S.items() if kind(b) == "MANIFOLD_SOLID_BREP"]); take, todo = set(), {solid}
        while todo: n = todo.pop(); take.add(n); todo |= refs(S[n]) - take
        off = max(E); E.update({n + off: renumber(S[n], lambda k: k + off) for n in take})
        m = re.fullmatch(r"SHAPE_REPRESENTATION\s*\(\s*''\s*,\s*\(([^)]*)\)\s*,\s*(#\d+)\s*\)", E[rep]) or die(f"{pn}: shape representation not as expected")
        E[rep] = f"ADVANCED_BREP_SHAPE_REPRESENTATION('',({m[1]},#{solid + off}),{m[2]})"
        E[part] = E[part].replace(f"'{pn}'", f"'{pn} (SR Fastener)'", 1)
    gone = [n for n, b in E.items() if refs(b) - E.keys()]
    if gone: die(f"{os.path.basename(path)}: entities {gone[:5]} point at nothing")
    open(path, "w", encoding="latin-1", newline="").write(head + "DATA;\n" + "".join(f"#{n} = {b};\n" for n, b in sorted(E.items())) + "ENDSEC;\nEND-ISO-10303-21;\n")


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
    doc, root = read(exp); fdesc = descs(exp); done = {}; kids = {apn: []}; screwdir = tempfile.mkdtemp()

    def part(ref):
        """write Parts/<PN>.stp once per part number"""
        pn = name(ref)
        if pn in done:
            if done[pn] != ref.Tag(): die(f"{pn}: two different products in Fusion's export")
            return pn
        done[pn] = ref.Tag(); dst = os.path.join(screwdir if pn in sr else parts, pn + ".stp")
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
    def finished(folder, fname, root_pn, multi, desc):
        f = os.path.join(folder, fname); assembly(folder, fname, root_pn, kids[root_pn], multi); finish(f, {**fdesc, **desc})
        embed(f, multi, {pn: os.path.join(screwdir, pn + ".stp") for pn in dict.fromkeys(p for p, _ in kids[root_pn]) if pn in sr})
    for spn in meta["subassemblies"]: finished(parts, spn + ".stp", spn, "", descs(os.path.join(rel, "Parts", spn + ".stp")))
    top = os.path.basename(asm[0]); finished(out, top, apn, "Parts/", descs(asm[0])); shutil.rmtree(screwdir)
    print(f"{top}: {len(kids[apn])} components, {len(os.listdir(parts))} files in Parts, {sum(1 for p in done if p in sr)} SR Fasteners part numbers inside")


if __name__ == "__main__": main()
