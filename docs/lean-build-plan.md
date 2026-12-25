# One 3-board PDM near $500: lean hand build (Dan J3 a, 2026-12-07; read 2026-12-07)

> **Superseded 2026-12-23** (ADR-2026-12-23-assembled-order): the boards are designed for a fully assembled order, not for a hand build at Spark. Kept as a record; current route: `docs/assembled-order-plan.md`, `docs/order-checklist.md`.

One PDM = 2 x board A, 1 x board B, 3 x input board. Prices USD, landed in the US. ASSUMED = no published price.

## Options by vendor and assembly mode

| Vendor | Assembly mode | Landed total | Meets press-fit +-0.05 mm? | Notes |
|---|---|---|---|---|
| JLCPCB boards + 1 combined stencil, parts from LCSC/US, Spark hand build | Hand place + Spark oven | **~$505-530** | Yes | the lean plan below |
| JLCPCB boards + 3 framed stencils, US parts, Spark hand build | Hand place + Spark oven | ~$690 | Yes | today's baseline |
| JLCPCB Economic, places basic passives only; Spark adds the rest | Partial | ~$450-560 ASSUMED | Yes | pays a 2nd board B (min qty 2) and 41 % duty; the hand-placed parts need paste on an already populated board (syringe), so a 2nd reflow |
| NextPCB turnkey ($200 off SMT) | Full | ~$700-800 ASSUMED | **No** (+-0.075 mm) | out on spec |
| JLCPCB Economic turnkey | Full | ~$850-950 ASSUMED | Yes | 2nd board B, ~$185 extended-part fees, 41 % duty |
| PCBWay ($29 assembly promo) | Full | ~$800-1,000 ASSUMED | Advanced tier only (sales quote) | |
| Elecrow / Aisler / MacroFab (US) | Full | $800 to over $1,200 | not published / no | Aisler press-fit +75 um max |
| OSH Park, AdvancedPCB $66 special | Bare | $300-560+ | **No** | 1/2 oz inner / not eligible |

## Lean plan, line by line

| Item | Baseline | Lean | How |
|---|---|---|---|
| Bare boards (JLCPCB, 5 of each) | ~$305 | ~$250-275 | input board on lead-free HASL (~$15-19 less), new-customer coupon ($6), Spark imports CPT and pays the legal 12.5 % duty instead of JLC's flat ~35 % (~$30-45 less, business only; else DDP ~$275) |
| Stencils | $102 | ~$15-30 | all 3 designs on ONE stencil (JLC allows it, free under 5 designs when we lay it out); frameless 280 x 280 ships in the board box (~$15-20, price ASSUMED) or framed 370 x 470 (~$29 + own shipping) |
| Parts | ~$264 incl. shipping | ~$225-235 | cheapest in-stock source per line (LCSC where cheaper, +35 % duty) ~ -$25; Spark's stock passives ~ -$25-31 (c8 rule) |
| Press-fit terminals | $24 | $24 | required |
| **Total** | **~$690** | **~$505-530** | |

## Risks / checks
- Frameless stencil only works if Spark's printer takes a tension frame, else tape it in a hand jig (ask Wesley; BACKLOG 2026-11-30).
- CPT import needs Spark to be the importer of record.
- Section 301 bare-board exclusion ends 2027-01-09: boards should land before then (order by about mid-December).
- Re-read JLCPCB prices in Dan's Chrome before checkout (board prices are from 2026-12-01).

Sources: jlcpcb.com/capabilities/pcb-capabilities (press-fit +-0.05, multilayer ENIG); jlcpcb.com/help/article/us-tariff-policy-faq (35-92.5 %, updated 2026-10-29); jlcpcb.com/help/article/combine-multiple-pcb-designs-onto-one-smt-stencil; jlcpcb.com/help/article/extra-charge-for-stencil; jlcpcb.com/help/article/pcb-assembly-price; nextpcb.com/pcb-capabilities (+-0.075); nextpcb.com/blog/nextpcb-discount; community.aisler.net/t/press-fit/4429; ghy.com/?p=31331 (exclusion to 2027-01-09); repo docs/parts-audit.csv, docs/quotes-2026-11-30.md.

## Final plan (J4 b = Dan imports, DDP; stencil changed to FRAMED by Dan 2026-12-19, ADR-2026-12-19-framed-stencil)

Itemized, one PDM, landed in the US, USD. Parts prices read 2026-11-30 (`docs/parts-audit.csv`), board prices
2026-12-01 (JLCPCB web price at the grown sizes): **re-quote both at go**. ASSUMED = no published price.

| # | Item | Qty | USD | Basis |
|---|---|---|---|---|
| 1 | Board A, 4 layer, ENIG, TG155, 1 / 1 oz, press-fit holes | 5 (2 used) | 80.60 | JLCPCB web price 2026-12-01 |
| 2 | Board B, same spec | 5 (1 used) | 105.80 | JLCPCB web price 2026-12-01 |
| 3 | Input board, 2 layer, lead-free HASL | 5 (3 used) | ~5.90 | ENIG price 21.10 minus JLCPCB's ENIG charge 15.20 (ASSUMED) |
| 4 | New-customer PCB coupon | | -6.00 | JLCPCB help 1142 (2026-09-09) |
| 5 | JLCPCB DDP tariff on 1-4 (~35 %) | | ~65.20 | JLCPCB tariff FAQ (35-92.5 %, 2026-10-29) |
| 6 | UPS DDP shipping, boards + stencil in one box | | 25.51 | JLCPCB checkout estimate 2026-12-01 |
| 7 | Stencil: ONE framed 736 x 736 mm (29 x 29 in, MPM AccuFlex frame; valid area 500 x 500), 0.12 mm, electropolished, holding the 270 x 170 panel | 1 | TBD | JLCPCB quote tool only (price not published); ships apart from the boards, own shipping TBD (supersedes the frameless ~9.72) |
| 8 | JLCPCB stencil tariff (~90 %) | | ~8.75 | ASSUMED from the 2026-03-17 rate |
| 9 | Parts, cheapest in-stock source per line (`docs/lean-build-bom.csv`, 55 lines) | 1 set | 226.19 | Mouser 116.84 (17 lines), Digi-Key 38.17 (4), LCSC 71.18 incl. 35 % duty (33) |
| 10 | Press-fit terminals Wurth 7461084 (Digi-Key) | 6 | 23.64 | Digi-Key 2026-11-30 |
| 11 | Parts shipping: Mouser free over $100; Digi-Key ~7; LCSC ~20 | | ~27.00 | ASSUMED (Mouser help page) |
| 12 | Paste (SAC305 Type 4) and flux | | 0 | Spark stock |
| | **Total** | | **~$573** | |
| | Spark-stock passives, if on hand (17 lines marked `maybe`) | | -10.19 | c8 rule: confirm with Spark |
| | Stencil laid out by us instead of JLCPCB's $4.20 | | 0 | JLCPCB charges nothing under 5 designs if we panel it |

Why it is above the 2026-12-07 estimate of $505-530: Dan chose DDP (CPT would save ~$30-45), parts shipping
(~$27) was not counted, and only ~$10 of passives are cheap generic lines that Spark might hold (not ~$25-31).
Left levers: Spark imports CPT (-30 to -45); have LCSC ship the LCSC lines with the JLCPCB boards (ASSUMED -20).

### Stencil change (Dan 2026-12-19, B2: "Framed, update now")
Spark's printer runs framed stencils only (Dan 2026-12-18: "We can only run framed stencil in the machine"); a frameless
sheet would mean rolling paste by hand. The order uses ONE JLCPCB framed stencil 736 x 736 mm (valid area 500 x 500) for
the 270 x 170 panel. Its price and separate shipping are TBD until the JLCPCB quote at go; rows 7-8 above change with it.
Flow at Spark (Dan 2026-12-19): paste printer (framed stencil) -> parts placed by hand (no pick-and-place program) ->
reflow oven. The stencil and its frame go only in the paste printer; the oven sees only the board.
OPEN for Wesley: the frame size Spark's MPM AccuFlex holds (the 736 x 736 mm / 29 x 29 in here is the public standard,
not confirmed on Spark's unit); the stencil must be ordered to that exact frame size.
