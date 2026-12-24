# Assembled-board order plan (Dan orders, 2026-12-23)

Dan, 2026-12-23 21:01 UTC: "I'm resolving to order complete assembled boards myself due to it being too difficult to
organize the machines at my work". This replaces the lean hand build at Spark (`docs/lean-build-plan.md`,
`docs/spark-build.md`) as the build route. Nothing here was ordered, uploaded or put in a cart: Dan orders and pays.

## 1. Short answer (prices USD, read 2026-12-23 unless dated)

| Order at JLCPCB (Standard PCBA, DDP) | What arrives assembled | Landed estimate |
|---|---|---|
| **One-board design** (`hardware/fab/one-board`) + input boards | 2 main boards (JLCPCB's minimum is 2) + 3 input boards = 1 PDM and a spare main board | **about 1,200** |
| 3-board design (`hardware/fab/board-a`, `board-b`) + input boards | 2 A + 2 B (minimum 2: one spare B) + 3 input = 1 PDM | **about 1,295** |
| Two complete PDMs | one-board: 2 main + 6 input, about 1,210; 3-board: 4 A + 2 B + 6 input, about 1,465 | |

The one-board is cheaper because one design pays the fixed assembly and board fees once, and its forced second
board is a whole spare main board instead of a spare board B. Both builds hold the same parts and fit the same
enclosure outside (the one-board uses the enclosure copy CPDM-ENC-200-F1, inside changes only, built and checked
2026-12-18, not yet published with a drawing: `docs/one-board-plan.md`). The estimate is not a quote: the live
JLCPCB quote at order time replaces it.

## 2. How the estimate is built

- Assembly fees: JLCPCB "PCB assembly price" page (last updated 2026-10-22, read 2026-12-23,
  https://jlcpcb.com/help/article/pcb-assembly-price), Standard, one side: setup 25.56, stencil 8.21, 1.53 per BOM
  line, 0.0016 per SMD joint, 0.0164 per hand joint + 3.58 labour, 0.45 placement check, packing 0.50; + 20
  inspection for the globally sourced terminal T1-T8 (ASSUMED to count as a connector, as in
  `docs/assembly-options.md` first estimate 3.1). Counts from `hardware/fab/*/*-bom-jlcpcb.csv` and the pad counts
  in `docs/assembly-options.md` (A 464 SMD / 20 hand joints, B 700 / 52, input 143 / 12, one-board 1628 / 92).
- Minimum assembled quantity 2 (Economic 2-50, Standard 2-80,000; PCBA capabilities page, read 2026-12-23,
  https://jlcpcb.com/capabilities/pcb-assembly-capabilities). Standard takes a single board up to 460 x 500 mm, so
  the 260.5 x 96.8 mm one-board fits.
- Parts: every JLCPCB BOM line at its LCSC price break for the lot, never under LCSC's smallest quantity; LCSC
  product API read 2026-12-23. The MCU is priced as STM32F446RET6 (C69336, 10.07, 3,140 in stock), the approved
  alternate, because STM32F446RET7 (C1343794) has 0 stock. Crystal ECS-80-18-30Q-CES-TR 0.89 and terminal
  74650074R 3.411 (Digi-Key, `docs/parts-audit.csv`, read 2026-11-30).
- Bare boards: JLCPCB calculator 2026-12-18 (`docs/one-board-plan.md`): 10 A + 5 B + 15 input 223.68; 5 one-board +
  15 input 149.25. Tented vias, ENIG, TG155, 1 oz inner, press-fit holes.
- Duty: 35 % on boards, fees and parts (JLCPCB US tariff FAQ, last updated 2026-12-22: individuals must take DDP,
  total "About 35%~92.5%", no adjustment inside 35-90 %; https://jlcpcb.com/help/article/us-tariff-policy-faq).
  The per-product rate table is an image: 35 % for PCB and SMT is carried from the 2026-11-23 read (ASSUMED still
  current). Shipping 27 (UPS DDP quote 24.82-29.57, 2026-12-18).

| Lot | Fees | Parts | Bare | Sum | + 35 % | + shipping |
|---|---|---|---|---|---|---|
| 3-board, 1 PDM: 2 A, 2 B, 3 input | 107.77 + 134.16 + 50.29 = 292.22 | 140.94 + 274.06 + 7.59 = 422.59 | 223.68 | 938.49 | 1,266.96 | **1,294** |
| One-board, min lot: 2 main, 3 input | 141.51 + 50.29 = 191.80 | 519.05 + 7.59 = 526.64 | 149.25 | 867.69 | 1,171.38 | **1,198** |
| 3-board, 2 PDMs: 4 A, 2 B, 6 input | 109.91 + 134.16 + 51.57 = 295.64 | 259.38 + 274.06 + 12.57 = 546.01 | 223.68 | 1,065.33 | 1,438.20 | **1,465** |
| One-board, 2 PDMs: 2 main, 6 input | 141.51 + 51.57 = 193.08 | 519.05 + 12.57 = 531.62 | 149.25 | 873.95 | 1,179.83 | **1,207** |

Not priced: PCBWay (assembles 1 piece, but publishes no fee list and charges 47.5 % on assembled boards) and
NextPCB (hole tolerance +-0.075 mm fails the press-fit spec): `docs/assembly-options.md` 3.

## 3. Parts the assembly house does not stock or fit

| Part | Where | Status 2026-12-23 | Who handles it |
|---|---|---|---|
| Press-fit power terminals Wurth 7461084 (2 per A, 2 per B; 6 per PDM) | A J1 / J2, B J1 / J3 | never soldered, not in the JLCPCB BOM | Dan presses them in after delivery (arbor press + jig `tooling/press-fit-jig`); buy at Digi-Key 732-3203-ND, 23.64 per PDM (2026-11-30) |
| MCU STM32F446RET7 | U4 (1 per section) | LCSC 0 in stock | pick the approved alternate STM32F446RET6 (C69336) in the BOM step (85 C grade: `docs/parts-audit.md`) |
| FRAM CY15B064J-SXE (C2953601) | 1 per section | LCSC 0 | JLCPCB global sourcing / parts pre-order (9-15 days) |
| TVS SM8S24CA (C1976790) | D2, 1 per section | LCSC 0 | global sourcing; Bourns SM8S24CA-Q is the approved part |
| Crystal ECS-80-18-30Q-CES-TR | Y1, 1 per section | no LCSC number | global sourcing by maker part number |
| Output terminals Wurth 74650074R | B T1-T8 | no LCSC number, no approved alternate | global sourcing; soldered by JLCPCB by reflow (pin in paste; the paste layer has the openings) or by hand with an iron, never wave: Wurth data sheet rev 002.002 (2022-08-01) p. 4 "Wave soldering is not applicable. Reflow soldering is recommended." Asked for in the PCBA remark (`docs/order-checklist.md`); JLCPCB must confirm the method (its public pages name only wave, selective and hand soldering for through-hole parts). Corrected 2026-12-24: this row said hand / wave |
| BOOT switch CJS-1200TB1 (C2921631), JST BM12B-GHS-TBT (C20089173), 10 uF CL21B106KPQNNNE (C32635), 100 nF 0402 CL05B104KO5NNNC (C1525), input-board 10 nF (C57112) | several | LCSC 0 today | JLCPCB's own assembly stock differs from LCSC: check each in the BOM step; pre-order or take JLCPCB's suggested same-value part for the passives |
| USB-C, Micro-Fit, terminals (through-hole) | A J5, B J2, input J2, B T1-T8 | in the BOM | JLCPCB fits them (hand joints are in the fees); T1-T8 never by wave, see their row |
| Input-board pull-up / pull-down solder jumpers | 16 per input board | open on delivery by design | Dan bridges the ones he needs (`docs/order-checklist.md`) |

## 4. What changes in the package

- The order files already exist per design: `hardware/fab/<board>/` (Gerber zip, `*-bom-jlcpcb.csv`,
  `*-cpl-jlcpcb.csv`, `fab-notes.md`, assembly drawing) and the click-by-click `docs/order-checklist.md` (3-board;
  via text fixed in PR #210). A one-board section of the checklist is written if Dan picks that design.
- Dropped: the Fusion `.f3z` and EAGLE exports (they were for sharing with Wesley for the Spark build), the framed
  stencil, the mixed customer panel and the Wesley oven / printer questions.
- Kept as JLCPCB's order-time confirmation: press-fit hole 1.475 mm +-0.05 mm and hole-wall copper (Wurth wants
  25-60 um, JLCPCB publishes an 18 um average): it is in the PCB remark of each fab note, so no separate pre-order
  message is needed.

## 5. Why not ONE assembled big board? (Dan, 2026-12-23 ET)

- JLCPCB assembles 2 boards at least (Economic 2-50, Standard 2-80,000), so the one-board lot is 2 main boards.
  The second board adds about $253 before duty (parts $249, fees $4), about **$342 with 35 % duty**. A single at
  JLCPCB would be about $856 landed; it cannot be ordered.
- PCBWay assembles 1 piece. Read from its public calculators on 2026-12-23 ET (no account, no upload):
  bare one-board 260.5 x 96.8 mm, 4 layers, TG150-160, ENIG, 5 pcs (its least) **$140.71** (+ DHL $40.28);
  assembly service, 1 big board (49 unique parts, 441 SMD parts, 3 QFP, 11 through-hole parts) **$119.69**
  (2 boards $188.41); 3 input boards (7 unique, 135 SMD, 3 through-hole) **$29**. PCBWay marks the assembly
  price "subject to our review" and "Customs duties and VAT are not included".
- ASSUMED: parts for 1 PDM $270-325 (LCSC prices of section 2 plus up to 20 % turnkey markup; PCBWay prices
  parts only after a BOM upload), bare input boards about $30, duty 47.5 % (August 2026 estimate, billed by the
  courier), shipping about $40. Total about **$900-1,000** for one PDM with no spare, against about $1,200 for
  two main boards at JLCPCB.
- MacroFab and other US no-minimum houses publish no prices: a real price needs an account and the files
  uploaded (not done).
- Default until Dan answers K7: the JLCPCB lot of 2 stays the recommendation (a spare for about $340, firmer price).
