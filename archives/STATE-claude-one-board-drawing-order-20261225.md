# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: claude/one-board-drawing-order
Last_Verified_SHA: 10c68cb
Updated: 2026-12-25 -- Claude Code

## Current Goal
- Objective: one-board enclosure CPDM-ENC-200-F1 rev B: the lid can be fitted over tightened copper posts, a build-order check stops this class of fault, and the drawing shows a buildable order with the board's power terminals
- Spec_Ref: docs/enclosure-v2c.md section 8; ADR-2026-12-24-lid-post-scallops

## Active Blocker
- Status: NONE
- Detail: none. CAD jobs run on Windows under a memory limit (never touch the shared WSL)

## Next Single Step
- [NEXT] Merge PR 245, copy the staged revB folder beside revA in the models folder and check it against MANIFEST-revB.sha256; then rev G when the coordinator says go

## Pointers
- Branch_States: none
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-24-lid-post-scallops, ADR-2026-12-24-3-board-enclosure-too
