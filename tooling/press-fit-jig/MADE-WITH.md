# Made with: press-fit hand press CPDM-JIG-100

- Tool: build123d 0.13.0 (handbuilt-cad CAD venv, WSL); checks, FEA (Gmsh 4.14 + CalculiX 2.21 via handbuilt-cad
  `tools/quick_fea.py`) and drawing (handbuilt-cad `drawing/asm.py`) from the same scripts.
- Build script: `tooling/press-fit-jig/src/build_jig.py` (all values in `src/jig_params.py`), run by `src/run_all.sh`
  (`build`, `check`, `fea`, `draw`). Method: feature-based (boxes, cylinders, cones), never mesh. Every model of this
  assembly is rebuilt only with this script (handbuilt-cad rule 28).
- Board STEPs for the fit check: `enclosure/v2c/src/export_boards.ps1 -Out <folder>` (KiCad 10 kicad-cli), read by
  `src/check_jig.py` through `BOARD_STEPS`.
- Screw, nuts, washers (rev B): number, description and body sizes come from SR Fasteners' own code (`sr_row` in
  `build_jig.py`, through `enclosure/v2c/src/sr_fasteners.py`; `SR_TOOLS` = the sr-tools checkout), 18-8 stainless (Dan's
  default, 2026-12-23). Their bodies (`<RUN_DIR>/hardware`) are for the drawing and the fit check only; the release STEP
  leaves them out until SR Fasteners inserts the real ones in Fusion (handbuilt-cad rule 22).
- Not in SR Fasteners, modelled from the standard's sizes: M12 threaded rod (DIN 976-1, A2, drawn at dia 12.0 x 145) and
  the two dowel pins (ISO 8734, dia 6 / 8 x 16). Maker part numbers TBD.
- Bought, modelled from the standard: steel ball ISO 3290-1 G25, dia 10 mm (`ISO3290-G25-D10`, a sphere dia 10.000).
- Terminal context: Wurth's own STEP `hardware/board-b-max/Models/7461084_Download_STP_7461084_rev1.stp`.
- Models home: `models\custom-pdm-press-jig-revA\revB\` (publish-to-models; rev A stays as the previous rev).

## Spec values and their sources (primary-source-spec-check)

| Value | Used | Source |
|---|---|---|
| Press-in force per pin | 140-250 N (ENIG, 1.6 mm, hole 1.425); 100-200 N at 1.475; 60-170 N at 1.525. Design: 250 N x 8 = 2000 N, checked at 2500 N | Wurth REDCUBE PRESS-FIT Design Guide (o120138v410), empirical press-fit force table, solid pin; https://www.we-online.com/components/media/o120138v410%20BCF_REDCUBE-PRESS-FIT-Design%20Guide_EN.pdf |
| Insertion force (data sheet) | min. 40 N per pin (a minimum only, no max) | Wurth 7461084 data sheet rev 001.003, 2025-06-18; https://www.we-online.com/components/products/datasheet/7461084.pdf |
| Extraction force | min. 30 N per pin, 24 h after pressing | same data sheet |
| PCB hole (our board) | finished 1.475 +-0.05, ENIG, Cu 25-60 um, board 1.6-3.2 mm | data sheet; our `hardware/fab/board-b/fab-notes.md` |
| Support matrix hole | 1.75 mm -0/+0.1, every pin supported for the whole stroke | data sheet (press-fit process notes) |
| Tool / stamp | a stamp on the part, so the thread is not damaged; right angle, one stroke | data sheet |
| Contact face | flat top annulus dia 10.0 / 6.24 (thread countersink inside) | Wurth STEP 7461084 (rev1) |
| Body height, pin length | 13.5 body; pins 3.5 +-0.2 below the body | Wurth STEP; data sheet drawing (3.5 +-0.2) |
| Body-to-board gap after pressing | about 0.1 mm, not pressed onto the board; pins stick out slightly | Design Guide (process); the data sheet's 0.3 +-0.2 is not labelled: TBD (unconfirmed meaning) |
| Press speed | 100-250 mm/min | Design Guide |
| Press type | manual lever press or pneumatic press | Design Guide |
| Clearance holes to parts / edge | press-fit holes 3 mm from other parts and the board edge ("The press-fit plated through-holes must be at least 3 mm away from the other components or the edge of the PCB"; no figure: read as the hole wall). Edge: met since presfit-edge 2026-12-01 (hole wall at drill dia 1.60 to the Edge.Cuts line >= 3.0: left 3.006, top 3.036; the lid-screw notches in the top edge keep >= 3.0 too; `tools/pcb_presfit_edge.py`; the notches leave the top stop a shorter contact, `check_jig.py` check 7); other parts near J1: not met (BACKLOG) | data sheet; design guide (Processing) |
| PETG (rejected for the load path) | yield 39 +-2 MPa, E 1.7 GPa (printed, horizontal) | Prusament PETG V0 TDS v1.0, 2023-08-17; https://cdn.shopify.com/s/files/1/1745/6181/files/prusament-petg-v0-technical-data-sheet.pdf |
| 6061-T6 | yield 276 MPa, E 68.9 GPa, nu 0.33, 2.7 g/cc | Aerospace Specification Metals, "Aluminum 6061-T6; 6061-T651"; https://www.aerospacemetals.com/wp-content/uploads/2023/06/Aluminum-6061-T6-6061-T651.pdf |
| 18-8 screw, nuts, washers | HHB-M16-2 x 100, NHX-M16-2, NHX-M12-1.75, WGP-M12 x 24 (all 18-8 SS) | SR Fasteners catalog (living-relation/sr-tools) |
| M12 rod, dowels, ball | standard designations; maker part numbers TBD | DIN 976-1, ISO 8734, ISO 3290-1 |

## Rev B, 2026-12-24: checks

- Fit on the real boards (KiCad 10.0.9 STEP exports of A and B with all parts, `check_jig.py`): no fails; top stop contact
  52.8 mm (A) / 97.3 mm (B), left stop 95.9 / 96.8 mm; nest to rod foot >= 3.5 mm. No body overlaps in the press except
  the three threads (rods in the base, screw in the crosshead), as drawn plain.
- `cnc_check.py`: nothing flagged on 101, 102, 103, 104, 106. FEA of the block and the cap: not repeated, neither part
  changed since rev A.
- Stainless instead of class 8.8, at 2500 N (hand calculation; yield 210 MPa = annealed 18-8, the weakest it can be):

| Part | Load | Stress | SF |
|---|---|---|---|
| M12 rod nearest the screw (X -35) | 2500 x 125 / 160 = 1953 N on 84.3 mm2, plus bending from the crosshead slope (2.3e-4 rad, 957 N mm) | 23 + 10 = 33 MPa | 6 |
| M16 screw | 2500 N on 157 mm2 | 16 MPa | 13 |
| Ball seat in the screw end (90 deg, contact circle dia 7.07) | 159 N per mm of circle | the first edge contact yields and beds in to a land of about 0.4 mm (mean pressure 2 x yield), 0.004 mm deep | does not move the 0.2 mm stop; the 6061 cap seat beds in the same way |

- Stainless on stainless can seize: anti-seize on the rods, grease on the M16 screw (on the drawing).

## Drawings B.01, 2026-12-24 (models unchanged)

- Assembly CPDM-JIG-100 is B.01, a drawing-only change (DRAWING-RULES 5): 11 steps; the dotted lines follow the real way in (from the
  front under the backed-off screw, then down); board B is a reference and its two terminals are drawn loose until pressed. The engine
  draws one straight line per part, so `draw_jig.py` wraps `asm.exploded_shapes` for the two-leg lines and the reference shapes.
- Part drawings `draw_parts.py`: 101, 102, 103, 104, 106 are at rev A (models unchanged since 2026-11-30), 105 at rev B.
- Process (five machined, the nest FDM printed) is an agent default from the BOM, not Dan's pick (ADR-2026-12-24-jig-part-drawings).
- Tolerances printed beside a size, all design values that stood in the rev A assembly notes:

| Size | Why |
|---|---|
| 104 height 15.30 +-0.02 | sets the press stop (board 1.6 + gap 0.2 + body 13.5) |
| 106 height 16.00 +-0.02 | both blocks carry the board at one height |
| 106 holes 1.75 +0.10 / -0.00 | Wurth support matrix (data sheet) |
| 101 dowel holes dia 6 H7, dia 8 H7 | press fit of the m6 dowels |
| 101 M12x1.75-6H, 102 M16x2-6H | thread classes |

- 106 width and depth print as 16.00 because the height does (one number in the model), so they take +-0.20 instead of +-0.3.
