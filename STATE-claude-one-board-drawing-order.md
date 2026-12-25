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
- Detail: heavy builds wait for free memory on the work PC (another CAD job shares it)

## Next Single Step
- [NEXT] Rebuild rev A from the recreated inputs (switches off) and prove it with enclosure/one-board/compare_release.py, then build rev B
- [NEXT] Write enclosure/one-board/storyboard.py and the assembly-order check, wire it into run_one.sh
- [NEXT] Fusion copy (lock), drawing rev B, file, PR

## Pointers
- Branch_States: none
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-24-gap-pad-overhang
