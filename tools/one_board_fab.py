"""JLCPCB fab outputs + checks for the one-board PCB (reuses tools/gen_fab_jlcpcb.py unchanged).

usage (repo root, KiCad 9 python): python tools/one_board_fab.py [--kicad-cli <kicad-cli 10>]
Writes hardware/fab/one-board/ (gerbers, drill, BOM / CPL, jlcpcb-drc.txt, fab-notes.md, assembly SVG).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
args = sys.argv[1:]
if not (args == [] or (len(args) == 2 and args[0] == "--kicad-cli")):      # anything else (--help too) used to rewrite the order files
    raise SystemExit(__doc__)
cli = None
if "--kicad-cli" in args:
    i = args.index("--kicad-cli"); cli = args[i + 1]; del args[i:i + 2]
sys.argv = [sys.argv[0], "ONE"]
import gen_fab_jlcpcb as G  # noqa: E402

import copper_order as C  # noqa: E402

G.BOARDS["ONE"] = ("one-board", "one-board", "one-board")
# same copper as board B (one-board.kicad_dru / verify_copper use B's order, docs/one-board-plan.md)
C.ORDER["ONE"] = dict(C.ORDER["B"], pcb="hardware/one-board/one-board.kicad_pcb", fab="one-board",
                      why="same as board B (one-board track, 2026-12-15)")
C.FAB_TAG["one-board"] = C.FAB_TAG["ONE"] = "ONE"
if cli:
    G.CLI = cli
elif os.name != "nt":
    G.CLI = "kicad-cli"
G.main()
os._exit(0)
