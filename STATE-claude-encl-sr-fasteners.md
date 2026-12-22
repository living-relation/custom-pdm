# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: claude/encl-sr-fasteners
Last_Verified_SHA: b42b224
Updated: 2026-12-22 -- Claude Code (DansPC)

## Current Goal
- Objective: every screw row of the enclosure F1 BOM carries the SR Fasteners number written by SR's own code (Dan 2026-12-22); outside and look unchanged; phase 1 = dry run only, no PR, no release, nothing locked
- Spec_Ref: handbuilt-cad CAD-RULES 22 / 30, DRAWING-RULES 102 / 104

## Active Blocker
- Status: NONE
- Detail: none (M1 M6 stud = McMaster 1078N128 cut to 19 is a coordinator default, needs Dan's confirmation; BACKLOG 2026-12-22)

## Next Single Step
- [NEXT] Phase 2 on the work PC once Fusion is free: enclosure/v2c/src/fusion_v2c.py sr_place, STEP export, step_diff, rev G release, PR (BACKLOG 2026-12-22). Dry run passed 2026-12-22: drawing check ok, 57 part models = rev F

## Pointers
- Branch_States: none
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-22-one-board
