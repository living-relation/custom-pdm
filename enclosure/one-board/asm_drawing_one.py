"""Assembly drawing package of the one-board enclosure copy CPDM-ENC-200-F1, from the same drawing script as the 3-board
CPDM-ENC-100-F1 (enclosure/v2c/src/asm_drawing_v2c.py, never edited from here): same sheets, part-group steps, notes and rules;
only what names the assembly differs (file name, title, its own rev log, the board step). Never edit the PDF: change the build.

New part number, never released: rev A, "Initial" (handbuilt-cad CAD-RULES 1, DRAWING-RULES 3 and 10). The release date comes from
enclosure/one-board/release/<assembly>.RELEASES.json once the Fusion copy is made and the release filed (DRAWING-RULES 12a). While
that record does not exist the drawing prints a REVIEW COPY note and the rev row carries the day it was drawn.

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
     'RELEASED = os.path.exists(REL_SRC); REL_OUT = os.path.join(OUT, APN + ".RELEASES.json")\n'
     'if RELEASED: shutil.copyfile(REL_SRC, REL_OUT)\n'
     'elif os.path.exists(REL_OUT): os.remove(REL_OUT)')
swap('REV_ROWS = [', 'REV_ROWS = [("A", "Initial")]\n', end='DRAWING_REV = ')
swap('REV_MARKS = (', 'REV_MARKS = []\n', end='# after note 4')
swap('title=f"ENCLOSURE ASSEMBLY {VAR}"', 'title=f"ENCLOSURE ASSEMBLY {VAR}, ONE-BOARD PCB"')
swap('source="custom-pdm-enclosure-v2c-F1-assembly.step"', 'source=os.path.basename(meta["assembly"]["file"])')
swap('title="BOARDS ON THE GAP PADS AND STUDS"', 'title="MAIN BOARD ON THE GAP PADS"')
swap('subtitle="BOARD SCREWS M3 x 8 INTO THE SINK BOSSES"', 'subtitle="BOARD SCREWS M3 x 8 INTO THE SINK BOSSES. THE ONE WITH THE SMALL HEAD (4.5) GOES BESIDE THE +12 V TERMINAL OF BOARD SECTION B, NOWHERE ELSE: MAX 0.3 N·m"')
# standoffs with a built-in stud (Dan N3 b, 2026-12-24): no set screws in step 1, the standoffs go through the board in step 5
swap('title="STUDS (SET SCREWS), GAP PADS, TIE MOUNTS", subtitle="SET SCREWS ARE THE STUDS', 'title="GAP PADS, TIE MOUNTS", subtitle="', end='GAP PADS CENTERED ON')
swap('mv(pick("standoff-studs-"), (0, 0, 40)) + ', '')
swap('assert steps[4]["no"] == 5', '', end='for st in steps: st["balloon_base"]')
swap('F-F STANDOFFS SPUN ONTO THE STUDS;', 'SHRINK THE SLEEVES ON THE 25 mm STANDOFFS FIRST: FLUSH WITH THE STUD END, TOP 6 BARE; STANDOFFS THROUGH THE BOARD INTO THE HEAT SINK POSTS, TURN BY THE HEX, MAX 0.3 N·m;')
# insulating sleeves (N4 default, 2026-12-24): drawn below their standoffs in step 5 so they can be ballooned, on them in every later view
swap('STD = items_of("standoffs-M3x25")', 'STD = items_of("standoffs-M3x25", "standoff-sleeves-")')
swap('custom=mv(pick("standoffs-"), (0, 0, 30))', 'custom=mv(pick("standoffs-"), (0, 0, 34)) + mv(pick("standoff-sleeves-"), (0, 0, 4))')
# one line: sheet 1 has no room for more
swap('"SET SCREWS (STUDS) 5.0 INTO THE M3 SINK BOSSES;', '"STANDOFFS AND THE SCREWS IN THEM: MAX 0.3 N·m. STUDS GO 6.2 DEEP."', end=',\n                   "BOARDS DRAWN')
# review copy: said in note 4, one line, so note 8 (3 lines) still ends inside the border and step 1 can point at note 7
swap('"MODEL: build_v2c.py (build123d). THE STEP FILES GOVERN."]',
     '"MODEL: build_one.py (build123d). THE STEP FILES GOVERN." if RELEASED else "REVIEW COPY, NOT RELEASED. MODEL: build_one.py; STEP FILES GOVERN."]')

# notes 9 and 10, only on the one-board copy: the standoff foot beside live +12 V (ADR-2026-12-24-n4-standoff-sleeve; docs/enclosure-v2c.md 7e)
# and the bought parts with no maker model. 3 more lines: the notes start 13 mm higher, in the free space under the lid-off view.
swap('KEEP THE BOX CLEAN AND DRY INSIDE."]',
     'KEEP THE BOX CLEAN AND DRY INSIDE.",\n'
     '               "KNOWN ITEM: STANDOFF FOOT 0.74-0.93 FROM LIVE +12 V AT A1 H1, A2 H1. SLEEVE MUST SIT DOWN ON THE BOARD; KEEP THE BOX CLEAN AND DRY.",\n'
     '               f"STANDOFFS, SCREW (ITEMS {_items(FROM_SHEET)}): DRAWN FROM MAKER DATA SHEETS."]')
swap('A270_NOTES = [f"ITEMS', 'FROM_SHEET = ["24294", "005.13.908", "SNSS-M3-8-SD"]\nA270_NOTES = [f"ITEMS')
swap('ck = asm.make_assembly(', '_nb = asm.notes_block\nasm.notes_block = lambda sh, x, y, notes, **k: _nb(sh, x, y + 13, notes, **k)\nck = asm.make_assembly(')

if __name__ == "__main__":
    if "--check" in sys.argv:
        print("one-board drawing swaps: OK")
        sys.exit(0)
    sys.path.insert(0, SRC)
    g = {"__name__": "__main__", "__file__": os.path.join(SRC, "asm_drawing_v2c.py")}
    exec(compile(text, g["__file__"], "exec"), g)
