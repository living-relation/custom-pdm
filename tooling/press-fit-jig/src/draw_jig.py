"""Assembly drawing package CPDM-JIG-100 (handbuilt-cad drawing/asm.py, 11x17) + one-page printed parts list, FROM THE MODELS
in <RUN_DIR>/Parts and <RUN_DIR>/hardware (build_jig.py) and the BOM CSV. The real board B (KiCad STEP export with its parts) is the
context on the nest. Steps follow the real build order; loose parts sit on the axis they go in along.
Usage: RUN_DIR=<run> BOARD_STEPS=<folder with board-B.step> DRAWING_INITIALS=<requester> $CAD_PY draw_jig.py
  -> <RUN_DIR>/drawings/CPDM-JIG-100.pdf (+ .checks.json, previews), CPDM-JIG-100-printed-parts.pdf
Never edit the PDF: change the model / this spec and re-run."""
import os, sys, json, csv, datetime
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
HB = os.environ.get("HANDBUILT_CAD", os.path.expanduser("~/projects/handbuilt-cad"))
for d in ("drawing", "tools/render", "tools/checks", "tools"): sys.path.insert(0, os.path.join(HB, d))
import numpy as np
import asm, revs
from build123d import import_step, Location, Compound
import jig_params as P
import build_jig as B

RUN = os.environ["RUN_DIR"]; PD = os.path.join(RUN, "Parts"); OUT = os.path.join(RUN, "drawings"); os.makedirs(OUT, exist_ok=True)
APN = "CPDM-JIG-100"; REV = "B.01"      # B.01: drawing-only change to released rev B (DRAWING-RULES 5): build steps redrawn, part drawings added
bom = list(csv.DictReader(open(os.path.join(RUN, f"BOM-{APN}.csv"), encoding="utf-8")))
meta = json.load(open(os.path.join(RUN, "meta.json")))
items = []
for r in bom:
    pn = r["part_number"]; hw = meta["fasteners"].get(pn); m = hw or meta["parts"][pn]
    f = os.path.join(RUN, "hardware", hw["file"]) if hw else os.path.join(PD, pn + ".stp")
    s0 = import_step(f)                        # each file is in the part's own frame; placements from meta.json
    items.append(dict(item=int(r["item"]), qty=int(r["qty"]), pn=pn, desc=r["name"], mat=r["material"],
                      mfr="TBD" if r["process"].startswith("bought") and not hw else "",   # maker number not chosen
                      shapes=[s0.moved(Location(tuple(l))) for l in m["locs"]]))
NO = {it["pn"]: it["item"] for it in items}
S = lambda pn: items[NO[pn] - 1]["shapes"]
def pick(pn, idx, vec): return [(NO[pn], S(pn)[i], vec) for i in idx]
BASE, HEAD, CAP, GAUGE, NEST, BLOCK, BALL = [f"CPDM-JIG-{n}" for n in (101, 102, 103, 104, 105, 106)] + ["ISO3290-G25-D10"]
ROD, D6, D8 = "DIN976-1-M12x145-A2", "ISO8734-6x16-A", "ISO8734-8x16-A"
SCREW, N16, N12, W12 = [next(p for p in meta["fasteners"] if p.startswith(k)) for k in ("HHB-M16", "NHX-M16", "NHX-M12", "WGP-M12")]
JAM, LOW, TOP = (0, 3), (1, 4), (2, 5)          # M12 nuts per rod: on the base, under and over the crosshead (build_jig.fasteners)
n = lambda *pns: [NO[p] for p in pns]
O = (0, 0, 0)
gx, gy = P.GAUGE_PARK
gauge_on_block = S(GAUGE)[0].moved(Location((-gx, -gy, P.ZS)))
# reference board: board B with its parts (KiCad STEP export), J1 under the screw. Its two press-fit terminals are kept apart: they
# are loose until this press has pressed them, so the steps show them going in.
bs = import_step(os.path.join(os.environ["BOARD_STEPS"], "board-B.step")); sol = bs.solids()
pcb = max(sol, key=lambda s: s.bounding_box().size.X * s.bounding_box().size.Y)
pt, qt = P.term_pq("J1"); p2, q2 = P.term_pq("J2")            # J2 of the nest = J3 on board B
to_jig = Location((-P.X0 - pt, P.Y0 - qt, P.ZS - pcb.bounding_box().min.Z))
MIN_V = 60.0                                   # leave out 0805-size chips: they only blacken the view
ctx = [s.moved(to_jig) for s in sol if s is pcb or s.volume > MIN_V]
def terminal(x, y):                            # the 7461084 body at (x, y)
    hit = [s for s in ctx if 1000 < s.volume < 1300 and abs(s.center().X - x) < 1 and abs(s.center().Y - y) < 1]
    assert len(hit) == 1, (x, y, len(hit)); return hit[0]
T1, T2 = terminal(0, 0), terminal(p2 - pt, q2 - qt)
board = [s for s in ctx if s is not T1 and s is not T2]
PAIR2 = Location((pt - p2, qt - q2, 0))        # nest, blocks and board on dowel hole pair 2
T_UP = P.PIN_BELOW - 1.0                       # an unpressed terminal stands on its pin tips, about 1 mm in the holes
OPEN = 25.0                                    # screw backed off (about 12 turns) while parts go in and out
screw_up = [s.moved(Location((0, 0, OPEN))) for p in (SCREW, N16) for s in S(p)]

# Steps may carry 'ref': [(shape, vec)] = reference shapes with no item number (board, terminals, the raised screw), pulled out like
# parts. A part that slides in from the front and then drops gets both legs of that path as its dotted line, never a diagonal.
# 'path': [[point, point, ...]] draws these dotted lines instead (a step whose parts move together, or to another place).
_exploded = asm.exploded_shapes
def exploded_shapes(items_, st, ctx_=()):
    shs, moving, pairs = _exploded(items_, st, ctx_)
    for s, vec in st.get("ref", []):
        shs.append(s.moved(Location(tuple(vec))))
    if st.get("path"): return shs, moving, [(np.array(a, float), np.array(b, float)) for pl in st["path"] for a, b in zip(pl, pl[1:])]
    legs = []
    for a, b in pairs:
        over = np.array([a[0], a[1], b[2]]); legs += [(a, over), (over, b)]
    return shs, moving, legs
asm.exploded_shapes = exploded_shapes

frame0 = n(BASE, D6, D8, ROD, HEAD, N12, W12)  # the frame without the press screw
frame = frame0 + n(SCREW, N16)
up = [(s, O) for s in screw_up]
def lift(shapes, vec): return [(s, vec) for s in shapes]
def at2(shapes): return [s.moved(PAIR2) for s in shapes]
def plus(p, *vecs): return tuple(p[k] + sum(v[k] for v in vecs) for k in range(3))
def seated(pn, dz=0.0): return S(pn)[0].moved(Location((0, 0, dz)))
B_IN = (0, -190, 8); T_LIFT = (0, 0, 28)        # step 9: the board in front of the nest, its first terminal above it
bc = tuple(pcb.moved(to_jig).center())
corners = [(x - pt, P.NEST_Q[0] - qt, 0) for x in P.NEST_P]                  # step 11: the nest's two front corners, on hole pair 1
SHIFT = (pt - p2, qt - q2, 0); UP2 = (0, 0, 14)
steps = [
    dict(no=1, title="PRESS THE DOWELS INTO THE BASE", subtitle="5.5 mm STANDS PROUD; DIA 6 BEHIND, DIA 8 IN FRONT, SO THE NEST ONLY FITS ONE WAY",
         base=n(BASE), custom=pick(D6, [0], (0, 0, 45)) + pick(D8, [0], (0, 0, 45))),
    dict(no=2, title="SCREW IN THE TIE RODS, LOCK WITH A NUT", subtitle="ROD END FLUSH WITH THE BASE BOTTOM; ANTI-SEIZE ON THE THREADS",
         base=n(BASE, D6, D8), custom=pick(ROD, [0, 1], (0, 0, 60)) + pick(N12, JAM, (0, 0, 205))),
    dict(no=3, title="LOWER NUTS AND WASHERS", subtitle="SET BOTH WASHER TOPS 85 mm ABOVE THE BASE, LEVEL",
         base=n(BASE, D6, D8, ROD), custom=pick(N12, JAM, O) + pick(N12, LOW, (0, 0, 70)) + pick(W12, [0, 2], (0, 0, 85))),
    dict(no=4, title="CROSSHEAD OVER THE RODS, UPPER WASHERS AND NUTS", subtitle="M16 TAPPED HOLE TO THE LEFT, OVER THE PRESS POINT",
         base=n(BASE, D6, D8, ROD), custom=pick(N12, JAM + LOW, O) + pick(W12, [0, 2], O) + pick(HEAD, [0], (0, 0, 55)) + pick(W12, [1, 3], (0, 0, 75)) + pick(N12, TOP, (0, 0, 90))),
    dict(no=5, title="PRESS SCREW WITH ITS TWO STOP NUTS", subtitle="RUN BOTH M16 NUTS UP THE SCREW FIRST, THEN SCREW IT DOWN THROUGH THE CROSSHEAD; GREASE",
         base=frame0, custom=pick(N16, [0], (0, 0, 30)) + pick(N16, [1], (0, 0, 40)) + pick(SCREW, [0], (0, 0, 130))),
    dict(no=6, title="SUPPORT BLOCKS INTO THE NEST", subtitle="LIGHT PRESS FIT, HOLES UP, FLUSH WITH THE NEST BOTTOM",
         base=n(NEST), custom=pick(BLOCK, [0, 1], (0, 0, 45))),
    dict(no=7, title="NEST ONTO THE DOWELS", subtitle="SCREW BACKED OFF; SLIDE IN FROM THE FRONT ABOVE THE DOWELS, THEN DROP ONTO THEM, HOLE PAIR 1: THE FIRST TERMINAL PLACE (J1) IS UNDER THE SCREW",
         base=frame0, ref=up + lift(S(BLOCK), (0, -190, 15)), custom=pick(NEST, [0], (0, -190, 15))),
    dict(no=8, title="SET THE STOP WITH THE GAUGE, NO BOARD",
         subtitle=f"IN FROM THE FRONT, THEN DOWN: GAUGE ON THE BARE BLOCK, CAP OVER IT, BALL (ITEM {NO[BALL]}) IN THE SEAT. SCREW DOWN TO CONTACT, RUN BOTH STOP NUTS DOWN ON THE CROSSHEAD AND LOCK THEM. BACK OFF, TAKE ALL THREE OUT",
         base=frame0 + n(NEST, BLOCK), ref=up, custom=[(NO[GAUGE], gauge_on_block, (0, -120, 8))] + pick(CAP, [0], (0, -162, 10)) + pick(BALL, [0], (0, -205, 12))),
    dict(no=9, title="FIRST TERMINAL ONTO THE BOARD, BOARD ONTO THE NEST",
         subtitle="STAND THE LOOSE TERMINAL ON ITS HOLES BY HAND, PIN TIPS IN. SCREW BACKED OFF: BOARD IN FROM THE FRONT ABOVE THE NEST, THEN DOWN, ITS EDGES AGAINST THE LEFT AND BACK STOPS",
         base=frame0 + n(NEST, BLOCK), ref=up + lift(board, B_IN) + [(T1, plus(B_IN, T_LIFT))],
         path=[[bc, plus(bc, (0, 0, B_IN[2])), plus(bc, B_IN)], [plus((0, 0, P.ZS + P.T_PCB), B_IN), plus((0, 0, P.ZS + P.T_PCB), B_IN, T_LIFT)]]),
    dict(no=10, title="CAP, THEN BALL, THEN PRESS TO THE STOP",
         subtitle=f"IN FROM THE FRONT, THEN DOWN: CAP OVER THE TERMINAL, BALL (ITEM {NO[BALL]}) IN THE CAP SEAT. TURN THE SCREW DOWN IN ONE GO UNTIL THE STOP NUT LANDS, THEN BACK IT OFF",
         base=frame0 + n(NEST, BLOCK), ref=up + lift(board, O) + [(T1, (0, 0, T_UP))],
         custom=[(NO[CAP], seated(CAP, T_UP), (0, -135, 8))] + [(NO[BALL], seated(BALL, T_UP), (0, -215, 10))]),
    dict(no=11, title="NEST TO HOLE PAIR 2, PRESS THE SECOND TERMINAL",
         subtitle="STAND THE SECOND TERMINAL ON ITS HOLES (J2 ON BOARD A, J3 ON BOARD B). LIFT THE NEST WITH THE BOARD OFF THE DOWELS, FORWARD, DOWN ON THE OTHER HOLE PAIR; CAP, BALL AND PRESS AS IN STEP 10",
         base=frame0, ref=up + lift(at2(board + [T1] + S(BLOCK)), UP2) + [(T2.moved(PAIR2), plus(UP2, (0, 0, T_UP)))],
         custom=[(NO[NEST], S(NEST)[0].moved(PAIR2), UP2)], path=[[c, plus(c, UP2), plus(c, UP2, SHIFT), plus(c, SHIFT)] for c in corners]),
]
for st in steps: st["balloon_base"] = n(BASE) if st["no"] == 1 else []
rl = os.path.join(OUT, APN + ".REVLOG.md")
if os.path.exists(rl): os.remove(rl)
revs.add_release(rl, "A", "Initial", date=datetime.date(2026, 11, 30), title=APN)
revs.add_release(rl, "B", "NEST FITS THE LARGER BOARDS; STAINLESS SCREW, NUTS, WASHERS, RODS", date=datetime.date(2026, 12, 24), title=APN)
notes = [
    "LOAD 2000 N PER TERMINAL (8 X 250 N, WURTH GUIDE); ALL PARTS CHECKED AT 2500 N.",
    "SIZES, THREADS AND TOLERANCES OF THE MADE PARTS: DRAWINGS CPDM-JIG-101 TO CPDM-JIG-106.",
    f"PRESS SCREW (ITEM {NO[SCREW]}): TURN A 90° SEAT, DIA 9, IN THE THREAD END FOR THE BALL.",
    "NEST POCKETS: LIGHT PRESS ON THE SUPPORT BLOCKS; SCRAPE THE PRINT TO FIT.",
    "THREADS DRAWN PLAIN. BOARD B SHOWN FOR REFERENCE.",
]
marks = [dict(rev="B", item=NO[NEST]), dict(rev="B", page=(121, 29), note_text="note 5")] + [dict(rev="B", bom=NO[p]) for p in (ROD, SCREW, N16, N12, W12)]
marks[0]["sheet"] = "step:6"
spec = dict(items=items, context=ctx, title="PRESS-FIT HAND PRESS (WURTH 7461084)", pn=APN, rev=REV, project="custom-pdm tooling", revlog=rl,
            source=APN + ".step", model_units="mm", stage_sheets=[steps[:4], steps[4:8], steps[8:10], steps[10:]], bom_h=1.6,
            notes=notes, rev_marks=marks)
asm.make_assembly(spec, os.path.join(OUT, APN + ".pdf"), os.path.join(OUT, APN + "_preview"))
res = json.load(open(os.path.join(OUT, APN + ".checks.json")))
print(json.dumps({k: res.get(k) for k in ("ok", "not_ballooned", "sheets", "layout_overlaps", "sheet_ref_problems")}, default=str)[:2000])

# ---- one-page printed parts list (handbuilt-cad cad-drawing rule) ----
import smooth_render
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt, matplotlib.image as mpimg
printed = [r for r in bom if "printed" in r["process"]]
fig = plt.figure(figsize=(17, 11)); fig.suptitle(f"{APN} PRINTED PARTS LIST (rev {REV}, 24/12/26)", fontsize=18, x=0.05, ha="left")
for k, r in enumerate(printed):
    png = os.path.join(OUT, r["part_number"] + "_thumb.png")
    smooth_render.render(os.path.join(PD, r["part_number"] + ".stp"), png, view="iso", edges=True, size=(1200, 900))
    ax = fig.add_axes([0.05, 0.25 - 0.0 * k, 0.45, 0.6]); ax.imshow(mpimg.imread(png)); ax.axis("off")
    fig.text(0.55, 0.78 - 0.3 * k, "\n".join([f"PART NO.  {r['part_number']}", f"TITLE  {r['name']}", f"QTY  {r['qty']}",
             f"MATERIAL  {r['material']}", f"MASS  {r['mass_g']} g if solid (less at 30 % infill)", "PRINT: flat on the bed (stops up), 0.2 mm layers,",
             "4 walls, 30 % infill, no supports (it carries no press load).", "After printing: ream the dowel holes 6.1 / 8.1 from below;",
             "scrape the two 16 x 16 pockets to a light press on the blocks."]),
             fontsize=13, va="top", family="monospace")
fig.savefig(os.path.join(OUT, APN + "-printed-parts.pdf")); fig.savefig(os.path.join(OUT, APN + "-printed-parts_preview.png"), dpi=60)
print("printed parts list", len(printed))
