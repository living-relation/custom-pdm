# Simulation and check index

> Start here for the plain-words result: `docs/board-proof-2026-12.md` (every function and its proof, 2026-12-24).

Every simulation and check of the custom PDM in one list: what it simulates, how, when it last ran, what it found and
where it lives. Job drivecycle, 2026-11-23, branch `test/drive-cycle` on `main` 19479b5. Every row marked 2026-11-23
was run in this job on DansPC from own scratch copies (WSL `/home/daniel/scratch/drivecycle`, `%TEMP%\drivecycle`).
Nothing on the boards was changed. Counts are PASS / WARN / FAIL (INFO not counted) as each tool prints them.

## 1. All simulations and checks

| Tool | What it simulates / checks | Method | Last run | Result | File |
|---|---|---|---|---|---|
| s0 board audit | each board alone: reset states, every output and input, current reading, temperatures, BOR, watchdog, sleep | real dingoFW logic built as a host shared object (`sim_core.cpp`), hardware modelled from the pin map | 2027-01-02 | 97 of 97 | `firmware/sim/s0_board_audit.py` |
| s1 system | the three boards as one PDM: commissioning, link loss, thermal and fans, sensor failures, wake set, per-output link loss | same host sim, three boards + ECU + PC tool on one CAN bus | 2027-01-02 | 94 of 94 | `firmware/sim/s1_system.py` |
| s2 boot blip | a "default ON at loss" output pulses at power-up | host sim | 2026-11-14 (finding kept) | 1 finding | `firmware/sim/s2_boot_blip.py` |
| s3 features | pro-PDM feature parity (logic, timers, flashers, wipers, PWM, keypads, protection, tables) | host sim, one board A per scenario | 2027-01-02 | 181 of 181, 0 XFAIL | `firmware/sim/s3_features.py` |
| s4 CAN system | whole car bus: response-time analysis and the real boards with the dummy car traffic, unplug / replug | Davis et al. 2007 RTA + host sim | 2027-01-02 | 10 of 10 | `firmware/sim/s4_can_system.py` |
| **s5 drive cycle (new)** | a day in the car on all three boards with the ST185 starter (section 2) | host sim, three boards + dummy ECU / keypad / car traffic + PC tool, load models, 1 ms pin checks | 2027-01-02 | 34 of 34, 0 XFAIL; 16 of 16 mutants RED | `firmware/sim/s5_drive_cycle.py` |
| **s5 car (carsim; re-sized fusesize 2026-11-25; pop-ups on the factory relay 2026-12-25)** | a day in the ST185 with the FULL car config (`docs/st185-car-config.dummy.md`, DUMMY): 13 car loads on outputs rated for their st185 fuses (3 on board A output pairs), the DRL pop-up raise relay, ECU after-run hold, battery shed, auto sleep and key-off wakes (section 5) | host sim, three boards + the ECU's main relay output + car traffic, load and motor models, 1 ms pin checks | 2026-12-25 | 31 of 31, 0 XFAIL; mutants: section 5 | `firmware/sim/s5_car_cycle.py` |
| Renode bench | the real ARM binaries of A1, A2, B on an emulated STM32F446 (CAN, ADC, I2C, FRAM, IWDG, option bytes) | Renode 1.17.0 + Robot tests | 2026-11-23 | see section 3 | `firmware/sim/renode/` |
| UI tests | the PC app (dingoConfig copy): one-PDM view, Write All, presets, faults, live tests against the sim | xUnit; live tests drive the host sim through `ui/tests/sim_bridge.py` | 2027-01-02 | 623 of 623 | `ui/tests/CustomPdm.Tests` |
| Starter export (new) | the ST185 starter as the wire values the app writes, for s5 | xUnit test that writes / checks the file | 2026-11-23 | PASS | `ui/tests/CustomPdm.Tests/StarterParamsExportTests.cs`, `firmware/sim/data/st185-starter.params.dummy.tsv` |
| **s6 failure (new)** | settings memory read wrong, bus held, slow supply, bad settings values, dead temperature sensor, stopped current measuring, PC cable pulled in mid-write, USB with no CAN, settings transfer step by step, log messages, random abuse, both boards | host sim with a faulty I2C bus and memory; `--fuzz`, sanitizer build `SAN=1` | 2027-01-02 | 76 of 76 (the firmware of 2026-12-31: 12 of its first 24 failed) | `firmware/sim/s6_failure.py` |
| **s7 roll-over (new)** | the 32-bit clock running over (49.7 days awake) 0.7-8 s after power-up, through s1, s3-s6, s8 and s10; and the clock at 100 s | host sim, `SIM_CLOCK_START_MS` | 2027-01-02 | 46 of 46 | `firmware/sim/s7_rollover.py` |
| **s8 blocks (new)** | every logic block (conditions, timers, flashers, counters, switches, pairs, PWM, CAN inputs and outputs) against a second version written from its description, random settings and inputs | host sim; `--rounds`, `--seed` | 2027-01-02 | 42 of 42 | `firmware/sim/s8_blocks.py` |
| **s9 USB line (new)** | damaged, cut and foreign text on the USB line, CAN frames without data | host sim, the real USB reader | 2027-01-02 | 5 of 5 | `firmware/sim/s9_usb_line.py` |
| **s10 rules (new)** | random settings on all outputs, pairs, PWM, soft start, flashing and sleep, random switches, shorts and heat: every pin edge held against plain safety rules (off means off, over the limit means cut, healthy means on) | host sim; `--rounds`, `--seed` | 2027-01-02 | 22 of 22 | `firmware/sim/s10_rules.py` |
| **stack check (new)** | deepest stack use of every thread and of nested interrupts | GCC call graph of the real build; the Renode bench measures the use in a run | 2027-01-02 | PASS: interrupts 1,164 of 2,048 bytes | `firmware/tools_custom/stack_check.py` |
| **verify_single_faults (new)** | every small part open / shorted, every contact loose, neighbours touching, ground or 12 V lost, on A, B and the one-board | ngspice DC circuit built from the real netlists, 2,025 faults x 4 cases | 2027-01-02 | PASS: 0 unknown; the 2 weak spots of 2027-01-01 are fixed and fail the check if they come back (81 faults on the boards before), `docs/failure-campaign-2027-01.md` | `tools/verify_single_faults.py` |
| **verify_failure_points (new)** | supply voltage and current going up until something breaks | data-sheet limits; the board heat models bisected on current | 2027-01-01 | PASS: A 70 A, B 165 A, supply 28 V | `tools/verify_failure_points.py` |
| **verify_supply_dip (new)** | a dead short on one output: does the supply dip restart a processor, how high does +12 V kick | ngspice: battery, feed, PROFET, 5 V and 3.3 V supplies; 72 cases | 2027-01-02 | 70 PASS, 2 WARN (cold weak battery on a thin feed) | `tools/verify_supply_dip.py` |
| verify_spice | current sense, input board, TVS surges, 3V3 start-up, CAN termination | ngspice circuit simulation (WSL user-level ngspice) | 2026-11-23 | 101 / 5 / 0, RESULT PASS | `tools/verify_spice.py` |
| verify_tolerance | every reading chain at -40 / 25 / 85 / 105 C | Monte Carlo (20 000) + hard corners | 2026-11-23 | 23 / 5 / 0 | `tools/verify_tolerance.py` |
| verify_power | rails vs battery, BOR, reverse battery, ISO 7637-2 / 16750-2, turn-off energy | data-sheet limits stacked, L-R energy | 2026-11-23 | 29 / 3 / 2 | `tools/verify_power.py` |
| verify_switching | PWM loss, freewheel diodes, minimum on-time, inrush vs presets, short circuit, parallel pair | data-sheet slew / EON / EOFF model | 2026-11-23 | 17 / 7 / 4 | `tools/verify_switching.py` |
| verify_mcu | firmware pins vs ST pin data vs PCB pads, clocks, CAN timing, IWDG, FRAM, sleep current | KiCad 9 pcbnew + ST open pin data | 2026-12-25 | 19 / 1 / 0 | `tools/verify_mcu.py` |
| verify_si | CAN / USB pair impedance, PWM spectrum, decoupling loops | 2-D field solver + loop inductance | 2026-11-23 | 3 / 2 / 0 | `tools/verify_si.py` |
| verify_dfm | via-in-pad, edge, silk, drills, BOM, footprint geometry vs the enclosure build | KiCad 9 pcbnew | 2026-11-23 | 7 / 7 / 0 | `tools/verify_dfm.py` |
| verify_cpl | every placement on its pads (JLC footprint overlay) | EasyEDA footprints vs our pads | 2026-11-23 | RESULT PASS (A 129, B 194 with 1 "check" Y1, IN 48) | `tools/verify_cpl.py` |
| verify_layout | crystal, I2C rise time, decoupling distance, mask dams, USB / CAN length | KiCad 9 pcbnew geometry | 2026-11-23 | RESULT PASS, 8 WARN | `tools/verify_layout.py` |
| verify_copper | +12 V feed drop and copper self-heating at every output at rating (184 A), no sink | finite-difference current flow on the real copper | 2026-11-23 | RESULT FAIL (2) | `tools/verify_copper.py` |
| verify_thermal_box | whole box: sink, lid air, board B FEA, fans on / failed, part ratings, board B limits | runs `thermal_board_b.py` (finite volume, 0.3 mm grid) + box nodes | 2026-11-23 | 27 / 4 / 5 on 19479b5; 20 / 9 / 7 on main bc32eca (new current-dependent model, job thermal) | `tools/verify_thermal_box.py`, `tools/thermal_board_b.py` |
| heat-sim (enclosure) | the enclosure and sink in air (R_sys fans on / off) | Gmsh + Elmer FEA | before 2026-11-20 (presim uses its R_sys); not run in this job | R_sys 0.47 / 0.98 K/W | `sim/heat/` |
| KiCad DRC / ERC / parity | board rules, schematic vs PCB | kicad-cli | 2026-11-22 (finalcheck) | known stock-pattern errors only | `docs/order-readiness.md` section 3 |
| gen_fab_jlcpcb hole check + JLC DRC | fab outputs, co-located holes, JLC limits | KiCad 9 python | 2026-11-22 (finalcheck) | PASS | `tools/gen_fab_jlcpcb.py` |
| copper_order --check | ordered copper = fab notes = stackups | table check | 2026-11-22 (orderprep) | PASS | `tools/copper_order.py` |
| enclosure build checks | overlaps, clearances, lugs, BOM / part files, CNC | handbuilt-CAD build | 2026-11-22 (revF) | PASS | `enclosure/v2c/src/build_check_all.sh` |
| DbcGen --check | DBC files vs the firmware messages | dotnet tool | not run in this job (no firmware message change) | - | `ui/tools/DbcGen` |

Last known counts before this job (docs/order-readiness.md): power 3 W 2 F, switching 7 W 4 F, thermal_box 4 W 5 F,
dfm 7 W, tolerance 5 W: the same today on 19479b5; on main bc32eca (merged here) verify_thermal_box gives 9 W 7 F with the new heat model.

## 2. Part 1: the drive cycle (s5)

**Result: PASS (job configfix, 2026-11-23, branch `fix/drive-cycle-config` merged with main b75c243).** All 24 output
pins of A1, A2 and B followed the ST185 starter's logic every 1 ms through the whole 220 s cycle, every change inside its
timing window: 34 of 34 checks, 0 XFAIL. No watchdog reset, no unplanned MCU reset, no CAN overrun. 16 of 16 one-line
config mutations turned the run RED (each by a failed check, not a crash). The car config (`ui/examples/st185-car.dummy.json`)
gets its own run in the carsim job.

How it works, in plain words:
- The ST185 starter (`ui/examples/st185-starter.json`, a dummy) is turned into the exact values the app writes
  (`StarterParamsExportTests`, which also fails if the file and the starter ever differ). s5 reads each board's own
  param table, checks it is the same list, writes it with Write All + Burn like the app, reads it back, and restarts
  the boards from their FRAM. Nothing is added on top of the starter any more.
- Loads: steady current, inrush and kind from `tools/presim_parts.py` CAR_LOADS (the same table as the thermal and
  switching checks): motors (fans, pump, wiper) start at 4 x and settle, LED / electronic loads have a short
  capacitor inrush, coils (horn, A/C clutch) rise with L / R. Switchboard 2 A, cluster 1.5 A and LED turn lamps
  0.2 A are ASSUMED. A wiper motor with a park cam drives B IN4.
- A separate logic model of the car, written from the starter's own words (README, the /pdm trigger texts), says
  what every output should do; it is not taken from the firmware.

The day, step by step (all PASS):

| Step | What happens | Checked (measured) |
|---|---|---|
| Write All | starter onto three fresh boards, burn, restart | table = file on all three, CRC, read-back |
| Key on, ECU prime | IN15 on, ECU sends pump on for 2 s | CAN-Lambda on at key-on with no trip (inrush 20 A / 200 ms), switchboard / cluster over CAN <= 140 ms |
| Crank | 6.0 V for 80 ms, 9.6 V for 1.2 s, then 14.2 V | no reset, nothing switches |
| Lights, turn signals, hazard, horn, wipers | as the starter | 25-29 ms; 352 / 352 ms flashing; wiper parks on the cam, intermittent 4.006 s |
| Coolant 80 -> 105 -> 85 C | radiator fan from the CAN value, condenser fan from the ECU byte | on at 92, off at 88; 1 s soft start ramps the duty (0.12 / 0.37 / 0.70 / 1.0) |
| A/C | IN20 (OEM A/C switch) | 15-32 ms |
| Hot day | boards to the thermal model's temperatures (B 94.4 C, A 79.2 C since hwtemp; were 93.4 / 84.6 C) and back | no cut since hwtemp (board A factory 98 / 104 C from its FEA map; was: A1 / A2 cut at 80 C); B runs on |
| ECU frames lost 3 s | ECU silent, pump, radiator and condenser fans on | all three OFF 1004-1006 ms after the last frame (the ECU keeps control), back with the frames |
| Board B unplugged 3 s | B's CAN off | A1 switchboard off at 961 ms, cluster kept by its off-delay, all back |
| Overcurrent | 0.25 Ohm short on the low beams | cut in 4 ms, 4 retries 1102 ms apart, latched, Reset faults: on again |
| Key off | IN15 off, ECU stops 2 s later | switchboard 111 ms, cluster 5.0 s later |
| Auto sleep | no request | CAN TX muted 10.0 s (B) / 10.1 s (A1, A2) after the key off, each board asleep 30.2 s after its last received frame (40.3 s after the key off), none woke another |
| Wake | key on, ECU frames | all three wake on the first frame (1 ms), outputs follow again |

Firmware current readings matched the load model within 0.3 % on every steady load of 2 A or more.

Board power for the thermal job: `firmware/sim/data/s5_board_power.csv` (switch conduction loss per board and mean
current per output, every 0.5 s). Over the 220 s cycle: A1 31 J (mostly the short), A2 under 0.1 J, B 260 J (1.18 W
mean, 3.1 W peak over 0.5 s). RDS(ON) is interpolated between the data-sheet 25 C and 150 C values at the board
temperature + 15 K (ASSUMED). The full 10 ms current trace (model and firmware reading per output) is written to the
run's output folder.

What the first run (drivecycle, 2026-11-23) found, and what configfix did (coordinator defaults + Dan 2026-11-23):

1. CAN-Lambda tripped at key-on (limit 10 A = inrush 10 A / 100 ms; the load starts at 8.1 A x 1.5 for 100 ms):
   starter B OUT5 inrush 20 A / 200 ms (limit stays 10 A = the LAM fuse); the UI keeps inrush = the preset rule
   (Module 2 x limit) when a preset output's limit is edited (`PdmPresets.LimitEdited`).
2. Radiator fan off / condenser fan on at ECU loss, condenser fan on after key off: Dan's rule, every ECU-commanded
   load goes OFF at ECU frame loss (the ECU keeps control and does its own shutdown and after-run; a key off is not a
   fault). Starter condenser fan "off at loss"; the device presets: fans off at loss, and any ECU-commanded output off
   at ECU loss (`PdmPresets.EcuLoss`). The car config file follows the same rule (fans, EPS enable: off at loss).
3. The PDM never slept by itself: auto sleep on all three boards (`ui PdmKeyOff`: stock `device.sleepEnabled` +
   `device.muteCanTxInput`, stock `core/sleep.cpp` CheckEnterSleep; SLEEP_TIMEOUT 30 s in `boards/custompdm_*/port.h`).
4. A/C on a keypad button: the starter now has the OEM A/C switch on IN20 (no keypad).
5. Closed by hwtemp (2026-11-23: board A FEA map, U6 79.2 C, factory 98 / 104 C): hot day board A cut its lamps at the estimated 84.6 C (board A has no FEA sensor map; BACKLOG,
   ADR-2026-11-20-fwsafety c); board B unplugged stops the pump after 1 s and drops A1's switchboard (as designed).
   The low-voltage cutout / load shed is researched in the carsim job (not in the starter).

Not modelled: the PROFET's own current limit / thermal restarts in a short (the firmware side is), real CAN error
frames, STOP mode itself (a wake is modelled as the MCU reset that follows it), load inductance at turn-off.

## 3. Part 2: every check re-run, and every FAIL / WARN

Firmware and UI on `main` 19479b5 (host sim .so built from an LF `git archive`): s0 76 of 76, s1 91 of 91, s3 111 of
111, s4 10 of 10, s5 35 of 35 + 1 XFAIL (configfix re-run on branch fix/drive-cycle-config + main b75c243: s0 76 of 76, s1 91 of 91, s3 111 of 111, s4 10 of 10, s5 34 of 34, 0 XFAIL). Renode bench 39 of 39 (binaries built from main 63053b9, own scratch HOME;
no firmware change between that and bc32eca). UI tests 467 of 467 with the live sim on this branch merged with main
bc32eca (first run before the merge: 458 of 459, the wall-clock test `WriteAllSpeedTests` A1 8.8 s vs 8.5 s while
Renode and s5 ran beside it; 4 of 4 alone). s5 re-run on the merged branch: same result.

Each FAIL / WARN, what it means, and what covers it ("NOT COVERED" = no ADR or accepted disposition found):

| Check | Verdict | What it means (plain words) | Covered by |
|---|---|---|---|
| tolerance: battery sense 9-16 V | PASS x 2 | the battery reading is at most 0.41 V off, most at 16 V (limit 0.5 V; up to 1.17 V before the D1 change of 2027-01-02) | ADR-2027-01-02-overnight-fixes |
| tolerance: digital input, remote ground +1 V | WARN | a switch-to-ground input whose ground is 1 V off sits at the edge of "low" | bench list ("+1 V ground offset"); no ADR |
| tolerance: analog input 4.5 / 4.9 V | WARN x 2 | the 0-5 V input reads 66-142 mV off at the top | bench list; Dan 2026-11-08: analog sensors come in through the ECU |
| power: reverse battery, board B freewheel diodes | FAIL | a reversed battery shorts through D13-D28 | ADR-2026-11-21-reverse-battery (accepted: not protected) |
| power: horn turn-off energy (A1 OUT5) | FAIL | with an assumed 5-30 mH the horn's turn-off energy is over the BTS7008 clamp rating; the starter uses A1 OUT5 for the horn | ADR-2026-11-20-presim-findings (6): bench-measure L |
| power: ISO 7637-2 pulse 3a on an input | WARN | a 0.1 us -220 V pulse puts 216 V across a 0603 resistor | order-readiness "Accept for a first board spin" |
| power: load dump on inputs | WARN | battery-switched inputs push current into +3V3 | accept list (pcb-verification Left 4) |
| power: solenoid turn-off energy (A2 OUT5) | WARN | a big solenoid without a diode may exceed EAR; A2 OUT5 is a spare | bench list (load inductance) |
| switching: motor PWM heat, BTS7004 / BTS70012 | FAIL x 2 | hard-switched motors at 100-400 Hz heat the switch more than DC | ADR-2026-11-20-fwsafety (d): motor presets 22 / 64 / 60 Hz |
| switching: fan PWM vs BYG23M | FAIL x 2 | PWM above about 32 / 50 Hz overloads board B's freewheel diodes | ADR-2026-11-20-fwsafety (d) (fans 22 Hz; s5 runs them at 22 Hz) |
| switching: PWM loss, lamp / motor on BTS7008 and lamps on BTS7004 / BTS70012 | WARN x 4 | at 100 Hz PWM a lamp may draw only 6.8 / 12.5 / 23.8 A before the PWM heat beats DC | configfix: /pdm warns under the output (`PdmPresets.Warnings`: real PWM above the PWM-heat current of its switch) |
| switching: 65 W halogen on board A | WARN | its cold start (69 A) is above the PROFET's self-limit (65 A hot): it restarts itself | configfix: /pdm warns under a halogen-lamp preset output (`PdmPresets.Warnings`: above 61 W on board A) |
| switching: radiator fan inrush | WARN | a hard 5 x start (150 A) is at the BTS70012 limit (146 A hot) | partly: the fan preset soft start (s5 shows the ramp); bench (fan L / inrush) |
| switching: parallel pair B OUT3 + OUT4 | WARN | a pair trips at 52 A, not 62 A | ADR-2026-11-20-fwsafety (d) |
| mcu / fault states: PA15 pull-up on B OUT7, PB10 on A OUT1 and B OUT6 | FAIL (2026-12-24), **PASS since 2026-12-25** (pull-down resistors on the boards) | the output is on for about 3 ms at each power-up / reset (OUT7), and for as long as the chip has no firmware or sits in its bootloader | docs/board-faults-2026-12.md fault 1: resistor to ground, needs a board change |
| load dump, unsuppressed (battery cut off while an old alternator charges) | PASS / WARN (2026-12-24, `tools/verify_load_dump.py`) | up to a 200 A alternator the three input TVS hold the switches at 31 V; the standard's worst corner (101 V, 0.5 Ohm) overheats one TVS by 7 C if one part clamps 1 V lower | thermal curve past 100 ms is extrapolated |
| order files: copper + drill vs the circuit | PASS x 4 (2026-12-24, `tools/verify_gerber_netlist.py`) | no short, no open, no pad without copper or mask opening on boards A, B, the input board and the one-board | - |
| mcu: sleep current | WARN | 3.3 mA (25 C) / 11.2 mA (85 C) for the whole PDM asleep | accept list |
| si: VDDA decoupling 7.1 nH, A and B | WARN x 2 | the new VDDA caps sit 7 mm from pin 13 | ADR-2026-11-20-hwprotect (b) (bench item) |
| dfm: via-in-pad A / B / IN | WARN x 3 | vias inside pads | ADR-2026-11-20-presim-findings (5) / hwprotect (c): ordered filled + capped |
| dfm: thin silk A / B / IN | WARN x 3 | cosmetic | accept list (pcb-verification Left 5) |
| dfm: 3D clash baseline | WARN | the tool compares with old board STEPs (94adcc4) | enclosure re-checked on the current boards (order-readiness section 5, revF); tool baseline stale |
| layout: crystal ground, I2C rise 304-306 ns, U3 +5V cap 69-71 mm (A and B) | WARN x 8 | stock dingoPDM layout items | accept list (pcb-verification Left 5) |
| copper: self-heating A (10.0 K) and B (47.3 K) | FAIL x 2 | at every output at rating with no sink the copper heats past the screen line | ADR-2026-11-22-copper (worst cases, not blockers) + ADR-2026-11-20-boardb-feed (150 A cap) |
| thermal_box: 150 A on B, fans failed (3 splits) | FAIL x 3 | laminate 131.7-133.1 C over 130 C | ADR-2026-11-20-boardb-feed + fwsafety (c): board B cuts at 104 C first (transient PASS) |
| thermal_box: FRAM / MCU at 150 A, fans failed | FAIL x 2 | 121 C local, over the 105 C rating | same: the 104 C cut comes first |
| thermal_box: FRAM / MCU at 150 A, fans on | WARN x 2 | 106 C local vs 105 C | ADR-2026-11-20-fwsafety (c) (binding limit); FRAM: COVERED by hwtemp (CY15B064J-SXE, 125 C) |
| thermal_box: input-board DIP switches at 150 A | WARN x 2 (main bc32eca: WARN 75 C + FAIL 81 C) | lid air 74 C (fans on) / 79 C (failed) vs the Omron A6S 70 C rating (car loads: 69.3 C) | COVERED by hwtemp: solder jumpers JP1-JP16 (laminate 130 C), `docs/parts-audit.md` 17 |
| thermal_box (main bc32eca): UI hot-spot offset | FAIL | the new heat map's largest laminate offset is 20.0 K, the UI constant `PdmThermal.BoardBLaminateOffsetK` is 19.6 K | COVERED by hwtemp: 20.0 K (board A 19.8 K, both hot spot - 21 K) |
| thermal_box (main bc32eca): 150 A fans failed, part ratings | FAIL x 5, WARN x 6 | the new model runs hotter with the fans failed (board B sensor 128-131 C, laminate 139-142 C; 5 V module, crystals, X7R caps 128 C) | as above: board B cuts at its sensor's 104 C first (fwsafety c, boardb-feed); re-check the transient with the new model |
| spice: ISO 7637-2 pulse 1 | WARN x 2 | -29 to -32 V on +12 V | accept list (BACKLOG hwfix) |
| spice: 8 inputs at 14.4 V into +3V3 | WARN | 27 mA pushed into +3V3 | accept list (pcb-verification Left 4) |
| spice: analog 5 V at 125 C | WARN | reads 3 % low | bench list; analog via ECU (Dan 2026-11-08) |
| spice: three 120R on the bus | WARN | a closed PDM termination jumper weakens CAN | Dan 2026-11-08 (termination install-specific) + order-checklist: JP1 open |
| s5: CAN-Lambda inrush | fixed | tripped at key-on | configfix: inrush 20 A / 200 ms, UI inrush rule |
| s5: hot day board A cut | finding | lamps / cluster off at the estimated 84.6 C | COVERED by hwtemp: board A FEA map (U6 79.2 C) and factory 98 / 104 C |
| s5: fans at ECU loss | fixed | radiator off / condenser on at loss | Dan 2026-11-23: every ECU-commanded load off at ECU loss (configfix) |
| s5: condenser fan after key off, no auto sleep | fixed | 30 A fan on with the key off | configfix: off at loss + auto sleep (PdmKeyOff) |
| s5: A/C on the keypad | fixed | no keypad in the car | configfix: A/C on the OEM switch IN20 |

## 5. The full-PDM car config (s5 car, carsim 2026-11-23)

Dan's brief: every load of the car's fuse / relay boxes on the PDM, except what the ECU controls and powers (Dan 07:44:
pump, EPS, fans, heater, A/C, ETB, pedal, boost, injectors, coils stay on their relays). Config `ui/examples/st185-car.dummy.json`
(map `ui/tests/CustomPdm.Tests/St185Car.cs`), wire values `firmware/sim/data/st185-car.params.dummy.tsv`, run
`firmware/sim/s5_car_cycle.py <so dir> [--mutants]`. Sim .so built from an LF `git archive` of origin/main (no firmware
change on the branch). Result (fusesize, 2026-11-25: every output rated for its circuit's st185 fuse, see the car
config doc; stop / back-up lamps, wipers and washer back on their OEM switches; re-run 2026-12-25 with the pop-ups on the factory relay): **31 of 31 PASS, 0 XFAIL**; mutants:
**13 of 13 RED**, each by a failed check (shed level / delay / operator, horn and tail inputs, windows and CSB3 trigger,
pop-up raise relay trigger, flasher time, mute, an unpaired follower, defogger latch, A1 wake mask). UI tests 487 of 487 with
the live sim (first run, 2026-11-23: 32 of 32 with the 20-load map).

| Phase | Checked (measured) |
|---|---|
| Write All + Burn | car config = file on all three boards, read back |
| Parked | every board mutes 10 s after IN5 / IN7 / IN9 are off and sleeps 30 s after the bus went quiet |
| Key on | B wakes on its ignition input, A1 / A2 on bus activity; CAN-Lambda (A1 pair, over CAN), windows, CSB3, cluster on |
| Crank 6 V / 9.6 V | no reset, nothing switches, no shed |
| Lights and pop-up raise | the pop-up raise relay (A1 OUT4, an ordinary output) is on 26 ms after the DRL switch with the key on, stays on with the head lamps, off with the DRL switch; the factory relay runs the pop-up motors, so they are not in this run (ADR-2026-12-25-popups-factory-relay); DRL off with the head lamps; low / high beams on B over CAN 125 ms |
| Turn / hazard | first flash 28-29 ms, 352 / 352 ms (A2 pairs) |
| Horn | B OUT7, its switch on A1 over CAN: 100 ms |
| Defogger | push on, push off (latched input) |
| Night rain, all on | 48.3 A RMS in all (A1 12.2 A, A2 0 A, B 36.1 A): `firmware/sim/data/s5_car_currents.dummy.json` |
| ECU CAN silent 3 s | no PDM output changes, no fault (the PDM reads no ECU frame) |
| Low battery, engine off | defogger off 30.15 s after 11.6 V, still off at 12.4 V, back at 13.9 V; nothing else shed |
| Key off, ECU after-run hold 37 s | CSB3, cluster, DRLs stay on (IN5), no mute, no sleep, 11.5 V sheds nothing, no fault |
| ECU release | every output off, no fault, mute 9.94-10.0 s after IN5 (last frame), asleep 40.2 s |
| Parking lights / hazards, key off | tail switch wakes A1, A1 wakes A2 / B; lamps on; hazards keep it awake; asleep again 40.3 s after |
| Whole cycle | no watchdog / other reset, no CAN overrun, no output fault, current readings within 0.4 % (a pair read on its primary: the sum) |
| Pairs | every follower pin follows its primary: the follower switches 2-3 ms BEFORE its primary, on and off (host sim; for 2-3 ms one channel carries the whole load, e.g. the lamp's cold inrush) |

Finding (for the bench, not a board change): the sim's CAN model needs an acknowledging node for a frame to be seen;
on the car a board in standby wakes on bus activity (MCP2562FD wake-up pattern), so the s5 car run models that wake.

Thermal on the night-rain currents (`--case carfull`; tools/thermal_a.py, thermal_board_b.py, verify_thermal_box.py
--carfull, all on the merged main thermal model; re-run 2026-11-25 for the fusesize map): board A1 (12.2 A, the
CAN-Lambda pair on U8) sink 61.4 / 63.8 C, Tj max 75.3 / 77.6 C (U8), laminate 86.0 / 88.4 C, its MCP9808 70.0 / 72.4 C
(fans on / failed); board B (36.1 A) sink 61.5 / 63.6 C, Tj max 70.5 / 72.5 C, laminate 87.3 / 89.4 C, its own MCP9808
71.8 / 73.8 C (critical 104 C); box 2.9-3.4 W. Every carfull row PASS. verify_thermal_box --carfull in all:
31 PASS / 8 WARN / 4 FAIL / 9 INFO; the 4 FAIL are the known 150 A fans-failed rows (ADR-2026-11-20-boardb-feed,
fwsafety c), none from the car config. (First run, 2026-11-23, 20-load map: A1 10.4 A, B 41.4 A, all PASS.) The car config is far lighter than the old "car" case (118 A on B) because the
ECU's fans and pump are not on the PDM.

## 4. How to run

- s5: `python3 firmware/sim/s5_drive_cycle.py <sim out dir> [--out dir] [--json file]`; `--mutants` runs the 12
  mutations (each in its own process and .so copy, expect 12 of 12 RED); `--proposals` applies the XFAIL fixes
  (expect every XFAIL to XPASS); `--hot-a C` sets board A's hot-day temperature. About 25 s.
- Starter values: `dotnet test ui\tests\CustomPdm.Tests --filter StarterParamsExportTests` checks the file; with
  `CUSTOMPDM_WRITE_STARTER_PARAMS=1` it writes it (after the starter changes).
- s5 car: `python3 firmware/sim/s5_car_cycle.py <sim out dir> [--out dir] [--json file] [--mutants]` (about 3 min).
- Car config values: `$env:CUSTOMPDM_WRITE_CAR_CONFIG='1'; dotnet test ui\tests\CustomPdm.Tests --filter St185CarTests` writes the JSON and the TSV.
- The rest: `AGENTS.md` "Commands" and `automation.yml`.
