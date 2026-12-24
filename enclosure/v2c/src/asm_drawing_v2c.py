"""Assembly drawing of the v2c enclosure with install-order sheets, generated FROM THE MODELS (handbuilt-cad drawing/asm.py:
B-rep hidden-line removal, BOM from the build's BOM CSV, balloons, exploded install steps with dotted lines, rev log top right).
Usage: $CAD_PY asm_drawing_v2c.py F1   (RUN_DIR; HANDBUILT_CAD = handbuilt-cad checkout, default ~/projects/handbuilt-cad)
Reads <run>/<VAR>/meta.json (placements), xref/Parts/<PN>.stp, BOM-v2c-<VAR>.csv; writes <run>/<VAR>/drawings/CPDM-ENC-100-<VAR>.pdf
(+ .checks.json, preview PNGs) and CPDM-ENC-100-<VAR>.REVLOG.md beside it.
Install order (access_v2c.py STAGES, Dan 2026-11-20): heat-sink subassembly (set-screw studs, gap pads, tie mounts, fans) ->
boards -> T5-T8 lugs -> standoffs / copper / risers / carrier / OUT1-4 lugs -> input deck, hub, harness -> lid + lid screws -> feet + foot screws (the feet cover the
corner lid screws, so the lid screws go in first). Boards are drawn as their bare PCB (largest solid of the board STEP) so the
hidden-line pass stays tractable; every other part is its full model. Never edit the PDF: change the build, re-run this."""
import os, sys, json, csv, shutil
import numpy as np
VAR = sys.argv[1] if len(sys.argv) > 1 else "F1"
HB = os.environ.get("HANDBUILT_CAD", os.path.expanduser("~/projects/handbuilt-cad"))
for d in ("drawing", "tools/render", "tools/checks", "tools"): sys.path.insert(0, os.path.join(HB, d))
import asm, revs
from build123d import import_step, Location, Compound
from OCP.gp import gp_Trsf
from OCP.TopLoc import TopLoc_Location
RUN = os.path.join(os.environ["RUN_DIR"], VAR); PD = os.path.join(RUN, "xref", "Parts"); OUT = os.path.join(RUN, "drawings")
os.makedirs(OUT, exist_ok=True)
meta = json.load(open(os.path.join(RUN, "meta.json"))); PL = meta["placements"]
APN = meta["assembly"]["name"]
bom = list(csv.DictReader(open(os.path.join(RUN, f"BOM-{meta['rev']}-{VAR}.csv"), encoding="utf-8")))
def loc(m):
    t = gp_Trsf(); t.SetValues(m[0], m[1], m[2], m[3], m[4], m[5], m[6], m[7], m[8], m[9], m[10], m[11]); return Location(TopLoc_Location(t))
SHP = {}
def part_shape(pn):
    if pn not in SHP:
        s = import_step(os.path.join(PD, pn + ".stp"))
        if pn.startswith("CPDM-PCB-"): s = max(s.solids(), key=lambda x: x.volume)        # bare PCB (see docstring)
        SHP[pn] = s
    return SHP[pn]
INST = {nm: [part_shape(p["pn"]).moved(loc(m)) for m in p["m"]] for nm, p in PL.items()}   # meta item -> placed shapes
NO = {r["part_number"]: i + 1 for i, r in enumerate(bom)}; PN_OF_NO = {n: pn for pn, n in NO.items()}
items = []
for r in bom:
    pn = r["part_number"]; shs = [s for nm, p in PL.items() if p["pn"] == pn for s in INST[nm]]
    # DRAWING-RULES 102: MFR P/N = the maker's part number of a bought item; blank for made parts, boards, harnesses and
    # SR Fasteners parts (their part number says the size) and the generic splice. Material wraps in its column.
    std = r["fastener_source"] == "sr" or r["maker"].startswith(("ISO", "DIN", "generic"))
    mfr = pn if r["kind"].startswith("bought") and not std else ""
    pad = pn in meta["gap_pads"]   # cut from sheet: the row says which sheet (full text in the BOM CSV)
    items.append(dict(item=NO[pn], qty=int(r["qty"]), pn=pn, desc=r["name"] + (", cut from 0.040 in sheet GP3000S30-0.040-02-0816" if pad else ""), mfr=mfr, mat=("Bergquist TGP 3000, silicone + fiberglass" if pad else r.get("material") or "") + (", ORDER CLASS A2-70: NOTE 5" if pn in meta["a270"] else ""), shapes=shs,
                      **({"fastener_source": "maker"} if r["fastener_source"] == "maker" else {}),   # DRAWING-RULES 104: SR Fasteners does not offer it
                      primary=pn in ("CPDM-ENC-102", f"CPDM-ENC-101-{VAR}", "CPDM-ENC-112", "CPDM-ENC-113")))
def no(nm): return NO[PL[nm]["pn"]]
def pick(*pre): return [nm for nm in PL if nm.startswith(pre)]
def mv(names, vec, only=lambda s: True):
    """custom moves: exactly the shapes of these meta items (a PN shared by two install steps moves only here); only = a filter for
    one BOM row whose pieces go in at different steps"""
    return [(no(nm), s, vec) for nm in names for s in INST[nm] if only(s)]
mid = lambda s: s.bounding_box().center()
# M4 x 6 = the four T5-T8 lug screws; M4 x 8 = four riser foot screws (heads at z 13) and four OUT1-4 lug screws on the riser seats
FOOT = lambda s: mid(s).Z < 15
LOW = lambda s: 15 <= mid(s).Z < 26                                 # OUT1-4 lug tiers, seats z 19 / 29
HIGH = lambda s: mid(s).Z >= 26
DECK = lambda s: mid(s).Z < 34                                      # M3 x 8: deck screws (seat z 33.8), under the input-board screws (39.3)
fan_ax = np.mean([s["axis"] for s in meta["screws"] if s.get("grp") == "fan"], axis=0)
FAN = tuple(float(v) for v in fan_ax * 45.0); FANS = tuple(float(v) for v in fan_ax * 80.0)
SINK = [no("heat-sink")]; BOARDS = [no(nm) for nm in pick("board-")]
scr = lambda grp: [nm for nm in PL if nm.startswith("screws_") and nm.endswith("_" + grp)]
plain_m3x8 = [nm for nm in PL if nm == "screws_ISO4762-M3x8"]
# Install steps (Dan 2026-12-21: "explode views are too busy ... hide components to make explode views follow assembly order,
# using part groups"): one part group per step, in the access_v2c.py STAGES order (heat-sink-sub, boards, harness, lid, feet).
# Each step shows only the part(s) its group mounts onto (base, by BOM item: no screws, so no not-yet-fitted screw shows) and
# explodes only its own group; everything not installed yet, and earlier parts it does not need, is hidden.
items_of = lambda *pre: list(dict.fromkeys(no(nm) for nm in pick(*pre)))
STD = items_of("standoffs-M3x25"); BARS = items_of("copper-bar", "copper-boss"); RISE = items_of("copper-risers", "carrier-", "ring-lugs")
steps = [
    # STAGE heat-sink-sub
    dict(no=1, title="STUDS (SET SCREWS), GAP PADS, TIE MOUNTS", subtitle="SET SCREWS ARE THE STUDS FOR THE STANDOFFS OF STEP 5: 5.0 INTO THE THREADED BOSSES OF THE HEAT SINK (ITEM 1, NOT SCREWS). GAP PADS CENTERED ON THE RAISED BLOCKS WITHIN 0.4, TACKIER SIDE DOWN, CLEAR OF THE BOSSES; EDGES HANG OVER ON PURPOSE, DO NOT TRIM OR FOLD (NOTE 7); TIE MOUNTS ON M3 x 6 BUTTON SCREWS",
         base=SINK, custom=mv(pick("standoff-studs-"), (0, 0, 40)) + mv(pick("gap-pads-"), (0, 0, 22)) + mv(pick("tie-points"), (0, 0, 22)) + mv(scr("tie"), (0, 0, 45))),
    dict(no=2, title="FAN-LEAD CORD GRIP, FANS, FAN SCREWS", subtitle="FAN SCREWS M3 x 16 INTO THE FAN WALL",
         base=SINK, custom=mv(pick("fan-lead-gland"), (0, 0, 30)) + mv(pick("fans-"), FAN) + mv(scr("fan"), FANS)),
    # STAGE boards
    dict(no=3, title="BOARDS ON THE GAP PADS AND STUDS", subtitle="BOARD SCREWS M3 x 8 INTO THE SINK BOSSES",
         base=SINK + items_of("gap-pads-"), custom=mv(pick("board-"), (0, 0, 40)) + mv(scr("board"), (0, 0, 75))),
    dict(no=4, title="T5-T8 LUGS AND SCREWS", subtitle="ON THEIR 12 AWG HARNESS WIRES, BEFORE THE COPPER BARS: THE BARS COVER TWO OF THE SCREWS. M4 x 6, NOT LONGER (HEAT SINK BELOW): LUBRICATE, MAX 1.2 N·m, NO IMPACT DRIVER (HEAT SINK HIDDEN FOR CLARITY)",
         base=BOARDS, custom=mv(pick("ring-lugs-T5-8"), (0, 0, 30)) + mv(pick("screws_ISO4762-M4x6"), (0, 0, 55))),
    dict(no=5, title="STANDOFFS, M6 STUDS, COPPER BARS, BOSSES, M6 SCREWS", subtitle="F-F STANDOFFS SPUN ONTO THE STUDS; M6 STUDS 9.0 INTO THE TERMINALS, 11.0 PROUD; M6 LUBRICATED, MAX 3.9 N·m, NO IMPACT DRIVER (HEAT SINK HIDDEN FOR CLARITY)",
         base=BOARDS, custom=mv(pick("standoffs-"), (0, 0, 30)) + mv(pick("screws_M6"), (0, 0, 40)) + mv(pick("copper-bar"), (0, 0, 55)) + mv(pick("copper-boss"), (0, 0, 95)) + mv(pick("screws_ISO4762-M6"), (0, 0, 120))),
    dict(no=6, title="OUT1-4 RISERS", subtitle="M4 x 8: LUBRICATE, MAX 1.2 N·m, NO IMPACT DRIVER (HEAT SINK HIDDEN FOR CLARITY)",
         base=BOARDS + BARS, custom=mv(pick("copper-risers"), (0, 0, 45)) + mv(pick("screws_ISO4762-M4x8"), (0, 0, 85), FOOT)),
    dict(no=7, title="CARRIER", subtitle="M3 x 6 INTO THE CARRIER STANDOFFS (HEAT SINK HIDDEN FOR CLARITY)",
         base=BOARDS + BARS + items_of("copper-risers"), custom=mv(pick("carrier-"), (0, 0, 45)) + mv(pick("screws_ISO4762-M3x6"), (0, 0, 85))),
    dict(no=8, title="OUT1-4 LUGS", subtitle="LOWER TWO LUGS AND SCREWS FIRST: THE UPPER LUGS COVER THEM. M4 x 8: LUBRICATE, MAX 1.2 N·m, NO IMPACT DRIVER (HEAT SINK HIDDEN FOR CLARITY)",
         base=BOARDS + BARS + items_of("copper-risers", "carrier-"), custom=mv(pick("ring-lugs-OUT"), (0, 0, 25), LOW) + mv(pick("screws_ISO4762-M4x8"), (0, 0, 40), LOW)
         + mv(pick("ring-lugs-OUT"), (0, 0, 70), HIGH) + mv(pick("screws_ISO4762-M4x8"), (0, 0, 90), HIGH)),
    dict(no=9, title="INPUT DECK AND INPUT BOARDS", subtitle="DECK SCREWS M3 x 8 INTO THE STANDOFFS FIRST: THE INPUT BOARDS COVER THEM (HEAT SINK HIDDEN FOR CLARITY)",
         base=BOARDS + STD, custom=mv(pick("input-deck"), (0, 0, 30)) + mv(plain_m3x8, (0, 0, 50), DECK) + mv(pick("input-board", "vendor-J2"), (0, 0, 85)) + mv(plain_m3x8, (0, 0, 110), lambda s: not DECK(s))),
    dict(no=10, title="USB HUB", subtitle="HUB SCREWS M2.5 x 12 THROUGH THE SPACERS",
         base=SINK, custom=mv(pick("hub-standoffs"), (0, 0, 25)) + mv(pick("vendor-hub"), (0, 0, 45)) + mv(scr("hub"), (0, 0, 70))),
    dict(no=11, title="PANEL CONNECTORS X1 / X2, USB-C BULKHEAD", subtitle="LOCK WASHERS AND PANEL NUTS INSIDE; MATING PLUGS SHOWN",
         base=SINK, custom=mv(pick("vendor-X", "vendor-plug", "usbc-"), (0, -80, 0)) + mv(pick("panel-washers"), (0, -40, 0)) + mv(pick("panel-nuts"), (0, 25, 0))),
    dict(no=12, title="OUT1-4 WIRES", subtitle="10 AWG WIRES ONTO THE OUT1-4 LUGS (HEAT SINK HIDDEN FOR CLARITY)",
         base=BOARDS + RISE, custom=mv(pick("wires-"), (0, 0, 60))),
    # STAGE harness
    dict(no=13, title="HARNESS CPDM-HAR-200", subtitle="AFTER THE DECK SCREWS, BEFORE THE LID: PADS SOLDERED, X1 / X2 CONTACTS IN FROM INSIDE, MICRO-FIT / GH PLUGGED, FAN LEADS THROUGH THE CORD GRIP",
         base=BOARDS + items_of("input-deck", "input-board", "vendor-X"), custom=mv(pick("harness-", "splices-", "fan-lead-sleeve"), (0, 0, 70)) + mv(pick("microfit-housings"), (0, -45, 105)) + mv(pick("gh-housings"), (0, 30, 120))),
    # STAGE lid
    dict(no=14, title="HEAT-SET INSERTS INTO THE LID, LID, LID SCREWS", subtitle="LID SCREWS M4 x 12 FROM BELOW - BEFORE THE FEET",
         base=SINK, custom=mv(pick("lid"), (0, 0, 130)) + mv(pick("heat-set-inserts"), (0, 0, 60)) + mv(scr("lid"), (0, 0, -70))),
    # STAGE feet
    dict(no=15, title="FEET AND FOOT SCREWS", subtitle="AFTER THE LID SCREWS: THE FEET COVER THE CORNER LID SCREWS",
         base=SINK + [no("lid")], custom=mv(pick("heat-sink-foot"), (0, 0, -45)) + mv(scr("feet"), (0, 0, -95))),
]
assert steps[4]["no"] == 5 and steps[4]["title"].startswith("STANDOFFS"), "step 1 names step 5 as the standoff step"
for st in steps: st["balloon_base"] = []
# the two M4 lengths must land in the right steps (both rows hold screws of the board power terminals): step -> (length, count)
_m4 = {st["no"]: sorted(PN_OF_NO[n] for n, s, _ in st["custom"] if PN_OF_NO[n].startswith("SSH-M4-0.7 x ") and " x 12 " not in PN_OF_NO[n]) for st in steps}
_m4 = {k: (v[0].split(" x ")[1].split()[0], len(v)) for k, v in _m4.items() if v}
assert _m4 == {4: ("6", 4), 6: ("8", 4), 8: ("8", 4)}, ("M4 screws per install step", _m4)
# the steps must obey every screw-before-part rule the access check found (access.json "order"): two T5-T8 screws lie under the copper bars
STEP = {id(s): st["no"] for st in steps for _, s, _ in st["custom"]}
SCREWS = [(mid(s), STEP[id(s)]) for nm in PL if nm.startswith("screws_ISO") for s in INST[nm] if id(s) in STEP]
bad = []
for o in json.load(open(os.path.join(RUN, "access.json"))).get("order", []):
    near = min(SCREWS, key=lambda c: (c[0].X - o["at"][0]) ** 2 + (c[0].Y - o["at"][1]) ** 2 + (c[0].Z - o["at"][2]) ** 2)[1]
    if o["before"] in INST and near > min(STEP[id(s)] for s in INST[o["before"]]): bad.append((o["screw"], o["at"], near, o["before"]))
assert not bad, f"install steps fit a part before a screw it covers: {bad}"
rl = os.path.join(OUT, APN + ".REVLOG.md")
if os.path.exists(rl): os.remove(rl)
# Each letter's date comes from its release record (DRAWING-RULES 12a), never typed here: the repo keeps the register in
# enclosure/v2c/release/<APN>.RELEASES.json (dates from the merged PRs / release records: A #46, B #110, C + D #118, E #130, F #131),
# copied beside the rev log so revs.add_release reads it; a mismatch stops the build (RevRecordError).
# run.sh runs a copy of src/ in scratch, so the record is read from the worktree (WT, set by run.sh) when given.
REL_SRC = os.path.join(os.environ["WT"], "enclosure", "v2c", "release", APN + ".RELEASES.json") if os.environ.get("WT") \
    else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "release", APN + ".RELEASES.json")
shutil.copyfile(REL_SRC, os.path.join(OUT, APN + ".RELEASES.json"))
REV_ROWS = [("A", "Initial"),
            ("B", "v2c: rebuilt from own sources (KiCad board STEPs, maker CAD); every part its own STEP with PN"),
            ("C", "Maker CAD for the Sunon fan, Phoenix 3240083 ring lug and LTW bulkhead"),
            ("D", "Separate feet, gap pads, heat-sink subassembly; fan wall 6.0; CnLinko USB-C bulkhead; standoffs on set-screw studs; board-boss taps 6.5; screw-on 168 C tie mounts; fan-lead cord grip; ruthex maker STEP; install-order sheets"),
            ("E", "Real round 3-D wires: harness subassembly CPDM-HAR-200 (one solid per wire ID) replaces the ribbon / USB placeholders; boards with the 5 V module"),
            ("F", "USB hub under X2 on M2.5 screws, right-angle USB-C plugs at the boards; real X1 / X2 cavity map; loom re-laid; wire-end parts (T5-T8 lugs, Micro-Fit / GH housings, splices, fan-lead sleeve)")]
DRAWING_REV = os.environ.get("DRAWING_REV") or None   # clerical drawing rev (e.g. F.01, DRAWING-RULES 5); unset = the newest rev-log letter
for L_, d_ in REV_ROWS: revs.add_release(rl, L_, d_, date=None, title=APN)
# DRAWING-RULES 33: triangles accumulate, so every letter after A marks what it changed (lists as released: D PR #118,
# E PR #130, F PR #131; B and C added 2026-12-15). B rebuilt every part from our own sources, so its one mark is note 4 (the
# model / STEP note) rather than every BOM row; C swapped in maker CAD with the same part numbers, so it marks those parts' rows.
def _rows(rev, *pre): return [dict(rev=rev, bom=NO[pn]) for pn in NO if pn.startswith(pre)]
def _rows_nm(rev, *pre): return [dict(rev=rev, bom=n) for n in dict.fromkeys(no(nm) for nm in pick(*pre))]   # by item name (fasteners)
REV_MARKS = ([dict(rev="B", note=4)]
             + _rows("C", "MF30101V1", "3240083")
             + _rows("D", "94868A", "1722N", "8183K", "RX-M4", "CPDM-ENC-110", "CPDM-ENC-112", "CPDM-ENC-113", "LP-16-", "CPDM-ENC-102", "CPDM-ENC-101") + _rows_nm("D", "standoff-studs-", "screws_ISO7380", "screws_ISO4762-M3x16", "screws_ISO4762-M3x6")
             + _rows("E", "CPDM-HAR-200", "CPDM-PCB-A", "CPDM-PCB-B")
             + _rows("F", "CPDM-HAR-200", "CPDM-ENC-101", "5997", "3240083", "43025-1200", "D-436-37", "GENERIC-SOLDER-SPLICE", "GHR-12V-S", "RNF-100") + _rows_nm("F", "screws_ISO4762-M2.5"))
# after note 4 (the rev B triangle marks note 4); item numbers from the BOM, never typed (ADR-2026-12-23-terminal-screws-a270)
def _items(pns): ns = [str(n) for n in sorted(NO[p] for p in pns)]; return ns[0] if len(ns) == 1 else ", ".join(ns[:-1]) + " AND " + ns[-1]
STUD6 = PL[pick("screws_M6_stud")[0]]["pn"]; M6N = [STUD6] + [p for p in meta["a270"] if "-M6-" in p]; M4N = [p for p in meta["a270"] if "-M4-" in p]
A270_NOTES = [f"ITEMS {_items(meta['a270'])}: ORDER AS STAINLESS CLASS A2-70 (ISO 3506-1), NOT 18-8; THE P/N DOES NOT STATE THE CLASS. ITEM {NO[STUD6]} (STUD) IS A2-70.",
              f"BOARD POWER TERMINALS: MAX 3.9 N·m FOR M6 (ITEMS {_items(M6N)}), 1.2 N·m FOR M4 (ITEMS {_items(M4N)}). LUBRICATE; NO IMPACT DRIVER."]
# note 7: the pads hang over the pedestals on purpose (ADR-2026-12-24-gap-pad-overhang); step 1 names this note by number
PAD_NOTE = ["GAP PADS OVERHANG THE BLOCKS ON PURPOSE (INSULATION): DO NOT TRIM."]   # one line: sheet 1 has no room for more
A270_NOTES += PAD_NOTE
assert 4 + len(A270_NOTES) == 7, "step 1 points at note 7"
# note 8 (3 lines) fits sheet 1 only because note 1 is one line: known item, accepted for release and under review (docs/enclosure-v2c.md 7d "Not fixed by this", measured on the board files)
A270_NOTES += ["KNOWN ITEM: LIVE 12 V COPPER UNDER SOLDER MASK 0.55-0.6 FROM THE 14 HEAT SINK BOARD POSTS. MEETS IPC-2221 (COATED) AND IEC 60664-1 POLLUTION DEGREE 2, NOT 3: KEEP THE BOX CLEAN AND DRY INSIDE."]
spec = dict(items=items, title=f"ENCLOSURE ASSEMBLY {VAR}", pn=APN, revlog=rl, rev=DRAWING_REV, source="custom-pdm-enclosure-v2c-F1-assembly.step",   # SOURCE box = model file name only (DRAWING-RULES 43 / 59)
            customer=False,   # title-block company box stays blank (Dan K2 a, 2026-12-22; DRAWING-RULES 43: the engine ignores spec company)
            ortho_sheet="bom",   # front / top / right size views on the first BOM sheet, as large as fits (Dan 2026-12-21; DRAWING-RULES 13c)
            model_units="mm", units="mm",   # units follow the model: build_v2c.py is designed in mm (DRAWING-RULES 43); no spec tol: the engine's ISO 2768-m assembly block
            open_hide=[no("lid"), no("heat-set-inserts-M4")] + [no(nm) for nm in scr("lid")], open_label="TRIMETRIC - LID REMOVED",
            iso_balloons={"open": []}, stage_sheets=[steps[:4], steps[4:8], steps[8:12], steps[12:]], bom_h=1.5,
            notes=["INSTALL PER {sheets:step:1..step:15}. HARNESS BEFORE LID, LID SCREWS BEFORE FEET.", "SET SCREWS (STUDS) 5.0 INTO THE M3 SINK BOSSES; F-F STANDOFFS SPUN DOWN ONTO THEM TO CLAMP THE BOARDS.",
                   "BOARDS DRAWN AS THE BARE PCB; COMPONENTS PER THE BOARD STEP.", "MODEL: build_v2c.py (build123d). THE STEP FILES GOVERN."] + A270_NOTES,
            rev_marks=REV_MARKS)
ck = asm.make_assembly(spec, os.path.join(OUT, APN + ".pdf"), os.path.join(OUT, APN + "_preview"))
res = json.load(open(os.path.join(OUT, APN + ".checks.json")))
print(json.dumps({k: res.get(k) for k in ("ok", "not_ballooned", "sheets", "sheet_order", "bom_sheets", "layout_overlaps", "sheet_refs", "sheet_ref_problems", "ortho_sheet", "ortho_scale", "ortho_warnings", "rev_marks", "rev_marks_unplaced", "rev_marks_missing", "revlog_date_problems", "units", "units_source", "units_warnings", "company_row", "dim_crossings", "fastener_finish_warnings")}, default=str)[:3000])
