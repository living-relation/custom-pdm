# One-board redesign (parallel track)

Status: Phase 1 built (branch `claude/project-thread-4f5e6o`, 2026-12-15). Nothing ordered; the order hold stands.

## Scope (Dan, 2026-12-15)
- A parallel redesign that does not touch the existing 3-board design and fits the same footprint, so it uses the same enclosure (Dan, 2026-12-15 12:19 UTC).
- Dan's pick on the scope card (12:20 UTC): **one PCB, keep the 3 MCUs**. Today's A, A, B and the 3 input circuits on one board in today's spots; firmware, UI and CAN behaviour unchanged. A one-MCU version is a later option only.
- The existing boards, their generators and the released enclosure are not changed (ADR-2026-12-15-panel-no-redesign still governs the current design and its order route).

## Build
`python tools/build_one_board.py` (Linux / cloud / WSL / Windows; KiCad 9 python for the PCB, kicad-cli 10 for netlist / ERC / DRC). Stages:

| Stage | What it does |
|---|---|
| `tools/one_board_sch.py` | One root sheet with three sheets A1, A2, B; every file of a board copied with a prefix (`A1_MCU.kicad_sch`). UUIDs remapped (uuid5), references offset (A1 +1000, A2 +2000, B +3000: U8 -> U1008), nets prefixed (`A1_PF_OUT1`, `/A1/MCU/...`) except the shared ones. ERC exclusions of both boards carried over. |
| `tools/one_board_pcb.py` | The finished A board twice and B once, at the enclosure positions (`enclosure/v2c/src/build_v2c.py` X0: B 0, A1 +113.39 mm, A2 +187.78 mm, same y). One outline 260.42 x 96.80 mm with the 5 lid-boss notches (r 5.0). Nets from the merged netlist pad by pad. Zone outlines clipped to their own board, then refilled. Each board's DRC rules scoped to its own area (rule areas `ONEBOARD_A1/A2/B`), DRC exclusions carried over. |
| `tools/one_board_join.py` | GND bridge pour on In1.Cu and +12V bridge pour on B.Cu across both 1.75 mm seams; CAN_H / CAN_L A1 to A2 on F.Cu (repo grid router, zone-aware: never through a non-GND pour). Deterministic UUIDs: a rebuild is byte-identical. |
| `tools/one_board_verify_copper.py` | `tools/verify_copper.py` solver with the one-board configuration. |

Output: `hardware/one-board/` (PCB KiCad 9 format 20241229, schematics KiCad 10 format 20260306, as the source boards).

## Phase 1 results (2026-12-15, cloud, KiCad 9.0.9 + kicad-cli 10.0.9)
- ERC 0; DRC 0 violations, 0 unconnected, 0 schematic-parity issues, with a kicad-cli 10 zone refill.
- 501 footprints (2 x 145 A + 211 B) - the same parts, positions and copper as the source boards (schematic parity 0).
- Copper (`tools/one_board_verify_copper.py`, ordered 35 / 35 um, every output at its rating, each section's M6 +12V terminal held by its bar):
  - every output drop identical to the 3-board run (A 2.1-2.8 mV, B 2.4-5.9 mV);
  - +12V worst driver drop 89.6 mV (B U26) vs 93.8 mV on board B alone; A sections 39.7-56.5 mV vs 39.0-51.5 mV on board A alone (the seam bridge shares some of B's current); all under the 100 mV limit;
  - self-heating with no sink (h 10, both faces): peak 97.6 K vs 105.0 K on board B alone. The "hot spot above the board mean" check fails as it already does on board B alone (61.8 K vs 46.8 K): the bigger board lowers the mean. The real heat check is the box heat model (Phase 3).
- Silk: references are 2 characters longer. Each is narrowed to its old length where the stroke allows; 22 that still clash are hidden on silk (still on the Fab layer): C1001, C1006, C1009, C1052, C2001, C2006, C2009, C2052, C3063, D3008, R1003, R1006, R1007, R1009, R2003, R2006, R2007, R2009, R3003, U1002, U2002, U3002.

## Findings that shape the next phases
1. **The input boards are not beside the main boards.** They sit on the input deck (CPDM-ENC-103) on 25 mm standoffs ABOVE the main row (`build_v2c.py`: IN_X 64 / 130 / 196, y -14.6 to -80.6, z about 37 mm). A single flat PCB of the main-row size must therefore hold the input circuits itself; a 270 x 170 board (the "one board for everything" quote) does not fit the box.
2. **Room for the input circuits (Phase 2 study, `tools/one_board_room.py`, 2026-12-15).** Per input board: 26 x 0603 R, 9 x 0603 C, 9 x SOT-23, 16 solder jumpers plus 12 wire connections for X2; the tightest row layout of board B's 9 channels is about 28 x 24 mm (the A sections use 5 channels + the analog one, about 20 x 24 mm). The earlier "52-54 % free by courtyard" was wrong as a measure: it ignored tracks, vias and pours. Counting those (top: only GND pour is usable; bottom: only the +3V3 pours, the rest of B.Cu is the +12V feed and output copper, and the board sits 4 mm above the heat sink), the free room is 2000-3200 mm2 per section but split into small pockets: the biggest free rectangle is 16 x 10 mm on top (A sections), 10 x 10 / 15 x 8 mm on top of the B section and none at 10 x 10 on its bottom. So the input circuits do not fit in today's spots without moving tracks and parts of the proven sections. Asked Dan (J7, 2026-12-15): (a) keep the 3 small input boards on the deck (recommended), (b) A1 / A2 inputs on the bottom side and B keeps its input board, (c) re-lay out all three sections. Picture: project files notes/one-board/input-room-2026-12-15.png.
3. **Board B's CAN stays on its wire pads.** B's CAN pads (J3006) sit in a pocket that board B's +12V feed copper closes on every layer (F.Cu output / +12V pours, In2 feed plane, B.Cu back pour); a via there would pierce the feed. So CAN_H / CAN_L run in copper from A1 to A2 only, and B keeps `B_CAN_H` / `B_CAN_L`, joined to the bus by its wire pads and the X2 harness as today (2 CAN wires fewer in the harness).
4. **Feed.** The copper bars still carry the 150 A; the board's own +12V copper is joined across the seams and shares a few % (drops above).

## Defaults taken (technical, logged here for the coordinator's DECISIONS entry)
- Reference scheme +1000 / +2000 / +3000 per section (keeps every part traceable to its source board).
- Shared nets: GND, +12V on all sections; CAN between A1 and A2 (finding 3).
- Seam bridges on In1 (GND) and B.Cu (+12V) only; F.Cu seam left open (no new copper next to the M6 terminals and output pads).
- Silk references narrowed / hidden as above (cosmetic; assembly uses the Fab layer and the parts list).

## Fab outputs (2026-12-15, `tools/one_board_fab.py`, reuses `tools/gen_fab_jlcpcb.py` unchanged)
- `hardware/fab/one-board/`: 13 Gerber / drill files, 452 placements in 49 BOM lines, assembly SVG, fab notes (copper as board B: 1 oz outer + 1 oz inner).
- JLCPCB limits: no DRC violations, no co-located holes, no hole pairs under the limits, zone fill current; worst: PTH annular ring 0.150 mm (J1005, limit 0.15), via-via hole gap 0.241 mm (limit 0.2). A re-run writes identical files.

## Next
- Phase 2: waits on Dan's J7 pick (finding 2). With (a) nothing changes on the main PCB: the GH links J1006 / J2006 / J3007 stay and the deck stays.
- Phase 3: box heat model (sim/heat) with the one-board geometry, enclosure clash checks (input deck gone, same studs, bars, pedestals), cost re-quote. Fab outputs done (below). Section 301 bare-board exclusion ends 2027-01-09: a one-board order lands after it (about +35 USD on 5 boards, notes/board-count-cost-2026-12-15.md).
