# Board faults found 2026-12-24 (both designs)

Found while proving the boards by simulation and data-sheet checks. Boards A, B and the one-board use the same circuits,
so each fault is in both designs. No board has been built. Status is kept here until the boards are changed.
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
Firmware cannot fix it, because the firmware is not running then. This is a board change: Dan decides (question U1).

Worked out and tried on copies of both designs (2026-12-24, `tools/pf_pulldown.py`, not in the board builds until Dan says yes):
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
