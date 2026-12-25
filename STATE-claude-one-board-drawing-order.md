# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: claude/one-board-drawing-order
Last_Verified_SHA: ca0493f
Updated: 2026-12-24 -- Claude Code

## Current Goal
- Objective: one-board enclosure CPDM-ENC-200-F1 rev B: the lid can be fitted over tightened copper posts, a build-order check stops this class of fault, and the drawing shows a buildable order with the board's power terminals
- Spec_Ref: docs/enclosure-v2c.md section 8; ADR-2026-12-24-lid-post-scallops

## Active Blocker
- Status: NONE
- Detail: CAD jobs run on Windows under a memory limit (never touch the shared WSL)

## Next Single Step
- [NEXT] TASK.md step 1: set gnd_relief_x in enclosure/one-board/build_one.py from the lid shift map (the lid still scrapes the ground bar 16 to 22 mm up), rebuild, order_check_v2c.py must pass

## Pointers
- Branch_States: none
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-24-lid-post-scallops, ADR-2026-12-24-3-board-enclosure-too
