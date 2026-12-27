# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: claude/encl-bom-leaders
Last_Verified_SHA: none
Updated: 2026-12-27 -- Claude Code (work PC)

## Current Goal
- Objective: drawing-only reissue of both enclosure drawings, H.02 (3-board) and D.02 (one-board): parts lists read bottom to top, bent leaders, wires drawn in place. Models stay rev H / rev D.
- Spec_Ref: docs/enclosure-v2c.md 7h

## Active Blocker
- Status: BLOCKED
- Detail: no final drawing exists yet. Both final draws were stopped on the work PC at 2026-12-27 00:50 ET, before their first step view: Dan wants the memory of that PC free, so they run on DansPC (Dan 2026-12-27 00:48 ET)

## Next Single Step
- [NEXT] On DansPC: follow MANIFEST.txt in OneDrive _claude-staging/encl-bl-handover (inputs, commands, sheet checks), draw both, look at every sheet; both must end DRAWING READY
- [NEXT] Then file revH.02 / revD.02 (hash-checked), add the release README rows and manifests, open the PR, pr-closeout

## Pointers
- Branch_States: none
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-26-n7-old-releases, ADR-2026-12-26-wires-drawn-in-place
