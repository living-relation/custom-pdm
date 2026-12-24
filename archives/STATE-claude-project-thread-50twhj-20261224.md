# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: claude/project-thread-50twhj
Last_Verified_SHA: f021eb8
Updated: 2026-12-24 -- claude-project-thread-50twhj: order plan section 5 added (one assembled big board at PCBWay ~USD 900-1,000 vs two at JLCPCB ~USD 1,200; second JLCPCB board adds ~USD 340); before that, the status board link recorded in repo-profile.json

## Current Goal
- Objective: this chat coordinates all work: PDM boards ordered assembled by Dan (ADR-2026-12-23-assembled-order), firmware feature parity, enclosure released, one-PDM PC tool (open, affordable, fully featured PDM)
- Spec_Ref: none

## Active Blocker
- Status: NONE
- Detail: none

## Next Single Step
- [NEXT] Press jig revB: publish to the models folder with its drawing re-run; Fusion import re-check of A / B (grown + notched outline) (BACKLOG 2026-12-01; heat model sizes done in PR #191)
- [NEXT] Build route = assembled boards ordered by Dan (ADR-2026-12-23-assembled-order, docs/assembled-order-plan.md): estimate 2026-12-23 one-board ~USD 1,200 (2 main + 3 input) vs 3-board ~USD 1,295; a single big board only at PCBWay ~USD 900-1,000, no spare (section 5); waits on Dan K7 (which design); then: one-board section of docs/order-checklist.md if picked, live JLCPCB quote in Dan's browser, Dan orders and pays. Fusion .f3z / EAGLE exports dropped; leftover on the work PC RESEARCH-SPARK-ENGR: local branch claude/leanpkg3-fusion-f3z (2 unpushed commits, A + B 3D exports) to review and clean
- [NEXT] One-board track (docs/one-board-plan.md; Dan 2026-12-18: J7 a = keep the 3 input boards; 3-board enclosure unchanged): fab, box fit, heat (within 2.3 K), enclosure copy CPDM-ENC-200-F1 built + all v2c checks pass on DansPC (outside unchanged), cost 149 vs 224 USD for 5 PDMs; left only if Dan wants to build it: publish the copy + drawing, then order route (ADR-2026-12-22-one-board)
- [NEXT] Waiting on Dan: E3 b = enclosure drawing stays unlocked until he says lock; newest is clerical revF.05 (2026-12-21: size views on sheet 2 at 1:4, company box blank per K2 a; models `custom-pdm-enclosure-revF\revF.05`); two handbuilt-cad engine faults left on it: D / F triangles inside the BOM table at item 13, false line under one lid slot in the top view (plugin report)

## Pointers
- Branch_States: generated (state_manager.py branches)
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-23-assembled-order
- Last_Cleanup: 2026-11-30 @ c6a78c9
- Question_Counter: K8
