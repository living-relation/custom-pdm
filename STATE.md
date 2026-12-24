# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: main
Last_Verified_SHA: 3d2c5f2
Updated: 2026-12-24 -- claude (plugin-update thread): automatic workstation file updates are on for this repo; the DansPC update switches and CAD setup re-run wait for Dan (P1, BACKLOG); before that, one-board enclosure sleeves and small-head screw (PR #227)

## Current Goal
- Objective: this chat coordinates all work: PDM boards ordered assembled by Dan (ADR-2026-12-23-assembled-order), firmware feature parity, enclosure released, one-PDM PC tool (open, affordable, fully featured)
- Spec_Ref: none

## Active Blocker
- Status: NONE
- Detail: none

## Next Single Step
- [NEXT] Order = one-board assembled at JLCPCB, 2 main + input boards, ~USD 1,200 est. (Dan K7 a; ADR-2026-12-23-one-board-order; steps docs/order-checklist.md): live quote in Dan's browser, Dan orders and pays; leftovers in BACKLOG 2026-12-23; board files rebuilt 2026-12-24 (screw-hole rings 4.6 mm beside the +12 V terminals, docs/one-board-plan.md): order only from the current hardware/fab/one-board
- [NEXT] One-board enclosure CPDM-ENC-200-F1: Fusion update and rev A on the work PC (steps: BACKLOG 2026-12-24 "FIRST for CPDM-ENC-200-F1 rev A" and its addition; review copy 20261224-1251); 3-board rev G is on hold

## Pointers
- Branch_States: generated (state_manager.py branches)
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-24-plugin-update-switches, ADR-2026-12-24-bh1-small-head-screw, ADR-2026-12-24-n4-standoff-sleeve
- Last_Cleanup: 2026-11-30 @ c6a78c9
- Question_Counter: N5 (plugin-update thread: P2)
