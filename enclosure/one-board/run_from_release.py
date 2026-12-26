"""Rebuild the drawing's input folder from a FILED release of the one-board enclosure, so a drawing-only revision is drawn from the
released model itself (no build, no Fusion, no board or vendor CAD needed).

    $CAD_PY run_from_release.py <released rev folder> <RUN_DIR>/F1

    $CAD_PY run_from_release.py <released rev folder> <new RUN_DIR>/F1 --onto <finished build run>/F1        (either enclosure)

With --onto the new run is the build run with every part file and every place taken from the release; only the SR Fasteners screws, which the release
holds inside its assembly file, stay the build's own twins. For a drawing-only revision of a release that a PC does not rebuild to the last hundredth
(2026-12-26: the M6 terminal top, read off the board STEP, came out 0.008 higher than in rev H / rev D). Run order_check_v2c.py on it, then the drawing.

Reads <rev>/*-assembly.step (tree, places, SR Fasteners screw bodies) and Parts/, after checking every file against MANIFEST.sha256.
Writes meta.json (item names as build_v2c.py / build_one.py give them, placements, screw axes), the released BOM and xref/Parts/.
Stops when a part number is unknown, a count differs from the released BOM, or a part file does not sit where the assembly has it."""
import csv, glob, hashlib, json, os, shutil, sys
import numpy as np
from build123d import Shape, export_step, import_step, Location
from OCP.collections import Sequence_TDF_Label as Seq
from OCP.gp import gp_Trsf
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDF import TDF_Label
from OCP.TDocStd import TDocStd_Document
from OCP.TopLoc import TopLoc_Location
from OCP.XCAFDoc import XCAFDoc_DocumentTool, XCAFDoc_ShapeTool as ST

VAR = "F1"
HERE = os.path.dirname(os.path.abspath(__file__))
# part number -> the build's item name; a function where two items share one part number (x, y, z of the placement)
SR = " 18-8 SS"
NAMES = {
    "CPDM-PCB-ONE": "board-ONE", "CPDM-PCB-IN": "input-boards", "43045-1200": "vendor-J2-Molex-43045-1200",
    "CPDM-ENC-101-F1": "heat-sink", "CPDM-ENC-112": "heat-sink-foot-112", "CPDM-ENC-113": "heat-sink-foot-113",
    "CPDM-ENC-110-1": "gap-pads-110-1", "CPDM-ENC-110-2": "gap-pads-110-2", "CPDM-ENC-110-3": "gap-pads-110-3", "CPDM-ENC-110-4": "gap-pads-110-4",
    "MF30101V1-1000U-A99": "fans-Sunon-MF30101V1", "1722N12": "tie-points", "8183K5": "fan-lead-gland",
    "HD34-24-21SN": "vendor-X1-HD34-24-21SN", "HDP24-24-47SE-L017": "vendor-X2-HDP24-24-47SE-L017",
    "HD36-24-21PN": "vendor-plug-HD36-24-21PN", "HDP26-24-47PE-L015": "vendor-plug-HDP26-24-47PE-L015",
    "2414-001-2486": "panel-washers-2414-001-2486", "2411-001-2405": "panel-nuts-2411-001-2405", "LP-16-C05SX-02-101": "usbc-bulkhead-LP-16-C05SX-02-101",
    "5997": "vendor-hub-Adafruit-5997", "94669A096": "hub-standoffs-M2.5x4",
    "CPDM-ENC-104": "copper-bar-BATT", "CPDM-ENC-105": "copper-bar-GND", "CPDM-ENC-106": "copper-boss-M6-BATT-GND", "S6X20FSS": "screws_M6_stud_20_(threaded_rod)",
    "CPDM-ENC-107": "copper-risers-OUT1-4-low", "CPDM-ENC-108": "copper-risers-OUT1-4-high", "CPDM-ENC-109": "carrier-G10-OUT1-4",
    "005.13.908": "standoffs-M3x8-MF-carrier", "24294": "standoffs-M3x25-MF", "HSTTK25-48-Q": "standoff-sleeves-M3x25",
    "3240083": lambda x, y, z: "ring-lugs-T5-8" if z < 12 else "ring-lugs-OUT1-4", "CPDM-HAR-201": "wires-OUT1-4-10AWG", "CPDM-ENC-103": "input-deck",
    "CPDM-HAR-200": "harness-CPDM-HAR-200", "43025-1200": "microfit-housings-43025-1200", "GHR-12V-S": "gh-housings-GHR-12V-S",
    "D-436-37": "splices-CAN-D-436-37", "GENERIC-SOLDER-SPLICE": "splices-fan-solder", "RNF-100-3-16-0-SP": "fan-lead-sleeve",
    "CPDM-ENC-102": "lid", "RX-M4x8.1": "heat-set-inserts-M4", "RX-M3x5.7": "heat-set-inserts-M3-deck", "SNSS-M3-8-SD": "screws_SNSS-M3x8_board",
    "SSH-M3-0.5 x 12" + SR: "screws_ISO4762-M3x12_feet", "SSH-M3-0.5 x 16" + SR: "screws_ISO4762-M3x16_fan", "SSH-M2.5-0.45 x 12" + SR: "screws_ISO4762-M2.5x12_hub",
    "SSH-M6-1 x 10" + SR: "screws_ISO4762-M6x10", "SSH-M6-1 x 14" + SR: "screws_ISO4762-M6x14", "SSH-M4-0.7 x 8" + SR: "screws_ISO4762-M4x8",
    "SSH-M3-0.5 x 6" + SR: "screws_ISO4762-M3x6", "SSH-M4-0.7 x 6" + SR: "screws_ISO4762-M4x6", "SBH-M3-0.5 x 6" + SR: "screws_ISO7380-M3x6_tie",
    "SSH-M4-0.7 x 12" + SR: "screws_ISO4762-M4x12_lid",
    "SSH-M3-0.5 x 8" + SR: lambda x, y, z: "screws_ISO4762-M3x8_board" if z < 12 else "screws_ISO4762-M3x8"}


def label(lab):
    a = TDataStd_Name()
    return a.Get().ToExtString() if lab.FindAttribute(TDataStd_Name.GetID_s(), a) else ""


def tree(path, keep=("CPDM-HAR-200",)):
    """[(part number, 3x4 matrix, shape in its own frame)] of every leaf; `keep` = subassemblies taken as one item"""
    doc = TDocStd_Document(TCollection_ExtendedString("x")); r = STEPCAFControl_Reader(); r.SetNameMode(True)
    r.ReadFile(path); r.Transfer(doc); tool = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()); out = []; free = Seq(); tool.GetFreeShapes(free)
    assert free.Length() == 1, free.Length()

    def walk(lab, loc):
        comps = Seq(); ST.GetComponents_s(lab, comps)
        for i in range(1, comps.Length() + 1):
            c = comps.Value(i); ref = TDF_Label(); ST.GetReferredShape_s(c, ref); l2 = loc.Multiplied(ST.GetLocation_s(c)); n = label(ref)
            if ST.IsAssembly_s(ref) and n not in keep: walk(ref, l2); continue
            t = l2.Transformation(); out.append((n, [t.Value(a, b) for a in (1, 2, 3) for b in (1, 2, 3, 4)], ST.GetShape_s(ref)))
    walk(free.Value(1), TopLoc_Location()); return label(free.Value(1)), out


def loc(m):
    t = gp_Trsf(); t.SetValues(*m); return Location(TopLoc_Location(t))


def screw_axis(s):
    """unit vector from the tip to the head of a screw: the long side of its box, towards its centre of mass (the head is heavier)"""
    b = s.bounding_box(); e = [b.size.X, b.size.Y, b.size.Z]; i = int(np.argmax(e)); c = s.center(); mid = b.center()
    v = [0.0, 0.0, 0.0]; v[i] = 1.0 if (c.X, c.Y, c.Z)[i] > (mid.X, mid.Y, mid.Z)[i] else -1.0; return v


def released(rel):
    """the assembly file of a filed release, after checking every file of the folder against its MANIFEST"""
    for ln in open(os.path.join(rel, "MANIFEST.sha256"), encoding="utf-8"):
        h, f = ln.strip().split(None, 1); f = f.lstrip("*")
        assert hashlib.sha256(open(os.path.join(rel, f), "rb").read()).hexdigest() == h, f"{f} is not the released file"
    asm, = glob.glob(os.path.join(rel, "*-assembly.step")); return asm


def onto(rel, build, run):
    """the build run `build` with the released part files and places (see the top of this file)"""
    asm = released(rel); meta = json.load(open(os.path.join(build, "meta.json"))); PD = os.path.join(run, "xref", "Parts"); os.makedirs(PD, exist_ok=True)
    at, far, n, own = {}, 0.0, 0, set()
    for pn, m, _ in tree(asm)[1]: at.setdefault(pn, []).append(m)
    for nm, p in meta["placements"].items():
        f = os.path.join(rel, "Parts", p["pn"] + ".stp")
        if not os.path.exists(f):
            assert nm.startswith("screws_ISO"), f"{nm}: {p['pn']} is not in the release"
            shutil.copyfile(os.path.join(build, "xref", "Parts", p["pn"] + ".stp"), os.path.join(PD, p["pn"] + ".stp")); own.add(p["pn"]); continue
        shutil.copyfile(f, os.path.join(PD, p["pn"] + ".stp"))
        for i, m in enumerate(p["m"]):
            d = [float(np.linalg.norm(np.subtract(m[:12], q))) for q in at[p["pn"]]]; k = int(np.argmin(d)); assert d[k] < 0.05, f"{nm}: no such place in the release, nearest {d[k]:.3f}"
            p["m"][i] = list(at[p["pn"]].pop(k)) + list(m[12:]); far = max(far, d[k]); n += 1
    left = {pn: len(q) for pn, q in at.items() if q and pn not in own}; assert not left, f"in the release, not in the build: {left}"
    for f in glob.glob(os.path.join(build, "BOM-*.csv")): shutil.copyfile(f, os.path.join(run, os.path.basename(f)))
    json.dump(meta, open(os.path.join(run, "meta.json"), "w"), indent=1)
    print(f"done: {n} places and their part files from {os.path.basename(rel)} (largest shift {far:.4f} mm); the build's own screws: {sorted(own)}")


def main():
    rel, run = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    if "--onto" in sys.argv: return onto(rel, os.path.abspath(sys.argv[sys.argv.index("--onto") + 1]), run)
    asm = released(rel); PD = os.path.join(run, "xref", "Parts"); os.makedirs(PD, exist_ok=True)
    top, leaves = tree(asm); PL = {}; screws = []; own = {}
    for pn, m, shp in leaves:
        nm = NAMES[pn]; nm = nm(m[3], m[7], m[11]) if callable(nm) else nm
        PL.setdefault(nm, dict(pn=pn, m=[]))["m"].append(m)
        if pn not in own:
            f = os.path.join(rel, "Parts", pn + ".stp"); g = os.path.join(PD, pn + ".stp")
            if os.path.exists(f): shutil.copyfile(f, g)
            else: export_step(Shape(shp), g)                       # SR Fasteners bodies live only inside the released assembly
            own[pn] = import_step(g); a, b = Shape(shp).bounding_box(), own[pn].bounding_box()
            assert max(abs(p - q) for p, q in zip((*a.min, *a.max), (*b.min, *b.max))) < 0.02, f"{pn}: the part file is not where the assembly has it"
        if nm.startswith("screws_") and "stud" not in nm:
            screws.append(dict(item=nm, pn=pn, grp=nm.rsplit("_", 1)[1] if nm.count("_") > 1 else "", axis=screw_axis(own[pn].moved(loc(m)))))
    bom = list(csv.DictReader(open(os.path.join(HERE, "release", f"BOM-one-board-{VAR}.csv"), encoding="utf-8")))
    if not os.path.exists(os.path.join(HERE, "release", f"BOM-one-board-{VAR}.csv")): raise SystemExit("no released BOM")
    have = {}
    for pn, _, _ in leaves: have[pn] = have.get(pn, 0) + 1
    want = {r["part_number"]: int(r["qty"]) for r in bom}; assert have == want, {k: (have.get(k), want.get(k)) for k in {*have, *want} if have.get(k) != want.get(k)}
    a270 = [r["part_number"] for r in bom if "A2-70" in r["note"] and r["fastener_source"] == "sr"]
    meta = dict(variant=VAR, rev="one-board", assembly=dict(file="xref/" + os.path.basename(asm), name=top), placements=PL, screws=screws, a270=a270,
                gap_pads={pn: [] for pn in want if pn.startswith("CPDM-ENC-110-")}, from_release=os.path.basename(rel))
    shutil.copyfile(os.path.join(HERE, "release", f"BOM-one-board-{VAR}.csv"), os.path.join(run, f"BOM-one-board-{VAR}.csv"))
    json.dump(meta, open(os.path.join(run, "meta.json"), "w"), indent=1)
    print("done", top, len(leaves), "components", len(want), "part numbers", len(PL), "items", len(screws), "screws, a270", a270)


if __name__ == "__main__": main()
