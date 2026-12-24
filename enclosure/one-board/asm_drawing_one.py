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
swap('title="BOARDS ON THE GAP PADS AND STUDS"', 'title="MAIN BOARD ON THE GAP PADS AND STUDS"')
swap('MODEL: build_v2c.py (build123d)', 'MODEL: build_one.py (build123d)')
swap('THE STEP FILES GOVERN."] + A270_NOTES',
     'THE STEP FILES GOVERN."] + A270_NOTES + ([] if RELEASED else ["REVIEW COPY, NOT RELEASED."])')

if __name__ == "__main__":
    if "--check" in sys.argv:
        print("one-board drawing swaps: OK")
        sys.exit(0)
    sys.path.insert(0, SRC)
    g = {"__name__": "__main__", "__file__": os.path.join(SRC, "asm_drawing_v2c.py")}
    exec(compile(text, g["__file__"], "exec"), g)
