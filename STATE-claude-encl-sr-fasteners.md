# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: claude/encl-sr-fasteners
Last_Verified_SHA: f3c8f20
Updated: 2026-12-23 -- Claude Code (DansPC)

## Current Goal
- Objective: every enclosure F1 fastener stainless with SR's own number, terminal screws A2-70, M6 joints 9.0 deep; outside unchanged; dry run only, no PR, no release, nothing locked
- Spec_Ref: docs/enclosure-v2c.md section 7b (torque recheck); handbuilt-cad CAD-RULES 22 / 30, DRAWING-RULES 43 / 104

## Active Blocker
- Status: NONE
- Detail: none; M2 and M3 taken as defaults Dan may change (ADR-2026-12-23-terminal-screws-a270, -m6-depth)

## Next Single Step
- [NEXT] Phase 2 on the work PC: fusion_v2c.py sr_place, STEP export, step_diff, rev G, PR (BACKLOG 2026-12-22). All checks passed 2026-12-23, logs WSL ~/scratch/encSR2/logs

## Pointers
- Branch_States: none
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-23-m6-depth
