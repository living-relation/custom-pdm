# Made with: press-fit hand press CPDM-JIG-100

- Tool: build123d 0.13.0 (handbuilt-cad CAD venv, WSL); checks, FEA (Gmsh 4.14 + CalculiX 2.21 via handbuilt-cad
  `tools/quick_fea.py`) and drawing (handbuilt-cad `drawing/asm.py`) from the same scripts.
- Build script: `tooling/press-fit-jig/src/build_jig.py` (all values in `src/jig_params.py`), run by `src/run_all.sh`
  (`build`, `check`, `fea`, `draw`). Method: feature-based (boxes, cylinders, cones), never mesh. Every model of this
  assembly is rebuilt only with this script (handbuilt-cad rule 28).
- Board STEPs for the fit check: `enclosure/v2c/src/export_boards.ps1 -Out <folder>` (KiCad 10 kicad-cli), read by
  `src/check_jig.py` through `BOARD_STEPS`.
- Fasteners (M12 rods, nuts, washers, M16 screw, dowel pins) are not modelled: handbuilt-cad rule 22 (they are added
  with SR Fasteners once the assembly is in Fusion). They are BOM lines from `FASTENERS` in `build_jig.py`.
- Bought, modelled from the standard: steel ball ISO 3290-1 G25, dia 10 mm (`ISO3290-G25-D10`, a sphere dia 10.000).
- Terminal context: Wurth's own STEP `hardware/board-b-max/Models/7461084_Download_STP_7461084_rev1.stp`.
- Models home: `models\custom-pdm-press-jig-revA\revA\` (publish-to-models).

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
| M12 8.8 / M16 8.8 / ISO 8734 / ISO 3290 hardware | standard designations; supplier part numbers TBD at order (McMaster pages are not machine-readable here) | ISO 4017, ISO 4032, ISO 7089, DIN 976-1, ISO 8734, ISO 3290-1 |
