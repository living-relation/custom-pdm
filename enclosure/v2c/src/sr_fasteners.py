"""SR Fasteners part numbers and descriptions for the enclosure BOM, written by SR Fasteners' own code, never typed here
(handbuilt-cad CAD-RULES 22 / 30, DRAWING-RULES 104; Dan 2026-12-22: "Must use sr fastener Smart part numbers").
Reads SRFastener/fastener_core.py + data/catalog.json of the sr-tools checkout: $SR_TOOLS, else <Projects>/active/sr-tools
beside this repo. Only size, length and finish key are chosen here; a length or finish SR Fasteners does not sell stops the build."""
import hashlib, os, sys
FAM = {"4762": "SSH-M", "7380": "SBH-M", "4029": "SSC-M"}   # build_v2c screw() fam (ISO number) -> SR Fasteners family
FIN = {"SSH-M": "SS", "SBH-M": "SS", "SSC-M": "SS"}         # all 18-8 stainless (Dan 2026-12-23, relayed by the coordinator; fusion_v2c.py takes each finish from meta.json)
def _root():
    if os.environ.get("SR_TOOLS"): return os.environ["SR_TOOLS"]
    wt = os.environ.get("WT") or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
    return os.path.join(os.path.dirname(wt.replace("\\", "/").split("/.claude/worktrees/")[0]), "sr-tools")
ROOT = _root()
if not os.path.exists(os.path.join(ROOT, "SRFastener", "fastener_core.py")):
    raise SystemExit(f"SR Fasteners code not found in {ROOT}: clone github.com/living-relation/sr-tools there or set SR_TOOLS")
if ROOT not in sys.path: sys.path.insert(0, ROOT)
from SRFastener import fastener_core as fc
CAT = fc.load_catalog()
def _sha(*p): return hashlib.sha256(open(os.path.join(ROOT, "SRFastener", *p), "rb").read().replace(b"\r\n", b"\n")).hexdigest()[:12]
SOURCE = dict(repo="living-relation/sr-tools", core_sha256=_sha("fastener_core.py"), catalog_sha256=_sha("data", "catalog.json"))
USED = {}    # SR part number -> dict(family, size, L, finish): meta.json "sr_fasteners", read by fusion_v2c.py
def fields(fam, size, L):
    """dict(pn, name, material) as SR Fasteners writes them for this ISO family number, size and length (mm)"""
    code = FAM[fam]; f = fc.family(CAT, code); row = fc.size_row(f, size)
    if fc.length_key(row, L) is None: raise ValueError(f"SR Fasteners {code} {size} has no {L:g} mm length: {row['lengths']}")
    b = fc.bom_fields(CAT, f, row, L, FIN[code])                 # raises when the finish is not sold in this size
    USED[b["part_number"]] = dict(family=code, size=size, L=float(L), finish=FIN[code])
    return dict(pn=b["part_number"], name=b["description"], material=b["finish"])
def dims(fam, size, L):
    """catalog head / body sizes in mm of the body SR Fasteners builds"""
    f = fc.family(CAT, FAM[fam]); g = fc.geometry(f, fc.size_row(f, size), L)
    return {k: round(v * 10, 4) for k, v in g.items() if isinstance(v, (int, float))}
