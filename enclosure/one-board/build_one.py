"""Enclosure copy for the one-board PCB (Dan 2026-12-18: keep the 3-board enclosure unchanged; the big board gets its own
modified copy; nothing on the outside or the look of the enclosure changes).

This is NOT a second copy of the enclosure source: it reads enclosure/v2c/src/build_v2c.py (the released 3-board build,
never edited from here), swaps the three main boards for the one-board PCB, gives the build its own assembly number, and runs it (run_one.sh gives it its own RUN_DIR, so the v2c checks run on it unchanged). Every other part, the outside, the lid, the sink, the bars, the deck with the 3 input boards and
the wiring stay byte-for-byte what v2c builds. Box fit (docs/one-board-plan.md): the one-board outline is the three
outlines plus the two 1.75 mm seams; the seams cross nothing in the box (GH cables pass 0.5 mm above them, the board
bosses below them are supports), so no enclosure part moves.

usage (WSL): bash enclosure/one-board/run_one.sh   (build + every v2c check, own RUN_DIR)
board-ONE.step: kicad-cli pcb export step of hardware/one-board/one-board.kicad_pcb with the A / B model folders (as
export_boards.ps1 does for board A / B), placed like board B (same KiCad frame).
"""
import os
import sys

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "v2c", "src")
text = open(os.path.join(SRC, "build_v2c.py"), encoding="utf-8").read()


def swap(old, new, count=1):
    global text
    n = text.count(old)
    assert n == count, (old[:60], n)
    text = text.replace(old, new)


swap('ASM = f"CPDM-ENC-100-{VAR}"', 'ASM = f"CPDM-ENC-200-{VAR}"')
# its own assembly file name and description (never the 3-board assembly's; every shared part file keeps its name and description)
swap('AFILE = f"custom-pdm-enclosure-{REV}-{VAR}-assembly.step"', 'AFILE = f"custom-pdm-enclosure-one-board-{VAR}-assembly.step"')
swap('f"custom-pdm enclosure {REV} {VAR} assembly |', 'f"custom-pdm enclosure one-board {VAR} assembly (one main PCB, 3 MCUs) |')
swap('custom-pdm-enclosure-{REV}-{VAR}-flat"', 'custom-pdm-enclosure-one-board-{VAR}-flat"')
swap('custom-pdm-enclosure-{REV}-{VAR}-assembly-flat.step"', 'custom-pdm-enclosure-one-board-{VAR}-assembly-flat.step"')
swap('stepI = import_step(os.path.join(BOARDS, "input-board.step"))',
     'stepI = import_step(os.path.join(BOARDS, "input-board.step"))\n'
     'stepONE = import_step(os.path.join(BOARDS, "board-ONE.step"))')
swap('part("CPDM-PCB-IN",',
     'part("CPDM-PCB-ONE", stepONE, "One-board main PCB (boards A1 + A2 + B on one PCB, 3 MCUs)", '
     '"one-board track (docs/one-board-plan.md); KiCad hardware/one-board, STEP of one-board.kicad_pcb", '
     '"FR4 4-layer PCB assembly", "board", source="hardware/one-board/one-board.kicad_pcb")\n'
     'part("CPDM-PCB-IN",')
swap('item("board-B", "CPDM-PCB-B", [L(X0["B"] + 37.846, -33.274, Z_BOT)], (0.1, 0.45, 0.15))',
     'item("board-ONE", "CPDM-PCB-ONE", [L(X0["B"] + 37.846, -33.274, Z_BOT)], (0.1, 0.45, 0.15))\n'
     'CAT.pop("CPDM-PCB-A"); CAT.pop("CPDM-PCB-B")   # one-board: A / B are not in this box (every CAT part needs an item)')
swap('item("board-A1", "CPDM-PCB-A", [L(X0["A1"] + 37.846, -33.274, Z_BOT)], (0.1, 0.45, 0.15))\n', '')
swap('item("board-A2", "CPDM-PCB-A", [L(X0["A2"] + 37.846, -33.274, Z_BOT)], (0.1, 0.45, 0.15))\n', '')

# Standoffs, sleeves, the small-head screw and the heat-sink subassembly CPDM-ENC-120 are the same parts as in the 3-board enclosure since
# 2026-12-25 (ADR-2026-12-25-mf-standoffs-3board), so nothing about them is swapped here; CPDM-ENC-220 is no longer used.

if __name__ == "__main__":
    if "--check" in sys.argv:          # only prove the swaps still apply to the current build_v2c.py
        print("one-board enclosure swaps: OK")
        sys.exit(0)
    sys.path.insert(0, SRC)
    os.chdir(SRC)
    g = {"__name__": "__main__", "__file__": os.path.join(SRC, "build_v2c.py")}
    exec(compile(text, g["__file__"], "exec"), g)
