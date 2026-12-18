"""Run a sim/heat script on the one-board geometry (docs/one-board-plan.md), leaving the 3-board model unchanged.

usage: HEAT_GEOM=revF python3 -I tools/one_board_heat.py <mesh_heat.py | run_cases.py | report_revf.py> [args ...]

The one-board PCB is the three boards joined across the two 1.75 mm seams (tools/one_board_pcb.py: same parts and
copper, the board outlines merged, seam copper on In1 GND and B.Cu +12V). Here each seam is split between its two
neighbours, so the three board slabs touch and conduct into each other; every load, chip, pedestal, boss and the sink
stay as in revF. Heat per board stays the same total (run_cases spreads it over the slab volume from groups.json).
"""
import os
import runpy
import sys

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sim", "heat")   # kept out of sim/heat so heat-sim outputs do not read as stale
sys.path.insert(0, HERE)
import geometry as G  # noqa: E402

ORDER = ("B", "A1", "A2")
for left, right in zip(ORDER, ORDER[1:]):
    gap = G.BOARD_X0[right] - (G.BOARD_X0[left] + G.BOARD_W[left])
    assert 1.0 < gap < 2.5, (left, right, gap)
    G.BOARD_W[left] += gap / 2
    G.BOARD_X0[right] -= gap / 2
    G.BOARD_W[right] += gap / 2
G.ONE_BOARD = True

script = sys.argv[1]
sys.argv = [os.path.join(HERE, script)] + sys.argv[2:]
runpy.run_path(sys.argv[0], run_name="__main__")
