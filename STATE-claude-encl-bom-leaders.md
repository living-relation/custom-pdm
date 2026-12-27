# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: claude/encl-bom-leaders
Last_Verified_SHA: none
Updated: 2026-12-26 -- Claude Code (work PC)

## Current Goal
- Objective: drawing-only reissue of both enclosure drawings, H.02 (3-board) and D.02 (one-board): parts lists read bottom to top, bent leaders, wires drawn in place. Models stay rev H / rev D.
- Spec_Ref: docs/enclosure-v2c.md 7h

## Active Blocker
- Status: BLOCKED
- Detail: drawing template (handbuilt-cad plugin) calls both drawings NOT READY for two faults of its own: screws counted as fitted again, threads in maker models it can't simplify. Sent to HB and WS Plugins 2026-12-26

## Next Single Step
- [NEXT] When the plugin fix is in: redraw both, look at every sheet, file revH.02 and revD.02, update the release records, pr-closeout

## Pointers
- Branch_States: none
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-26-n7-old-releases, ADR-2026-12-26-wires-drawn-in-place
