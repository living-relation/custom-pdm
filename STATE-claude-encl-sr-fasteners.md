# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: claude/encl-sr-fasteners
Last_Verified_SHA: f3c8f20
Updated: 2026-12-23 -- Claude Code (RESEARCH-SPARK-ENGR)

## Current Goal
- Objective: every enclosure F1 fastener stainless with SR's own number, terminal screws A2-70, M6 joints 9.0 deep; outside unchanged; dry run only, no PR, no release, nothing locked
- Spec_Ref: docs/enclosure-v2c.md section 7b (torque recheck); handbuilt-cad CAD-RULES 22 / 30, DRAWING-RULES 43 / 104

## Active Blocker
- Status: BLOCKED
- Detail: (1) fusion-desktop lock held by another job; (2) SparkleBots has no live v2c assembly, only the archive (BACKLOG 2026-12-23 hub line). M2 / M3 stay defaults Dan may change

## Next Single Step
- [NEXT] Phase 2 on the work PC: get the live assembly into SparkleBots, then fusion_v2c.py sr_place, STEP export, step_diff, rev G, PR. Staged input, hashes checked: C:\Users\Administrator\Projects\_scratch\encl-revG (stage, step_sha_seed.json)

## Pointers
- Branch_States: none
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-23-m6-depth
