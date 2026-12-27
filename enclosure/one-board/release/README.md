# one-board enclosure CPDM-ENC-200-F1: release records

**Current: rev D with drawing D.02 (2026-12-26).** Every screw now has a thread to hold on to and every hole is whole: input deck with smaller windows and six M3 thread inserts, heat sink and foot with their screw holes in full material, and the board of 2026-12-25. Outside, lid, bars and wires are unchanged. The drawing follows the layout of the 3-board drawing F.03. It is in the OneDrive models folder, `custom-pdm-enclosure-one-board-revA\revD\`, beside rev C (rev A was removed on 2026-12-25, Dan N6 a, rev B on 2026-12-26, Dan N7 a; the job folder keeps its name). The drawing is a review copy, not locked: APPROVED BY and DATE stay blank until Dan approves, then the newest drawing issue (now D.01) gets the stamp as D.02 and the date goes in `CPDM-ENC-200-F1.RELEASES.json`.

> **DO NOT BUILD rev C or rev B (found 2026-12-25):** five of the six screws that hold the input deck have no full seat (the windows cut into their holes), the six input-board screws have nothing to screw into, and three fan-screw holes are half open. Dan rejected the rev C drawing. What was found and changed: `docs/enclosure-v2c.md` 7h.

> **DO NOT BUILD rev A (found 2026-12-24).** Its lid cannot be fitted: four screw posts inside the lid's back wall hit the edge of the ground copper bar (CPDM-ENC-105) by 2.0 mm on the way down, and the two copper terminal posts, already in their lid holes with 0.49 mm play, stop it from being shifted past the bar. It only shows while the lid is lowered (about 8 to 24 mm above its seat), so the overlap checks of the finished box passed.

| Rev | Date | Manifest copy (sha256 of every filed file) | BOM |
|---|---|---|---|
| **D** | 2026-12-26 | `MANIFEST-revD.sha256` (assembly drawing PDF sha256 `94360467dbfe2f976a0a33fa70e3b18a46432d6f70d8424dd473fa86f05c9a63`) | `BOM-one-board-F1.csv` (56 part numbers) |
| **D.01** | 2026-12-26 | `MANIFEST-revD.01.sha256` (assembly drawing PDF sha256 `e3ba1fa2f6d00e03254c0b731a466311c2d1df3a28e4800054a18304ab6ecf8f`) | clerical, drawing only (folder `revD.01`, beside revD; use it in place of the rev D drawing): the long standoffs come down with their heat-shrink sleeve on, with an enlarged side view; step 1 and each group of bench wires (X1, X2, CAN and fan) have a sheet of their own at 1:1; 14 step views, 12 sheets (was 12 and 9). Model = revD, drawn from its released part files; parts list, sizes and item numbers unchanged. Review copy: APPROVED BY and DATE stay blank until Dan approves, then the stamp is D.02 |
| **D.02** | 2026-12-27 | `MANIFEST-revD.02.sha256` (assembly drawing PDF sha256 `c68423222f6bb9b39fa4b8349f6635e3761bac0d843168385749a3a0683c0ac1`) | clerical, drawing only (folder `revD.02`, beside revD; use it in place of the rev D and D.01 drawings): parts list reads bottom to top, bent leaders, boards drawn plain, wires drawn in place; drawn in a cloud session. Review copy until Dan approves it. Filed in the models folder 2026-12-27, checked against the manifest |
| C (**do not build**) | 2026-12-25 | `MANIFEST-revC.sha256` (assembly drawing PDF sha256 `bd7641188b163e5a8eaa9f219dd8e6b3fee1c1ec596dcf1d5f392be4a91add7c`) | 55 part numbers; same parts and numbers as rev B, shapes of 103, 105 and 109 changed |
| B (**do not build**) | 2026-12-25 | `MANIFEST-revB.sha256` (assembly drawing PDF sha256 `2e3bac7c8355d6f5dc9130d33aed5e6ccbacfb0311720a604468cdc892efead6`) | 55 part numbers, 171 components (the BOM file in git history) |
| A (**do not build**) | 2026-12-24 | `MANIFEST-revA.sha256` (assembly drawing PDF sha256 `75b23b85de01afb45a8e77aecda58316006eed1cb8c0c00b058be0f9e18ebacd`) | same numbers; only the text of CPDM-ENC-105 differs |

Rev D was made with Fusion `custom-pdm-enclosure-one-board-F1` v16, rev C with v13, rev B with v10, rev A with v7 (from review package 20261224-1251). Known items, all revs, printed on the drawing and in SUMMARY.md: live 12 V copper 0.55-0.6 mm from the heat sink's 14 board bosses (note 8), and the standoff foot 0.74-0.93 mm from the +12 V terminals at A1 H1 and A2 H1 (note 9). Keep the box clean and dry inside.

## Older review copies (not releases)

| State | Date | Where | BOM |
|---|---|---|---|
| last review copy, became rev A (sleeves, small-head screw) | 2026-12-24 | DansPC, WSL parts home `~/cad-parts/custom-pdm-enclosure-one-board_1223/runs/20261224-1251/` (91 files, its own `MANIFEST.sha256`; assembly drawing PDF sha256 `059b6e2f1ce8941b9d081200ed0a393c79c11aed538bc39fc530672990d23291`) | `BOM-one-board-F1.csv` (55 part numbers) |
| replaced review copy (bare standoffs beside +12 V, do not use) | 2026-12-24 | same place, `20261224-1051/` (90 files, its own `MANIFEST.sha256`; assembly drawing PDF sha256 `e803409ecd27c66e05b9efc333ed1b39899316ad2ae306b6b86882272303ad30`) | 53 part numbers |
| replaced review copy (8 set screws, do not use) | 2026-12-24 | same place, `20261224-0340/` (89 files, its own `MANIFEST.sha256`; assembly drawing PDF sha256 `9172524b3151a3928f968b62da7f2daa9c3d9cb879ab1b454ad72ac928df6d49`) | 55 part numbers |
| replaced review copy (gap pads cut to the pedestal outline, do not use) | 2026-12-24 | same place, `20261224-0011/` (drawing sha256 `e60b1d32fa5ec6d99ede19e95dba9c8f35ce764da651ddb86e0908d0ba6ec6fa`) | same numbers |
| replaced review copy (old M4 terminal screws, do not use) | 2026-12-23 | same place, `20261223-2155/` (drawing sha256 `2a51fcc388f950378d8324c4f1b3d91a6648e58c4c8726c656f43fe084f60c32`) | same |

The release date is in `CPDM-ENC-200-F1.RELEASES.json`; `asm_drawing_one.py` reads it. All are generated: change the build, never these files.
