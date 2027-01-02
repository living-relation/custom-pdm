# Will the boards work? Every function and its proof (2026-12-24)

Made for Dan's request: "run all simulations and tests on the board and the logic circuits and everything to make sure the
physical board will actually function as it's intended." It covers both designs: the 3 boards (A1, A2, B) and the one-board,
plus the 3 input boards. It adds to `docs/confidence-report.md`; the raw rows are in `docs/simulation-index.md`.

> Added 2027-01-01: both designs were run to failure, `docs/failure-campaign-2027-01.md`. 4 firmware faults fixed; 2 board weak spots fixed on 2027-01-02 (Dan, U2 a).

## The short answer

- **No board has been built, so nothing here is proof that a real board works.** It shows that the design is right as far
  as calculation and simulation can show it.
- The review found **two real faults in both designs** that all the earlier tests had missed (`docs/board-faults-2026-12.md`):
  1. Some outputs switch on by themselves while a control chip restarts. **Fixed on the boards 2026-12-25: a small resistor per output.**
  2. The 3.3 V supply could rise past the chip's limit while a board sleeps. **Fixed in the firmware.**
- Both had been missed for the same reason: the tests took it for granted that every chip pin is low in reset, and that the
  3.3 V supply stays at 3.3 V. Both are now tested.
- Everything else passed, or is a limit that was already known and accepted (listed below).
- The one-board uses the same circuit as the 3 boards: all 503 parts have the same value and every connection matches
  one to one. So each circuit result below counts for both designs. Copper and rule checks were run on each layout separately.

## Every function

"Re-run" = run again on 2026-12-24. "New" = did not exist before this review. "Bench" = only a real board can settle it.

| Function | What was checked | Result | What is left for the bench |
|---|---|---|---|
| 12 V feed | copper heating and voltage drop on the real copper, each layout (re-run) | Pass: 52 mV lost at 60 A on A, 94 mV at 184 A on B, 89 mV at 304 A on the one-board. The quick screen without a heat sink fails on B and the one-board at those currents; the full heat model with the sink is the one that counts (row Heat) | real heat at 40, 80 and 150 A |
| Voltage spikes from the car | standard car pulses (re-run) | Pass; one short negative pulse drives the feed to about -30 V for 2 ms: known, data sheets give no rating | pulse test, if wanted |
| Battery cut off while charging | the large spike of an older alternator (new) | Pass up to a 200 A alternator: the switches see 31 V, limit 35 V. In the standard's very worst case one clamp could overheat | none planned |
| Reversed battery | current paths (re-run) | **Not protected** on board B: accepted 2026-11-21 | never reverse the battery |
| 5 V and 3.3 V supplies | start-up, 6 V while cranking, 24 V jump start (re-run) | Pass | start-up with all capacitors; the maker's module is modelled, not its exact control loop |
| 3.3 V while asleep | switch inputs at 12 V (new) | **Fault 2**, fixed: stays 3.30 V | measure it once |
| Outputs on and off | 24 outputs, each one, in software and on emulated chips (re-run) | Pass | each output with a real load |
| Outputs while a chip resets, is empty or is being loaded | every output pin (new) | **Fault 1** (board B outputs 6 and 7, board A output 1), fixed: all 24 outputs stay off | look at board B output 7 during power-up once |
| Overload and short circuit | trip time, retries, final cut-off, the switch's own limit (re-run) | Pass | a real short on one output |
| Switching off coils | energy in the switch (re-run) | Pass on board B (diodes fitted). A horn or solenoid with no diode on a **board A** output fails with assumed coil values; the car setup has the horns on board B | measure the coils |
| Dimming and motor speed | heat from fast switching (re-run) | Lamps pass with lower limits; motors only at the low speeds the presets use (22 to 64 Hz) | motor heat |
| Current reading | worst-case parts, -40 to 105 C (re-run) | Pass: within about 7 % at full load, 18 % at 1 A | compare with a clamp meter |
| Switch inputs | levels, spikes, 24 inputs traced from plug to pin (re-run) | Pass; a switch ground that is 1 V off is right at the edge | ground offset |
| Analog inputs | accuracy (re-run) | Pass to about 4.5 V, 0.1 V off near 5 V | check near 5 V |
| Battery reading | accuracy (re-run) | Up to 0.41 V off near 16 V (0.55-1.17 V before 2027-01-02) | compare with a multimeter |
| CAN | timing with a full car bus, ends, one board unplugged (re-run) | Pass, 27 % load at worst | real cable; damaged frames are not simulated |
| USB | wiring, loading mode, pull-ups (re-run) | Pass | plug it in |
| Settings memory and temperature sensor | reads, writes, power loss (re-run) | Pass; the bus edge is 5 ns slower than the ideal, as in the original design | none planned |
| Restart, watchdog, brown-out | stuck program, low voltage (re-run) | Pass on emulated chips | real timing of each chip |
| Sleep and wake | outputs off, wake by switch, CAN, USB (re-run, new checks) | Pass in software; the chip's real deep sleep cannot be emulated | sleep current, each wake source |
| Three boards as one | CAN link loss, one board missing, whole drive cycle (re-run) | Pass | the same on the bench |
| Chip pins | every used pin against ST's tables (re-run) | Pass. Two switch types and the memory chip were checked against earlier notes, not a fresh data sheet | none planned |
| Wiring of the made boards | copper and drill files turned back into a circuit and compared with the drawings (new) | Pass on all 4 boards: no shorts, no breaks | the board house's own electrical test |
| Layout rules | the drawing program's rules and the board house's limits (re-run) | Pass: 0 open items on all boards | - |
| Part positions | 372 parts laid over the assembler's own library (re-run) | Pass; the 2 crystals have no entry there and fit either way round | look at the first board |
| Heat | sink, fans, 60 C cabin (design-leftovers thread, 2026-12-24) | Pass with fans on. Fans failed: the car's loads pass; at 150 A the 104 C cut-off has to act first | thermocouples |
| PC tool | all screens against the simulated boards and the new firmware (re-run) | Pass, 487 of 487 tests | a real USB-CAN adapter |
| Fan, box and wiring | not part of this review | The released boxes cannot be closed (enclosure thread, 2026-12-24) | - |

**Pop-up headlights:** the factory relay runs the motors (Dan V1 = a, 2026-12-25), so nothing on the PDM has to stop or brake them. The one output that asks for the raise is an ordinary output, checked in the car simulation.

## Values that are assumed, not known

- Coil values of the horn, solenoids and fans; how evenly two paired outputs share current.
- How the input clamp heats up in pulses longer than 0.1 s (extended from the maker's curve), and how evenly three clamps share.
- What a chip with no firmware draws (about 6 mA, estimate).
- Heat model: air flow, contact pads, 60 C cabin.
- No sign of radio noise or static discharge problems can be shown by these tools; only a lab can.

## First power-up, short list

Full steps with limits: `docs/confidence-report.md` 3.3. Stop at the first failure.

1. No power: check there is no short from 12 V, 5 V and 3.3 V to ground.
2. 12 V from a bench supply set to 250 mA, nothing else connected: 5 V and 3.3 V are right, nothing gets warm.
3. Load the firmware over USB **before any switch wire can carry 12 V**.
4. Restart it a few times with a test lamp on board B output 7: it must stay dark.
5. Check CAN messages and the PC tool readings (battery, temperature).
6. Each output with a small load: only that one turns on, and the current reading agrees with a clamp meter.
7. Overload one output: it cuts, retries, then stays off until reset.
8. Each input, to ground and to 12 V.
9. Sleep with one switch at 12 V: 3.3 V stays under 3.6 V, supply current about 5 mA plus 3 mA for that switch.
10. All boards together, then heat at 40, 80 and 150 A with the fans on.
