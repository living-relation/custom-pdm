# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: main
Last_Verified_SHA: 5b72592
Updated: 2026-12-24 -- claude (enclosure thread): released enclosures marked DO NOT BUILD (lid hits the ground bar, docs/enclosure-v2c.md section 8); order files still NOT READY (docs/board-faults-2026-12.md)

## Current Goal
- Objective: this chat coordinates all work: PDM boards designed for an assembled order, order files ready as design output (buying is Dan's, out of scope), firmware feature parity, enclosure released, one-PDM PC tool (open, affordable, fully featured)
- Spec_Ref: none

## Active Blocker
- Status: BLOCKED
- Detail: enclosures: one-board rev A and 3-board rev F cannot be closed (one-board rev B in work, then 3-board rev G). Order files: both designs have two circuit faults (docs/board-faults-2026-12.md): an output that switches on in reset (board change, question U1 to come) and +3V3 too high in sleep (firmware fix in work)

## Next Single Step
- [NEXT] Firmware: hold the input pins low in sleep, tests first; then draw the pull-down resistors on the layouts and ask Dan U1; collect every board fault so the boards change once
- [NEXT] The enclosure thread releases one-board rev B (lid fix, build-order check, new W039 path, USB cable fit), then puts the same into the 3-board rev G

## Pointers
- Branch_States: generated (state_manager.py branches)
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-24-jig-part-drawings, ADR-2026-12-24-heat-grid-02, ADR-2026-12-24-no-phone-layout
- Last_Cleanup: 2026-12-24 @ 68b9fde
- Question_Counter: N6
