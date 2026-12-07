# One 3-board PDM near $500: lean hand build (Dan J3 a, 2026-12-07; read 2026-12-07)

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
