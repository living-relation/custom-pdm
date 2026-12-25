# one-board enclosure CPDM-ENC-200-F1: release records

**Current: rev B (2026-12-25).** The lid can now be fitted: the ground copper bar has four notches for the lid's screw posts, and every build step was checked by moving the parts in. It goes in the OneDrive models folder, `custom-pdm-enclosure-one-board-revA\revB\`, beside rev A (the job folder keeps its name). The drawing is a review copy, not locked: APPROVED BY and DATE stay blank until Dan approves, then the drawing gets the stamp as B.01 and the date goes in `CPDM-ENC-200-F1.RELEASES.json`.

> **DO NOT BUILD rev A (found 2026-12-24).** Its lid cannot be fitted: four screw posts inside the lid's back wall hit the edge of the ground copper bar (CPDM-ENC-105) by 2.0 mm on the way down, and the two copper terminal posts, already in their lid holes with 0.49 mm play, stop it from being shifted past the bar. It only shows while the lid is lowered (about 8 to 24 mm above its seat), so the overlap checks of the finished box passed.

| Rev | Date | Manifest copy (sha256 of every filed file) | BOM |
|---|---|---|---|
| **B** | 2026-12-25 | `MANIFEST-revB.sha256` (assembly drawing PDF sha256 `2e3bac7c8355d6f5dc9130d33aed5e6ccbacfb0311720a604468cdc892efead6`) | `BOM-one-board-F1.csv` (55 part numbers, 171 components) |
| A (**do not build**) | 2026-12-24 | `MANIFEST-revA.sha256` (assembly drawing PDF sha256 `75b23b85de01afb45a8e77aecda58316006eed1cb8c0c00b058be0f9e18ebacd`) | same numbers; only the text of CPDM-ENC-105 differs |

Rev B was made with Fusion `custom-pdm-enclosure-one-board-F1` v10, rev A with v7 (from review package 20261224-1251). Known items, both revs, printed on the drawing and in SUMMARY.md: live 12 V copper 0.55-0.6 mm from the heat sink's 14 board posts (note 8), and the standoff foot 0.74-0.93 mm from the +12 V terminals at A1 H1 and A2 H1 (note 9). Keep the box clean and dry inside.

## Older review copies (not releases)

| State | Date | Where | BOM |
|---|---|---|---|
| last review copy, became rev A (sleeves, small-head screw) | 2026-12-24 | DansPC, WSL parts home `~/cad-parts/custom-pdm-enclosure-one-board_1223/runs/20261224-1251/` (91 files, its own `MANIFEST.sha256`; assembly drawing PDF sha256 `059b6e2f1ce8941b9d081200ed0a393c79c11aed538bc39fc530672990d23291`) | `BOM-one-board-F1.csv` (55 part numbers) |
| replaced review copy (bare standoffs beside +12 V, do not use) | 2026-12-24 | same place, `20261224-1051/` (90 files, its own `MANIFEST.sha256`; assembly drawing PDF sha256 `e803409ecd27c66e05b9efc333ed1b39899316ad2ae306b6b86882272303ad30`) | 53 part numbers |
| replaced review copy (8 set screws, do not use) | 2026-12-24 | same place, `20261224-0340/` (89 files, its own `MANIFEST.sha256`; assembly drawing PDF sha256 `9172524b3151a3928f968b62da7f2daa9c3d9cb879ab1b454ad72ac928df6d49`) | 55 part numbers |
| replaced review copy (gap pads cut to the pedestal outline, do not use) | 2026-12-24 | same place, `20261224-0011/` (drawing sha256 `e60b1d32fa5ec6d99ede19e95dba9c8f35ce764da651ddb86e0908d0ba6ec6fa`) | same numbers |
| replaced review copy (old M4 terminal screws, do not use) | 2026-12-23 | same place, `20261223-2155/` (drawing sha256 `2a51fcc388f950378d8324c4f1b3d91a6648e58c4c8726c656f43fe084f60c32`) | same |

The release date is in `CPDM-ENC-200-F1.RELEASES.json`; `asm_drawing_one.py` reads it. All are generated: change the build, never these files.
