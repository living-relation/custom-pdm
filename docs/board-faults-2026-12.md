# Board faults found 2026-12-24 (both designs)

Found while proving the boards by simulation and data-sheet checks. Boards A, B and the one-board use the same circuits,
so each fault was in both designs. No board has been built. **Status 2026-12-26: both fixed** (fault 1 on the boards, Dan's answer to U1,
ADR-2026-12-26-board-change-u1; fault 2 in the firmware). The text below is the finding as it was before the change.
Every number below comes from `tools/verify_fault_states.py` (run it again after a board change).

## Fault 1: outputs that switch on while the control chip is in reset or in its bootloader

| Output | Chip pin | When it is on by itself | Why |
|---|---|---|---|
| Board B OUT7 | PA15 | about 3 ms at every power-up, watchdog reset and wake-up from sleep; for good on a chip with no firmware; the whole time in the bootloader | JTDI pin: the chip has a 30-50 kOhm pull-up on it during and after reset (STM32F446 data sheet DS10693, pin table and Table 56) |
| Board A OUT1 (A1 and A2) | PB10 | in the bootloader, with battery power on | bootloader USART3_TX pull-up (ST AN2606 Rev 71, STM32F446xx table) |
| Board B OUT6 | PB10 | in the bootloader, with battery power on | same |

Numbers: the output switch input sinks only 2 / 10 / 25 uA (min / typ / max) and turns on at 2.0 V at the latest (1.3 V typ;
Infineon PROFET +2 12V data sheets). Through the pull-up and the 4.7 kOhm series resistor it sees **2.85 V typ, 1.93 V
worst, 3.23 V best** (ngspice): on. The 3 ms is the reset pin's 100 nF charging through its 30-50 kOhm pull-up to 1.8 V.

The older check (`tools/verify_mcu.py`) called this harmless because it counted "a few us after reset release" and left out
the time reset itself lasts. The host simulator also assumed every pin is low in reset.

Fix: one 4.7 kOhm resistor to ground on the chip side of each of the three signals: 0.43 V worst case (off is below 0.8 V).
Firmware cannot fix it, because the firmware is not running then. It is a board change: Dan said yes on 2026-12-25 (question U1, a).

In both designs since 2026-12-26 (`tools/pf_pulldown.py`, a late stage of both board builds; first tried on copies 2026-12-24):
the 4.7 kOhm 0805 resistor both boards already use, on the top side. Board A R63 at (6.89, 25.5); board B R82 (OUT6) at
(26.88, 30.55) and R83 (OUT7) at (33.13, 38.24); one-board R1063, R2063, R3082, R3083 at the same spots of each section. Board compare: only
the new parts, one short track each, the ground pour around them and two label texts (R29 on A, R16 on B) change; no hole, terminal,
outline or other part. DRC, ERC and parity 0 / 0 / 0 on A, B and the one-board; `verify_fault_states.py` PASS on all.

![The resistors on both layouts](diagrams/board-fault-1-resistors.png)

## Fault 2: the 3.3 V supply rises above the chip's limit while a board sleeps

Each 12 V switch input feeds about 2.3 mA through its 4.7 kOhm resistor and clamp diode (BAT54S) into +3V3. Awake, the board
uses 40-60 mA, so it does no harm. Asleep it uses about 1 mA and the regulator cannot take current back. ngspice, 14.4 V, 20 uF:

| Inputs held at 12 V | Time to 4.0 V (chip absolute maximum) | After 3 s |
|---|---|---|
| 1, chip at 25 C (typical draw) | 10 ms | 6.4 V |
| 1 or 2, chip at 85 C (maximum draw) | never | 3.3 V |
| 4, chip at 85 C (maximum draw) | 9 ms | 4.3 V |
| 8, any | about 1 ms | over 6 V |

(The model has no breakdown of the chips, so the end voltages only show that nothing on the board stops the rise.)
4.0 V is the STM32F446 absolute maximum (DS10693 Table 13); the memory and the temperature sensor sit on the same supply.
It was listed since 2026-11-20 as a mild warning without numbers. Sleep is off by default; a car setup turns it on.

Fix (done in the firmware, ADR-2026-12-24-sleep-input-hold): it holds every input pin low while asleep, so the input current goes
to ground through the chip pin (about 3 mA, limit 25 mA) and +3V3 stays at 3.30 V. An input that may wake the board stays an
input unless it is already on when the board falls asleep; then it is held low too and checked every 2 s. **Not covered by firmware:** a chip without firmware or held in reset, with several inputs at 12 V.
Rule until then: flash each board on the bench before its inputs are wired to 12 V. A clamp on +3V3 would cover that case too;
it is a board change and goes with fault 1 if it is wanted.

## Same board change: smaller bare ring at screw hole H1 (3-board design only, done 2026-12-26)

Not a fault: a known gap (ADR-2026-12-25-3board-h1-known-gap). The bare ring at H1 of boards A1, A2 and B sat 0.58 mm from the bare
+12 V M6 terminal J1; clean and dry is fine (IEC 60664-1 pollution degree 2), damp dirt (degree 3: 0.8 mm in air, 1.10 mm along the
surface) is not. The one-board already had the 4.6 mm ring (PR 225). Boards A and B have it too now, put in together with the resistors of
fault 1 (`tools/h1_ring.py`, the last change of both board builds; the one-board build uses the same script).

![Ring before and after](diagrams/board-h1-ring.png)

| Gap to bare +12 V at H1, mm | Before | With the 4.6 ring | Better? |
|---|---|---|---|
| Bare ring, top (A1, A2, B) | 0.583 | **1.133** | yes, meets both damp-dirt figures |
| Bare ring, bottom, to the terminal's pads | 1.119 | 1.669 | yes |
| Board B screw head, dia 5.5 | 0.683 | 0.683 | **no**: still under 0.8; needs the one-board's small-head screw (head 4.5: 1.18), an enclosure change |
| A1 / A2 standoff, hex 4.5, a corner pointing at the terminal | 0.835 (0.90 as placed in the rev G model) | same | **no**: over 0.8 in air, under 1.10 along the surface |
| Heat-sink post, dia 6, bottom, to the terminal's pads | 0.969 | 0.969 | **no**: over 0.8, under 1.10 |

So the ring alone moves the closest metal from 0.58 to 0.83 mm on A1 / A2 but only to 0.68 on B. With the small-head screw too, all three
holes are over 0.8 in air; 1.10 along the surface is still missed at the standoff corners and the posts.

**Seating (computed):** the standoff's flats (4.5) lie inside the 4.6 ring; only its six corners reach past it, by 0.3. The screw head and
the heat-sink post reach past the ring by 0.45 and 0.7. They still sit on the full ring: it stands higher than the bare laminate and
mask beside it, and no outer copper lies under them (hole keep-out 3.6 from the centre; nearest track edge 3.2). Contact area and pressure at
0.3 N*m (about 500 N, friction factor 0.2 ASSUMED; hole 3.2, bearing face of the head 5.07 ASSUMED):

| On the ring | Area 5.7 -> 4.6 ring, mm2 | Pressure, MPa |
|---|---|---|
| Standoff | 9.5 -> 8.4 | 53 -> 60 |
| Board B screw head | 12.2 -> 8.6 | 41 -> 58 |
| Heat-sink post, below | 17.5 -> 8.6 | 29 -> 58 |

FR-4 stands about 440 MPa in compression (64,000 psi, BGM FR4 data sheet; direction not stated). The one-board has the same ring. No
torque is written down for these M3 screws on the 3-board drawing.

**Checks on the real boards after the change (rings + resistors, 2026-12-26; same results as on the copies):** DRC / ERC / unconnected / parity 0 on A, B and the one-board; board-house limits and hole check 0;
order files against the schematic: no shorts, no opens on A, B, one-board; fault states PASS; part positions and layout PASS; one-board
rebuilt from the changed boards PASS, its rings come out the same. +12 V drop: A 51.5 mV (same), B 93.8 -> 93.6 mV, one-board 89.4 mV
(same; the known no-heat-sink heat screen still fails on B and the one-board, as before). Board compare: besides the resistors only H1's ring changes;
the inner +12 V planes of B (ground plane of A) grow in to 2.55 mm from the hole centre (was 3.10), so on B they now reach 0.2 under the edge of the screw
head and 0.45 over the edge of the post, with 0.2 mm of FR-4 between. The one-board is already like that.
