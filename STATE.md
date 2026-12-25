# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: main
Last_Verified_SHA: ca0493f
Updated: 2026-12-25 -- Claude Code (one-board enclosure thread): enclosure rev B made and checked, its drawing waits for Dan's approval; 3-board enclosure DO NOT BUILD until rev G; order files NOT READY until U1

## Current Goal
- Objective: this chat coordinates all work: PDM boards designed for an assembled order, order files ready as design output (buying is Dan's, out of scope), firmware feature parity, enclosure released, one-PDM PC tool (open, affordable, fully featured)
- Spec_Ref: none

## Active Blocker
- Status: BLOCKED
- Detail: 3-board enclosure rev F cannot be closed (do not build; rev G fixes it). One-board enclosure: rev B replaces rev A, drawing is a review copy until Dan approves. Order files: some outputs switch on while the control chip resets; the resistors are drawn and wait for Dan (question U1)

## Next Single Step
- [NEXT] Dan answers U1 (BACKLOG.md); on yes follow the BACKLOG 2026-12-24 boardproof line: resistors into both board builds, order files remade and checked
- [NEXT] 3-board enclosure rev G on the coordinator's go: same bar notches, W039 route and build-order check as one-board rev B (docs/enclosure-v2c.md 7f)

## Pointers
- Branch_States: generated (state_manager.py branches)
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-24-lid-post-scallops, ADR-2026-12-24-sleep-input-hold, ADR-2026-12-24-jig-part-drawings
- Last_Cleanup: 2026-12-24 @ 68b9fde
- Question_Counter: N6
