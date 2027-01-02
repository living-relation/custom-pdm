# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: living-relation/project-thread-cvtb23
Last_Verified_SHA: 085f47a
Updated: 2027-01-02 -- claude (failure thread): second night of run-to-failure tests done, 108 more faults fixed (docs/failure-campaign-2027-01.md 6); drawings H.02 / D.02 still wait for Dan

## Current Goal
- Objective: this chat coordinates all work: PDM boards designed for an assembled order, order files ready as design output (buying is Dan's, out of scope), firmware feature parity, enclosure released, one-PDM PC tool (open, affordable, fully featured)
- Spec_Ref: GOAL.md

## Active Blocker
- Status: BLOCKED
- Detail: both enclosure drawings (3-board H.02 on rev H, one-board D.02 on rev D; parts list bottom to top, bent leaders, plain boards) wait for Dan's approval; every older model rev is do-not-build. The order files of 2027-01-02 hold the crack-safe capacitors and the input-board diode (U2 a)

## Next Single Step
- [NEXT] Dan approves or marks up drawings H.02 / D.02 (filed in the models folder 2026-12-27, hash-checked; copies in the shared project files, enclosure/); on yes stamp the next issue (release README files)

## Pointers
- Branch_States: generated (state_manager.py branches)
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2027-01-02-overnight-fixes, ADR-2027-01-01-board-change-u2, ADR-2027-01-01-failure-limits
- Last_Cleanup: 2026-12-24 @ 68b9fde
- Question_Counter: N9
