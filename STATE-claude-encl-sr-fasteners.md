# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: claude/encl-sr-fasteners
Last_Verified_SHA: 0751de8
Updated: 2026-12-23 -- Claude Code (DansPC)

## Current Goal
- Objective: every enclosure F1 screw row carries SR's own number, all 18-8 stainless (relayed by the coordinator 2026-12-23, to confirm with Dan); outside unchanged; dry run only, no PR, no release, nothing locked
- Spec_Ref: docs/enclosure-v2c.md section 7b (torque recheck); handbuilt-cad CAD-RULES 22 / 30, DRAWING-RULES 43 / 104

## Active Blocker
- Status: NONE
- Detail: M2 (screw strength) and M3 (M6 screw depth) wait for Dan before rev G, in full in BACKLOG "Open questions"; stud BelMetric S6X20FSS cut to 19 is a default Dan can change

## Next Single Step
- [NEXT] Phase 2 on the work PC once Dan answers M2 and M3: fusion_v2c.py sr_place, STEP export, step_diff, rev G, PR (BACKLOG 2026-12-22). Dry run passed 2026-12-23: BOM check 0 fails, drawing ok, 57 parts = rev F

## Pointers
- Branch_States: none
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-22-one-board
