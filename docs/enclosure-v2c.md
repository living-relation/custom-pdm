# Enclosure v2c (v2b rebuilt from our own sources; Grok TEST 2 b look, real vendor models)

Status: v2c build of 2026-11-16 (F1, the pick), branch `feat/enclosure-v2c`. Claude owns the enclosure design (Dan, `DECISIONS.md` 2026-11-16). Decisions behind the shape: `DECISIONS.md` 2026-11-12 (enclosure lines, h2a, v1-v5, A1a; Dan's v2b review: b1a, b2a, b3a, b4a and the OUT1-4 wire-way) and 2026-11-13 (c1b, d1a, e1a: OUT1-4 copper offset risers in a G10 carrier). Results, not decisions. Sections 1-6 describe v2b; v2c is v2b except the changes in section 0.
Scripts: `enclosure/v2c/src/` (build123d, WSL; `automation.yml` ids `enclosure-v2c-build`, `enclosure-v2c-render`). Inputs (board STEPs from our KiCad, maker CAD): `enclosure/v2c/vendor/README.md`.
Release: **rev F** (2026-11-22: USB hub under X2 on M2.5 screws, right-angle USB-C plugs at the boards, X1 / X2 wires on the real TE cavity map, loom re-laid under the reduced wire rules of `wirecheck_v2c.py` (a wire through a part, outside the box, a tight bend or a gross pile-up fails; wire-on-wire pairs are counted and listed), wire-end parts) in `C:\Users\danie\.personal OneDrive\OneDrive\Desktop\models\custom-pdm-enclosure-revF\revF\`, rev E kept beside it as the previous rev (revD deleted after the hash check). Before that: **rev E** (2026-11-21, real round 3-D wires: harness subassembly CPDM-HAR-200 with one solid per wire ID of `harness/enclosure-wire-list.csv`, boards with the 5 V module) in `C:\Users\danie\.personal OneDrive\OneDrive\Desktop\models\custom-pdm-enclosure-revE\revE\`, rev D kept beside it as the previous rev. Earlier text: release (handbuilt-cad publish-to-models layout): rev C (2026-11-20, maker CAD for the last three drawn bought parts; see section 0b) in `C:\Users\danie\.personal OneDrive\OneDrive\Desktop\models\custom-pdm-enclosure-revD\revC\`; rev B (second release after v2b) in `...\revB\` (assembly STEP with external references to `parts\<part number>.stp`, per-part rev logs, drawings of the made parts generated from the models by `src/drawings_v2c.py` (handbuilt-cad drawing engine), BOM, checks, review views, sources). Never edit a drawing: change `build_v2c.py`, rebuild, regenerate.
Fusion: project `custom-pdm`, folder `enclosure-v2b`, designs `custom-pdm-enclosure-v2b-F1` v4 / `-F2` (v2b); the v2c Fusion state is in section 8.

## 0. v2c (2026-11-16): what changed vs v2b

Rebuilt without Grok's pack: board STEPs exported from our KiCad boards (`export_boards.ps1`, main 94adcc4; the 2026-11-17 layout fix changed vias only, no component or outline), maker CAD re-downloaded. Every other part is v2b's geometry; `src/compare_v2b.py` checks that part by part against the surviving v2b build (WSL `~/scratch/encl-v2b/runs/F1/brep`): lid, input deck, copper bars, M6 bosses and studs, gap pads, standoffs, inserts, tie points, USB-C bulkhead and cables, Adafruit hub, input boards, X1 / X2 and their plugs are identical (symmetric difference 0 mm3, or same solid volume and box where OCC's cut fails). Everything else that differs is in the table.

| Change | v2b | v2c | Why |
|---|---|---|---|
| OUT1-4 riser seat to terminal centre | OUT2 / OUT4 7.52, OUT1 / OUT3 8.19 mm | 8.5 mm all four (OUT2 / OUT4 seats x 28.9 -> 30.85, OUT1 / OUT3 (43.5, -43.2) -> (43.33, -43.48), mirrored) | M4 foot-screw head (dk 7.0) was 0.02 mm from the OUT2 / OUT4 seat column (0.69 at OUT1 / OUT3); now 1.0 mm to the column, 0.72 mm measured to the modelled R0.5 column-root fillet (cutter corner radius) |
| Riser parts | 4 solids | 2 part numbers x 2: low CPDM-ENC-107 (10.27 tall), high CPDM-ENC-108 (20.27 tall); R0.5 root fillet modelled; M4 tap 8 deep, low riser tap drill through (v2b: 10 deep drill left a 0.27 mm floor) | same shape per tier; the fillet is what the cutter leaves; no sub-minimum floor |
| Lid-screw counterbores (12, heat sink) | dia 7.5 | dia 8.0 (DIN 974-1, M4 SHCS) | head (dk 7.0) had 0.25 mm round it |
| F1 fans | centre z -23.0 | z -23.5 | upper M3 fan-screw heads were 0.25 mm under the plate |
| F1 fan wall and fins | fins stopped 1.0 mm short of the fan wall; 1.0 mm bridge under each 28 fan hole | fins run into the wall; 12 wide notch from the fin tips into each fan hole (screw corners keep 1.25 mm) | CNC check: a 1 mm slot 30 deep takes no cutter; the bridge would have been 0.5 mm after the fan move |
| Riser foot arm | R4 (8 wide) | R3.75 (7.5 wide; the dk 7.0 foot-screw head still bears fully) | CNC check: the G10 web between neighbouring key slots (T pitch 9.5) was 1.3 mm, under the 1.52 mm composite minimum; now 1.8 mm |
| Fan screws | 8 x M3 x 16 drawn vertical | 8 x M3 x 12, horizontal through the fan into the 3 mm wall | v2b drew them wrong |
| Panel nuts X1 / X2 | drawn (AF 47.6, 6 thick ASSUMED) | TE 2411-001-2405 CAD (6.35 thick) + TE lock washer 2414-001-2486 (2.28) under it | real maker CAD |
| Boards | Grok's pack STEPs (KiCad export of feat/board-fix), J3 / J6 bodies cut out | our KiCad (main), J3 / J6 are wire pads already (nothing cut: 0 bodies); board A / B now also carry the DC/DC converter body (16.5 x 10.4, top z 13.6) that the pack lacked | own sources |
| Input-board J2 | no model (none in the KiCad library) | Molex 43045-1200 maker STEP placed on each input board | real maker CAD |
| Parts / assembly files | one assembly STEP, parts as solids inside it | every part its own STEP file named by part number (STEP product name = PN, description = what, material, maker, rev); the assembly STEP references them (external references, one instance per placement); BOM CSV from the placements | Dan 2026-11-16 |

Checks (F1): interference / near-miss of every part pair: section 5; bare-metal and head rule: section 5b; BOM / part files: `bomcheck_v2c.py` 0 fails (127 components, 40 part numbers, all external references with PN + description); CNC: section 7. Same-net head rule (new, `lugcheck_v2c.py`): every socket head against every bare-metal feature beyond its bearing face, same net included, >= 0.5 mm: v2b build 14 findings (OUT2 / OUT4 foot screws 0.02 / 0.03 mm, 12 lid-screw counterbores 0.25 mm), v2c 0 of 35 heads.
Fusion: see section 8 (open items) for the state of the Fusion update.

## 0b. Rev C (2026-11-20): maker CAD for the last drawn bought parts

| Part | Rev B (drawn) | Rev C (maker CAD, `enclosure/v2c/vendor/README.md`) | Effect |
|---|---|---|---|
| Sunon MF30101V1-1000U-A99 fans | spec drawing, 10 thick, bore + blades | DigiKey "Manufacturer Provided" STEP: solid envelope 30 x 30 x 10.4 | fan east face +0.4; 3 x M3 x 12 per fan (the maker model's 4th corner holds the lead-wire retainer, hole partly blocked; the sink's 4th tapped hole stays, unused); 1.6 mm (3 threads) into the 3 mm wall |
| Phoenix 3240083 ring lugs | 17.5 ring-to-barrel-end, barrel OD 6.0 | phoenixcontact.com STEP: 14.0, OD 5.6 | OUT1-4 wire ends follow; lug-lug min 8.16 (was 6.12), lug-other screw 5.09, lug-riser 4.56 |
| Amphenol LTW UC-00PMFY-SC7001 | catalogue: square flange, 29.3 body | amphenolltw.com STEP + drawing rev C: round flange 25 inside, nut AF 25.4 outside (moved out by the wall in the build), FPC 47 to a 44-pin Y-beam | USB cable starts at the FPC end, 3 lower to pass under the input deck; see section 8 for the Y-beam |

Checks (revC build): BOM 0 fails (125 components, 40 PNs); head rule 0 of 33; clearance as rev B plus one new overlap: input deck vs the straight-modelled FPC Y-beam end (17.4 mm3); made parts byte-identical to rev B in their STEP data (drawings, CNC, mass unchanged).

Heat: internal I2R heat (bars, joints, contacts, harness) was left out of the model and is optimistic, not conservative: estimate and effect in `docs/heat-analysis.md` section 3.

## 1. What it is

Grok's TEST 2 variant b, kept as close as the decisions allow: contoured MJF PA12 lid with a low terrace (power terminals) and a tall main body, slots on the main top, latch tabs and skirt, one-piece machined aluminium finned base, bolt-through feet, 12 x M4 screws from below into heat-set inserts in the lid.

Two base variants share everything above the base plate:
- **F1**: Grok's 2 x 30 mm Sunon MF30101V1 fans, now inside the heat-sink envelope (east fan bay, fins stop 18 mm short; fans bolt to a 3 mm wall machined in the sink and push west). Nothing sticks out past the enclosure outline.
- **F2**: one Noctua NF-A6x15 PWM blowing UP into the fins from a machined pocket in the fin field (centre x 150, y -52), 2 mm air gap under the fan inlet to the mounting surface, 24 swept fins + 24 splitters that turn the air outward in a radial spiral.

## 2. Changes vs Grok b, and why

| Change | Why (decision) |
|---|---|
| Housing deeper (lid y -132..12, main top z 66) | X1 / X2 on the front long side with real cut-outs, flange and panel-nut room (DECISIONS 2026-11-12 target look, h2a) |
| X1 TE HD34-24-21SN and X2 TE HDP24-24-47SE-L017 horizontal on the front wall in drafted turrets; real TE models, TE D-flat cut-outs | h2a, v4a |
| Feet: 24 AF hex bosses with two 4 mm webs each, bolt-through | "more reinforced-looking feet" |
| Copper fully inside; only terminal tops show through the terrace collars | v2 covered copper |
| Terminals = custom copper hex bosses, female-threaded (M6 for BATT / GND, M4 for OUT1-4); collars raised 6 mm (38.23 vs Grok 32.23) so the M6 boss is 15 mm tall: 6 mm stud thread below, 8 mm of the M6 x 10 lug screw above | v3b, A1a |
| BATT / GND copper bars (20 x 5 / 15 x 5, C110) run B -> A1 -> A2 and land on every board's M6 feed terminals; OUT1-4 copper bosses sit straight on board B T1-T4 (tops in Grok's recessed terrace bay), so no straps are needed (p2a's straps fall away: the boss IS the covered terminal) | e4a, b1b, v2 / v3b |
| Board A J3 and board B J6 bodies removed; flat taped wire ribbons from the pads to X1 / X2, tie points in the base | a1a, a2b, k1a |
| One sealed USB-C bulkhead (Amphenol LTW UC-00PMFY-SC7001) at z 30 on the front wall + Adafruit 5997 hub, one USB cable per board | y1a (replaces Grok's 3 USB slots) |
| Fans embedded in the sink (F1) or pocketed blowing up (F2) | v5; F1 goes forward (b2a), F2 kept as an alternative only |
| OUT1-4 wire-way: an open channel in the terrace from the OUT1-4 bay to the west lid edge (27.9 wide, floor z 19.2, 10.8 below the terrace top), between the BATT and GND collars; Grok's centre divider rib in the bay removed; bay floor 19.73 -> 19.2. The four ring lugs lie flat on the boss tops (z 20.73) and the 10 AWG wires leave horizontally at z 23.7 in four lanes (y -44.8 / -37.6 / -30.0 / -22.0); OUT1 / OUT3 lugs are turned 30 deg so their wires pass beside, not over, the OUT2 / OUT4 screws | Dan 2026-11-12: "the 4 terminals in the recess are too deep to connect a wire to; there needs to be a recess along the lid to the edge so there's a wire way" (t1a: lug flat, stud up) |
| Input boards kept on Grok's deck (25 mm M3 standoffs on board H holes) | v2: no clash with the real connector models |
| OUT1-4 (2026-11-13): the plain copper bosses on T1-T4 are replaced by 4 copper OFFSET RISERS held in ONE G10 carrier. Each riser = a 4 mm thick foot arm (R4) screwed to its REDCUBE terminal + a dia 8 seat column 8.5 mm away (v2c; v2b had 7.52 / 8.19), so the lug seats are taller AND further apart. Two tiers: OUT2 / OUT4 (west pair) seats at z 19.0, OUT1 / OUT3 (east pair) at z 29.0 (e1a raised them from 25.0), so the east pair's lugs and wires pass over the carrier between the west lugs. The carrier keys every riser (slots follow the riser outline, they can't turn), holds each lug in its own pocket with solid G10 walls between, and bolts to two M3 x 8 standoffs on board B H2 / H4, so lug-screw torque goes into the carrier and the heat-sink posts, not into the soldered REDCUBEs. The bay is now an open well over the carrier (its top is the bay floor); the wire-way still runs to the west lid edge, floor z 18.5. Grok-style thin ribs were not used (Dan: too thin / flexible). | c1b, d1a (Dan 2026-11-13) |

## 3. Size and mass

| | F1 | F2 |
|---|---|---|
| Body (lid + base, no feet) | 280.2 x 144.0 x 104 mm | same |
| With feet (10 mm) | 280.2 x 144.0 x 114 mm | same |
| Front protrusion: X1 / X2 receptacles | 21 mm past the lid (y -153.2) | same |
| With mating plugs fitted | 61 mm past the lid (y -192.6) | same |

Mass: see section 6.

## 4. Heat (unchanged by the wire-way: the lid is not in the heat model, the plate top inside the lid is adiabatic; same Elmer model as `docs/heat-analysis.md`, HEAT_GEOM v2b-F1 / v2b-F2; 60 C air; board-top under the hottest chip; Tj = that + about 1-2 K)

Values: heat-sink max / board top under the hottest chip for gap-pad k = 1 / 3 / 6 W/mK (C). Tj limit 150 C.

| Variant | Air case | Worst load 31.1 W | Typical 17.4 W |
|---|---|---|---|
| F1 | fans on (flat or wall) | 74.5 / 142 / 119 / 113 - pass (k 1: about 6 K margin) | 68.1 / 106 / 94 / 90 - pass |
| F1 | fans off, wall (fins vertical, open channels) | 90.6 / 159 / 139 / 133 - k 1 fails, k 3 passes | 81.7 / 121 / 109 / 106 - pass |
| F1 | fans off, flat (fins down) | 133.8 / 202 / 182 / 176 - fail | 105.8 / 145 / 133 / 130 - pass (k 1 thin) |
| F2 | fan on (flat or wall), ESTIMATE | 78.0 / 146 / 122 / 116 - pass (k 1: about 2 K margin) | 70.1 / 108 / 95 / 92 - pass |
| F2 | fan off, wall | 103.9 / 172 / 148 / 142 - k 1 fails, k 3 marginal | 90.1 / 128 / 115 / 112 - pass |
| F2 | fan off, flat | 137.5 / 205 / 181 / 175 - fail | 107.9 / 146 / 133 / 129 - pass (k 1 thin) |

Reading it: with the fans running both variants keep every chip under 150 C at worst load (pick a gap pad of k 3 or better); F1 runs about 3-4 K cooler than F2 and is a full simulation input, F2 is an estimate. With the fans off, worst-case load needs the firmware thermal limit (e3c) in both. Fans see 60 C intake air in both (they push), inside the Sunon 70 C rating; Noctua's rating is to check. Plots: `docs/diagrams/heat-v2b-F1-*.png`, `docs/diagrams/heat-v2b-F2-*.png`.

Notes:
- Fans on: forced convection dominates, so the result holds flat or on a wall.
- Fans off: "open channels" (Elenbaas, fins as vertical channels open both ends) is the wall-mount case with the fins vertical; "fins down, closed top" (envelope method) is the flat case.
- F2 is an estimate, not CFD: fan curve against laminar friction in the radial channels at a representative radius (60 mm), turn / entry / exit losses K 2.5, half the flow bypassing at the open fin tips (all ASSUMED, `sim/heat/convection.py`), applied to a straight-fin field of the same wetted area as the swept fins. OpenFOAM was not run: Noctua's public CAD licence excludes flow simulation of their fan model, and a fan-curve CFD of the swirl is a separate job.
- Internal I2R heat (copper bars, bolted joints, X1 / X2 contacts, harness) is not in the model; leaving it out is optimistic. Estimate and effect: `docs/heat-analysis.md` section 3 ("Left out, OPTIMISTIC"): about +1.5 to +2.1 K on the sink and every chip with the fans on, plus about 6 W into the air under the lid that the model does not have.

## 5. Clashes (interference check of every part pair, `enclosure/v2c/src/clearance_v2c.py`)

F1 (final build): no unintended overlaps. Every remaining overlap is by design: screws and studs in their threads (copper bosses, M6 / M4 terminals on the boards, M3 into the sink and standoffs), the mating plugs seated in X1 / X2, wire ribbons soldered on the board pads, and USB cable ends entering the bulkhead, the hub and the three board USB-C receptacles (cable plugs are not modelled).
Fixed in this build: F1 fan against a foot web (fans moved to mid +/-16 mm), USB-C cable through board A2 and through the terrace (bulkhead raised to z 30, cable lane at z 30 under the main lid and z 22 under the low terrace), USB cables against the B J6 ribbon (board lane at z 7.8), A2 ribbon against X2's rear body (routed 1 mm clear), B J6 ribbon against X2.
F2 (final build): same result, no unintended overlaps. Fixed: the Noctua fan sat 1 mm into its four mounting posts (the public model is 16 mm tall, not 15); pocket and posts now sized to the model.
F1 rebuild with the OUT1-4 wire-way (2026-11-12, after Dan's review): still no unintended overlaps. New by-design overlaps: each 10 AWG wire end inside its ring-lug barrel (crimp), lugs touching their boss tops and screw heads. Closest new gaps: OUT1 wire to the wire-way wall 0.25 mm (flexible wire), OUT3 lug to the bay wall 0.65 mm, wires to the OUT2 / OUT4 screws 2.0 mm, wires to the bosses 2.4 mm. Fixed on the way: OUT3 and OUT1 wires against the wire-way walls (lanes re-spaced).
F1 rebuild after e1a (2026-11-13): no unintended overlaps; on the way the widened carrier hit the BATT / GND bars (carrier now stops at y -53.4 / -13.14, just clear of them), the lower lug tips hit the wire-way wall (lower lugs turned to 172 / 188 deg) and the well liner touched the BATT boss (re-cleared dia 16). Earlier F1 rebuild with the OUT1-4 copper risers + G10 carrier (2026-11-13, c1b / d1a): no unintended overlaps. New by-design overlaps: M4 x 6 foot screws in the REDCUBE threads, M4 x 8 lug screws in the copper seats, M3 standoffs in board B H2 / H4 and the sink posts, wire ends crimped in the lug barrels. Closest new gaps: carrier to BATT / GND bars 0.46 mm (bars notched dia 11 at the standoffs), lid to lugs 0.5 mm, carrier to lid 0.6 mm, carrier to foot screws 0.6 mm, carrier to J6 bundle 1.03 mm, lid to wires 1.4 mm, risers to J6 bundle 1.5 mm, carrier to wires 1.9 mm, lugs to foot screws 2.27 mm. Fixed on the way: risers OUT2 / OUT4 touching (R5.5 obrounds at the 9.5 mm T pitch; now foot arm R4 + column, 1.5 mm apart with a G10 web), upper lug barrels 0.39 mm apart (now 2.1 mm), carrier against the wire-way liner and the well, J6 ribbon through the risers (rerouted between the tiers).
F1 v2c build (2026-11-20, `clearance_v2c.py`, 521 solid pairs): no unintended overlaps. By design: screws / studs in their threads, X1 / X2 nuts on the receptacle threads (TE CAD), plugs mated, Molex J2 pins in the input-board holes, crimps, cable ends. Closest bare-metal / new gaps: carrier to foot-screw heads 0.35 mm (G10, not metal), lid to washers 0.005 (washer seated on the wall), risers to the J6 bundle 0.49 (insulated), lid to M6 bosses 0.49, all lugs / risers / screws per section 5b.

Both Fusion designs (`custom-pdm-enclosure-v2b-F1` v4, `-F2` v3, saved 2026-11-13 14:00 ET) hold the e1a builds (F1 risers + carrier with the e1a clearance fix; F2 smooth fins + flow cone + the same OUT stack), imported from WSL `~/scratch/encl-v2b/runs/<variant>/custom-pdm-enclosure-v2b-<variant>-assembly.step`.

## 6. Parts (purchased parts from real models; sources and licences: `enclosure/v2c/vendor/README.md`; part numbers, quantities and descriptions of every part: the release BOM `BOM-v2c-F1.csv`, made by `build_v2c.py` from the assembly placements)

| Part | Part number | Model source |
|---|---|---|
| X1 receptacle (outputs) | TE HD34-24-21SN | TE customer view model (te.com, terms accepted, v4a) |
| X1 mating plug | TE HD36-24-21PN | TE customer view model |
| X2 receptacle (signals, CAN) | TE HDP24-24-47SE-L017 | TE customer view model |
| X2 mating plug | TE HDP26-24-47PE-L015 | TE customer view model |
| Panel nuts X1 / X2 | TE 2411-001-2405 | TE customer view model (v2c; v2b drew it, 6 thick ASSUMED, the real nut is 6.35) |
| Lock washers X1 / X2 | TE 2414-001-2486 | TE customer view model (v2c, new) |
| Input-board J2 | Molex 43045-1200 | Molex STEP AP242 (molex.com, v2c, new) |
| USB-C bulkhead | Amphenol LTW UC-00PMFY-SC7001 | Amphenol LTW maker STEP + 2D drawing rev C (amphenolltw.com, revC; revB drew it from the catalogue). Round housing flange dia 25 inside, hex nut AF 25.4 outside (the build moves the maker's nut out by the 3 mm wall), FPC tail 47 mm to a 44-pin Y-beam contact (see section 8) |
| USB hub | Adafruit 5997 (CH334F, 4 port) | Adafruit_CAD_Parts STEP (MIT) |
| Fans F1 | 2 x Sunon MF30101V1-1000U-A99 (30 x 30 x 10) | Sunon maker STEP via DigiKey "Manufacturer Provided" (agreement accepted 2026-11-20, revC): solid envelope 30 x 30 x 10.4, no bore / blades (fit only) |
| Fan F2 | Noctua NF-A6x15 PWM (60 x 60 x 15) | Noctua public CAD STEP |
| Boards A1, A2, B, input boards | this repo | v2c: STEPs exported from our KiCad by `enclosure/v2c/src/export_boards.ps1` (J3 / J6 are wire pads, a1a / a2b); v2b used Grok's pack copies |
| Heat-set inserts | ruthex RX-M4x8.1 | envelope OD 5.6 x 8.1 |
| Screws | ISO 4762 / threaded rod | build123d fasteners (screw_dimensions.csv) |
| OUT1-4 ring lugs | Phoenix Contact 3240083 = C-RC 6/M4 DIN (M4, 6 mm2 / 10 AWG, non-insulated; M4 kept: the lug screw goes into copper, not into the REDCUBE) | Phoenix Contact maker STEP (phoenixcontact.com product page Downloads > CAD data, simplified model, revC): 8.0 wide, 1.0 thick, ring centre to barrel end 14.0, barrel OD 5.6 (revB drew 17.5 / 6.0 from catalogue dims) |
| OUT1-4 wires | 10 AWG GXL (31 A each) | OD 4.2 ASSUMED |
| Copper bosses BATT / GND (custom, 3-axis mill) | hex AF 13 x 15, M6 female both ends, C110 copper | this build |
| Copper offset risers OUT1-4 (custom, 3-axis mill) | C110; foot arm R3.75 x 4 thick (v2c; v2b R4) with M4 clearance hole on the T centre, seat column dia 8, seat 8.5 mm from the T centre (v2c), R0.5 column-root fillet, M4 tapped 10 deep; height 10.27 (OUT2 / OUT4, CPDM-ENC-107) and 20.27 (OUT1 / OUT3, CPDM-ENC-108); from 12 x 20 flat bar (low) and 25 x 20 bar (high), 2 setups (top profile + holes, flip and face to height); no undercuts | this build |
| Carrier OUT1-4 (custom, 3-axis mill) | G10 / FR4 (stiffer than PEEK so it does not creep under bolt load at 70-80 C, cheap, good insulator; PEEK would be tougher and cleaner to cut but softer and dearer); about 50.5 x 55.2 x 16.2 mm (with ears) from 3/4 in plate; all features from the top (riser key slots through, lug pockets 5 deep, ears 5 thick, M3 counterbores), flip and face; carbide tools + dust extraction for glass-epoxy | this build |
| Carrier standoffs | 2 x M3 x 8 M-F hex AF 5.5 on board B H2 / H4 (replace those board screws; male end into the sink posts) + 2 x M3 x 8 SHCS | PN TBD |
| Riser screws | foot: 4 x M4 x 8 ISO 4762 into the REDCUBE (all of its 2.5 mm thread; M4 x 6 until 2026-12-23), max 1.2 N*m, threadlocker; lug: 4 x M4 x 8 ISO 4762 into the copper seat (7 mm engagement) | build123d fasteners |
| Copper bars (custom) | BATT 20 x 5, GND 15 x 5, C110, insulating film under | this build |
| Base (custom, one-piece 6061) | F1 / F2 | this build |
| Lid, input deck (MJF PA12) | | this build |

Mass of the made parts (densities Al 2.70, PA12 1.01, Cu 8.94 g/cm3; boards, connectors, fans and screws not included):

| Part | F1 | F2 |
|---|---|---|
| Base / heat sink (6061) | 1774 g | 1544 g |
| Lid (PA12) | 233 g | 233 g |
| Input deck (PA12) | 25 g | 25 g |
| BATT + GND bars (Cu) | 295 g | 295 g |
| Copper bosses BATT / GND (Cu) | 34 g | 34 g |
| OUT1-4 risers (Cu) | 28 g | 28 g |
| OUT1-4 carrier (G10, 1.85 g/cm3) | 24 g | 24 g |
| Flow cone (PA12) | - | 3 g |
| Total | 2413 g | 2187 g |

(2026-11-13 builds, v2b `mass_v2b.py`.) v2c F1 (2026-11-20, `enclosure/v2c/src/mass_v2c.py`): heat sink 1775 g, lid 233, deck 25, bars 164 + 131, bosses 34, risers 31, carrier 31 (the v2b table above under-stated it: 16.9 cm3 of G10 is 31 g), total 2423 g.

## 5b. OUT1-4 risers + carrier (2026-11-13, Dan c1b / d1a / e1a)

- e1a (Dan 2026-11-13, after reviewing the riser / carrier render): the first riser layout had the upper (east) lug ring 0.9 mm from a lower lug and 1.0 mm from a lower lug-screw head. Fix applied: upper lug tier raised 4 mm (seat z 25 -> 29, lug top about flush with the terrace top z 30), seats moved to OUT2 / OUT4 (28.9, -44.9 / -21.64) and OUT1 / OUT3 (43.5, -43.2 / -23.34) (mirrored about y -33.27), lug angles OUT2 172, OUT4 188, OUT1 166, OUT3 194 deg, wire lanes y -43.3 / -37.8 / -28.7 / -23.2, G10 carrier widened to y -53.4 to -13.14 (just clear of the BATT / GND bars), upper block y -51.9 to -14.64. The wire-way between the BATT and GND collars is unchanged.
- v2c (2026-11-20, `enclosure/v2c/src/lugcheck_v2c.py`): lug to lug min 6.12 mm (OUT1-OUT3); lug to other-net screw min 5.0 mm; lug to other risers min 4.56 mm; head rule (every socket head vs every bare-metal feature beyond its bearing face, same net included, >= 0.5 mm): 0 of 35 (riser foot heads 0.72 mm, lid counterbores 0.50, fan screws 0.75). G10 web between neighbouring key slots 1.8 mm (foot R3.75).
- Bare-metal clearances after e1a (v2b `lugcheck_v2b.py`, F1 build, 3-D min distance): lug to lug min 5.57 mm (OUT1-OUT3); lug to any other-net screw min 5.24 mm (upper lug over the lower lug-screw head); lug to other risers min 6.70 mm. Same-net pairs (a lug and its own riser foot screw) are not counted. G10 carrier walls (from the build geometry): lower-pocket to carrier edge 3.0 mm, upper-pocket to edge 3.2 mm, lower-to-upper pocket wall 3.7 mm (no line of sight between lugs).
- Wires: insulated wire may touch plastic (Dan 2026-11-13); only bare metal (lugs, screws, risers) is held to real clearance, so no wire-to-wall gap is required.

- REDCUBE 74650074R (board B T1-T4): M4 internal thread, max tightening torque 1.2 N*m and 50 A max at 20 C (Wurth datasheet 74650074R, properties table, https://www.we-online.com/catalog/datasheet/74650074R.pdf); thread 2.5 mm, right through (data sheet drawing, product page, maker STEP; section 7c); body 3.0 mm tall (KiCad / Wurth 3D model). The foot screw (M4 x 8) is tightened to that limit once; afterwards every lug torque goes into the copper seat and the G10 carrier, which is keyed on the risers and bolted to the heat-sink posts through two M3 standoffs.
- Lug seats (after e1a): OUT2 / OUT4 at z 19.0 (west pair), OUT1 / OUT3 at z 29.0 (east pair); lugs flat on the seat columns, wires leave horizontally (t1a) in four lanes y -43.3 / -37.8 / -28.7 / -23.2 (low / high / high / low tier, z 22 / 32 / 32 / 22).
- Separation: west pair lugs sit in separate G10 pockets with solid G10 between them (no line of sight); east pair rings are separated by a solid G10 wall >= 4.9 mm in the raised carrier block, their barrels end 2 mm apart in air; east lugs pass 5.2 mm above the west lug-screw heads (was 1.0 before e1a). Riser feet of neighbouring terminals (T1-T4 pitch 9.5 mm) are 2.0 mm apart with a 1.8 mm G10 web between (v2c, foot R3.75; v2b R4: 1.5 / 1.3).
- Tool access: every M4 lug screw has an open dia 11 pocket above it (3 mm hex key / bit); west screw heads top z 24 (6 below the terrace), east heads top z 34 (4 above the terrace). The foot screws are reached through the open key slots before the lugs go on.
- Assembly: 1) risers onto T1-T4 (M4 x 8, 1.2 N*m max, threadlocker); 2) standoffs into the sink posts through board B H2 / H4; 3) carrier down over the risers, 2 x M3 x 8 into the standoffs; 4) lugs + M4 x 8.
- Copper bars: notched dia 11 (insulating sleeve) where the carrier standoffs pass at board B H2 / H4: BATT 20 x 5 keeps about 13 x 5 there, GND 15 x 5 keeps about 8.7 x 5 (about 3.5 A/mm2 at 150 A over a few mm).
- Clashes (F1 rebuild): see section 5; renders (v2c build, 2026-11-20) `docs/diagrams/enclosure-v2c-F1-outbay-sw.png`, `-outbay-nw.png`, `-outstack-exploded.png`, `-section-OUT-bay.png`, `-iso.png`, `-iso-nw.png`, `-iso-lid-off.png`, `-top.png`, `-front.png`, `-section-BATT-stud.png`, `-section-sink-board-stack.png`, `-under.png` (the v2b F1 renders were removed: superseded).

## 5c. F2 update (2026-11-13, Dan: smooth fins + flow cone; F1 stays the pick, b2a)

- Swept fins rebuilt as SMOOTH solids: each fin centreline is one tangent-continuous spline through the log spiral (points every 2 mm, theta = theta0 + 0.55 ln(r / 31)), offset +/- 1.25 to a constant 2.5 mm thickness with round (arc) ends, extruded to the 30 mm fin depth, fin tips filleted 1.0; no polyline facets, so the 3-axis toolpath follows one smooth curve per side. 24 long fins from r 31 + 24 splitters from r 62.
- Narrowest channel 4.61 mm (normal pitch r x 2 pi / N x cos 28.8 deg minus the 2.5 mm fin, at r 31 for the long fins and r 62 where the splitters start; channels widen outward). Tool: dia 4 mm 3-flute carbide end mill for aluminium with 0.5 corner radius (0.3 mm per side to the channel walls, 0.5 mm root radius at the plate), long-reach for the 30 mm fin depth, with step-downs; fin root fillets come from that corner radius. Fin ends are R 1.25 (convex), no concave corner tighter than the tool.
- Flow cone (replaced 2026-11-13 16:05, Dan's sketch: "the reverse shape of a velocity stack"): MJF PA12, revolved CONCAVE trumpet flare. Generator = quarter-ellipse centred at (r 29, z_apex): r = 29 - 28 cos(phi), z = z_apex + 10.5 sin(phi), phi 0..90 deg. It starts as a narrow point (tip R 1.0, rounded) aimed down at the Noctua hub with a vertical tangent, 1.5 mm above the fan outlet face (z_apex -18.5; the hub is solid, no flow there), and flares outward to base R 29 on the plate underside (z -8) with a HORIZONTAL tangent, so it blends tangentially into the plate and the axial flow turns smoothly 90 deg into the radial channels. R 29 is about the NF-A6x15 blade-tip circle and ends 2 mm inside the fin roots (r 31), so no fin is trimmed and no channel is blocked; the fan posts (r 35.4, dia 8) clear it by 2.4 mm. Height 10.5, volume 2.86 cm3, about 3 g. Mount: the pointed tip leaves no room for a screw head, so one M3 x 12 countersunk screw (ISO 10642) goes in from the plate TOP (90 deg countersink, head flush) into an M3 heat-set insert (short, 4 long, bore dia 4.0 x 4.3 deep) in the cone base; the insert wall is >= 4 mm. The old paraboloid (convex dome, R 26) and its M3 tap from below are gone. Clearances (3-D min distance, `cone_patch` build): cone tip to the nearest fan geometry 2.5 mm; cone sits flush on the plate (contact, no overlap); countersunk head flush in the plate top, 4.0 mm below board A1 and 3.0 mm from the nearest gap pad; screw tip 0.2 mm short of the insert bore bottom. Only the cone, the sink (material removed only) and the cone screw changed, so those three were checked against every other part; a full pairwise re-run was started too.
- Fan inlet: the Noctua inlet face is at z -36, the mounting surface (foot bottoms) at z -48, so 12 mm free inlet gap under the fan.
- Heat: F2 numbers in section 4 are from the straight-fin-equivalent estimate and do not include the cone (old or new); the cone change does not alter that estimate method, so they were not re-run (an F2 flow simulation is still excluded by Noctua's CAD licence).
- Renders: `enclosure-v2b-F2-iso.png`, `-under.png`, `-section-fan-cone-fins.png`, `-cone-iso.png` (re-rendered 2026-11-13 after the cone change). The cone change was applied to the existing F2 build with `enclosure/v2b/src/cone_patch_v2b.py` (the full build needs the git-ignored PACK / VENDOR folders); `build_v2b.py` carries the same geometry for the next full build.

## 7. CNC check (v2c, 2026-11-20)

Tool: handbuilt-cad `tools/cnc_check.py` via `enclosure/v2c/src/cnc_v2c.sh`, on each machined part's own STEP. Cutters assumed: standard end mills r 1.0 / 1.5 / 2.0 / 3.0 / 5.0 / 6.0 (dia 2-12; the 4 mm fin channels take a dia 3-4 cutter). Walls per handbuilt-cad `docs/CNC-MACHINING-RULES.md`: 0.762 mm metal, 1.52 mm composite. Reach checked from +Z and -Z only (3-axis, one flip): anything unreachable from both is an undercut.

| Part | Setups | Thinnest wall | Unreachable from +Z / -Z | Sharp vertical inside corners |
|---|---|---|---|---|
| CPDM-ENC-101-F1 heat sink (6061) | 3 (top, bottom, east side for the fan wall) | 0.99 mm | 0.22 % = the fan-wall holes (side setup, noted) | 55 (fin-to-fan-wall joints, foot-web / hex joints, fin keep-outs) |
| CPDM-ENC-104 / -105 bars (C110) | 2 | 1.27 / 3.1 mm | 0 | 0 |
| CPDM-ENC-106 M6 boss (C110 hex bar) | 2 | 3.99 mm | 0 | 0 |
| CPDM-ENC-107 / -108 risers (C110) | 2 | 1.49 mm | 0 | 2 (20 deg where the R3.75 arm meets the dia 8 column) |
| CPDM-ENC-109 carrier (G10) | 2 | 1.79 mm | 0.01 % | 6 (upper-block step, ear corners) |

Found and fixed in the model before release (v2c): 1 mm fin-to-fan-wall slot (no cutter fits: fins now run into the wall), 0.5 mm bridge under the fan holes (12 mm notch), 1.3 mm G10 web between riser key slots (foot R3.75: 1.8 mm), 0.27 mm floor under the low riser tap drill (drilled through).
Not yet modelled: the sharp vertical inside corners in the table get the cutter radius (drawing note "INSIDE CORNERS: CUTTER RADIUS ALLOWED"); CNC-MACHINING-RULES asks for 1.3 x the tool radius modelled (e.g. R1.3 for a dia 2 cutter) before a quote. Horizontal inside edges (fin roots, boss bases) take the bull-nose corner radius (note).

## 7b. Torque recheck for stainless screws (2026-12-23, all F1 screws 18-8 instead of 8.8 zinc)

Only two joint torques exist in this repo, both Wurth maximums set by the brass terminal, not by the screw: M6 7461084 3.9 N*m, M4 74650074R 1.2 N*m. No torque was ever set for the other screws, and no preload, contact-resistance or heat result used a screw grade (the heat model's 20 uOhm per bolted joint is ASSUMED).

Allowable = Bossard maximum at friction 0.1 (lowest realistic, lubricated; 90 % of Rp0.2, no safety factor). Margin = allowable / required.

| Joint | Old basis (8.8 / 10.9) | Required, max | A2-70 allowable | Margin | Plain 18-8 (A2-50 values) | Margin |
|---|---|---|---|---|---|---|
| Board A J1 / J2, M6 x 14 screw through the bar (x4; M6 x 16 until rev F) | 9.0 N*m | 3.9 | 6.3 | 1.6 | 2.9 | **0.74, yields** |
| Board B J1 / J3, M6 stud (x2, A2-70 part) | 14.9 N*m (10.9, friction 0.12) | 3.9 | 6.3 | 1.6 | - | - |
| Board B T1-T4 riser foot, M4 x 8 (x4; M4 x 6 until rev F) | 2.6 N*m | 1.2 | 1.85 | 1.5 | 0.86 | **0.72, yields** |
| Board B T5-T8 lugs, M4 x 6 (x4; M4 x 8 until rev F) | 2.6 N*m | 1.2 | 1.85 | 1.5 | 0.86 | **0.72, yields** |

- **Default since 2026-12-23 (ADR-2026-12-23-terminal-screws-a270): the 12 screws of this table are ordered as stainless class A2-70**; the BOM rows and drawing notes 5 and 6 say so. The M4 x 8 row (8) holds the 4 riser feet and the 4 riser-seat screws, so the whole row is A2-70 (16 screws to order). M6 x 14 is not an ISO 4762 preferred length but is sold: BelMetric BSH6X14SS, stated A2-70, DIN 912 / ISO 4762 (https://belmetric.com/m6x1-0-a2-stainless-din-912-allen-socket-head-cap-screw/, read 2026-12-23; stock not confirmed). No seller was checked for the M4 sizes.
- Plain 18-8 is the real risk: McMaster 91292A135 (M6 x 16, 18-8) states 70,000 psi (483 MPa) and no property class, under A2-70 (700 MPa) and just under A2-50 (500 MPa). At friction 0.2 it would just hold (4.6 and 1.35 N*m). SR Fasteners' number says 18-8 and no class, so the class must be ordered on purpose.
- Clamp load at the same 3.9 N*m (computed, Kellermann-Klein; Bossard's table agrees): 3.3 kN for zinc at friction 0.14 (ASSUMED), 1.7 kN for dry stainless at 0.3, 4.4 kN lubricated at 0.1. M4 at 1.2 N*m: 1.5 / 0.8 / 2.0 kN. So dry stainless can halve the clamp load on the copper. Wurth gives no minimum clamp load for the current rating: electrical adequacy is NOT proven either way.
- No maker figure exists here (not found) for: M6 x 10 in the copper boss, M4 x 8 in the riser seats, Phoenix 3240083, ruthex inserts, 94868A standoffs. Bossard A2-70 / A2-50 maximums at 0.1: M2.5 0.46 / 0.22, M3 0.80 / 0.37, M4 1.85 / 0.86, M6 6.3 / 2.9 N*m (the screw only, not the copper, aluminium, brass or plastic it goes into).
- Galling: stainless in stainless is only the M3 screws and M3 set screws in the 94868A standoffs. (One-board: only the 8 M3 screws in the tops of the standoffs, section 7e.) Lubricate or anti-seize, clean threads, slow and steady, no impact driver (Bossard, Nord-Lock). No universal torque reduction (Fabory): use the friction-0.1 column when lubricated. Nothing found on stainless in copper or brass.
- **Screw-in depth (ADR-2026-12-23-m6-depth):** Wurth 7461084 (data sheet and maker STEP): blind M6, thread 9.0 mm minimum, full-width bore 11.5 deep. The build stops if these numbers change:

| M6 joint into the terminal | Under the head / above the terminal | Length | In the thread | Below the tip | Until rev F |
|---|---|---|---|---|---|
| Board A screw (x4) | 5.0 bar | 14 | 9.0 | 2.5 | M6 x 16: 11.0 in, 2.0 past the guaranteed thread |
| Board B stud (x2), uncut | 11.0 proud: 5.0 bar + 6.0 in the copper boss, 1.0 below the M6 x 10 lug screw | 20 | 9.0 | 2.5 | 19 mm: 8.0 in |

  9.0 is nominal, with no margin: screw length and bar thickness tolerances can take it a few tenths either way (the bore leaves 2.5 mm). The stud has no shoulder: set it 11.0 above the terminal (install step 4).
- M4 terminals: section 7c.

Sources, read 2026-12-23: Bossard T-tables 01/2025 pp. 61 and 64 (https://assets.eu.ctfassets.net/0vp0u5uh75zd/3S40LEUM235Qk3rJk2phR1/c715f9f45232756c12b59aa681c7fede/060_074_Preload_tightening_torques_Fastening_EN_01_2025.pdf) and its ISO 3506-1 table (https://assets.eu.ctfassets.net/0vp0u5uh75zd/4x0XlZ4jmVDayHkCwm6bJa/9e75bd94ce96f715cfaf56a06860ebc5/029_038_Stainless_steel_fasteners_Fastening_EN_01_2025.pdf); https://www.mcmaster.com/91292A135/; https://www.we-online.com/catalog/datasheet/7461084.pdf and 74650074R.pdf; https://www.nord-lock.com/it-it/insights/bolting-tips/2017/prevent-bolt-galling-and-seizing; https://www.fabory.com/en/group/the_seizing_of_stainless_steel_fasteners.

## 7c. M4 terminal screws: length and air gap (2026-12-23, ADR-2026-12-23-m4-terminal-screws)

The T1-T4 pad gap named at the end of this section is closed by section 7d.

Both enclosures (CPDM-ENC-100-F1 and -200-F1). The Wurth 74650074R thread is 2.5 mm long and goes right through; the board has a 4.3 hole under it, then air, then the grounded heat sink. T1-T8 are live 12 V outputs. The generator stops if a joint uses less than the full thread or a tip comes closer than 2.0 mm to the heat sink.

| Joint | Under the head | Screw | Thread used (of 2.5) | Past the thread end | Tip to heat sink |
|---|---|---|---|---|---|
| T5-T8 lug | 1.0 lug | M4 x 8 (until rev F) | 2.5 | 4.5 | 1.73, too close |
| **T5-T8 lug** | 1.0 lug | **M4 x 6** | 2.5 | 2.5 | **3.73** |
| T1-T4 riser foot | 4.0 foot | M4 x 6 (until rev F) | 2.0 | - | 4.61 |
| **T1-T4 riser foot** | 4.0 foot | **M4 x 8** | **2.5** | 1.5 | **3.31** (pedestal; the larger gap pad of 7d passes 0.73 under the tip) |

The riser seats keep M4 x 8 (7 mm into tapped copper). The order list does not change: 4 x M4 x 6 and 8 x M4 x 8, the feet and the T5-T8 lugs only trade places.

- **Thread, maker:** the data sheet's handling page says that for a blind hole "the dimension of the thread length in the drawing (page 1) defines the minimum screw-in depth". Ours is a through thread, so the maker gives no figure for it; the rule used here is the same one, all 2.5 mm. Torque stays at the maker's 1.2 N*m maximum for both lengths. The general rule (Bossard: about 0.8-1.0 d in steel or cast iron, thread run-out not counted) cannot be met by any screw in this terminal, so it is not the test.
- **Why the riser foot changed:** a new M4 x 6 may be 5.76 long (ISO 4762) and its first turns, up to 1.4 mm, are not full thread. Worst case only about 0.4 mm of full thread holds, and it would strip. M4 x 8 keeps at least 2.3.
- **Strength (computed; brass Rm 360 ASSUMED, shear 0.6 Rm):** 2.5 mm of thread holds 4.2 kN against 2.0 kN of clamp load at 1.2 N*m and friction 0.1: margin 2.1. 2.0 mm: 1.7. 0.4 mm: 0.3.
- **Air gap needed, 2.0 mm** = 0.8 electrical + 1.2 mechanical.
  - Electrical 0.8: the IEC 60664-1 floor for pollution degree 3 (50 V system, overvoltage category III, 800 V impulse), read through TI SLUP419 tables 4 and 5, not in the standard itself. It covers load dump: this board clamps it at 35 V (`docs/parts-audit.md` 13.3 / 14). IPC-2221B asks less (0.6 bare, 31-50 V; read in a copy).
  - Mechanical 1.2: screw 0.29 long (ISO 4762), terminal height 0.2 (Wurth), lug 0.1 and board seat 0.1 (ASSUMED), vibration and dirt 0.5 (ASSUMED).
  - UL's 1.6 mm (up to 50 V, other than field wiring; read in a parts maker's UL certificate) is met too. The old 1.73 would drop to 1.44 with the longest screw alone.
- **Closest live metal now:** the terminals' own pins, not the screws. T5-T8: 3.23 mm. **T1-T4: the pins are 1.48 mm and the solder pads about 0.90 mm from the edge of the heat-sink pedestal**, just over the 0.8 floor and under UL's 1.6. Already so in rev F; not changed here (BACKLOG).

**T1-T4 pads to the heat sink, measured 2026-12-24** (one-board package, 3-D; pads from `one-board.kicad_pcb`, pins from the board STEP; copper face 0.035 below the board body as in the build model). No part was changed.

- **Smallest gap of bare live metal, 0.902 mm:** the edge of the pad (3.2 dia) to the top edge of the pedestal, 0.365 sideways and 0.825 down. One such pad per terminal: T1 and T3 at x 46.911, T2 and T4 at x 28.781. The outer pad on the same side: 1.056 (T1, T3) and 1.089 (T2, T4). The other two pads of each terminal see only the plate, 3.965. Pins: 1.485.
- **Faces:** the long inner side faces of the two pedestals (27.54 x 5.92, top at z 3.14): y -42.924 (under U3008 / U3009, next to T1 / T2) and y -23.624 (under U3010 / U3011, next to T3 / T4), with the top face at z 3.14.
- **Live copper under the solder mask is closer: 0.825 mm**, all along both pedestals. The bottom +12 V pour and the four output pours run over the pedestals and past their edges; over the pedestal the gap pad is in between, just past the edge only solder mask and air. Output vias (tented) sit 0.61 to 0.87 beside the edges, and one at each outer corner reaches over it. No notch can bring this copper to 2.0 mm: right above the pedestal it is always 0.825 (3.965 - 3.14). Only insulation (gap pad past the edge, coating) or moving copper on the board changes it.
- **Smallest relief for 2.0 mm at the bare pads:** round notches of radius 3.42 centred on the 8 pads next to the pedestals, at least 1.2 deep (floor at z 1.9 or lower; pins then 2.2). They reach 1.46 into the 5.92 wide pedestal and take 13.96 of its 163.0 mm2 top (8.6 %), each pedestal. Checked on a cut copy of the heat sink: pads 2.00, pins 2.22.
- **Under the power chips:** no exposed pad is cut and no +12 V via lies over a notch (the one output via at each outer pedestal corner does), but the notches stop only 0.07 (U3011) to 0.20 mm (U3009) from the exposed pads; today the pedestal goes 1.5 mm past them. The heat path spreads less on that side (not simulated). There is no room for tolerance: solder standing 0.5 proud needs radius 3.57 and would go up to 0.09 mm under U3008, U3010 and U3011.

Sources, read 2026-12-23: https://www.we-online.com/en/components/products/datasheet/74650074R.pdf (rev 002.002); https://www.we-online.com/en/components/products/WP-THRBU_THROUGH-HOLE; Bossard "Length of engaged thread" 01/2025 p. 52 (https://assets.eu.ctfassets.net/0vp0u5uh75zd/3wPlDC2XQOYT3XOdwCk6lz/9a9282ffd29746a7a7f6b0149509f1cf/052_Length_engaged_thread_Fastening_EN_01_2025.pdf); ISO 4762:2004 Table 1 and Fig. 1; https://www.ti.com/lit/pdf/slup419.

## 7d. Gap pads larger than the pedestals: insulation under the live copper (2026-12-24, ADR-2026-12-24-gap-pad-overhang)

Both enclosures. The boards, terminals, heat sink and everything outside are unchanged: only the cut size of the four gap pads.

**What was there** (measured on the KiCad copper; the same on board A / B and the one-board; copper face 0.035 below the board, pedestals 3.14):

| Live metal | To the pedestal, straight | Where |
|---|---|---|
| Bare T1-T4 solder pads, 4 inner / 4 outer | 0.90 / 1.06-1.09 mm | beside the two T1-T4 pedestals only; the next bare pads (J3 wires, board A) are 3.9 or more away |
| T1-T4 pins (1.06 square, 0.77 out of the board) | 1.49 mm | same |
| +12 V and output copper under solder mask | 0.825 mm | past every edge of all 7 pedestals |

**What the rules ask** (12 V system, load dump clamped at 35 V, so 35 V peak; pollution degree is our ASSUMPTION: 2 for the sealed box, 3 as the careful case):

| Rule | Needed | Today 0.825 / 0.90 |
|---|---|---|
| IPC-2221 Table 6-1, 31-50 V peak: bare lead or pad (A6) / copper under mask (B4) | 0.4 / 0.13 mm | met |
| IEC 60664-1 air gap, up to 800 V impulse: pollution degree 2 / 3 | 0.2 / 0.8 mm | met; at degree 3 by only 0.025, less than the real tolerances |
| IEC 60664-1 surface path (steady voltage, 16 V): degree 2 / 3 | 0.45 / 1.10 mm | met: 0.365 along the board + 0.86 down the pad edge = 1.23 |
| IEC 60664-1 solid insulation | no minimum thickness; it must stand the voltage | - |
| Our own target (7c): 0.8 + 1.2 mechanical margin | 2.0 mm | **not met** |

So the electrical minimum was already met; the gap was only short of our own 2.0. A pad cut to the pedestal's exact outline also has no margin: Bergquist cuts 0.040 in pads to +/-0.89 mm, and an uncovered strip of pedestal faces live copper.

**The fix:** each pad is cut larger and sits centred on its pedestal.

| Pad | Pedestal | Cut | Past the edges, x / y |
|---|---|---|---|
| CPDM-ENC-110-1 (x2, T1-T4) | 27.54 x 5.92 | **35 x 15** | 3.73 / 4.54; covers all 8 solder pads, 0.9 past them |
| CPDM-ENC-110-2 (T5-T8 drivers) | 5.64 x 76.83 | **11.5 x 83** | 2.93 / 3.08 |
| CPDM-ENC-110-3 (x2) | 18.04 x 5.64 | **24 x 11.5** | 2.98 / 2.93 |
| CPDM-ENC-110-4 (x2) | 15.90 x 5.74 | **22 x 11.5** | 3.05 / 2.88 |

- **Result:** every bare pad has the pad between it and the pedestal. Copper that no pad covers is at least 3.0 mm from a pedestal, and still 2.1 with the worst cut (0.445 per edge) and 0.45 mm of misplacement (ASSUMED). The build stops if that drops under 2.0, a solder pad is not covered, or a pad could reach a board boss (it would lift the board; nearest 0.92).
- **All 7 pads, not only T1-T4:** the masked copper is the same distance away at every pedestal. Same sheet, same step, no extra part.
- **Symmetric:** a pad cannot go on the wrong way round.
- **Solder pins press into the overhang.** They stick out 0.77 mm (up to about 1.3 with pin and board tolerance; data sheet 3.0 +/-0.2 below the body, 0.5 feet) and the free pad is 1.016 thick. The pins stand 1.4 mm beside the pedestal with 4 mm of air below, so the soft overhang (Shore 00 30, 180 kPa) bends down and is not pinched. It has a fiberglass carrier; the maker claims puncture resistance, no test of ours. Even a pin right through it would leave today's 1.49 mm. The flat pad model shows this as an overlap with the board at those 8 pins: expected.
- **Material:** Bergquist (Henkel) GAP PAD TGP 3000, 0.040 in, breakdown > 3,000 VAC (ASTM D149; the sheet does not say at which thickness; resellers list 2.5 kV for this one, not read at the source), UL 94 V-0, -60 to 200 C. Sheet GP3000S30-0.040-02-0816 (8 x 16 in, tack both sides): number built from the maker's ordering table and listed in Mouser's copy of the data sheet by a web search; no shop page would open here, stock not checked.
- **Heat:** the squeezed contact is the pedestal top, fully covered before and after for all 7, at 0.86 mm. Nothing over the chips changed, so the heat model was not run again.
- **Not fixed by this: the heat sink's 14 board bosses** (dia 6, they touch the board; already so in rev F). They are now the closest live metal to the sink. Masked +12 V copper 0.55-0.6 mm beside a boss: meets IPC-2221 (0.13) and IEC degree 2 (air 0.2, surface 0.45, about 0.1 to spare before board-to-boss tolerance), **misses IEC degree 3** (0.8 / 1.10). Bare +12 V pad 0.97 from each H1 boss: meets IPC (0.4), degree 2 and the degree 3 air gap, misses the degree 3 surface path (1.10). A gap pad cannot cover it; a smaller boss adds only 0.25 mm at dia 5.5. Decide before the heat sink is released or ordered (BACKLOG 2026-12-24).
- **Checked 2026-12-24, both enclosures rebuilt:** clash list as before plus those 8 pins (4.9 mm3); screw heads, access, wires, lugs, BOM and the 9 machined parts pass; outside unchanged. Part files that differ from the build before: the four gap pads and the heat-sink subassembly CPDM-ENC-120-F1 that holds them. The heat sink file is the same.
- Rejected: notches in the pedestals (stop 0.07-0.20 mm from the power chips' pads and do nothing for the masked copper); polyimide or Formex strip (an extra part and step); pads larger only at T1-T4.

Sources, read 2026-12-24: https://datasheets.tdx.henkel.com/BERGQUIST-GAP-PAD-TGP-3000-en_GL.pdf (April 2021); Bergquist selection guide, Gap Pad tolerances (https://www.farnell.com/datasheets/57348.pdf, undated); https://www.we-online.com/components/products/datasheet/74650074R.pdf (rev 002.002); https://www.ti.com/lit/pdf/slup419 pp. 7-8. IEC values beyond TI's from a 2018 committee draft of edition 3 on beama.org.uk, IPC values from Altair and Sierra Circuits pages (https://help.altair.com/pollex/topics/pollex/verification/dfe_ipc_material_r.htm, https://www.protoexpress.com/blog/ipc-2221-circuit-board-design/): second-hand, the standards themselves were not read.

## 7e. One-board enclosure: standoffs with a built-in stud (2026-12-24, Dan N3 b, ADR-2026-12-24-stud-standoff-parts)

First only on CPDM-ENC-200-F1; the 3-board enclosure has the same standoffs since its rev H (7h). The 8 set screws are gone; each standoff now screws through the board into the heat-sink post.

| Place | Part | Hex | Body | Stud | Thread in the post | Thread for the screw on top |
|---|---|---|---|---|---|---|
| Input deck x6 (B H5, H6; A1 H1, H4; A2 H1, H4) | Keystone 24294, stainless | 5.0 | 25 | 8.0 | 6.23 (was 5.0) | 8.0; the M3 x 8 goes 5.0 in |
| OUT1-4 carrier x2 (B H2, H4) | Ettinger 005.13.908, 1.4305 | 5.5 | 8 | 8.0 | 6.23 (was 5.0) | 5.0; the M3 x 6 goes 4.2 in |

- **Thread in the post:** stud 8.0 less the 1.77 board = 6.23 = 2.1 D, the same as the M3 x 8 board screws in the same posts. The 1.5 D rule holds without an exception. The tap is 6.5 deep, drill 8.0. Keystone publishes no stud tolerance on the catalogue page or product page (TBD): measure the studs on arrival, longest usable 8.3 (thread end 0.27 deeper than drawn). Ettinger's stud tolerance is +/-0.15: the longest stud on a thin board reaches about 6.5, where the stud's 0.4 tip chamfer has no thread and the drill still has 1.5 left.
- **Strength (computed):** pulling the thread out of the aluminium takes about 4.8 kN (6061-T6, tensile 260 MPa ASSUMED minimum, shear 0.6 of it, 5.5 mm of full thread, internal shear area by the usual ISO / FED-STD-H28 formula). The stud breaks first, at about 1.7-1.9 kN (undercut dia 2.2 h13, 1.4305 at 500 MPa ASSUMED minimum): margin about 2.5 for the heat sink.
- **Torque: max 0.3 N*m, our figure.** Neither maker publishes one. Bossard's A2-50 maximum for M3 is 0.37 at friction 0.1 (section 7b); the undercut stud is thinner than a full M3, so less. At 0.3: about 0.7 kN of clamp load and about 250 MPa in the smallest undercut. The M3 screw in the top of a standoff has the same maximum, because tightening it also turns the standoff; when undoing it, hold the hex where a wrench reaches.
- **Hex beside the pad:** the board pads are dia 5.7. Hex corners reach 2.89 (5.0) and 3.18 (5.5) from the hole centre; the nearest copper is 3.20 (a +3V3 track at A1 / A2 H1) and 3.60 (carrier holes). The flat seat is about as wide as the hex across flats, inside the pad.
- **CAD:** drawn from the makers' published sizes, not maker CAD (vendor/README.md). End chamfers are ASSUMED. The Keystone STEP can replace the drawn part once it is at hand; Ettinger has none.
- **Heat-sink subassembly:** CPDM-ENC-220-F1 = CPDM-ENC-120-F1 without the 8 set screws. A new number because the 3-board enclosure still had its set screws. Since 3-board rev H / one-board rev D (7h) both use CPDM-ENC-120-F1, now without set screws; 220 is not used any more.
- **Buying:** Ettinger sells 005.13.908 in packs of 100 (39.10 EUR, read 2026-12-24); 2 are needed.
- **Checked 2026-12-24 (one-board build with sleeves, all pass):** clashes only where expected (each stud only in its own post); screw heads 0 of 48; access, wires, lugs, BOM / part files 0; machining 9 of 9; outside the same to 0.0. `standoff_check_one.py`: with the board on, each hex turns freely, sleeve on (next line) and a dia 9.25 nut driver (ASSUMED size) fits over the top 6 mm of all 8, tightest free room dia 11.2. The access check knows screws only; standoff access is covered by this script alone.
- **Two standoffs beside live +12 V (N4, default taken 2026-12-24, ADR-2026-12-24-n4-standoff-sleeve):** at A1 H1 and A2 H1 the bare M6 power terminal is 3.433 from the standoff axis. The hex stops where the thread stops, so a bare corner could end up 0.55 from it (a flat 0.93). All 6 long standoffs (input deck) now wear an insulating sleeve, all six so none can be mixed up:
  - **Part:** Panduit HSTTK25-48-Q, clear Kynar (PVDF) heat-shrink, 6.4 min expanded / 3.2 max recovered, wall 0.30 nominal, -55 to 175 C; the input boards it stands under reach 99 C at worst, the laminate limit of the main board is 130 C (heat-analysis.md). Sold as 48 in pieces; one piece makes all 6. The maker's page says "For Dry Locations" and shrinks it from 135 C.
  - **Fitting, on the bench before step 5:** shrink it on the hex, then trim to 19, flush with the stud end and never past it (the clamped face stays metal on board). The top 6 stays bare for the nut driver.
  - **Along the standoff (0-19 mm):** 0.25 of air plus the sleeve wall to the terminal at any turn. Drawn with the full 0.30 wall; stretched over the hex it is thinner (about 0.2, computed from the recovered cross-section). The bare top 6 mm is more than 5 mm from the terminal.
  - **At the foot, on the board:** the hex is 5.77 across corners, but it stands on a round seat of 5.0 (30 degree end chamfer, ASSUMED: neither standoff maker draws it). With 5.26 the limit for 0.8 in air and 4.66 for the 1.10 surface path, the seat meets the first and misses the second: **0.93** from the terminal, along the board, if the end of the sleeve sits tight on the chamfer. The sleeve reaches the board and the foot is inside it, but a cut edge is not a seal: **if the end sits loose, the way under it to the bare chamfer is about 0.74** (0.546 to the sleeve's inside at the corner + 0.19 to the chamfer, computed), just under the 0.8 wanted. The 1.10 surface path is not met either way. All of it is far over degree 2 (0.2 / 0.45).
  - **Worst case, sleeve cut short by 0.3 or more:** a bare corner is 0.55 from the terminal again. So trim it flush and look at each one before it goes in; check the end chamfer when the parts arrive.
  - **Board ring:** the bare copper ring under the standoff was dia 5.7, 0.58 from the terminal whatever stood on it (the earlier "0.84 with the old hex" was true above the board only). PR 225 made it 4.6 at A1 H1, A2 H1 and B H1: 1.13. The standoff seat overhangs it by 0.2 and is now the closest metal. Boards A and B of the 3-board design still have 5.7.
- **Board B H1, small-head screw (default 2026-12-24, ADR-2026-12-24-bh1-small-head-screw):** the normal M3 x 8 board screw has a 5.5 head, 0.68 from the bare +12 V terminal J3001. At this one hole: NBK SNSS-M3-8-SD, stainless A2-70, head 4.5 x 3.0, hex 2.5 (same key). Head **1.18** from the terminal, ring 1.13: meets 0.8 in air and 1.10 along the surface. Same length, so 6.23 of thread in the post. The head stands inside the 4.6 ring; it presses on about 7.9 mm2 (head less the 3.2 hole). Max 0.3 N*m, our figure: about 0.5 kN (friction factor 0.2 ASSUMED) and 65 MPa under the head; NBK itself warns to check that pressure. Sold in packs of 10 (USD 23.72, read 2026-12-24). It must not be swapped with the other board screws: step 3 of the drawing says so. SR Fasteners has no small-head screw; NBK's CAD needs a sign-in, so it is drawn from the table.
- Rejected for these three places: a slimmer stainless standoff (hex 4.5 or round) with an 8 mm stud: none found (RAF, Fascomp and McMaster hex 4.5 have a 4.76 stud; the RAF, Lyn-Tron and full Ettinger lists did not open); TE RNF-100 1/4 (wall 0.65 +/-0.3 nominal: could touch the terminal); a nylon screw at B H1 (stainless works); DIN 7984, ISO 14580 and ultra-low heads (all still 5.5 wide).
- **3-board enclosure unchanged (until its rev H, 7h):** all 28 build scripts are identical, and a build before and one after give 120 of 123 files byte for byte the same (file dates left out). The other three have the same size in bytes and the same content in another order: lid, wire harness and flat assembly compare shape for shape with difference 0.0 (flat assembly: all 1276 solids: volume, area, face and edge count, bounding box, centre; all 61 placements equal).

Sources, read 2026-12-24: the Keystone, Ettinger, Panduit and NBK pages in `enclosure/v2c/vendor/README.md`; Bossard as in section 7b.

## 7f. One-board rev B: the lid can be fitted (2026-12-24, ADR-2026-12-24-lid-post-scallops)

> **Replaced by rev C (7g).** Rev B can be built, but its lid passes the input deck with only 0.07 mm to spare. Use rev C.

**What was wrong in rev A.** Four lid screw posts (dia 9, y 5, x 20 / 75 / 130 / 185) stand 2.0 mm over the edge of the ground bar CPDM-ENC-105. Seated, nothing touches: the posts end above the bar's side. On the way down they hit it, from 24 to 9 mm above the seat. The two copper posts have to be tightened before the lid, so the lid cannot go around. The seated clash check could not see this. The 3-board enclosure has the same clash (fixed in its rev G).

**The fix.** Four notches in the edge of the bar: R5.5, 12.4 long, 3.0 deep, corners R1 (`gnd_relief`, `gnd_relief_x` in `build_v2c.py`, on in `build_one.py`). The lid comes down 1.4 mm towards the fan side until 15 mm up, then straight.

| Ground bar CPDM-ENC-105 (`bar_drop_v2c.py`) | rev A | rev B |
|---|---|---|
| 150 A feed: voltage drop / heat | 5.078 mV / 0.541 W | 5.378 mV / 0.572 W |
| 150 A feed: hottest spot over the terminals | 0.24 K | 0.26 K |
| 150 A over the full length | 7.775 mV / 1.166 W / 0.37 K | 8.244 mV / 1.237 W / 0.41 K |
| 100 A car | 3.386 mV / 0.240 W | 3.585 mV / 0.254 W |
| narrowest section | 42 mm2 | 42 mm2 (same place) |
| CNC check: setups / thinnest wall / flags | 2 / 3.1 mm / none | 2 / 3.1 mm / none |

![Lid posts at the ground bar, rev A and rev B, cut from the models](diagrams/enclosure-one-lid-at-ground-bar-revA-revB.png)

**The build order is now checked.** `order_check_v2c.py` moves every part in along its path, in the order of `storyboard_v2c.py`, with everything earlier in place, and tries a driver on every screw. Result on rev B: 22 steps, 204 rigid parts, 71 tools, no hit and no blocked tool. The same check on rev A stops at the lid. It lets pass: contacts of 0.5 mm3 or less, parts turning on their own thread, inserts pressed into the lid, and X2 rubbing 0.05 mm in its hole (BACKLOG). Wires that bend are held aside where a step says so. The order as a page: `enclosure/one-board/BUILD-ORDER.md`.

**Clearances (rev B, seated, every part pair, `clearance_v2c.py`).** No unintended overlap. The notches only take ground copper away, so no gap to live copper can get smaller. Measured the same before and after: ground bar to lid 0.3 (plastic), to the M6 stud 0.3 (same net), to the carrier 0.456 (G10), to the nearest wires 1.824 (insulated). BATT+ bar: to the lid 0.3 (plastic), to the carrier 0.1 (G10). `wirecheck_v2c.py`: 0 fails.

**The 3-board model did not change.** Built from main and from this branch: all 45 part numbers and 175 components equal. The lid check fails on it, as it must until its rev G. `compare_outside.py`: the one-board differs from it in the boards, the standoff parts and the ground bar only.

**Also in rev B.** Wire W039 ran 0.98 mm into itself; its new route (same length) clears itself by 4.17 mm.

## 7g. 3-board rev G and one-board rev C: the lid keeps 1.0 mm on the way down (2026-12-25, ADR-2026-12-25-lid-gap-1mm)

**Correction to rev B.** Rev B's lid goes on, but its tightest gap on the way down was **0.07 mm**, not the 0.3 to 0.5 written in 7f and in its summary: the lid's screw post at the fan side passes the edge of the input deck that close, 19 to 34 mm above the seat. The order check only asked "does it hit", so 0.07 passed. It now fails under 1.0 mm at the ground bar, the input deck and the riser carrier.

**Where the lid is close, both enclosures** (exact faces; the lid comes down 1.4 mm towards the fan side until 15 mm up, then slides back and goes straight down):

| Lid face | Part inside | Height above the seat | Before | Now |
|---|---|---|---|---|
| four screw posts, dia 9 | edge of the ground bar CPDM-ENC-105 | 24 to 9 | 3-board: hits by 2.0; one-board 1.0 | 1.0 |
| screw post at the fan side | edge of the input deck CPDM-ENC-103 | 34 to 19 | 0.07 (3-board straight down: hits by 1.3) | 1.1 |
| fan-side inner wall | edge of the input deck | last 20 | 0.77 | 1.0 or more |
| OUT1-4 well, outer wall | west edge of the input deck | 10 to 1 | 0.40 | 1.0 or more |
| ridge inside the back wall | edge of the ground bar | 5 to 1 | 0.49 | 1.0 or more |
| inner corner of the back wall | corner of the ground bar | 5 to 1 | 0.86 | 1.1 |
| OUT1-4 well, end walls | ends of the riser carrier CPDM-ENC-109 | 10 to 1 | 0.60 | 1.0 |
| 16 mm holes in the lid | copper terminal posts CPDM-ENC-106 | from 31 down | 0.49 | **0.49, not changed** |
| screw posts | edges of the main boards | 6 to 0 | 0.50 (one-board: 0.25 at one post) | **not changed** |

**What a printed lid can be off by** (makers' pages, read 2026-12-25): JLC3DP +-0.2 mm up to 100 mm, +-0.3 % above, and 0.2 to 0.4 mm between parts that fit together ([capabilities](https://jlc3dp.com/capabilities/3d-printing-service), [guide](https://jlc3dp.com/help/article/3d-printing-design-guideline)); Materialise PA12 MJF +-0.3 %, at least +-0.3 mm ([page](https://www.materialise.com/en/academy/industrial/design-am/pa12-mjf)); Xometry +-0.2 mm up to 100 mm, 0.2 % above. Over the lid's 280 mm that is about 0.6 to 0.85 mm, so 1.0 mm is safe and 0.5 mm is a "should fit".

**The change, inside only.** Input deck: ends at x 62.65 and 260.95 (were 62 and 262). Riser carrier: 0.4 shorter at each end, thinnest wall 1.59 mm (1.52 is the limit for glass-epoxy). Ground bar: relief R12, 0.7 deep, at the lid's ridge, and one corner R5 (was R4). Same part numbers, new revisions, same parts in both enclosures. The lid part is the same shape as in rev F and rev B.

| Ground bar at 150 A through the feed | 3-board rev F | one-board rev B | rev G / rev C |
|---|---|---|---|
| voltage drop / heat | 5.078 mV / 0.541 W | 5.378 mV / 0.572 W | 5.399 mV / 0.575 W |
| hottest spot over the terminals | 0.24 K | 0.26 K | 0.27 K |

![The three lid hits of the 3-board, rev F and rev G, cut from the models](diagrams/enclosure-3board-lid-hits-revF-revG.png)

**Still under 1.0 mm, and what it would take** (not done: each is a real change):
- **Copper posts in the lid holes, 0.49 mm.** a) turn the hex corners of the posts down to dia 14: 1.0 mm; seen only from close by. b) lid holes 17 instead of 16: 1.0 mm; seen from outside.
- **Lid screw posts beside the board edges, 0.50 mm (one-board: 0.25 at the west post).** a) a flat on each post: thins the 1.7 mm wall around the thread insert. b) move the screws: moves the holes in the heat sink. c) trim the board edge: a board change. If a printed lid binds here, file the post: it is plastic and out of sight.

**What rev G changes on the 3-board against rev F:** the three parts above with the four bar notches of 7f; the gap pads CPDM-ENC-110-1 to -4 (larger, 7d); wire W039; every screw, set screw and stud (stainless, SR Fasteners numbers; at the board terminals M6 x 14, M4 x 6 at T5-T8, M4 x 8 at T1-T4, stud M6 x 20 uncut, 7b); the build order (26 steps, OUT1-4 lugs after the lid: they hit the lid's well at 8 mm up when fitted before it). **Kept as it was:** set screws under the standoffs, no sleeves, no small-head screw, all boards.

**Build order check:** 3-board 26 steps, 210 rigid parts, 72 tools; one-board 26 steps, 204 rigid parts, 71 tools; no hit, no blocked tool. The same check on rev F and on rev B stops at the lid, as it must. Pages: `enclosure/v2c/BUILD-ORDER.md`, `enclosure/one-board/BUILD-ORDER.md`.

**Known item, 3-board only (ADR-2026-12-25-3board-h1-known-gap):** at hole H1 of boards A1, A2 and B the bare ring (dia 5.7) is 0.58 mm from the live +12 V terminal; at board B the screw head is 0.68 mm from it. The standoff corners at A1 and A2 are 0.90 mm away at the worst turn. Meets IEC 60664-1 pollution degree 2, not 3 (0.8 in air, 1.10 along the surface): drawing note 9. No board was changed for it.

## 7h. 3-board rev H and one-board rev D: every screw holds on to something (2026-12-25)

Dan rejected the one-board rev C drawing on 2026-12-25: standoffs that "screw into nothing", a screw hole through the edge of the plate under the input boards, sections cut from no view, a parts list in two directions, a standoff numbered as heat shrink. The first two were real faults in the model, in **both** enclosures and since before rev F. ADR-2026-12-25-deck-holes, ADR-2026-12-25-mf-standoffs-3board, ADR-2026-12-25-drawing-like-f03.

**What was wrong in the model, and the fix (inside the box only):**

| Place | Before | Now |
|---|---|---|
| Input deck CPDM-ENC-103, six holes over the standoffs | two holes fully in an open window, one at a window edge (35 % of its rim left), one with 78 % of its rim, one with 0.31 of plastic, one whole | windows stop 5.5 from each standoff axis; all six holes whole, full seat under each head |
| Same deck, six input-board screws M3 x 8 | plain holes, nothing for the thread to hold on to | six M3 thread inserts ruthex RX-M3x5.7 in 4.0 bores 7.0 deep, 5.7 of thread used |
| Heat sink CPDM-ENC-101-F1, fan screws | three of six tapped holes half open (cut before the fins were joined to the plate) | cut last: all six whole |
| Heat sink and foot CPDM-ENC-112, foot screw beside a board screw | 0.2 of metal between the two drills | foot screws turned to 35 degrees: 1.6 |
| 3-board: female-female standoffs on set screws | set screw 5.0 in the boss | one-piece male-female standoffs, as on the one-board (7e): stud 6.23 in the boss |

![Input deck before and after, cut from the models](diagrams/enclosure-input-deck-before-after.png)

![Fan screw holes in the heat sink before and after, cut from the models](diagrams/enclosure-fan-holes-before-after.png)

![Foot screw and board screw in the heat sink before and after, cut from the models](diagrams/enclosure-foot-screw-before-after.png)

**Why no check saw it:** every check until now asked whether parts touch or come too close. A screw in the air touches nothing, and a hole in a window is no overlap. Two checks now run with every build and fail on the old models (28 fails on rev G and on rev C):
- `fastener_check_v2c.py`: for each of the 99 fasteners the thread it goes into, how deep, the least depth with its source, and a full seat under the head; for each of the 144 holes in our own parts whether it is whole and how much material is round it. The table is `fasteners.md` in the run folder.
- `standoff_check_v2c.py` (was one-board only): the male-female standoffs, their sleeves, and the small-head screw.
- Least thread: 1.5 x D in aluminium (handbuilt-cad CNC thread rule), all of the terminal's thread at the Wurth terminals, 1.0 x D in brass and stainless (ASSUMED). Least wall: 0.762 in metal and 1.52 in glass-epoxy (handbuilt-cad CNC rules), 1.5 in printed parts, and round a thread insert what ruthex asks (1.6 for M3, 2.1 for M4; RX data sheet 2022-08-15).
- **Known, not changed:** the lid keeps 1.70 of plastic round its M4 inserts where ruthex asks 2.1. A thicker post would meet the board edge (BACKLOG 2026-12-25).

**New boards (PR 249).** The four new resistors of the 3-board (R63 on A1 and A2, R82 and R83 on B) and the four of the one-board stand at the places given, 0805 size, and nothing else moved. Smallest gap to anything in the box, same in both enclosures:

| Resistor | Nearest part | Nearest wire |
|---|---|---|
| R63 (A1, A2) | heat sink 5.73 | 6.72 |
| R82 (B) | short standoff of the riser carrier 4.78 | 13.38 |
| R83 (B) | ribbon plug housing 4.88 | 7.18 |

**Rev G used old board models.** Its boards A and B were exports of 2026-11-21: 0.25 smaller at the left and 1.55 at the top than the real boards (ADR-2026-12-01-presfit-edge), and without the four driver chips of board B. Rev H is built and checked on the true outlines: nothing new touches. Board to board is 1.75 (was 2.0), board B to the nearest lid insert 1.75 (was 2.0). The input board file now brings its own Micro-Fit socket J2; it is taken out there, because J2 is its own part in the assembly.

**Hole H1, 3-board (drawing note 9).** The bare ring is 4.6 on boards A and B too (read from the board files: pad 4.6, solder mask opening the same). What is left at each place, in mm to the bare +12 V terminal:

| Place | rev G | rev H |
|---|---|---|
| bare ring, top side (A1, A2, B) | 0.58 | 1.13 |
| B: screw head | 0.68 (head 5.5) | 1.18 (small head 4.5, NBK SNSS-M3-8-SD) |
| A1, A2: standoff, along its length | 0.90 at the worst turn | sleeve: 0.25 of air plus the sleeve wall |
| A1, A2: standoff foot on the board | | 0.93, about 0.74 if the end of the sleeve sits loose |

All the same as on the one-board now (7e), so both drawings carry the same note: known item, sleeve must sit down on the board. Other ways for the last place: a smaller standoff with an 8 mm stud was not found (7e); leaving it bare would be 0.55 at a corner.

**Checks on the released builds (2026-12-26), both enclosures:** build order 27 steps, 0 hits, 0 blocked tools (221 rigid parts 3-board, 217 one-board); 99 fasteners and 144 holes, 0 fails, 1 known; overlaps and gaps of every part pair: nothing unwanted, only the changed parts differ from rev G / rev C; wires 0 fails; tool access 0 fails; screw heads 0 of 47; outside of the two boxes the same (59 items compared). Lid on its way down: 1.0 to the ground bar and the carrier, 1.05 to the deck, 1.3 to the battery bar. Copper bars, 150 A over the full length: 7.2 mV on BATT+ and 8.3 mV on GND, hottest spot 0.4 K over the terminals, as before. Fusion tree 278 of 278 and 276 of 276; release STEP against the build 0 differences.

- Machining check of 101, 103 and 112: no wall under its limit. The thinnest metal, 0.79 under a blind hole for the USB hub, was the same in rev G.
- The new board models put the power terminals 0.008 higher, so the copper bars sit that much higher and the copper terminal posts CPDM-ENC-106 come out that much shorter. Far under any tolerance: no new part.

### Drawing issues H.01 and D.01 (2026-12-26, drawing only)

The first drawings of rev H and rev D hung each heat-shrink sleeve above its standoff, so it read as a second standoff with a heat-shrink number, and showed all bench wires in one small view. Models, parts lists and sizes are unchanged (ADR-2026-12-26-drawing-sleeves-wires).
- Step 6 (was step 4): each long standoff comes down with its sleeve on it; one balloon on the sleeve, one on the bare hex. Beside it one standoff at 2:1, the sleeve cut away on one side.
- Step 1 and the bench wires stand at 1:1, one view to a sheet: X1 (step 2), X2 (step 3), CAN and fan supply (step 4). 14 step views, 12 sheets.
- Drawn from the released part files, not from a new build: a new build puts the M6 terminals, and with them the copper bars and posts, 0.008 mm off the release. `run_from_release.py --onto` makes such a run and checks it against the release.

### Drawing issues H.02 and D.02 (2026-12-27, drawing only)

The parts lists of H.01 and D.01 read downward and most leaders were straight lines. Models, parts lists (rows, numbers, quantities) and sizes are unchanged (ADR-2026-12-26-bom-bottom-up, ADR-2026-12-26-wires-drawn-in-place).
- Parts lists read from the bottom up on sheets 1 and 2: header at the bottom, item 1 just above it.
- Every balloon and note line leaves the part at an angle and ends in a short level line.
- Wires and what hangs on their ends are drawn where they end up, in heavy lines with their number; a step shows only wires that are fitted by then. The four OUT wires (step 14) are a row of their own and lift out with their lugs, so the lugs can be seen.
- Step 6: the long standoffs are lifted higher, clear of the M4 x 6 screws behind them.
- Threads in maker models (board terminals, X2 plug) are drawn plain, not as spirals.
- Boards are drawn simplified (Dan 2026-12-27: "just show a simplified rectangular board with a few of the main components that need to be shown"): a plain plate with its mounting, terminal and wire-pad holes (1.4 mm and wider), the threaded power terminals and the plug sockets; no small parts, vias or slots. Models and STEP files keep the full boards.
- Drawn in a cloud session, not on a PC (Dan 2026-12-27), from the filed rev H / rev D assembly STEPs, hash-checked.
- Same 14 step views, same checked build order, 12 sheets.

## 8. Open items

- **DO NOT BUILD anything before 3-board rev H and one-board rev D.** 3-board rev G and one-board rev B and C: screws with nothing to hold on to and broken holes (7h). 3-board rev F (drawings to F.05) and one-board rev A: the lid cannot be fitted either (7f). **3-board: use rev H with drawing H.02. One-board: use rev D with drawing D.02.**
- **3-board rev H and one-board rev D (2026-12-26):** Fusion `custom-pdm-enclosure-v2c-F1` v7 (was v5) and `custom-pdm-enclosure-one-board-F1` v16 (was v13); CPDM-ENC-101-F1 v2, CPDM-ENC-103 v3, CPDM-ENC-112 v2, boards CPDM-PCB-A, -B, -IN and -ONE v2, heat-sink subassembly CPDM-ENC-120-F1 v10 (now in both boxes), new design RX-M3x5.7 v1. Both trees equal the build, all links newest. The drawings are review copies until Dan approves them. Records: the `release/README.md` of each.
- **3-board rev G and one-board rev C (2026-12-25):** Fusion `custom-pdm-enclosure-v2c-F1` v5 (was v3) and `custom-pdm-enclosure-one-board-F1` v13 (was v10); CPDM-ENC-103 v2, CPDM-ENC-105 v3, CPDM-ENC-109 v2, heat-sink subassembly CPDM-ENC-120-F1 v7 (its 16 screws now carry their real part numbers; the larger pads were already in it), CPDM-ENC-220-F1 v3 and CPDM-HAR-200 v6 not changed. Tree 274 of 274 and 270 of 270, all links newest, release STEP against the build 0 differences on both. Both drawings are review copies until Dan approves.
- **One-board enclosure, rev B (2026-12-25):** Fusion `custom-pdm-enclosure-one-board-F1` v10 with the ground bar CPDM-ENC-105 v2 and the harness CPDM-HAR-200 v6; all other parts as in rev A. Tree 270 of 270, all links newest, release STEP against the build 0 differences. The 3-board assembly was not opened: still v3 (its link to the bar and the harness will show as out of date until rev G). The drawing is a review copy until Dan approves it. Records: `enclosure/one-board/release/README.md`.
- **One-board enclosure, rev A (2026-12-24, do not build, see above):** Fusion `custom-pdm-enclosure-one-board-F1` v7 with CPDM-ENC-220-F1 v3 and the new designs 24294, 005.13.908, HSTTK25-48-Q and SNSS-M3-8-SD; tree 270 of 270, release STEP against the build 0 differences. Records: `enclosure/one-board/release/README.md`. The 3-board assembly was not opened: still v3, its CPDM-ENC-120-F1 still v5.
- Fusion (2026-12-24, work PC): both enclosures are live linked assemblies in hub SparkleBots, Dan > Personal > Custom PDM Enclosure: `Parts (live, shared)` (one design per part number, used by both), `One-board enclosure` (`custom-pdm-enclosure-one-board-F1`, CPDM-ENC-200-F1) and `3-board enclosure` (`custom-pdm-enclosure-v2c-F1`, CPDM-ENC-100-F1). The 3-board one is groundwork only: not released, on hold. SR Fasteners bodies: 3-board 16 in the heat-sink subassembly and 62 in the top assembly; one-board 8 and 61. Design ids: `enclosure/v2c/src/fusion_designs.json`. A changed part goes into the same design as a new version: steps in the header of `fusion_v2c.py`. `fusion_step_check.py` checks the STEP file Fusion wrote against the build's assembly STEP.
  - Known differences of that check, both assemblies: bought nut 2414-001-2486 volume 0.12 % (Fusion's import). In the 3-board assembly also wire W039 0.9 % (its old path crosses itself; Fusion merges the crossing), until rev G.
  - Fusion's script export writes AP214, with no AP242 option in its API; the release STEP needs a conversion to AP242 with external part files (handbuilt-cad `tools/step_release.py`).
- Drawn bought parts: none left since rev C (2026-11-20).
- USB-C bulkhead inner end (found rev C): UC-00PMFY-SC7001 ends in an FPC (47 mm) with a 44-pin Y-beam contact that presses onto PCB pads (maker drawing "Recommended PCB Layout"), not a USB-C socket. The "bulkhead -> USB cable -> hub" route needs an adapter PCB at the Y-beam end (or a bulkhead variant with a socket / cable); the straight-modelled FPC also reaches 11 mm under the input deck. Pick the fix before the harness / board order.
- Before a CNC quote: model the vertical inside-corner radii (section 7), pick the sink finish (clear anodise ASSUMED), put tolerances on the critical features (riser seat / foot holes, carrier key slots, sink pedestal tops), thread callouts are drawing notes (no cosmetic threads in the STEP).
- Heat: internal I2R heat estimate added (`docs/heat-analysis.md` section 3); the air under the lid is not modelled.
- F2 (Noctua) not rebuilt for v2c (F1 is the pick; the Noctua CAD was not re-downloaded): F2 stays at its v2b state (Fusion `-F2`, renders `enclosure-v2b-F2-*`).
- Since rev E the harness is modelled wire by wire (CPDM-HAR-200, `harness_paths_v2c.py`, bends at 3 x OD, `wirecheck_v2c.py`: no wire through a part). Still ASSUMED: X1 / X2 cavity positions, housing wire exits, 28 AWG OD 0.9, USB cable OD 4.0 and its plugs (not modelled); wires still cross through each other in the fan-outs behind X1 / X2 (listed by the check).
- BATT / GND collars: boss top z 39.23, 9.2 above the terrace, so their M6 lugs lie flat and the wires leave horizontally clear of the lid; route those wires west, north or south (the main body starts about 40 mm east).
- Renders: `docs/diagrams/enclosure-v2c-F1-*.png` (this build); `enclosure-v2b-F2-*.png` (F2, v2b).