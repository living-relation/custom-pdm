"""Assembly drawing package CPDM-JIG-100 (handbuilt-cad drawing/asm.py, 11x17) + one-page printed parts list, FROM THE MODELS
in <RUN_DIR>/Parts (build_jig.py) and the BOM CSV. Board B is drawn as context (bare PCB slab + the Wurth 7461084 maker STEP at J1).
Usage: RUN_DIR=<run> $CAD_PY draw_jig.py   -> <RUN_DIR>/drawings/CPDM-JIG-100.pdf (+ .checks.json, previews), CPDM-JIG-105-printed-parts.pdf
Never edit the PDF: change the model / this spec and re-run."""
import os, sys, json, csv, datetime
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
HB = os.environ.get("HANDBUILT_CAD", os.path.expanduser("~/projects/handbuilt-cad"))
for d in ("drawing", "tools/render", "tools/checks", "tools"): sys.path.insert(0, os.path.join(HB, d))
import asm, revs
from build123d import import_step, Location, Box, Align
import jig_params as P
import build_jig as B

RUN = os.environ["RUN_DIR"]; PD = os.path.join(RUN, "Parts"); OUT = os.path.join(RUN, "drawings"); os.makedirs(OUT, exist_ok=True)
APN = "CPDM-JIG-100"
bom = list(csv.DictReader(open(os.path.join(RUN, f"BOM-{APN}.csv"), encoding="utf-8")))
meta = json.load(open(os.path.join(RUN, "meta.json")))
items = []
for r in bom:
    pn = r["part_number"]; f = os.path.join(PD, pn + ".stp")
    shs = []
    if os.path.exists(f):                      # part files are in their own frame; placements from meta.json
        s0 = import_step(f); shs = [s0.moved(Location(tuple(l))) for l in meta["parts"][pn]["locs"]]
    items.append(dict(item=int(r["item"]), qty=int(r["qty"]), pn=pn, desc=r["name"][:44], mat=r["material"][:28], shapes=shs,
                      primary=pn in ("CPDM-JIG-101", "CPDM-JIG-102", "CPDM-JIG-105", "CPDM-JIG-103", "CPDM-JIG-106"),
                      no_balloon=not shs))
NO = {it["pn"]: it["item"] for it in items}
# context: board B (bare PCB) on the nest with the J1 terminal pressed, in the jig frame (nest at J1)
pt, qt = P.term_pq("J1")
pcb = Box(P.BOARD_W["B"], P.BOARD_H, P.T_PCB, align=(Align.MIN, Align.MAX, Align.MIN)).moved(Location((-pt, -qt, P.ZS)))
term = import_step(B.TERM_STEP).moved(Location((0, 0, P.ZS + P.T_PCB + P.GAP)))
ctx = [pcb, term]
S = lambda pn: items[NO[pn] - 1]["shapes"]
def mv(pn, vec): return [(NO[pn], s, vec) for s in S(pn)]
steps = [
    dict(no=1, title="BASE, DOWELS, TIE RODS", subtitle="DOWELS 6 + 8 PRESSED IN 5.5 PROUD; M12 RODS SCREWED THROUGH THE BASE TAPS + JAM NUTS (FASTENERS: BOM)",
         base=[NO["CPDM-JIG-101"]], custom=[]),
    dict(no=2, title="CROSSHEAD AND PRESS SCREW", subtitle="CROSSHEAD BOTTOM 85 ABOVE THE BASE, NUTS + WASHERS BOTH SIDES; M16 SCREW WITH 2 STOP NUTS",
         base=[NO["CPDM-JIG-101"]], custom=mv("CPDM-JIG-102", (0, 0, 60))),
    dict(no=3, title="BLOCKS INTO THE NEST, NEST ON THE DOWELS, BOARD ON TOP", subtitle="DOWEL PAIR J1 OR J2/J3 UNDER THE SCREW; BOARD AGAINST THE LEFT + TOP STOPS; TERMINAL PINS IN THEIR HOLES",
         base=[NO["CPDM-JIG-101"], NO["CPDM-JIG-102"]], custom=mv("CPDM-JIG-105", (0, -60, 40)) + mv("CPDM-JIG-106", (0, -60, 65))),
    dict(no=4, title="CAP + BALL ON THE TERMINAL, PRESS TO THE STOP", subtitle="STOP SET WITH GAUGE CPDM-JIG-104 ON THE BARE BLOCK (DOCS/SPARK-BUILD.MD 9)",
         base=[NO["CPDM-JIG-101"], NO["CPDM-JIG-102"], NO["CPDM-JIG-105"], NO["CPDM-JIG-106"]], custom=mv("CPDM-JIG-103", (0, 0, 30)) + mv("ISO3290-G25-D10", (0, 0, 55)) + mv("CPDM-JIG-104", (0, 0, 30))),
]
for st in steps: st["balloon_base"] = []
rl = os.path.join(OUT, APN + ".REVLOG.md")
if os.path.exists(rl): os.remove(rl)
revs.add_release(rl, "A", "Initial", date=datetime.date(2026, 11, 30), title=APN)
notes = [
    "LOAD: 2000 N PER TERMINAL WORST CASE (8 PINS X 250 N, WURTH DESIGN GUIDE, ENIG 1.6 MM, HOLE 1.425); EVERY PART CHECKED AT 2500 N.",
    "BASE 101: 2X M12X1.75-6H THRU AT X -35 / +125 ON THE SCREW LINE; DOWEL HOLES DIA 6 H7 AND DIA 8 H7, 12 DEEP, AT (45, 12) / (45, -30).",
    "CROSSHEAD 102: M16X2-6H THRU AT X 0 (SCREW AXIS); 2X DIA 13 THRU AT X -35 / +125; BOTTOM FACE 85 ABOVE THE BASE TOP.",
    "CAP 103: DIA 17 X 20; POCKET DIA 14.4 X 5 DEEP; RELIEF DIA 6.8 X 1 BELOW THE POCKET FLOOR; 90 DEG SEAT DIA 9 IN THE TOP. SCREW END: SAME 90 DEG SEAT DIA 9 (LATHE).",
    "GAUGE 104: DIA 14 X 15.30 +-0.02 (= BOARD 1.6 + GAP 0.2 + TERMINAL BODY 13.5).",
    "BLOCK 106 (X2): 16 X 16 X 16.00 +-0.02; 8X DIA 1.75 +0.1/-0 X 6 DEEP (WURTH SUPPORT MATRIX) ON PITCH 2.54 X 7.62, CENTRED. STANDS ON THE BASE.",
    "NEST 105: PETG, FLAT ON THE BED; 2X 16 X 16 THRU POCKETS FOR 106 (LIGHT PRESS, SCRAPE TO FIT); DOWEL HOLES REAM DIA 6.1 / 8.1 X 6 FROM BELOW. NO PRESS LOAD.",
    "FASTENERS (RODS, NUTS, WASHERS, SCREW, DOWELS) ARE BOM LINES ONLY: ADDED IN FUSION WITH SR FASTENERS (HANDBUILT-CAD RULE 22).",
    "BOARD B AND THE 7461084 TERMINAL ARE DRAWN AS CONTEXT. MODEL: tooling/press-fit-jig/src/build_jig.py (build123d). THE STEP FILES GOVERN.",
]
spec = dict(items=items, context=ctx, title="PRESS-FIT HAND PRESS (WURTH 7461084)", pn=APN, project="custom-pdm tooling", revlog=rl,
            source="build_jig.py (build123d)", stage_sheets=[steps], bom_h=1.6, notes=notes)
asm.make_assembly(spec, os.path.join(OUT, APN + ".pdf"), os.path.join(OUT, APN + "_preview"))
res = json.load(open(os.path.join(OUT, APN + ".checks.json")))
print(json.dumps({k: res.get(k) for k in ("ok", "not_ballooned", "sheets", "layout_overlaps", "sheet_ref_problems")}, default=str)[:2000])

# ---- one-page printed parts list (handbuilt-cad cad-drawing rule) ----
import smooth_render
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt, matplotlib.image as mpimg
printed = [r for r in bom if "printed" in r["process"]]
fig = plt.figure(figsize=(17, 11)); fig.suptitle(f"{APN} PRINTED PARTS LIST (rev A, 30/11/26)", fontsize=18, x=0.05, ha="left")
for k, r in enumerate(printed):
    png = os.path.join(OUT, r["part_number"] + "_thumb.png")
    smooth_render.render(os.path.join(PD, r["part_number"] + ".stp"), png, view="iso", edges=True, size=(1200, 900))
    ax = fig.add_axes([0.05, 0.25 - 0.0 * k, 0.45, 0.6]); ax.imshow(mpimg.imread(png)); ax.axis("off")
    fig.text(0.55, 0.78 - 0.3 * k, "\n".join([f"PART NO.  {r['part_number']}", f"TITLE  {r['name']}", f"QTY  {r['qty']}",
             f"MATERIAL  {r['material']}", f"MASS  {r['mass_g']} g", "PRINT: flat on the bed (stops up), 0.2 mm layers,",
             "4 walls, 30 % infill, no supports (it carries no press load).", "After printing: ream the dowel holes 6.1 / 8.1 from below;",
             "scrape the two 16 x 16 pockets to a light press on the blocks."]),
             fontsize=13, va="top", family="monospace")
fig.savefig(os.path.join(OUT, APN + "-printed-parts.pdf")); print("printed parts list", len(printed))
