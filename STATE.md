# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: main
Last_Verified_SHA: 73c7c38
Updated: 2026-12-24 -- claude (board-proof thread): two circuit faults found in both board designs; order files marked NOT READY (docs/board-faults-2026-12.md)

## Current Goal
- Objective: this chat coordinates all work: PDM boards designed for an assembled order, order files ready as design output (buying is Dan's, out of scope), firmware feature parity, enclosure released, one-PDM PC tool (open, affordable, fully featured)
- Spec_Ref: none

## Active Blocker
- Status: BLOCKED (order files only)
- Detail: both designs have two circuit faults (docs/board-faults-2026-12.md): an output that switches on in reset (board change, question U1 to come) and +3V3 too high in sleep (firmware fix in work)

## Next Single Step
- [NEXT] Firmware: hold the input pins low in sleep, tests first; then draw the pull-down resistors on the layouts and ask Dan U1; collect every board fault so the boards change once

## Pointers
- Branch_States: generated (state_manager.py branches)
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-24-no-phone-layout, ADR-2026-12-24-backlog-archive, ADR-2026-12-24-buying-out-of-scope
- Last_Cleanup: 2026-12-24 @ 68b9fde
- Question_Counter: N6
