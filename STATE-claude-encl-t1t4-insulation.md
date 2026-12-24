# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: claude/encl-t1t4-insulation
Last_Verified_SHA: 6c3dce6
Updated: 2026-12-24 -- Claude Code (DansPC)

## Current Goal
- Objective: solid insulation between the live copper of the main board(s) and the heat-sink pedestals (T1-T4 first), both enclosures, by a larger cut of the existing gap pads; no board, terminal, sink or outside change
- Spec_Ref: docs/enclosure-v2c.md sections 7c and 7d

## Active Blocker
- Status: NONE
- Detail: none

## Next Single Step
- [NEXT] enclosure/v2c/src/build_v2c.py: larger gap pad cuts (35x15, 11.5x83, 24x11.5, 22x11.5) with a guard, then rebuild both enclosures and run all checks (order and numbers: TASK.md)

## Pointers
- Branch_States: none
- Backlog: BACKLOG.md
- Latest_ADR: none
