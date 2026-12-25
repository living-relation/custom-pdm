# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: main
Last_Verified_SHA: 0ed7bbb
Updated: 2026-12-24 -- claude (board-proof thread): every board function has its proof listed (docs/board-proof-2026-12.md); released enclosures DO NOT BUILD (docs/enclosure-v2c.md section 8); order files NOT READY until U1

## Current Goal
- Objective: this chat coordinates all work: PDM boards designed for an assembled order, order files ready as design output (buying is Dan's, out of scope), firmware feature parity, enclosure released, one-PDM PC tool (open, affordable, fully featured)
- Spec_Ref: none

## Active Blocker
- Status: BLOCKED
- Detail: enclosures: one-board rev A and 3-board rev F cannot be closed (one-board rev B in work, then 3-board rev G). Order files: some outputs switch on while the control chip resets; the resistors are drawn and wait for Dan (question U1)

## Next Single Step
- [NEXT] Dan answers U1 (BACKLOG.md); on yes follow the BACKLOG 2026-12-24 boardproof line: resistors into both board builds, order files remade and checked
- [NEXT] The enclosure thread releases one-board rev B (lid fix, build-order check, new W039 path, USB cable fit), then puts the same into the 3-board rev G

## Pointers
- Branch_States: generated (state_manager.py branches)
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-24-sleep-input-hold, ADR-2026-12-24-jig-part-drawings, ADR-2026-12-24-heat-grid-02
- Last_Cleanup: 2026-12-24 @ 68b9fde
- Question_Counter: N6
