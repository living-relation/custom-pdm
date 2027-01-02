# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: living-relation/project-thread-cvtb23
Last_Verified_SHA: 65d8d82
Updated: 2027-01-01 -- claude (failure thread): both designs run to failure; 4 firmware faults fixed, 2 board weak spots wait for Dan (U2); drawings H.02 / D.02 still wait for Dan

## Current Goal
- Objective: this chat coordinates all work: PDM boards designed for an assembled order, order files ready as design output (buying is Dan's, out of scope), firmware feature parity, enclosure released, one-PDM PC tool (open, affordable, fully featured)
- Spec_Ref: GOAL.md

## Active Blocker
- Status: BLOCKED
- Detail: both enclosure drawings (3-board H.02 on rev H, one-board D.02 on rev D; parts list bottom to top, bent leaders, plain boards) wait for Dan's approval; every older model rev is do-not-build. The order files work as they are; U2 would make the boards safer

## Next Single Step
- [NEXT] Dan approves or marks up drawings H.02 / D.02 (filed in the models folder 2026-12-27, hash-checked; copies in the shared project files, enclosure/); on yes stamp the next issue (release README files)

## Pointers
- Branch_States: generated (state_manager.py branches)
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2027-01-01-failure-limits, ADR-2027-01-01-settings-reread, ADR-2026-12-28-z1-leftovers
- Last_Cleanup: 2026-12-24 @ 68b9fde
- Question_Counter: N9
