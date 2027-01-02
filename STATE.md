# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: main
Last_Verified_SHA: d25c529
Updated: 2027-01-01 -- claude (plugin-update thread): copied workstation close-out check refreshed; before that, old leftovers deleted (card Z1); enclosure drawings H.02 / D.02 still wait for Dan

## Current Goal
- Objective: this chat coordinates all work: PDM boards designed for an assembled order, order files ready as design output (buying is Dan's, out of scope), firmware feature parity, enclosure released, one-PDM PC tool (open, affordable, fully featured)
- Spec_Ref: GOAL.md

## Active Blocker
- Status: BLOCKED
- Detail: both enclosure drawings (3-board H.02 on rev H, one-board D.02 on rev D; parts list bottom to top, bent leaders, plain boards) wait for Dan's approval; every older model rev is do-not-build. The order files have no known fault left

## Next Single Step
- [NEXT] Dan approves or marks up drawings H.02 / D.02 (filed in the models folder 2026-12-27, hash-checked; copies in the shared project files, enclosure/); on yes stamp the next issue (release README files)

## Pointers
- Branch_States: generated (state_manager.py branches)
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-28-z1-leftovers, ADR-2026-12-27-drawing-boards-plain, ADR-2026-12-27-warning-bits
- Last_Cleanup: 2026-12-24 @ 68b9fde
- Question_Counter: N9
