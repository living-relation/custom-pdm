# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: main
Last_Verified_SHA: ea76430
Updated: 2026-12-18 -- encF03 (Claude Code), via PR #204: enclosure drawing clerical rev F.03 filed (after the one-board PR: box fit, heat model, enclosure copy)

## Current Goal
- Objective: this chat coordinates all work: PDM built at Spark (D1 a, hand-build: ADR-2026-11-30-dfm-spark), firmware feature parity, enclosure released, one-PDM PC tool (open, affordable, fully featured PDM)
- Spec_Ref: none

## Active Blocker
- Status: NONE
- Detail: none

## Next Single Step
- [NEXT] Press jig revB: publish to the models folder with its drawing re-run; Fusion import re-check of A / B (grown + notched outline) (BACKLOG 2026-12-01; heat model sizes done in PR #191)
- [NEXT] Lean hand build final (ADR-2026-12-15-ddp-package: DDP, ~USD 573, frameless stencil; package via tools/make_lean_package.py); board order ON HOLD (Dan J2 d, ADR-2026-12-07-order-hold; re-confirmed 2026-12-15 01:06 UTC): nothing bought; on go, re-quote JLCPCB boards + stencils in Dan's Chrome (prices dated 2026-12-01) and re-check 10-set supply; Section 301 bare-board exclusion ends 2027-01-09; J1 (assembled quote) parked
- [NEXT] Order route when the hold lifts (Dan J5, ADR-2026-12-15-panel-no-redesign): no board redesign; A + B + input on one JLCPCB customer panel 270 x 170 (quote 175.64 / 5 panels, 2026-12-15); first: JLC panel OK (press-fit + mixed 2/4 layer), Spark oven / printer fit, panel gerber tools/ stage (BACKLOG 2026-12-14)
- [NEXT] One-board track (docs/one-board-plan.md; Dan 2026-12-18: J7 a = keep the 3 input boards; 3-board enclosure unchanged, the big board gets a copy with the same outside / look): fab, box fit and heat done (within 2.3 K of the 3-board build); next DansPC: export board-ONE.step + run enclosure/one-board/build_one.py F1 and the v2c checks, then cost re-quote; coordinator: ADR for the scope pick + defaults (BACKLOG 2026-12-15)
- [NEXT] Waiting on Dan: E3 b = enclosure drawing stays unlocked until he says lock; newest is clerical revF.03 (2026-12-18, PR #204: release-record rev-log dates, triangles B-F; models `custom-pdm-enclosure-revF\revF.03`)

## Pointers
- Branch_States: generated (state_manager.py branches)
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-15-template-migrate
- Last_Cleanup: 2026-11-30 @ c6a78c9
- Question_Counter: J8
