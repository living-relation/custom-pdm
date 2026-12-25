# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: main
Last_Verified_SHA: e964233
Updated: 2026-12-24 -- claude (board-proof thread): sleep fault fixed in the firmware; order files still NOT READY for one board fault (docs/board-faults-2026-12.md)

## Current Goal
- Objective: this chat coordinates all work: PDM boards designed for an assembled order, order files ready as design output (buying is Dan's, out of scope), firmware feature parity, enclosure released, one-PDM PC tool (open, affordable, fully featured)
- Spec_Ref: none

## Active Blocker
- Status: BLOCKED
- Detail: order files only: in both designs some outputs switch on while the control chip resets or has no firmware (docs/board-faults-2026-12.md fault 1): board change, question U1 to come

## Next Single Step
- [NEXT] Draw the pull-down resistors on both layouts, check them, ask Dan U1; collect every board fault so the boards change once
- [NEXT] The enclosure thread puts the new W039 path and the USB cable fit check into the rev G rebuild (BACKLOG 2026-12-24)

## Pointers
- Branch_States: generated (state_manager.py branches)
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-24-sleep-input-hold, ADR-2026-12-24-heat-grid-02, ADR-2026-12-24-jig-rev-b-stainless
- Last_Cleanup: 2026-12-24 @ 68b9fde
- Question_Counter: N6
