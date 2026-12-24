# one-board enclosure CPDM-ENC-200-F1: release records

**Nothing is released yet.** Rev A ("Initial", first release of a new part number) waits for the Fusion step on the work PC (BACKLOG.md, 2026-12-24 "FIRST for CPDM-ENC-200-F1 rev A"). The newest review copy has insulating sleeves on the 6 long standoffs and a small-head screw at board B H1 (both beside live +12 V), and the board with the smaller screw-hole rings.

| State | Date | Where | BOM |
|---|---|---|---|
| review copy of rev A, newest (sleeves, small-head screw) | 2026-12-24 | DansPC, WSL parts home `~/cad-parts/custom-pdm-enclosure-one-board_1223/runs/20261224-1251/` (91 files, its own `MANIFEST.sha256`; assembly drawing PDF sha256 `059b6e2f1ce8941b9d081200ed0a393c79c11aed538bc39fc530672990d23291`) | `BOM-one-board-F1.csv` (55 part numbers) |
| replaced review copy (bare standoffs beside +12 V, do not use) | 2026-12-24 | same place, `20261224-1051/` (90 files, its own `MANIFEST.sha256`; assembly drawing PDF sha256 `e803409ecd27c66e05b9efc333ed1b39899316ad2ae306b6b86882272303ad30`) | 53 part numbers |
| replaced review copy (8 set screws, do not use) | 2026-12-24 | same place, `20261224-0340/` (89 files, its own `MANIFEST.sha256`; assembly drawing PDF sha256 `9172524b3151a3928f968b62da7f2daa9c3d9cb879ab1b454ad72ac928df6d49`) | 55 part numbers |
| replaced review copy (gap pads cut to the pedestal outline, do not use) | 2026-12-24 | same place, `20261224-0011/` (drawing sha256 `e60b1d32fa5ec6d99ede19e95dba9c8f35ce764da651ddb86e0908d0ba6ec6fa`) | same numbers |
| replaced review copy (old M4 terminal screws, do not use) | 2026-12-23 | same place, `20261223-2155/` (drawing sha256 `2a51fcc388f950378d8324c4f1b3d91a6648e58c4c8726c656f43fe084f60c32`) | same |

At the release: add `CPDM-ENC-200-F1.RELEASES.json` (the release date; `asm_drawing_one.py` reads it and drops the review-copy note) and the manifest copy here. All are generated: change the build, never these files.
