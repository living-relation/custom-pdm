# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: claude/project-thread-3t63ss
Last_Verified_SHA: 73d1a45
Updated: 2026-12-26 -- Claude Code (enclosure drawings thread): parts list direction corrected in DECISIONS (bottom to top, Dan 2026-12-26); drawings H.01 and D.01 get their parts lists redrawn once the drawing template is ready

## Current Goal
- Objective: this chat coordinates all work: PDM boards designed for an assembled order, order files ready as design output (buying is Dan's, out of scope), firmware feature parity, enclosure released, one-PDM PC tool (open, affordable, fully featured)
- Spec_Ref: none

## Active Blocker
- Status: BLOCKED
- Detail: both enclosure drawings (3-board H.01 on rev H, one-board D.01 on rev D) need their parts lists redrawn bottom to top, then Dan's approval; every older model rev is do-not-build. The order files have no known fault left

## Next Single Step
- [NEXT] Redraw the parts lists of H.01 and D.01 bottom to top (ADR-2026-12-26-bom-bottom-up) once the template has bent leaders; then Dan approves or marks them up, on yes stamp the next issue (release README files)

## Pointers
- Branch_States: generated (state_manager.py branches)
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-26-bom-bottom-up, ADR-2026-12-26-drawing-sleeves-wires, ADR-2026-12-25-deck-holes
- Last_Cleanup: 2026-12-24 @ 68b9fde
- Question_Counter: N8
