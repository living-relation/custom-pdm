# One-board redesign (parallel track)

Status: this is the design Dan orders (K7 a, ADR-2026-12-23-one-board-order; steps `docs/order-checklist.md`). Board, fab files, heat and enclosure checks done; the enclosure copy CPDM-ENC-200-F1 is built and checked, now at rev B (2026-12-25, `docs/enclosure-v2c.md` section 7f). Never build its rev A: the lid hits the ground bar while it is lowered. Nothing ordered yet.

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

## Enclosure and box fit (2026-12-18)
- Dan (2026-12-18): the 3-board enclosure stays unchanged; the big board gets its own modified copy, and nothing on the enclosure's outside or look changes (changes stay inside the box; ask him before anything that would touch the outside).
- Box fit (from `enclosure/v2c/src/build_v2c.py` and `harness_routes_v2c.json`): the one-board outline is the three released outlines plus the two 1.75 mm seams (world X 111.39-113.14 and 185.78-187.53). In those strips: no pedestal, gap pad or lid boss; board B's H5 / H6 bosses reach under the first seam from below (support only); the GH link cables W065-W082 leave A1 / A2's J6 west at Z 6.77 (wire bottom about 0.5 mm above the board top) and rise to the deck there, so they pass over the seam, not through it (insulated wire may touch the board anyway, rules/cad.md). Result: **no enclosure part moves**; the copy only swaps the three main boards for one.
- The copy: `enclosure/one-board/build_one.py` runs the released `build_v2c.py` with the three main-board items swapped for `CPDM-PCB-ONE` (assembly CPDM-ENC-200-F1, own run folder via `enclosure/one-board/run_one.sh`); `--check` proves the swaps still apply. Building it needs `board-ONE.step` plus the vendor CAD cache: a DansPC job (cloud has no vendor CAD).

## Heat model (2026-12-18, cloud, Elmer, HEAT_GEOM=revF, mesh m2 0.6)
`tools/one_board_heat.py` runs the unchanged revF model with the three board slabs joined across the seams (each seam split between its neighbours; same loads, sink, pads and bosses). Upper bound on seam conduction: the seam is modelled with the whole board's in-plane k, the real seam has copper on 2 of 4 layers.

| Case | Sink max 3-board / one-board (C) | Hottest part, Tj (C) | Board B / A1 / A2 max Tj, 3-board -> one-board (C) |
|---|---|---|---|
| rating, fans | 97.8 / 97.7 | B-U9 162.9 -> 162.6 | 162.9 -> 162.6 / 125.3 -> 125.8 / 121.2 -> 121.4 |
| feed150, fans | 76.0 / 75.9 | B-U9 115.0 -> 114.8 | 115.0 -> 114.8 / 68.2 -> 69.9 / 66.3 -> 66.5 |
| feed150, fans, pad k 1.5 | 76.3 / 76.2 | B-U9 122.7 -> 122.4 | 122.7 -> 122.4 / 68.3 -> 70.6 / 66.3 -> 66.7 |
| feed150, passive upper | 92.1 / 92.0 | B-U9 131.3 -> 131.0 | 131.3 -> 131.0 / 85.6 -> 87.2 / 84.3 -> 84.5 |
| feed150, passive lower | 128.6 / 128.4 | B-U9 167.7 -> 167.5 | 167.7 -> 167.5 / 122.0 -> 123.6 / 120.6 -> 120.9 |
| feed150a, fans | 71.0 / 70.8 | A1-U11 111.7 -> 110.7 | 74.9 -> 75.7 / 111.7 -> 110.2 / 110.9 -> 110.7 |
| car, fans | 72.3 / 72.3 | B-U9 118.3 -> 118.2 | 118.3 -> 118.2 / 82.0 -> 82.3 / 67.8 -> 68.0 |
| car, passive upper | 87.3 / 87.3 | B-U9 133.4 -> 133.3 | 133.4 -> 133.3 / 98.1 -> 98.5 / 84.4 -> 84.7 |
| car, passive lower | 116.5 / 116.4 | B-U9 162.5 -> 162.4 | 162.5 -> 162.4 / 127.2 -> 127.5 / 113.5 -> 113.7 |
| drive, fans | 63.8 / 63.8 | B-U8 84.9 -> 84.8 | 84.9 -> 84.8 / 64.1 -> 64.2 / 61.8 -> 61.8 |

Result: the one-board heats the same as the 3-board build within 2.3 K everywhere. The hottest part in every case is the same or up to 1.0 K cooler; A1 next to board B runs up to 2.3 K warmer (B's heat spreads over the seam) and stays far below B. The firmware temperature limits (docs/heat-analysis.md section 5) need no change for the one-board.

## Enclosure copy built and checked (2026-12-18, DansPC WSL, handbuilt-cad venv; no Fusion)
- `enclosure/one-board/export_one_board.ps1` exported `board-ONE.step` (kicad-cli 10.0.7, every 3D model found). `enclosure/one-board/run_one.sh` built the copy (`done F1 59 items 55 part numbers`, would-strip 0 0: the v2c box has 61 items / 56 part numbers, three boards became one) and ran every v2c check unchanged on its own run folder (~/scratch/encl-one), in 40 min:
  - clearance / show_check: every contact with board-ONE is a by-design one that the three boards also have (screws in board holes, bars / risers / lugs seated on the press-fit terminals, the GH housing in A2's J6), none in the two seam strips; no new unintended overlap.
  - lugcheck: head rule 0 findings of 48. bomcheck: 0 fails (CPDM-PCB-ONE x1, CPDM-PCB-IN x3). access (install order): 0 fails. wirecheck: 0 fails, no wire outside the free space. CNC check: all 9 machined parts rc 0.
- The outside and look are unchanged: no enclosure part moved or changed; only the boards inside differ. Not a release yet (no models-folder publish, no drawing): that waits until Dan wants the one-board built.

## Enclosure copy rebuilt with the stainless screws (2026-12-23, DansPC WSL, build123d; no Fusion)
Same generator and the same checks, now with the F1 screw changes of 2026-12-23 (`docs/enclosure-v2c.md` 7b): SR Fasteners 18-8 SS rows, M6 x 14 board A terminal screws, uncut BelMetric S6X20FSS studs, A2-70 buying note. handbuilt-cad toolkit fe833f2 for the build, checks and drawing (a first run on 087aae4 the same evening gave the same results); board exported again with KiCad 10.0.7. One command does all of it: `enclosure/one-board/run_one.sh`.

| Check | Result |
|---|---|
| Build | 59 items, 55 part numbers, no stray solids |
| Outside against the 3-board enclosure (`compare_outside.py`, same source) | PASS: 58 shared items, 17 of them seen from outside, difference 0.0 in place, size, volume, area and colour; only the 3 boards became 1 |
| Parts against released rev F (3-board run, same parts) | PASS: 55 parts equal; the only 2 that differ are the planned ones, M6 x 14 (was 16) and the 20 mm stud (was 19) |
| Clashes | PASS: no contact pair that the 3-board build does not have |
| Screw-head clearance and lugs | PASS: 0 findings of 48 heads |
| Screwdriver access, install order | PASS: 0 fails |
| Wires | PASS: 0 fails, none outside the free space |
| BOM against part files | PASS: 0 fails |
| Machining | PASS: all 9 machined parts |

- The model's one-board PCB is 1.649 mm thick, the 3-board ones 1.633, so its terminals stand 0.008 mm higher than the bars, risers and lugs are drawn: overlaps of 0.2-1.1 mm3 that are contact, not a clash.
- The board edge is 1.75 mm from the nearest lid insert (2.00 on the 3-board build).
- **Rebuilt again 2026-12-24 (night of 2026-12-23) for the M4 terminal screws** (`docs/enclosure-v2c.md` 7c, ADR-2026-12-23-m4-terminal-screws), both enclosures, toolkit 999ef52 for the one-board. Every check of the table above passed again: outside 58 shared items, difference 0.0; heads 0 of 48; access, wires and BOM 0 fails; all 9 machined parts; drawing ok. Against the review package before it: same BOM, all 55 part files the same shape, only the eight M4 screws at T1-T8 placed differently, no other new overlap.
- Terminal screws, measured on both board models: M6 screws and studs 9.0 mm in, about 2.5 mm clear below the tip, 11.52 mm full bore (3-board the same); M4 screws since the swap of the same evening (`docs/enclosure-v2c.md` 7c): riser feet M4 x 8 and T5-T8 lugs M4 x 6, both all of the 2.5 mm thread, tips 3.31 and 3.73 mm from the heat sink.
- Release state: **rev D** (`enclosure/one-board/release/README.md`); it replaces rev C, whose input deck had open screw holes (`docs/enclosure-v2c.md` 7h). Rev A cannot be built.
- **Since rev D (2026-12-25)** the only things this box has of its own are the board, the USB / wire lands on it and the assembly number: standoffs, sleeves, small-head screw and the heat-sink subassembly CPDM-ENC-120-F1 are the same in both enclosures. The drawing follows the 3-board drawing F.03: 12 step views from the 27 checked build steps, and one sheet with the joints cut from a real view. The drawing line below is history.
- Drawing (`enclosure/one-board/asm_drawing_one.py`): 6 sheets, same script and layout as the 3-board drawing: size views on sheet 2 at 1:4, 15 install steps by part group on sheets 3-6; mm, blank company box, SR numbers on every screw row, A2-70 on items 47 / 48 / 50 and in note 5, torque limits and "lubricate, no impact driver" in note 6 and steps 4, 5, 6 and 8, screw length M4 x 6 or M4 x 8 in steps 4, 6 and 8, note 7 and step 1 for the larger gap pads (docs/enclosure-v2c.md 7d), note 8 REVIEW COPY, NOT RELEASED. ok true; every problem list empty except `dim_crossings` (BACKLOG). All sheets looked at. Printed parts list (`printed_parts.py`): lid and input deck, MJF PA12.
- **Rebuilt 2026-12-24 with stud standoffs** (Dan N3 b; `docs/enclosure-v2c.md` 7e): no set screws, 57 items, 53 part numbers, heat-sink subassembly CPDM-ENC-220-F1. Checks in 7e; `run_one.sh` also runs `standoff_check_one.py` now. Drawing: standoffs go in at step 5, torque in note 2. Item numbers and the note numbers in the drawing line above are the older ones.
- Install order corrected (both enclosures, `asm_drawing_v2c.py`): the T5-T8 lugs now go on before the copper bars, which cover two of their four screws; before, the steps (rev F.05 too) fitted the bars first. The script now stops when a step breaks a screw-before-part rule of `access_v2c.py`. X1 connectors HD34-24-21SN / HD36-24-21PN are aluminum (te.com), not thermoplastic.

## Cost re-quote (2026-12-18, JLCPCB online calculator, SOURCED; nothing ordered)
Same spec as the 2026-12-15 quote: 4 layers 1.6 mm, ENIG, FR4 TG155, 1 / 1 oz, plugged vias, press-fit holes +-0.05; input board 2 layers, ENIG, tented vias. Web price, 3-4 day build, no shipping, no duty. Five complete PDMs:

| Build | Boards | Price (USD) |
|---|---|---|
| 3-board design | 10 x A 72.64 x 96.8 (89.55) + 5 x B 111.64 x 96.8 (105.83) + 15 x input 66.1 x 64.1 (28.30) | **223.68** |
| One-board (J7 a) | 5 x one-board 260.42 x 96.8 (120.95) + 15 x input (28.30) | **149.25** |

The one-board saves about 74 USD of bare boards per 5 PDMs (33 %): one design pays the fixed per-design fees (engineering, ENIG, inner copper, press-fit, about 100 USD a design) once instead of twice. Parts are the same in both builds. Shipping (UPS DDP, one box) was quoted at 24.82-29.57 either way. Stencils (ESTIMATE): one main-board stencil instead of an A and a B stencil. Section 301 bare-board exclusion ends 2027-01-09 (duty 12.5 % -> 37.5 %) for either build ordered after that date.

## Screw-hole rings beside the +12 V terminals (2026-12-24, cloud, KiCad 9.0.9 + kicad-cli 10.0.9)
- Finding (enclosure thread, confirmed here on `one-board.kicad_pcb` and the Wuerth 7461084 STEP, body 10 x 10 mm): the bare 5.7 mm copper ring of H1001 / H2001 / H3001 (A1 H1, A2 H1, B H1; no net, at heat-sink potential through the boss, standoff or screw) was 0.583 mm from the bare body of the +12 V M6 terminal beside it (J1001 / J2001 / J3001). Target (docs/enclosure-v2c.md 7e, IEC 60664-1 degree 3): 0.8 mm in air, 1.10 mm along the surface.
- Fix (`tools/one_board_pcb.py` `shrink_h1_rings`, the build stops if the gap is under 1.10): ring 4.6 mm on every copper layer at those three holes only: **1.133 mm**, both targets met. Hole 3.2 mm and every position unchanged; ring width 0.7 mm (JLCPCB minimum 0.15). The 3-board boards got the same ring on 2026-12-25 (ADR-2026-12-25-board-change-u1), with the pull-down resistors of all designs.
- Checks after the rebuild: ERC 0; DRC 0 violations / 0 unconnected / 0 parity (refilled); JLCPCB limits 0, co-located holes 0; fab outputs regenerated (6 copper / mask Gerbers changed, BOM / placement / drill identical). Copper: every output drop identical; +12V worst driver drop 89.6 -> 89.4 mV, self-heating peak 97.6 -> 97.1 K (a little more pour around the smaller rings).
- Not a board matter, passed to the enclosure thread: the metal on top of the ring is now the closest part. A hex foot or screw head up to 5.26 mm across its widest point keeps 0.8 mm in air, up to 4.66 mm keeps 1.10 mm; B H1's M3 cap screw head (5.5 mm) is 0.68 mm away, the standoffs at A1 / A2 H1 are question N4.

## Next
- Phase 2: closed. Dan picked J7 a (2026-12-18): keep the 3 small input boards on the deck; the main PCB keeps the GH links J1006 / J2006 / J3007.
- Phase 3: done (fab, box fit, heat, enclosure copy built and checked, cost). Rev A of the enclosure copy is released (2026-12-24). Left: the order (`docs/order-checklist.md`; Section 301 bare-board exclusion ends 2027-01-09).
