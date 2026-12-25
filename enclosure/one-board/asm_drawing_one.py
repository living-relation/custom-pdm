"""Assembly drawing package of the one-board enclosure CPDM-ENC-200-F1, from the drawing script of the 3-board CPDM-ENC-100-F1
(enclosure/v2c/src/asm_drawing_v2c.py, never edited from here): same sheet 1, BOM sheets and notes. Own here: the names, the rev log, and
since rev B the install steps, which are the build order that enclosure/v2c/src/order_check_v2c.py proved on this very model, and the
power terminals drawn on the board. Never edit the PDF: change the build or the storyboard.

Release dates come from enclosure/one-board/release/<assembly>.RELEASES.json (DRAWING-RULES 12a).

usage (WSL, after run_one.sh, same environment): $CAD_PY <copy>/asm_drawing_one.py F1     --check: only prove the swaps still apply
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "v2c", "src")
text = open(os.path.join(SRC, "asm_drawing_v2c.py"), encoding="utf-8").read()


def swap(old, new, end=None):
    """replace the one place `old` stands; with `end`, everything from `old` up to (not including) `end`"""
    global text
    assert text.count(old) == 1, (old[:60], text.count(old))
    i = text.index(old)
    j = text.index(end, i) if end else i + len(old)
    text = text[:i] + new + text[j:]


swap('REL_SRC = os.path.join(os.environ["WT"], "enclosure", "v2c", "release"',
     'REL_SRC = os.path.join(os.environ["WT"], "enclosure", "one-board", "release"')
swap('shutil.copyfile(REL_SRC, os.path.join(OUT, APN + ".RELEASES.json"))',
     'REL_OUT = os.path.join(OUT, APN + ".RELEASES.json"); shutil.copyfile(REL_SRC, REL_OUT)')
swap('REV_ROWS = [', 'REV_ROWS = [("A", "Initial"), ("B", "Lid can be fitted: 4 notches in the ground bar (CPDM-ENC-105); wire W039 re-routed; steps in the checked build order, board terminals shown")]\nRELEASED = REV_ROWS[-1][0] in json.load(open(REL_SRC))   # no release date yet for the newest letter = review copy\n', end='DRAWING_REV = ')
swap('REV_MARKS = (', 'REV_MARKS = _rows("B", "CPDM-ENC-105", "CPDM-HAR-200") + [dict(rev="B", note=1), dict(rev="B", note=3)]\n', end='# after note 4')
swap('title=f"ENCLOSURE ASSEMBLY {VAR}"', 'title=f"ENCLOSURE ASSEMBLY {VAR}, ONE-BOARD PCB"')
swap('source="custom-pdm-enclosure-v2c-F1-assembly.step"', 'source=os.path.basename(meta["assembly"]["file"])')
# rev B: the power terminals and the plug sockets of the boards are drawn, so no lug, riser or bar looks bolted to a bare board. Sizes from
# the board STEP: Wurth 7461084 M6 press-fit (6) and Wurth 74650074R M4 (8); the vertical plug sockets where the harness plugs in
swap('if pn.startswith("CPDM-PCB-"): s = max(s.solids(), key=lambda x: x.volume)        # bare PCB (see docstring)',
     'if pn.startswith("CPDM-PCB-"): s = SV.board_shape(s, {(10.0, 10.0, 17.0): 6, (7.0, 7.0, 5.5): 8} if pn == "CPDM-PCB-ONE" else {},\n'
     '                                                          [(4.9, 18.3, 4.2), (9.0, 9.1, 3.2), (9.0, 9.2, 5.6)])   # PCB, power terminals, plug sockets')
swap('import asm, revs\n', 'import asm, revs\nimport step_views as SV, storyboard_v2c as SB\n')
# rev B: the install steps are the checked build order (storyboard_v2c.py; order_check_v2c.py must have passed on this very run)
swap('# Install steps (Dan 2026-12-21:', '''_oc = json.load(open(os.path.join(RUN, "order_check.json"))); assert len(_oc["steps"]) == 22 and not _oc["hits"] and not _oc["blocked_tools"], "the build order has not passed order_check_v2c.py"
assert os.path.getmtime(os.path.join(RUN, "order_check.json")) > os.path.getmtime(os.path.join(RUN, "meta.json")), "order_check.json is older than the model"
_book = SB.steps(PL)
for _s in _book: _s["text"] = _s["text"].replace("{note:pads}", "NOTE 7")
BOOK = SV.Storyboard(SV.placed(meta, part_shape, no, loc), _book); STEPS = BOOK.engine_steps(); steps = [s for sh in STEPS for s in sh]
SV.install(asm, os.environ.get("VIEW_CACHE"))
import joint_views; joint_views.install(asm, INST, no, meta["m6_joint"]["bar_screw_in_terminal"], meta["m4_joint"]["lugs_T5_T8"]["thread_used"])
json.dump([dict(no=s["no"], title=s["title"], sheet=s["sheet"], **s["_book"]) for s in _book], open(os.path.join(OUT, "storyboard.json"), "w"), indent=1)
items_of = lambda *pre: list(dict.fromkeys(no(nm) for nm in pick(*pre)))
''', end='rl = os.path.join(OUT, APN + ".REVLOG.md")')
swap('stage_sheets=[steps[:4], steps[4:8], steps[8:12], steps[12:]]', 'stage_sheets=STEPS')
swap('INSTALL PER {sheets:step:1..step:15}. HARNESS BEFORE LID, LID SCREWS BEFORE FEET.', 'BUILD IN THE ORDER OF THE STEPS, {sheets:step:1..step:22}.')
swap('"BOARDS DRAWN AS THE BARE PCB; COMPONENTS PER THE BOARD STEP."',
     '"LUGS, RISERS AND BARS BOLT TO THE THREADED POWER TERMINALS FITTED TO THE BOARD (WURTH 7461084 M6 PRESS-FIT, 74650074R M4), NEVER TO THE BARE BOARD: SEE {sheet:bom}. OTHER BOARD PARTS ARE NOT SHOWN, EXCEPT PLUG SOCKETS."')
# one line: sheet 1 has no room for more
swap('"SET SCREWS (STUDS) 5.0 INTO THE M3 SINK BOSSES;', '"STANDOFFS AND THE SCREWS IN THEM: MAX 0.3 N·m. STUDS GO 6.2 DEEP."', end=',\n                   "LUGS, RISERS')
# review copy: said in note 4, one line, so note 8 (3 lines) still ends inside the border and step 1 can point at note 7
swap('"MODEL: build_v2c.py (build123d). THE STEP FILES GOVERN."]',
     '"MODEL: build_one.py (build123d). THE STEP FILES GOVERN." if RELEASED else "REVIEW COPY, NOT RELEASED. MODEL: build_one.py; STEP FILES GOVERN."]')

# notes 9 and 10, only on the one-board copy: the standoff foot beside live +12 V (ADR-2026-12-24-n4-standoff-sleeve; docs/enclosure-v2c.md 7e)
# and the bought parts with no maker model. 3 more lines: the notes start 16 mm higher, in the free space under the lid-off view.
swap('KEEP THE BOX CLEAN AND DRY INSIDE."]',
     'KEEP THE BOX CLEAN AND DRY INSIDE.",\n'
     '               "KNOWN ITEM: STANDOFF FOOT 0.74-0.93 FROM LIVE +12 V AT A1 H1, A2 H1. SLEEVE MUST SIT DOWN ON THE BOARD.",\n'
     '               f"STANDOFFS, SCREW (ITEMS {_items(FROM_SHEET)}): DRAWN FROM MAKER DATA SHEETS."]')
swap('A270_NOTES = [f"ITEMS', 'FROM_SHEET = ["24294", "005.13.908", "SNSS-M3-8-SD"]\nA270_NOTES = [f"ITEMS')
# DRAWING-RULES 57: the rev log row of a letter that is not approved yet carries no date (its date is the approval's)
swap("def _rows(rev, *pre)", """if not RELEASED:
    _t = open(rl, encoding="utf-8").read(); _d = _t.rstrip().rsplit("|", 2); open(rl, "w", encoding="utf-8").write(_d[0] + "|  |\\n")
def _rows(rev, *pre)""")
swap('ck = asm.make_assembly(', '_nb = asm.notes_block\nasm.notes_block = lambda sh, x, y, notes, **k: _nb(sh, x, y + 16, notes, **k)\nck = asm.make_assembly(')

if __name__ == "__main__":
    if "--check" in sys.argv:
        print("one-board drawing swaps: OK")
        sys.exit(0)
    sys.path.insert(0, SRC)
    g = {"__name__": "__main__", "__file__": os.path.join(SRC, "asm_drawing_v2c.py")}
    exec(compile(text, g["__file__"], "exec"), g)
