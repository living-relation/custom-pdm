# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: main
Last_Verified_SHA: a7325b2
Updated: 2026-12-25 -- claude (board-proof thread): smaller H1 ring tried on copies of A and B with the U1 resistors, all checks pass; U1 covers both. Enclosure drawings (rev G, rev C) are with Dan as review copies, N6 asked; order files NOT READY until U1

## Current Goal
- Objective: this chat coordinates all work: PDM boards designed for an assembled order, order files ready as design output (buying is Dan's, out of scope), firmware feature parity, enclosure released, one-PDM PC tool (open, affordable, fully featured)
- Spec_Ref: none

## Active Blocker
- Status: BLOCKED
- Detail: both enclosure drawings (3-board rev G, one-board rev C) wait for Dan's approval; 3-board rev F stays do-not-build. Order files: some outputs switch on while the control chip resets; the resistors and a smaller H1 ring are drawn and wait for Dan (question U1)

## Next Single Step
- [NEXT] Dan answers U1 (BACKLOG.md); on yes follow the two BACKLOG boardproof lines (2026-12-24, 2026-12-25): resistors and ring into the board builds, order files remade and checked
- [NEXT] Dan approves or marks up the two enclosure drawings; on yes stamp them as G.01 and C.01 (enclosure/v2c/release/README.md, enclosure/one-board/release/README.md)

## Pointers
- Branch_States: generated (state_manager.py branches)
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-25-lid-gap-1mm, ADR-2026-12-25-3board-h1-known-gap, ADR-2026-12-24-3-board-enclosure-too
- Last_Cleanup: 2026-12-24 @ 68b9fde
- Question_Counter: N7
