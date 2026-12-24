# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: claude/project-thread-50twhj
Last_Verified_SHA: f021eb8
Updated: 2026-12-23 -- claude-project-thread-50twhj: Dan picked the one-board design for the assembled order (K7 a, ADR-2026-12-23-one-board-order); order steps written in docs/order-checklist.md

## Current Goal
- Objective: this chat coordinates all work: PDM boards ordered assembled by Dan (ADR-2026-12-23-assembled-order), firmware feature parity, enclosure released, one-PDM PC tool (open, affordable, fully featured PDM)
- Spec_Ref: none

## Active Blocker
- Status: NONE
- Detail: none

## Next Single Step
- [NEXT] Press jig revB: publish to the models folder with its drawing re-run; Fusion import re-check of A / B (grown + notched outline) (BACKLOG 2026-12-01; heat model sizes done in PR #191)
- [NEXT] Order = one-board assembled at JLCPCB, 2 main + input boards, ~USD 1,200 est. (Dan K7 a; ADR-2026-12-23-one-board-order; steps docs/order-checklist.md): live quote in Dan's browser, Dan orders and pays; work-PC leftovers in BACKLOG 2026-12-23
- [NEXT] One-board track (docs/one-board-plan.md): now the build; left: publish the enclosure copy CPDM-ENC-200-F1 + its drawing (built and checked on DansPC 2026-12-18, outside unchanged)
- [NEXT] Waiting on Dan: E3 b = enclosure drawing stays unlocked until he says lock; newest is clerical revF.05 (2026-12-21: size views on sheet 2 at 1:4, company box blank per K2 a; models `custom-pdm-enclosure-revF\revF.05`); two handbuilt-cad engine faults left on it: D / F triangles inside the BOM table at item 13, false line under one lid slot in the top view (plugin report)

## Pointers
- Branch_States: generated (state_manager.py branches)
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-23-one-board-order
- Last_Cleanup: 2026-11-30 @ c6a78c9
- Question_Counter: K8
