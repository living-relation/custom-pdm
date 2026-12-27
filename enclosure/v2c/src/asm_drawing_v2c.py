"""Assembly drawing of the v2c enclosure with install-order sheets, generated FROM THE MODELS (handbuilt-cad drawing/asm.py:
B-rep hidden-line removal, BOM from the build's BOM CSV, balloons, exploded install steps with dotted lines, rev log top right).
Usage: $CAD_PY asm_drawing_v2c.py F1   (RUN_DIR; HANDBUILT_CAD = handbuilt-cad checkout, default ~/projects/handbuilt-cad)
Reads <run>/<VAR>/meta.json (placements), xref/Parts/<PN>.stp, BOM-v2c-<VAR>.csv; writes <run>/<VAR>/drawings/CPDM-ENC-100-<VAR>.pdf
(+ .checks.json, preview PNGs) and CPDM-ENC-100-<VAR>.REVLOG.md beside it.
Install steps = the build order of storyboard_v2c.py, which order_check_v2c.py must have passed on this very run, in its grouped views (views():
a few step views to a sheet as on drawing F.03, Dan 2026-12-25), then one sheet with the joints cut open. Boards are drawn as the bare
PCB + their threaded power terminals + the plug sockets, so nothing looks bolted to a bare board; every other part is its full model.
Never edit the PDF: change the build or the storyboard, re-run this. The one-board drawing is this script with a few words swapped
(enclosure/one-board/asm_drawing_one.py)."""
import os, sys, json, csv, shutil
VAR = sys.argv[1] if len(sys.argv) > 1 else "F1"
HB = os.environ.get("HANDBUILT_CAD", os.path.expanduser("~/projects/handbuilt-cad"))
for d in ("drawing", "tools/render", "tools/checks", "tools"): sys.path.insert(0, os.path.join(HB, d))
import asm, revs
import step_views as SV, storyboard_v2c as SB, joint_views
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
# threaded power terminals on each board, by the size of their solid in the board STEP: Wurth 7461084 (M6 press-fit), 74650074R (M4); then the plug sockets
M6_TERM, M4_TERM = (10.0, 10.0, 17.0), (7.0, 7.0, 5.5); TERMINALS = {"CPDM-PCB-A": {M6_TERM: 2}, "CPDM-PCB-B": {M6_TERM: 2, M4_TERM: 8}, "CPDM-PCB-ONE": {M6_TERM: 6, M4_TERM: 8}}
SOCKETS = [(4.9, 18.3, 4.2), (9.0, 9.1, 3.2), (9.0, 9.2, 5.6)]
SHP = {}
def part_shape(pn):
    if pn not in SHP:
        s = import_step(os.path.join(PD, pn + ".stp"))
        if pn.startswith("CPDM-PCB-"): s = SV.board_shape(s, TERMINALS.get(pn, {}), SOCKETS)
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
scr = lambda grp: [nm for nm in PL if nm.startswith("screws_") and nm.endswith("_" + grp)]
_book = SB.steps(PL); _oc = json.load(open(os.path.join(RUN, "order_check.json")))
assert [q["title"] for q in _oc["steps"]] == [q["title"] for q in _book] and not _oc["hits"] and not _oc["blocked_tools"], "the build order has not passed order_check_v2c.py"
assert os.path.getmtime(os.path.join(RUN, "order_check.json")) > os.path.getmtime(os.path.join(RUN, "meta.json")), "order_check.json is older than the model"
VIEWS = SB.views(PL); BOOK = SV.Storyboard(SV.placed(meta, part_shape, no, loc), VIEWS); SB.check_views(VIEWS, _book, BOOK.P.values()); JNO = len(VIEWS) + 1
for _s in VIEWS: _s["text"] = _s["text"].replace("{note:pads}", "NOTE 7")
STEPS = BOOK.engine_steps() + [joint_views.group(JNO)]
SV.install(asm, os.environ.get("VIEW_CACHE"))
json.dump([dict(no=s["no"], title=s["title"], sheet=s["sheet"], steps=s["steps"], **s["_book"]) for s in VIEWS], open(os.path.join(OUT, "storyboard.json"), "w"), indent=1)
rl = os.path.join(OUT, APN + ".REVLOG.md")
if os.path.exists(rl): os.remove(rl)
# Each letter's date comes from its release record (DRAWING-RULES 12a), never typed here: the repo keeps the register in
# enclosure/v2c/release/<APN>.RELEASES.json (dates from the merged PRs / release records: A #46, B #110, C + D #118, E #130, F #131),
# copied beside the rev log so revs.add_release reads it; a mismatch stops the build (RevRecordError).
# run.sh runs a copy of src/ in scratch, so the record is read from the worktree (WT, set by run.sh) when given.
REL_SRC = os.path.join(os.environ["WT"], "enclosure", "v2c", "release", APN + ".RELEASES.json") if os.environ.get("WT") \
    else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "release", APN + ".RELEASES.json")
REL_OUT = os.path.join(OUT, APN + ".RELEASES.json"); shutil.copyfile(REL_SRC, REL_OUT)
REV_ROWS = [("A", "Initial"),
            ("B", "v2c: rebuilt from own sources (KiCad board STEPs, maker CAD); every part its own STEP with PN"),
            ("C", "Maker CAD for the Sunon fan, Phoenix 3240083 ring lug and LTW bulkhead"),
            ("D", "Separate feet, gap pads, heat-sink subassembly; fan wall 6.0; CnLinko USB-C bulkhead; standoffs on set-screw studs; board-boss taps 6.5; screw-on 168 C tie mounts; fan-lead cord grip; ruthex maker STEP; install-order sheets"),
            ("E", "Real round 3-D wires: harness subassembly CPDM-HAR-200 (one solid per wire ID) replaces the ribbon / USB placeholders; boards with the 5 V module"),
            ("F", "USB hub under X2 on M2.5 screws, right-angle USB-C plugs at the boards; real X1 / X2 cavity map; loom re-laid; wire-end parts (T5-T8 lugs, Micro-Fit / GH housings, splices, fan-lead sleeve)"),
            ("G", "Lid can be fitted and keeps 1.0 on the way down: 4 notches and a relief in the ground bar (CPDM-ENC-105), input deck (CPDM-ENC-103) and riser carrier (CPDM-ENC-109) narrower; larger gap pads; stainless screws, at the board terminals M6 x 14, M4 x 6 (T5-T8), M4 x 8 (T1-T4), uncut stud; wire W039 re-routed; X1 shell material corrected; steps in the checked build order"),
            ("H", "Input deck (CPDM-ENC-103): windows clear of its screw holes, M3 thread inserts for the input boards; one-piece male-female standoffs with sleeves; heat sink and foot (CPDM-ENC-101, -112): all screw holes in full material; small-head screw at board B; new boards; drawing in 12 step views, joints cut from one view")]
RELEASED = REV_ROWS[-1][0] in json.load(open(REL_SRC))   # no release date yet for the newest letter = review copy
DRAWING_REV = os.environ.get("DRAWING_REV") or None   # clerical drawing rev (e.g. F.01, DRAWING-RULES 5); unset = the newest rev-log letter
for L_, d_ in REV_ROWS: revs.add_release(rl, L_, d_, date=None, title=APN)
# DRAWING-RULES 57: the row of a letter that is not approved yet (no release record) carries no date: its date is the approval's
_rel = json.load(open(REL_SRC)); _t = open(rl, encoding="utf-8").read().split("\n")
open(rl, "w", encoding="utf-8").write("\n".join(l.rstrip().rsplit("|", 2)[0] + "|  |" if l.startswith("| ") and l.split("|")[1].strip() in {r for r, _ in REV_ROWS} - set(_rel) else l for l in _t))
# DRAWING-RULES 33: triangles accumulate, so every letter after A marks what it changed (lists as released: D PR #118,
# E PR #130, F PR #131; B and C added 2026-12-15). B rebuilt every part from our own sources, so its one mark is note 4 (the
# model / STEP note) rather than every BOM row; C swapped in maker CAD with the same part numbers, so it marks those parts' rows.
def _rows(rev, *pre): return [dict(rev=rev, bom=NO[pn]) for pn in NO if pn.startswith(pre)]
def _rows_nm(rev, *pre): return [dict(rev=rev, bom=n) for n in dict.fromkeys(no(nm) for nm in pick(*pre))]   # by item name (fasteners)
REV_MARKS = ([dict(rev="B", note=4)]
             + _rows("C", "MF30101V1", "3240083")
             + _rows("D", "94868A", "1722N", "8183K", "RX-M4", "CPDM-ENC-110", "CPDM-ENC-112", "CPDM-ENC-113", "LP-16-", "CPDM-ENC-102", "CPDM-ENC-101") + _rows_nm("D", "standoff-studs-", "screws_ISO7380", "screws_ISO4762-M3x16", "screws_ISO4762-M3x6")
             + _rows("E", "CPDM-HAR-200", "CPDM-PCB-A", "CPDM-PCB-B")
             + _rows("F", "CPDM-HAR-200", "CPDM-ENC-101", "5997", "3240083", "43025-1200", "D-436-37", "GENERIC-SOLDER-SPLICE", "GHR-12V-S", "RNF-100") + _rows_nm("F", "screws_ISO4762-M2.5")
             # G: the four changed made parts and the pads; every screw, set screw and stud (stainless, new part numbers); the wires; notes 1, 3 and 5 to 9
             + _rows("G", "CPDM-ENC-103", "CPDM-ENC-105", "CPDM-ENC-109", "CPDM-ENC-110", "CPDM-HAR-200") + [m for m in _rows_nm("G", "screws_", "standoff-studs-") if m["bom"] != NO.get("SNSS-M3-8-SD")]   # the small-head screw is new in H
             + [dict(rev="G", note=n) for n in (1, 3, 5, 6, 7, 8, 9)]
             # H: the deck and its inserts, heat sink and foot, the standoffs with their sleeves and studs, the small-head screw (one normal M3 x 8 less), the boards; notes 2, 9 and 10
             + _rows("H", "CPDM-ENC-101", "CPDM-ENC-103", "CPDM-ENC-112", "CPDM-PCB-", "RX-M3", "24294", "005.13.908", "HSTTK25", "SNSS", "SSH-M3-0.5 x 8") + [dict(rev="H", note=n) for n in (2, 9, 10)])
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
A270_NOTES += ["KNOWN ITEM: LIVE 12 V COPPER UNDER SOLDER MASK 0.55-0.6 FROM THE 14 HEAT SINK BOSSES UNDER THE BOARDS. MEETS IPC-2221 (COATED) AND IEC 60664-1 POLLUTION DEGREE 2, NOT 3: KEEP IT CLEAN AND DRY."]
H1_TEXT = "+12 V AT A1 H1, A2 H1. SEAT"   # kept on one line (no-break spaces, put in where the notes are drawn), so both lines of note 9 stay short: room beside it for two revision triangles
# note 9: the round foot of the standoff at H1 of boards A, beside the +12 V terminal: 0.93 along the board, 0.74 if the sleeve's end sits loose (docs/enclosure-v2c.md 7e, 7h)
FROM_SHEET = ["24294", "005.13.908", "SNSS-M3-8-SD", "HSTTK25-48-Q", "RX-M3x5.7"]
A270_NOTES += [f"KNOWN ITEM: STANDOFF FOOT 0.74-0.93 FROM LIVE {H1_TEXT} THE SLEEVE ON THE BOARD.",
               f"ITEMS {_items(FROM_SHEET)}: DRAWN FROM MAKER DATA SHEETS."]
NOTES_UP = 22   # room for notes 9 and 10: the notes start higher, in the free space under the lid-off view

spec = dict(items=items, title=f"ENCLOSURE ASSEMBLY {VAR}", pn=APN, revlog=rl, rev=DRAWING_REV, source=os.path.basename(meta["assembly"]["file"]),   # SOURCE box = model file name only (DRAWING-RULES 43 / 59)
            standards_read={"ISO 3506": "https://assets.eu.ctfassets.net/0vp0u5uh75zd/4x0XlZ4jmVDayHkCwm6bJa/9e75bd94ce96f715cfaf56a06860ebc5/029_038_Stainless_steel_fasteners_Fastening_EN_01_2025.pdf",      # Bossard's summary: class A2-70, 700 N/mm2
                            "IPC-2221": "https://www.smpspowersupply.com/ipc2221pcbclearance.html",      # a summary of table 6-1: coated, 50 V peak, 0.13 mm
                            "IEC 60664-1": "https://www.ti.com/lit/pdf/slup419"},      # TI's summary, tables 4 and 5 (docs/enclosure-v2c.md 7c)
            file=os.environ.get("ASM_STEP"),   # the filed assembly STEP: the template reads its tree for sub-assemblies (DRAWING-RULES 102b); nothing is drawn from it
            customer=False,   # title-block company box stays blank (Dan K2 a, 2026-12-22; DRAWING-RULES 43: the engine ignores spec company)
            ortho_sheet="bom",   # front / top / right size views on the first BOM sheet, as large as fits (Dan 2026-12-21; DRAWING-RULES 13c)
            model_units="mm", units="mm",   # units follow the model: build_v2c.py is designed in mm (DRAWING-RULES 43); no spec tol: the engine's ISO 2768-m assembly block
            open_hide=[no("lid"), no("heat-set-inserts-M4")] + [no(nm) for nm in scr("lid")], open_label="TRIMETRIC - LID REMOVED",
            iso_balloons={"open": []}, stage_sheets=STEPS, bom_h=1.5,
            notes=[f"BUILD IN THE ORDER OF THE STEPS, {{sheets:step:1..step:{len(VIEWS)}}}.", f"MALE-FEMALE STANDOFFS (ITEMS {_items(['24294', '005.13.908'])}): STUD THROUGH THE BOARD, 6.2 INTO THE HEAT SINK BOSS. MAX 0.3 N·m, SCREWS TOO.",
                   "LUGS, RISERS, BARS BOLT TO THREADED TERMINALS IN THE BOARD (WURTH 7461084 M6, 74650074R M4), NEVER TO THE BARE BOARD: SEE {sheet:step:%d}. OF THE OTHER BOARD PARTS ONLY PLUG SOCKETS ARE SHOWN." % JNO, "MODEL: build_v2c.py (build123d). THE STEP FILES GOVERN." if RELEASED else "REVIEW COPY, NOT RELEASED. MODEL: build_v2c.py; STEP FILES GOVERN."] + A270_NOTES,
            rev_marks=REV_MARKS)
joint_views.install(asm, BOOK, INST, no, meta["m6_joint"]["bar_screw_in_terminal"], meta["m4_joint"]["lugs_T5_T8"]["thread_used"], 6.23, "WIRES AND RIBBON PLUGS")
_nb = asm.notes_block
asm.notes_block = lambda sh, x, y, notes, **k: _nb(sh, x, y + NOTES_UP, [n.replace(H1_TEXT, H1_TEXT.replace(" ", "\u00a0")) for n in notes], **k)
ck = asm.make_assembly(spec, os.path.join(OUT, APN + ".pdf"), os.path.join(OUT, APN + "_preview"))
res = json.load(open(os.path.join(OUT, APN + ".checks.json")))
print(json.dumps({k: res.get(k) for k in ("ok", "not_ballooned", "sheets", "sheet_order", "bom_sheets", "layout_overlaps", "sheet_refs", "sheet_ref_problems", "ortho_sheet", "ortho_scale", "ortho_warnings", "rev_marks", "rev_marks_unplaced", "rev_marks_missing", "revlog_date_problems", "units", "units_source", "units_warnings", "company_row", "dim_crossings", "fastener_finish_warnings")}, default=str)[:3000])
