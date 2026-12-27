# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: main
Last_Verified_SHA: 73d1a45
Updated: 2026-12-27 -- Claude (keeper thread): question N7 answered a) and recorded (ADR-2026-12-27-n7-old-releases); N8 (shared items no longer needed) is in BACKLOG open questions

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
- Latest_ADR: ADR-2026-12-27-n7-old-releases, ADR-2026-12-26-bom-bottom-up, ADR-2026-12-26-drawing-sleeves-wires
- Last_Cleanup: 2026-12-24 @ 68b9fde
- Question_Counter: N9
