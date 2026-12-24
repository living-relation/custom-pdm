# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: claude/encl-one-board-fusion
Last_Verified_SHA: 436de03
Updated: 2026-12-24 -- Claude Code

## Current Goal
- Objective: both enclosures live in Fusion (SparkleBots), ready for a heat sink swap; then release CPDM-ENC-200-F1 rev A and CPDM-ENC-100-F1 rev G
- Spec_Ref: docs/enclosure-v2c.md sections 7c and 8

## Active Blocker
- Status: BLOCKED
- Detail: heat sink relief at T1-T4 not decided (bare pads 0.902 mm, masked copper 0.825; numbers in docs/enclosure-v2c.md 7c). No release, no models folder, no PR until the coordinator's message.

## Next Single Step
- [NEXT] With the same new heat sink STEP and part_geom.json entry in BOTH _scratch\encl-one\rel\one-board and \three-board (one shared design): take the fusion-desktop lock and run the swap in the header of enclosure/v2c/src/fusion_v2c.py, then fusion_step_check.py on the new export

## Pointers
- Branch_States: none
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-23-m4-terminal-screws
