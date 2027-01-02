# Building the boards at Spark (hand place + reflow oven)

> **Superseded 2026-12-23** (ADR-2026-12-23-assembled-order): the boards are designed for a fully assembled order, not for a hand build at Spark. Kept as a record; current route: `docs/assembled-order-plan.md`, `docs/order-checklist.md`.

Written 2026-11-30 by worker sparkbuild (branch `docs/spark-build`, from main c6a78c9), for Wesley (Spark Robotic) and
Dan. Question (Dan 2026-11-30 09:28): Wesley says the boards could be hand-placed on Spark's SMT line and run through
the reflow oven, with some hand soldering; is the part density OK for that? One PDM set = 2 x board A, 1 x board B,
3 x input board. Cost of this route: `docs/assembly-options.md` section 3, route 1.

Every number below was measured from the board files at c6a78c9 (`hardware/board-a/DingoPDM.kicad_pcb`,
`hardware/board-b-max/dingoPDM-Max.kicad_pcb`, `hardware/input-board/input-board.kicad_pcb`) with KiCad 9 python
(read only), and from `hardware/fab/<board>/` (BOM, CPL, paste Gerbers). "Ask Spark" = we do not know what Spark owns
or runs; nothing here assumes it.

## 1. Short answer

- **Yes, a manual build is feasible.** Every part sits on the top side, so each board gets one paste print and one
  oven pass. No BGA, no 0201, no QFN. The smallest passives are three 0402 caps per board A / B; the finest pitch
  is the 0.5 mm LQFP-64 MCU. Nothing needs a pick-and-place machine.
- **The hard parts are the exposed pads**: 8 PROFET switches on board B and 4 on each board A have a big thermal pad
  under the body on plain thermal vias (tented on the back, not filled) into the +12 V copper, and the TI 5 V module (MicroSiP, 0.6 mm pitch) has its pads
  fully under the body. These must go through the oven (or hot air with board preheat), and their joints can only be
  checked by X-ray or by testing.
- **Board B is the heaviest to reflow**: about 127 cm2 of +12 V and 122 cm2 of GND copper (all four 1 oz layers
  added up) on a 106 cm2 board, plus 8 big REDCUBE terminals soldered pin-in-paste. Profile the oven on a spare bare
  board B first.
- **Order of work:** one input board (practice), then one board A, then board B, then the rest.

## 2. Per board

Time assumption (ASSUMED, not measured at Spark): 15 s per simple part from cut tape (passives, diodes, SOT, SOIC),
60 s per fine-pitch or leadless IC (LQFP, MicroSiP, TSSOP / MSOP, TDSO / TSDSO, SOD-882, JST GH), 90 s per REDCUBE
terminal; plus about 10 min to set up and print paste, 10-15 min per oven run, and the iron and inspection times shown.
Later boards of the same design go faster.

| | Input board (x3) | Board A (x2) | Board B (x1) |
|---|---|---|---|
| Size, layers | 66.1 x 64.1 mm, 2 | 72.7 x 96.8 mm, 4 | 111.7 x 96.8 mm, 4 |
| Placements (CPL rows) | 46: 45 SMT + 1 THT | 129: 128 SMT + 1 THT | 194: 185 SMT + 8 THR + 1 THT |
| Unique parts (BOM lines) | 7 | 49 (5 "do not fit") | 52 (4 "do not fit") |
| Smallest part | 0603 (R / C) | 0402 (C52-C54); SOD-882 (D26, D27) | 0402 (C63-C65); SOD-882 (D29, D30) |
| Finest pitch | 1.25 mm (J1 JST GH) | 0.5 mm (U4 LQFP-64, pads 0.3 mm) | 0.5 mm (U4 LQFP-64, pads 0.3 mm) |
| Leadless (pads under body) | 0 | 3: U21 MicroSiP-10 (0.6 mm), D26, D27 | 3: U27 MicroSiP-10 (0.6 mm), D29, D30 |
| Exposed thermal pad (leaded) | 0 | 4 TDSO-14 (U8, U10, U11, U13) + D2 (DO-218AB tab 10.7 x 9.8 mm) | 4 TSDSO-24 (U8-U11) + 4 TDSO-14 (U23-U26) + D2 |
| Via-in-pad (plain, back tented; was filled + capped, section 9) | 7 (J1 x6, R26) | 55 (12 in each TDSO + U21 6 + R59) | 140 (21 in each TSDSO, 12 in each TDSO, U27 6, FB1, U22) |
| Sides | top only | top only | top only |
| Through-hole | J2 Micro-Fit 2x6 (iron) | J5 USB-C (iron); J1, J2 press-fit | J2 USB-C (iron); T1-T8 REDCUBE THR (oven); J1, J3 press-fit |
| BGA | none | none | none |
| Tightest copper gap to a neighbour part | 1.2 mm (D1-D9 row) | 0.40 mm (C52-R4) | 0.40 mm (C63-R10) |
| Hand-place time (ASSUMED, above) | ~12 min place; ~45 min first board incl. print, oven, J2, check | ~45 min place; ~1.6 h per board | ~70 min place; ~2.5 h |
| **Verdict** | **Oven + hand place OK** (an iron alone would also do) | **OK with care** | **OK with care** (hardest: profile first, inspect EPs) |

One set: 590 placements, about 7-8 h of tech time once the oven profile is set (ASSUMED), plus 1-2 h to profile the
oven on a spare bare board. None of the three needs pick-and-place.

## 3. Paste plan

- **Stencils: one per design, top side only** (the B_Paste Gerbers are empty; the CPLs list every part as Top).
  Made by JLCPCB from the existing `hardware/fab/<board>/gerber/*-F_Paste.gtp`; nothing needs to be regenerated.
- **Thickness 0.12 mm**, electropolished. JLCPCB's standard thicknesses are 0.10 / 0.12 / 0.15 / 0.18 / 0.20 mm at no
  extra cost, "commonly 0.10-0.12 mm for fine-pitch", and electropolishing is "Ideal for ICs <= 0.5 mm pitch"
  ([JLCPCB stencil capabilities](https://jlcpcb.com/capabilities/pcb-stencil-manufacturing), read 2026-11-30).
  Area ratio at 0.12 mm (opening area / wall area, needs >= 0.66): LQFP pad 0.3 x 1.55 mm = 1.05; MicroSiP pad
  0.3 x 0.65 mm = 0.86; SOD-882 opening 0.3 x 0.6 mm = 0.83. All pass. 0.15 mm would put more paste into the REDCUBE
  holes but gives the LQFP a ratio of 0.84 and more bridging risk; 0.12 mm is the default.
- **Framed or frameless: ask Spark.** Framed if Spark's paste printer takes a frame (JLCPCB's smallest framed stencil
  is 400 x 300 mm, valid area 240 x 140 mm: every board fits); frameless (from 280 x 380 mm) for a hand print jig.
  For a hand print, hold the board in a jig made from two spare bare boards of the same design taped around it, so
  the stencil lies flat.
- **The paste openings already handle the big pads:** each PROFET thermal pad, the D2 tab and the MicroSiP centre pad
  are printed as several smaller windows (checked: 20 paste features inside each PROFET pad, 4 inside D2, 3 inside
  each MicroSiP pad), and each REDCUBE pin has a 3.1 x 3.1 mm paste-only pad to over-print the hole (pin-in-paste).
- **Paste: SAC305 lead-free, no-clean, Type 4** (fine enough for the 0.3 mm pads; matches the parts' ratings and what
  JLCPCB would use). If Spark's line runs another alloy, use it (ask Spark); leaded Sn63/37 reflows about 30 C cooler,
  which helps board B's heavy copper, and is fine for a prototype.
- **One reflow pass per board**, top side. No glue, no second side.
- **Order per board:** print paste, check the print under magnification (LQFP and MicroSiP), place small to big
  (passives, then ICs, then U8-U11 before T1-T4 on board B), place T1-T8 last, reflow, inspect, then iron the
  through-hole parts (USB-C, Micro-Fit), then the press-fit terminals (section 4).
- **If the stencil prints paste on a "do not fit" pad** (A: U1, U14, D3, D5, D16, D17; B: U1, U12, D5, D7, D8, D10),
  wipe it off before placing. The solder jumpers (A JP1 / JP3, B JP1 / JP2, input JP1-JP16) get no paste.
- **Profile:** use one spare bare board B (5 are ordered, 1 is used) with a thermocouple on a PROFET pad and one near
  T1; run the paste maker's SAC305 profile with a longer soak until the heavy areas reach the peak too. Ask Spark how
  many zones the oven has and whether it has a profiler.

## 4. What Wesley can do with an iron, and what must go through the oven

| Iron OK (after reflow) | Refs | Notes |
|---|---|---|
| Molex Micro-Fit 2x6, through-hole | input J2 | 3 mm pitch, easy |
| USB-C, through-hole | A J5, B J2 | 16 pins in two close rows + 4 shell legs, 0.4 mm holes: fine tip, flux, check bridges |
| Solder jumpers (only if the setup asks for one) | A JP1 / JP3, B JP1 / JP2, input JP1-JP16 | JP1 on A / B is bridged in copper already |
| Touch-up of any 0603 / 0805 / 1206 / SOT-23 / SOD / SOIC / TSSOP / MSOP / JST GH joint | all | normal fine-tip work; TSSOP / MSOP drag solder with flux |
| LQFP-64 MCU (U4 on A and B) | A U4, B U4 | drag soldering works for a skilled tech, but the oven is better; use it only to fix bridges |
| REDCUBE terminals, backup only | B T1-T8 | if a hole did not fill in the oven: 100 W+ iron, big tip, board preheated (the pins sit in big copper); pin-in-paste in the oven is the plan |

| Oven or hot air with preheat only (no iron) | Refs | Why |
|---|---|---|
| PROFET switches, exposed pad | A U8, U10, U11, U13 (TDSO-14); B U8-U11 (TSDSO-24), U23-U26 (TDSO-14) | the +12 V supply goes only through the pad under the body, on 12-21 plain thermal vias into the big +12 V copper |
| TI 5 V module, MicroSiP-10 | A U21, B U27 | all pads under the body, 0.3 mm wide |
| SOD-882 ESD diodes (1.0 x 0.6 mm, leadless) | A D26, D27; B D29, D30 | pads under the body |
| TVS diode DO-218AB | A D2, B D2 | 10.7 x 9.8 mm tab on the GND copper: too much heat for an iron |
| REDCUBE THR terminals | B T1-T8 | made for reflow (pin-in-paste); see the iron backup above |

| Not soldered | Refs | How |
|---|---|---|
| Wurth 7461084 press-fit power terminals | A J1, J2; B J1, J3 | hand press CPDM-JIG-100 after all soldering, board supported under every pin (section 10). **Never solder them** (tin-plated press-fit pins oxidise under heat, Wesley 2026-11-30) |
| Do not fit | A U1, U14, D3, D5, D16, D17; B U1, U12, D5, D7, D8, D10 | leave empty (alternate footprints and spare LEDs) |

## 5. Risks in the dense areas, and how to inspect

| # | Area (refs) | Risk | What to do |
|---|---|---|---|
| 1 | PROFET thermal pads: B U8-U11, U23-U26; A U8, U10, U11, U13 | Pad not wetted or full of voids: the output works at low current but the chip overheats or drops out at load, and it looks like a design fault | Profile on a bare board B; X-ray if Spark has it (ask Spark); otherwise pull one PROFET off a practice board after reflow to look at the pad, and run the bring-up load and temperature steps (`docs/confidence-report.md`) on every output |
| 2 | Board B heat mass: +12 V / GND copper, T1-T8, D2 | Cold joints on T1-T8 (they carry up to 31 A on OUT1-4) and on the PROFET pads because the heavy areas lag the small parts | Thermocouple at T1 and a PROFET pad; longer soak; look at every REDCUBE hole from the bottom side (solder must show in each hole) |
| 3 | 5 V module and its caps: A U21 with C55-C57 (courtyards overlap, gaps 0.53-0.63 mm); B U27 with C66-C68 | Bridges or opens under the MicroSiP (0.3 mm pads, 0.6 mm pitch); `docs/confidence-report.md` names this module as the likely respin | Check the print here first; place carefully; X-ray (ask Spark) or check the 5 V rail before anything else at power-up |
| 4 | MCU U4 (LQFP-64, 0.5 mm) with its decoupling caps (A C11, C12, C14, C53; B C12, C13, C15, C64) tucked inside its outline | Bridges between pins; a cap knocked while placing the MCU | Place U4 before the caps around it; microscope on all four sides; fix bridges with flux and wick |
| 5 | 0402 caps next to 0805 resistors: A C52-R4 (0.40 mm copper gap, courtyards overlap); B C63-R10 (0.40 mm, same) | Tombstones, a part dragged onto the neighbour | Place with the vacuum pick, not tweezers; check under the microscope |
| 6 | Resistor and cap rows: A R11-R51 and B R17-R44 (0.61-0.63 mm gaps), B C59-C62 next to D21-D24 (0.57 mm) | Parts swapped (same 0805 size, different values) | Place one value at a time from the BOM; the courtyards only touch, copper gaps are normal |
| 7 | B T1-T4 next to U8-U11 | Their outlines overlap on the drawing (bodies 2.3 mm apart, `docs/pcb-verification.md`); a terminal set too far over blocks rework of the chip | Place U8-U11 first, then T1-T4; reworking U8-U11 later needs the terminal off first |
| 8 | Via-in-pad (151 on B, 58 on A, 21 on input) | Solder drains into a via if a cap is missing or dished | On delivery, check under magnification that the via pads are flat and plated over (fab notes ask JLCPCB to fill and cap them) |
| 9 | Paste on "do not fit" pads | Solder balls near the 5 V module and the LEDs | Wipe before placing (section 3) |

**Inspection plan:**
- Every board: microscope or loupe (10-40x, ask Spark) on the LQFP, MicroSiP, TSSOP / MSOP, TDSO / TSDSO leads,
  SOD-882 and 0402 parts; check every REDCUBE hole from the bottom side.
- Exposed pads (PROFETs, MicroSiP, D2): X-ray if Spark has one (ask Spark). If not: one destructive pull test on a
  practice board, then the electrical bring-up (5 V rail first, then each output at load, watching temperature).
- Before power: ohmmeter checks of +12 V, +5 V and +3.3 V to GND for shorts.

## 6. Tooling checklist (ask Spark for each)

| Tool | Needed for | Status |
|---|---|---|
| Vacuum pick-up pen | 0402, SOD-882, LQFP, MicroSiP | ask Spark |
| Fine ESD tweezers | everything else | ask Spark |
| Stereo microscope or 10-40x magnifier | paste check, fine-pitch placement, inspection | ask Spark |
| Paste printer, or a hand print jig + squeegee | paste print (framed vs frameless stencil, section 3) | ask Spark |
| Reflow oven with a profile for SAC305, and a thermocouple / profiler | one pass per board; profiling board B | ask Spark |
| Hot air station + bottom preheater (or hot plate, at least 120 x 100 mm for board B) | rework of exposed-pad parts | ask Spark |
| Fine-tip iron, and a 100 W+ iron with a big tip | USB-C, Micro-Fit, jumpers; REDCUBE backup | ask Spark |
| Flux (no-clean), solder wick, IPA | touch-up | ask Spark |
| X-ray | exposed-pad joints | ask Spark |
| Hand press CPDM-JIG-100 (printed nest + machined base, crosshead, support blocks, cap, gauge; bought M12 / M16 hardware) | Wurth 7461084 press-fit terminals | Spark makes it (no arbor press at Spark); section 10 |
| Bench supply with current limit, multimeter, thermal camera or probe | first power-up and load checks | ask Spark |
| SAC305 Type 4 no-clean paste (fresh, in date) | paste print | ask Spark |

## 7. Recommendation

1. **Build one input board first** as the practice run: 47 easy parts, 0603, SOT-23 and SOD-323, one print, one oven run.
   It proves the stencil, paste, placement and oven with little at stake.
2. **Profile the oven on a spare bare board B** (thermocouples on a PROFET pad and at T1).
3. **Build one board A**, inspect it, pull-test one PROFET on a practice board if there is no X-ray.
4. **Build board B, then the second A and the other two input boards.**
5. **JLCPCB-assembled reference board: not by default.** JLCPCB's minimum is 2 assembled per design, so a reference
   board A costs about $451-505 and a board B about $676-737 with duty (`docs/assembly-options.md` 3.3), most of the
   saving of building at Spark. Order one only if Spark has no X-ray **and** the practice pull test shows poorly
   wetted PROFET pads; then the board to order is B (most exposed pads, heaviest copper).

## 8. Proposals (not done: need Dan's yes, BACKLOG)

- Stencil for board B: if the practice run shows REDCUBE holes not filling at 0.12 mm, order a framed step stencil
  (0.15-0.18 mm over T1-T8, 0.12 mm elsewhere; step stencils are framed only at JLCPCB). Default: plain 0.12 mm.
- No board change is proposed: nothing measured here blocks a hand build.

## 9. Wesley's review (2026-11-30) and what changed

Wesley (Spark SMT line) reviewed the layouts (not the schematics) on 2026-11-30; Dan's answers A1 a, A2 a, A3 a,
F1 a, F2 a (2026-11-30). Board changes by `tools/pcb_dfm_spark.py` (branch `fix/dfm-spark`); DRC before / after:
0 active violations, 0 unconnected on all three boards.

| Wesley's point | Change |
|---|---|
| Vias in pads raise the board price | Small-part vias moved just outside their pads with a short track: A 6 of 7, B 14 of 16, input 16 of 23. Left (no DRC-clean spot): A R59.2; B FB1.2, U22.13; input J1.4-J1.8 and J1.12 (JST GH, 1.25 mm pitch), R26.2. The PROFET / 5 V module thermal vias stay (heat and supply path). All via-in-pad is now **plain, tented on the back, not filled** (fab notes + order remark): the POFV option is gone. |
| Reference designators on the silkscreen | Shown next to each part, 1.02 mm text, clear of pads, other silk and the edge: A 106 of 140, B 154 of 204, input 56 of 62. The rest (dense 0805 rows) had no clear spot: the assembly drawing `hardware/fab/<board>/<board>-assembly.svg` (fab layer: every reference and value, written by `tools/gen_fab_jlcpcb.py`) covers them; print it at 2:1. |
| T4 paste for the 0.5 mm LQFP and 0.3 mm pads | Spark has only T3: buy one jar of SAC305 (or Sn63/37) Type 4 for this build. |
| Press-fit terminals: no press at Spark; soldering them oxidises the tin | Würth has **no solder-type REDCUBE with an M6 internal thread** (the THR internal-thread range is M3-M5, 50-85 A), so a swap means new terminals, holes and enclosure parts. Instead: Dan builds the hand press CPDM-JIG-100 (section 10): aluminium support blocks with a 1.75 mm hole under every pin. Press after reflow and iron work. |
| USB-C on board B could go (SWD only) | Kept (Dan A2 a): dingoConfig and firmware updates use it. |
| Thin traces on board B / input board raise cost | Not changed: the smallest track is 0.2 mm on every board, inside JLCPCB's standard (no-surcharge) process. Ask Wesley which fab he had in mind. |
| Board B exclusion zone | The stock dingoPDM no-pour area around the 8 MHz crystal Y1 and the MCU (same on board A): keeps noise off the clock. Left as is. |
| GND pour spokes, 45 degree / sharp corners, messy input routing | Cosmetic or a few dollars on a 2-layer board: not changed (Wesley: "not necessary but better"). |
| Hand-build unless 10+ sets | Matches Dan A3 a: Spark hand-builds from bare boards + stencils; paid assembly only if a set lands under $650. |

## 10. Pressing the 7461084 terminals (hand press CPDM-JIG-100)

Spark has no arbor press, so Spark builds a small screw press. Model, checks and sources:
`tooling/press-fit-jig/` (`MADE-WITH.md` has every number with its Wurth source); STEP files and the assembly drawing:
`models\custom-pdm-press-jig-revA\revB\` (rev B: nest for the larger board outline, stainless screw, nuts, washers and rods; drawings B.01 with the build and press steps, plus one drawing per made part, in `revB.01\`).

- **Force.** Wurth's design guide: 140-250 N per pin on a 1.6 mm ENIG board at the smallest hole of our +-0.05 range
  (1.425 mm), so up to 2000 N for one 8-pin terminal. Every part is checked at 2500 N.
- **How it works.** An M16 x 2 screw turns in a tapped steel crosshead on two M12 rods over an aluminium base. It pushes
  a 10 mm steel ball onto an aluminium cap that sits on the terminal's flat top face only (the thread stays free).
  Under the board an aluminium support block with 8 holes of 1.75 mm (Wurth: 1.75 -0/+0.1, every pin supported)
  stands straight on the base. About 4 N m on the screw makes 2500 N (friction 0.15 ASSUMED): a 24 mm socket on a
  ratchet. One turn = 2 mm; about one turn a second = 120 mm/min (Wurth: 100-250 mm/min).
- **One nest for both boards.** A and B have their terminals at the same place from the left edge and the top edge
  (KiCad view), so one printed nest holds both: the board lies on the two blocks and four pads, against two edge stops.
  The nest sits on two dowels (6 mm and 8 mm, so it only fits one way); it has one hole pair for J1 and one for
  J2 (A) / J3 (B): the pair you put on the dowels puts that terminal under the screw.
- **Stop.** Two M16 nuts on the screw land on the crosshead when the terminal body is 0.2 mm above the board
  (Wurth: about 0.1 mm, never pressed onto the board; the frame gives about 0.05 mm under load, so expect about 0.25).

Set the stop (once per session, or after anything on the screw moved):
1. Nest on the dowels with the J1 hole pair, no board.
2. Gauge CPDM-JIG-104 (15.30 mm = board 1.6 + gap 0.2 + body 13.5) on the bare J1 block; cap on the gauge, ball in
   the cap seat. If the board measures thicker than 1.6 mm at its edge (calipers), put a shim of the difference
   under the gauge.
3. Turn the screw down until it just touches the ball (no load).
4. Run the lower M16 nut down onto the crosshead, lock it with the second nut. Back the screw off about 10 turns and
   take the cap, ball and gauge out.

Press a terminal (A: J1, J2; B: J1, J3):
1. Only after reflow and all iron work: never solder or heat a pressed terminal (Wurth). Look at the terminal pins
   and the holes first.
2. Stand the terminal on its holes by hand (the pin tips go in).
3. Board on the nest, its left edge and top edge against the stops.
4. Nest on the dowels with the hole pair of that terminal.
5. Cap on the terminal (pocket down), ball in the seat.
6. Turn the screw down in one go, steady, about one turn a second, until the stop nut lands (the torque jumps). Do
   not stop half way and go again.
7. Back the screw off and lift the cap. Check: body square to the board, a small gap under it all round, pin tips
   showing under the board.
8. Lift the nest, put it on the other hole pair, press the other terminal.
