# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: claude/one-board-drawing-order
Last_Verified_SHA: ca0493f
Updated: 2026-12-24 -- Claude Code

## Current Goal
- Objective: one-board enclosure CPDM-ENC-200-F1 rev B: the lid can be fitted over tightened copper posts, a build-order check stops this class of fault, and the drawing shows a buildable order with the board's power terminals
- Spec_Ref: docs/enclosure-v2c.md section 8; ADR-2026-12-24-lid-post-scallops (to write)

## Active Blocker
- Status: NONE
- Detail: CAD jobs run on Windows under a memory limit (never touch the shared WSL)

## Next Single Step
- [NEXT] Set gnd_relief_x (bar notch length) from the lid shift map, rebuild rev B, run order_check_v2c.py (must pass; a build with gnd_relief 0 must fail at step 19) and all v2c checks
- [NEXT] Prove the 3-board build unchanged; Fusion copy (lock); drawing rev B from the storyboard; file; PR
- [NEXT] Write docs/enclosure-v2c.md 7f, enclosure/v2c/BUILD-ORDER.md, BACKLOG lines (W1 closed, rev G open, X2 0.05 rub, U1 stays TBD)

## Pointers
- Branch_States: none
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-24-gap-pad-overhang
