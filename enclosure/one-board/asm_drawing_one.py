"""Assembly drawing package of the one-board enclosure CPDM-ENC-200-F1, from the drawing script of the 3-board CPDM-ENC-100-F1
(enclosure/v2c/src/asm_drawing_v2c.py, never edited from here): same sheets, steps and notes. Own here: the names, the rev log and the
notes that differ. Never edit the PDF: change the build or the storyboard.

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
swap('REV_ROWS = [', 'REV_ROWS = [("A", "Initial"), ("B", "Lid can be fitted: 4 notches in the ground bar (CPDM-ENC-105); wire W039 re-routed; steps in the checked build order, board terminals shown"),\n            ("C", "Lid keeps 1.0 to the parts inside on the way down: input deck (CPDM-ENC-103) and riser carrier (CPDM-ENC-109) narrower, relief in the ground bar (CPDM-ENC-105)"),\n            ("D", "Input deck (CPDM-ENC-103): windows clear of its screw holes, M3 thread inserts for the input boards; heat sink and foot (CPDM-ENC-101, -112): all screw holes in full material; new board; drawing in 12 step views, joints cut from one view")]\n', end='RELEASED = ')
swap('REV_MARKS = (', 'REV_MARKS = _rows("B", "CPDM-ENC-105", "CPDM-HAR-200") + [dict(rev="B", note=1), dict(rev="B", note=3)] + _rows("C", "CPDM-ENC-103", "CPDM-ENC-105", "CPDM-ENC-109") + _rows("D", "CPDM-ENC-101", "CPDM-ENC-103", "CPDM-ENC-112", "CPDM-PCB-", "RX-M3") + [dict(rev="D", note=2), dict(rev="D", note=10)]\n', end='# after note 4')
swap('title=f"ENCLOSURE ASSEMBLY {VAR}"', 'title=f"ENCLOSURE ASSEMBLY {VAR}, ONE-BOARD PCB"')
# review copy: said in note 4, one line, so note 8 (3 lines) still ends inside the border and step 1 can point at note 7
swap('"MODEL: build_v2c.py (build123d)', '"MODEL: build_one.py (build123d)')
swap('MODEL: build_v2c.py; STEP', 'MODEL: build_one.py; STEP')

if __name__ == "__main__":
    if "--check" in sys.argv:
        print("one-board drawing swaps: OK")
        sys.exit(0)
    sys.path.insert(0, SRC)
    g = {"__name__": "__main__", "__file__": os.path.join(SRC, "asm_drawing_v2c.py")}
    exec(compile(text, g["__file__"], "exec"), g)
