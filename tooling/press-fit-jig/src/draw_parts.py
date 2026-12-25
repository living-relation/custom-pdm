"""Part drawings (11x17, handbuilt-cad drawing/part.py) of the six made parts of CPDM-JIG-100, FROM THE MODELS in <RUN_DIR>/Parts.
Usage: RUN_DIR=<run> DRAWING_INITIALS=<requester> $CAD_PY draw_parts.py [101 102 ...]
  -> <RUN_DIR>/drawings/CPDM-JIG-1xx.pdf (+ .checks.json, previews)
Process (five machined, the nest FDM printed): the BOM's own process, an agent default, not Dan's pick
(ADR-2026-12-24-jig-part-drawings). Tolerances beside a size are the jig's design values (MADE-WITH.md), never made up here.
Points are in the drawing frame of part.py: part centred on X / Y, bottom at Z = 0. Never edit a PDF: change the model or this file."""
import os, sys, json, csv, datetime, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
HB = os.environ.get("HANDBUILT_CAD", os.path.expanduser("~/projects/handbuilt-cad"))
for d in ("drawing", "tools"): sys.path.insert(0, os.path.join(HB, d))
import part, revs
import jig_params as P

RUN = os.environ["RUN_DIR"]; PD = os.path.join(RUN, "Parts"); OUT = os.path.join(RUN, "drawings"); os.makedirs(OUT, exist_ok=True)
REPO = os.environ.get("REPO", os.path.abspath(os.path.join(HERE, "..", "..", "..")))
bom = {r["part_number"]: r for r in csv.DictReader(open(os.path.join(RUN, "BOM-CPDM-JIG-100.csv"), encoding="utf-8"))}
REV_A, REV_B = datetime.date(2026, 11, 30), datetime.date(2026, 12, 24)
PROC = {"machined": "machined", "machined (lathe)": "turned (lathe), milled", "3D printed (FDM)": "FDM"}

def ctr(rng): return (rng[0] + rng[1]) / 2
def bp(x, y, z=0.0): return (x - ctr(P.BASE_X), y - ctr(P.BASE_Y), z)          # jig XY -> base plate drawing frame
def hp(x, z=0.0): return (x - ctr(P.BASE_X), 0.0, z)                           # jig X -> crosshead
def np_(p, q, z=0.0): return (p - ctr(P.NEST_P), q - ctr(P.NEST_Q), z)         # nest frame (p, q) -> nest

D6, D8 = P.DOWEL[0][1], P.DOWEL[1][1]
# --- cap ---
CR = P.CAP_D / 2; cap_top = [("note", "top", (CR * .7071, CR * .7071, P.CAP_H), f"⌀{P.CAP_D:.1f}", 12, 12)]
def turned(h, side="left", name=""): return ("ord", "front", "v", side, (-CR if side == "left" else P.GAUGE_D / 2, 0, 0), [((-CR if side == "left" else P.GAUGE_D / 2, 0, h), name)])
# --- nest ---
(P0, P1), (Q0, Q1) = P.NEST_P, P.NEST_Q; W = P.ZS + P.WALL_UP; h = P.BOSS_HALF
T = {k: P.term_pq(k) for k in P.TERM}; o2 = np_(P0, Q0, P.SLAB)
sq = lambda t, sx, sy, z: np_(T[t][0] + sx * h, T[t][1] + sy * h, z)
zt = {"J1": P.SLAB, "J2": W}                    # pocket edges as seen from above: J2's left and top edges cut into the walls
top_u = [(np_(-P.EDGE_CL, Q0, W), "WALL FACE")] + [(sq(t, sx, -1, z), f"POCKET {w}") for sx, w in ((-1, "LEFT"), (1, "RIGHT"))
         for t, z in (("J2", W if sx < 0 else P.SLAB), ("J1", P.SLAB))] + [(np_(u, -v, P.ZS), "PADS") for u, v in (P.PADS[1], P.PADS[3])]
top_v = [(sq(t, -1, sy, zt[t]), f"POCKET {w}") for t in ("J1", "J2") for sy, w in ((-1, "BOTTOM"), (1, "TOP"))]
pads_v = [(np_(u, -v, P.ZS), "PAD") for u, v in P.PADS] + [(np_(P1, P.EDGE_CL, W), "WALL FACE")]
bot_u = [(np_(T[t][0] + D6[0], T[t][1] + D8[1]), "HOLES") for t in ("J2", "J1")]
bot_v = [(np_(T[t][0] + d[0], T[t][1] + d[1]), "HOLE") for t in P.TERM for d in (D6, D8)]
PETG_NOTES = ["PRINT FLAT ON THE BED, WALLS UP, 0.2 LAYERS, NO SUPPORTS.", "SIZES NOT SHOWN ARE DEFINED BY THE 3D MODEL.", "REAM THE ⌀6.1 AND ⌀8.1 HOLES AFTER PRINTING."]

SPECS = {
    "101": dict(title="BASE PLATE", threads={P.ROD_TAP: {"thread": "M12x1.75-6H", "at": [bp(x, 0) for x in P.ROD_X]}},
                hole_text={("Z", 6.0): "⌀6 H7 ↧12.0", ("Z", 8.0): "⌀8 H7 ↧12.0"}),
    "102": dict(title="CROSSHEAD", threads={P.SCREW_TAP: {"thread": "M16x2-6H", "at": [hp(0)]}}),
    "103": dict(title="PRESS CAP", hide_views=["right"], overall=False, hole_callouts=False, ordinates=False, dims=cap_top + [turned(P.CAP_H)],
                sizes_ok=[("Z", P.CAP_POCKET_H), ("Z", P.CAP_POCKET_H + P.CAP_RELIEF_H)],
                extra_sheets=[dict(views=["section", "top", "right", "bottom"], hide_views=["right"], section=dict(slot="front", origin=(0, 0, 0), label="A-A"), max_hole_groups=9, hole_callouts=True,
                                   dims=[("note", "top", (-P.CSK_D / 2 * .7071, P.CSK_D / 2 * .7071, P.CAP_H), f"⌵ ⌀{P.CSK_D:.1f} X 90°", -18, 14)])]),
    "104": dict(title="STOP SETTING GAUGE", hide_views=["right"], overall=False, typed_sizes=[dict(size_mm=P.GAUGE_H, decimals=2, unit="mm")],
                dims=[("note", "top", (P.GAUGE_D / 2 * .7071, P.GAUGE_D / 2 * .7071, P.GAUGE_H), f"⌀{P.GAUGE_D:.1f}", 12, 12), turned(P.GAUGE_H, "right", "±0.02")]),
    "105": dict(title="NEST, BOARDS A AND B", ordinates=True, hole_callouts=False, notes=PETG_NOTES,
                extra_sheets=[
                    dict(hide_views=["front", "right"], view_at={"top": (190, 160)}, scale=1.5, dims=[
                        ("ord", "top", "u", "below", np_(P0, Q0), top_u), ("ord", "top", "v", "left", np_(P0, Q0), top_v),
                        ("ord", "top", "v", "right", np_(P1, Q0), pads_v),
                        ("note", "top", sq("J2", .5, 1, W), f"2X POCKET {2 * h:.1f} X {2 * h:.1f} THRU", 14, 24),
                        ("note", "top", np_(P.PADS[2][0], -P.PADS[2][1] + P.PAD_D / 2, P.ZS), f"4X PAD ⌀{P.PAD_D:.1f}", 14, 40)]),
                    dict(views=["front", "top", "right", "bottom"], hide_views=["top", "right"], view_at={"bottom": (190, 128), "front": (190, 233)}, scale=1.25, hole_view={"Z": "bottom"}, hole_callouts=True, max_hole_groups=9, dims=[
                        ("ord", "bottom", "u", "below", np_(P0, Q1), bot_u), ("ord", "bottom", "v", "left", np_(P0, Q1), bot_v),
                        ("ord", "front", "v", "right", np_(P1, Q0), [(np_(P1, Q0, P.SLAB), "FLOOR TOP"), (np_(P1, Q0, P.ZS), "PAD TOP"), (np_(P1, Q0, W), "WALL TOP")])]),
                ]),
    "106": dict(title="SUPPORT BLOCK", min_hole=1.0, overall=False, typed_sizes=[dict(size_mm=P.ZS, decimals=2, unit="mm")],
                hide_views=["right"], hole_text={("Z", round(P.SUPPORT_HOLE, 1)): "⌀1.75 +0.10/-0.00 ↧6.0"},
                dims=[("ord", "front", "v", "right", (h, -h, 0), [((h, -h, P.ZS), "±0.02")]), ("lin", "top", (-h, -h, P.ZS), (h, -h, P.ZS), "h", "below"),
                      ("lin", "top", (-h, -h, P.ZS), (-h, h, P.ZS), "v", "left")]),
}
REV_MARKS = {"105": [dict(rev="B", page=(x, y), sheet=k) for k, x, y in ((1, 158, 88), (1, 275, 88), (2, 212, 255), (2, 318, 243), (3, 237, 207), (3, 305, 138))]}


def draw(n):
    pn = f"CPDM-JIG-{n}"; r = bom[pn]; sp = dict(SPECS[n])
    rl = os.path.join(OUT, pn + ".REVLOG.md")
    if os.path.exists(rl): os.remove(rl)
    revs.add_release(rl, "A", "Initial", date=REV_A, title=pn)
    if n == "105": revs.add_release(rl, "B", "FITS THE LARGER BOARDS (A 72.64, B 111.64 X 96.80)", date=REV_B, title=pn)
    spec = dict(file=os.path.join(PD, pn + ".stp"), pn=pn, material=r["material"].upper(), process=PROC[r["process"]], process_confirmed=True,
                revlog=rl, model_units="mm", project_dir=REPO, **sp)
    if n in REV_MARKS: spec["rev_marks"] = REV_MARKS[n]
    pdf = os.path.join(OUT, pn + ".pdf")
    part.make_part(spec, pdf, None, os.path.join(OUT, pn + "_preview"))
    ck = json.load(open(os.path.join(OUT, pn + ".checks.json")))
    print(pn, json.dumps({k: ck.get(k) for k in ("ok", "sheets", "layout_overlaps", "sizes_missing", "unclear_dims", "drafting_warnings", "hole_flags",
          "typed_sizes_differ", "no_tolerance_row", "naming_warnings", "added_tolerances", "radii_not_shown", "dim_crossings", "notes_refused") if ck.get(k) not in (None, [], {})}, default=str), flush=True)


if __name__ == "__main__":
    for n in sys.argv[1:] or SPECS: draw(n)
