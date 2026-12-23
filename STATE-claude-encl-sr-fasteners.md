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
- [NEXT] Confirm the re-run of 2026-12-23 (BOM check 0 fails, 57 parts = rev F; logs in WSL ~/scratch/encSR/logs and geo.log), then report to the coordinator; phase 2 on the work PC follows (BACKLOG 2026-12-22)

## Pointers
- Branch_States: none
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-22-one-board
