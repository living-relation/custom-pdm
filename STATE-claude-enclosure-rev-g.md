# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: claude/enclosure-rev-g
Last_Verified_SHA: 34da042
Updated: 2026-12-25 -- Claude Code

## Current Goal
- Objective: release the 3-board enclosure CPDM-ENC-100-F1 as rev G (lid can be fitted, checked build order), open the lid's gaps on the way down on both enclosures if free, and draw every step at full sheet size on both drawings
- Spec_Ref: ADR-2026-12-24-3-board-enclosure-too (Dan's yes); docs/enclosure-v2c.md 7f

## Active Blocker
- Status: NONE
- Detail: only the Fusion steps wait for the fusion-desktop lock (another job)

## Next Single Step
- [NEXT] Read the lid gap logs of both base builds (TASK.md step 1), then make the inside-only lid fix in enclosure/v2c/src/build_v2c.py (TASK.md step 2)

## Pointers
- Branch_States: none
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-24-3-board-enclosure-too
