# STATE (max 30 lines, overwrite only)
Repo: custom-pdm
Branch: fix/presfit-edge-3mm
Last_Verified_SHA: none
Updated: 2026-12-01 -- presfit-edge worker

## Current Goal
- Objective: Dan H2 'widen boards a touch': A / B outlines grow so every 7461084 press-fit hole wall keeps Wurth's 3 mm to the board edge
- Spec_Ref: Wurth 7461084 data sheet rev 001.003 (press-fit process notes); REDCUBE PRESS-FIT design guide o120138v410 (Processing)

## Active Blocker
- Status: BLOCKED (not merged; stopped before any enclosure change, per the job plan)
- Detail: the 1.55 mm top growth hits the 5 north lid-screw bosses (CPDM-ENC-102, dia 9 at y 5.0, reach y 0.5): 1.05 mm deep, 5.8 mm wide, at world x 20.0 / 75.0 (B), 130.1 / 185.1 (A1), 185.1 / 240.2 (A2); overlaps 13.7 / 11.4 / 7.0 mm3 (clearance_v2c F1)

## Next Single Step
- [NEXT] Coordinator: pick the fix (a board arc notches r 5.0 round each boss (rec) / b move the 5 north lid screws 1.6 mm north: lid + sink revG / c drop the top growth: accept 1.49 mm at the top edge (H2 a)), then finish this branch: docs, BACKLOG, archive, PR

## Pointers
- Branch_States: none
- Backlog: BACKLOG.md
- Latest_ADR: ADR-2026-12-01-dan-answers
