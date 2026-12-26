# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: main
Last_Verified_SHA: 7fe87d9
Updated: 2026-12-25 -- claude (pop-up thread): Dan's V1 a is done: the factory relay keeps the pop-up motors, one ordinary output raises them with the DRLs, the pop-up helper is out of the PC tool; UI tests 487 of 487, car simulation 31 of 31

## Current Goal
- Objective: this chat coordinates all work: PDM boards designed for an assembled order, order files ready as design output (buying is Dan's, out of scope), firmware feature parity, enclosure released, one-PDM PC tool (open, affordable, fully featured)
- Spec_Ref: none

## Active Blocker
- Status: BLOCKED
- Detail: both enclosure drawings (3-board rev G, one-board rev C) wait for Dan's approval; 3-board rev F stays do-not-build. The order files have no known fault left

## Next Single Step
- [NEXT] Enclosure thread: take the new board models, small-head screw at board B H1 on the 3-board, drawing note 9 (BACKLOG 2026-12-25)
- [NEXT] Dan approves or marks up the two enclosure drawings; on yes stamp them as G.01 and C.01 (enclosure/v2c/release/README.md, enclosure/one-board/release/README.md)

## Pointers
- Branch_States: generated (state_manager.py branches)
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-25-popups-factory-relay, ADR-2026-12-25-board-change-u1, ADR-2026-12-25-lid-gap-1mm
- Last_Cleanup: 2026-12-24 @ 68b9fde
- Question_Counter: N7
