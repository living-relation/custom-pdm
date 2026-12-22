# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: main
Last_Verified_SHA: d717378
Updated: 2026-12-21 -- encF04 (Claude Code), via fix/encl-drawing-f04: enclosure drawing clerical rev F.04 filed (mm, 12 install steps, current template)

## Current Goal
- Objective: this chat coordinates all work: PDM built at Spark (D1 a, hand-build: ADR-2026-11-30-dfm-spark), firmware feature parity, enclosure released, one-PDM PC tool (open, affordable, fully featured PDM)
- Spec_Ref: none

## Active Blocker
- Status: NONE
- Detail: none

## Next Single Step
- [NEXT] Press jig revB: publish to the models folder with its drawing re-run; Fusion import re-check of A / B (grown + notched outline) (BACKLOG 2026-12-01; heat model sizes done in PR #191)
- [NEXT] Lean hand build final (ADR-2026-12-15-ddp-package: DDP, ~USD 573; stencil FRAMED 736 x 736 (Dan B2 2026-12-19, ADR-2026-12-19-framed-stencil); package via tools/make_lean_package.py); board order ON HOLD (Dan J2 d, ADR-2026-12-07-order-hold; re-confirmed 2026-12-15 01:06 UTC): nothing bought; on go, re-quote JLCPCB boards + stencils in Dan's Chrome (prices dated 2026-12-01) and re-check 10-set supply; Section 301 bare-board exclusion ends 2027-01-09; J1 (assembled quote) parked
- [NEXT] Order route when the hold lifts (Dan J5, ADR-2026-12-15-panel-no-redesign): no board redesign; A + B + input on one JLCPCB customer panel 270 x 170 (quote 175.64 / 5 panels, 2026-12-15); re-confirmed by Dan 2026-12-18 (input board becomes 4L ENIG); first: JLC panel OK (press-fit + mixed 2/4 layer), Spark oven / printer frame fit (two notes drafted, Dan to send), panel gerber tools/ stage (BACKLOG 2026-12-14)
- [NEXT] One-board track (docs/one-board-plan.md; Dan 2026-12-18: J7 a = keep the 3 input boards; 3-board enclosure unchanged): fab, box fit, heat (within 2.3 K), enclosure copy CPDM-ENC-200-F1 built + all v2c checks pass on DansPC (outside unchanged), cost 149 vs 224 USD for 5 PDMs; left only if Dan wants to build it: publish the copy + drawing, then order route; coordinator: ADR for the scope pick + defaults (BACKLOG 2026-12-15)
- [NEXT] Waiting on Dan: E3 b = enclosure drawing stays unlocked until he says lock; newest is clerical revF.04 (2026-12-21: mm from the model, 12 install steps by part group, current template; models `custom-pdm-enclosure-revF\revF.04`); F.05 = size views onto the BOM sheet once handbuilt-cad can (plugin request sent), title-block company still the COMPANY placeholder

## Pointers
- Branch_States: generated (state_manager.py branches)
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-19-framed-stencil
- Last_Cleanup: 2026-11-30 @ c6a78c9
- Question_Counter: J8
