# Running both boards to failure (2027-01-01 and -02)

Dan's request: "continue tdd testing and simulation on both pdu board versions. Run exhaustive simulations to failure to find real board
design problems". It covers the 3 boards (A1, A2, B), the one-board and the input boards. No board has been built.
Older checks asked "does it work when all is well?". These ask "what breaks first, and how?". It adds to `docs/board-proof-2026-12.md`.

## Short answer

- **Software: 4 real faults**, each shown by a test first, all **fixed** in the firmware (section 1). The night of 2027-01-02 found
  **112 more** (one of them on the boards: the battery reading), fixed the same way (section 6).
- **Boards: 2 weak spots, the same in both designs, both fixed on 2027-01-02** with a small board change (Dan, U2 a; section 2).
- **No single part, contact or ground fault turns an output on by itself** (2,025 faults tried, one at a time).
- Limits of use are known now (section 3). The one that matters in the garage: **never jump-start from a running 24 V truck** (about 28 V).

## 1. Software faults (found by `firmware/sim/s6_failure.py`, 12 of its 24 checks failed on the old firmware, 24 of 24 pass now)

| What could happen | Cause | Fix |
|---|---|---|
| One misread bit, or a slow 3.3 V supply, at start-up wiped all saved settings | the settings were read once; any error wrote the factory settings over them | up to 4 reads, 20 / 40 / 80 ms apart. A memory that never answers restarts the chip; its content is never overwritten |
| A restart in the middle of a memory read left the board dead until the battery was taken off | the memory chip kept holding the data line (NXP UM10204 3.1.16) | the firmware clocks the line free (up to 9 clocks) at start-up and while running; the temperature reading comes back the same way |
| A current limit of "not a number" was accepted; a short then never tripped | every comparison with it is false | refused |
| A pair partner number from 8 to 255 was accepted and made the firmware write outside its memory | no range check | refused |

Random settings, frames, broken wires and shorts (3 seeds x 400 rounds x 2 boards, with the memory checker on): no crash, no reset.
**Still true:** power lost during a Save in the PC tool loses the settings on the board (8 KB memory, no room for two copies). The PC file has them.
A blank board starts 140 ms later than before, once.

## 2. Weak spots on the boards

Tool: `tools/verify_single_faults.py`. The real schematics as a circuit; every small part open, then shorted, every contact loose, neighbours
touching, ground or 12 V lost.

### Weak spot 1: one loose contact in the input cable can kill a control chip

Contact 10 of the 12-wire cable between a main board and its input board carries 3.3 V (A J6, B J7, one-board J1006 / J2006 / J3007). The
clamp diodes on the input board lean on it. Loose: each switch that gives 12 V puts **14.4 V on its chip pin; the limit is 7.3 V** (3.3 V
supply + 4.0 V, DS10693 Table 13). These pins have no diode of their own to the supply, so nothing else holds the voltage down. Only
about 3 mA can flow through the 4.7 kOhm resistor, so damage is possible, not certain.

**Fixed 2027-01-02 (Dan, U2 a):** one 5.1 V zener diode (D10, PDZ5.1B, a part both boards already use) from 3.3 V to ground on the input board.
Pins then stay under about 5.5 V and the sweep no longer shows the fault on any of the 5 sections. The rebuilt board has 0 rule errors and 0
open connections, the schematic matches, and no other part, hole or plug moved.

### Weak spot 2: a cracked ceramic capacitor shorts the 12 V feed

Ceramic capacitors crack when a board bends or a stud beside them is tightened, and a crack can turn into a short
([TDK](https://product.tdk.com/en/products/solutionguide/mlcc_flex-crack.html)). 44 of them (12 on each A, 20 on B) sit on the unfused 12 V side:

| Where | What a short does |
|---|---|
| Straight from 12 V to ground: A C2 C3 C23 C31 C33 C36; B C2 C3 C24 C28 C32 C36 C47-C50 | over 1,000 A until the main fuse opens; C3 and C2 sit 7 and 8 mm from the M6 feed stud |
| Behind the 1 A diode of the 5 V module: A C55 C56; B C66 C67 | burns the diode; the board goes dead |
| From 12 V to an output chip's ground pin: A C10 C22 C30 C35; B C23 C27 C31 C35 C51-C54 | 4.4 W in a 1/4 W resistor: it cooks and **no fuse opens** |

**Fixed 2027-01-02 (Dan, U2 a):** same size, same value, crack-safe types; only part numbers changed (`tools/cap_safe.py`). All have soft ends that
take up the bending. The 100 nF (TDK CEU4J2X7R1H104KT0Y0S) and the 47 nF (KEMET C0805Y473K5RAC7800) are also two capacitors in series inside one
body, so one crack is not a short. The 4.7 uF (TDK CGA4J1X7R1H475KT0Y0S) has soft ends only; no series type was found in this size. Height: up to
1.5 mm, the same as the 4.7 uF there before; the lowest part of the box above the boards is 8 mm up. The sweep still shorts them, and accepts it only
for these part numbers: any other capacitor on the 12 V side fails the check.
**Left over:** crack-safe means much less likely, not impossible. A solder splash or a wrong part would still short the feed until the main fuse opens.

### Seen and accepted

- Clamp diode off the board (bad solder joint): only its own input pin sees 12 V. Zener on the cable supply does not help there.
- The surge diode D2 shorting: how these parts are meant to fail; the main fuse blows.
- A chip resistor shorting: they fail open, not short.
- One supply part (regulator, its diode, its capacitors) gone: that board's 8 outputs go **off**. Ground lost on one board: the same.
- One board's ground terminal loose with the USB cables to the built-in hub in place (worked out by hand): the board keeps running, its ground current goes
  through its USB cable. 0.2 A normally; with a PWM motor on board B the freewheel diode's current too, 1.5 A on average at most (the diode's own rating).
  A USB-C cable carries 3 A, so nothing burns; nothing on the screen tells of it either. Battery wire or ground wire lost with a coil switched on: inside the
  surge tests (the ISO pulse for exactly this, and the surge diode limits the rest).

## 3. How far past normal before something breaks (`tools/verify_failure_points.py`)

Cabin air 60 C, fans on. Limits: chip 150 C, board material 130 C, control chip air 105 C.

| Pushed up | Made for | Stops at | What goes first |
|---|---|---|---|
| Board A, all outputs together | 60 A | 70 A (fans off 65 A) | board material near output 3 / 4's chip |
| Board B, all outputs together | 150 A | 165 A (fans off 130 A) | control chip gets too warm; the 104 C cut-off acts first |
| One A output alone | 7.5 A | 13.6 to 15.5 A | board material |
| One B output 1-4 alone | 31 A | 44.6 to 46.5 A | board material |
| One B output 5-8 alone | 15 A | 21.1 to 22.5 A | board material |
| Supply, held | 16 V | 28 V | output chips (absolute maximum) |

- **Current limits above the rating:** the PC tool allows them with a warning (Dan, 2026-11-15). The board then overheats at about 1.4 times the rating (B) or
  1.8 times (A) **before** the chip's own heat cut-off acts. Short peaks are fine; hours are not.
- **24 V jump start** stays inside every limit. Tightest: with all ten inputs of one board at 12 V, the 3.3 V supply reaches 4.0 V at 23 V if the
  board draws only 40 mA, at 25.5 V with 45 mA. Turn switches off before a 24 V jump start.
- **A running 24 V truck** (about 28 V) is at the output chips' maximum, and the inputs and the surge diode are past comfortable. Do not.
- **Power coming back in through an output wire:** with the main fuse out and 12 V on an output wire from somewhere else, that one chip feeds
  the whole PDM through a diode nothing can switch off. It stands about 2.8 A for good. Wiring rule: no output wire may also get 12 V from
  another source.
- The one-board has the same circuits, parts and copper per section; its box heat is within 2.3 K (`docs/one-board-plan.md`).

## 4. Assumed, not known

Surge diode cooling 15 K/W; lid air 90 C; clamp and supply draw of a real chip; steady current (no car load does that for hours at the limit). Two
faults at once: section 6. Vibration, water and radio noise are not covered.

## 5. All runs of this campaign

s0 90 of 90, s1 92 of 92, s3 117 of 117, s4 10 of 10, s5 34 of 34 and 31 of 31, s6 24 of 24, emulated-chip bench 39 of 39, PC tool 492 of 492 (one
timing test re-run alone: it was slow while heat models ran beside it). Stock firmware unchanged, byte for byte.

## 6. Second round, night of 2027-01-02

Dan: "Don't stop to prompt me. Use your picks on questions and continue threads working until morning". Every fault below was shown by a
failing test first. No outline, hole, plug or look changed.

### Found and fixed

| What could happen | Cause | Fix | Test |
|---|---|---|---|
| A counter button with "hold to reset" stopped counting for good after the first slow press | the hold time ran from the last count, not from the press (also in the upstream firmware) | timed from the press | `s3` (3 checks), `s7_rollover.py` |
| Below freezing the board temperature on the screen and on CAN stayed at 0.0 C | a negative number put straight into an unsigned field is 0 on the real chip; a PC wraps it, so the simulator hid it | sent and read as a signed number, in the PC tool and the CAN files too | emulated chip at -10 and -25 C, `s0` |
| A number with a decimal factor (12.6 V) read one step low (12.5) on the screen and for the ECU | cut off instead of rounded | rounded, limits held | `s3`, `s0` |
| A blown turn-signal bulb was never reported | the "draws nothing" timer needs 500 ms, a flash lasts 350 ms, and each flash started it again | time adds up over the flashes; the warning stays on between them | `s3` (3 checks) |
| Board B's interrupts could need 1,164 bytes of a 1,024-byte stack: silent memory damage, rare | default stack size of the operating system | 2,048 bytes; the sensor thread got room too | `firmware/tools_custom/stack_check.py` |
| The battery reading could be 0.8 V low at 13.8 V, 1.2 V at 16 V | the small 3.3 V protection diode on that line leaks | the 5.1 V type of the same diode (agent's pick, both designs; order files remade) | `verify_tolerance.py`, limit 0.5 V: now 0.41 V |
| While the PC tool read or wrote all settings, a board went silent for up to 4 s; another board then dropped an output that an input here held on | status messages stopped for the whole transfer | every third round of status still goes out (longest silence 300 ms) | `s1` (2 checks) |
| A keypad that got power after the board, or lost it for a moment, stayed dead | it is silent until it is started, and the start message never left the board | started when it says hello; held buttons are let go | `s3` F11 |
| Wiper wash did nothing with the wiper switch off | the program left the wash at its first step | wash runs to its end | `s3` F8 (5 checks) |
| A true "bit is set" condition showed as off | its value was the bit's weight (4), not 1 | 1 | `s3` F1 |
| A PWM output set to 1-15 Hz was simply fully on | the number does not fit the 16-bit timer | runs at 16 Hz | `s3` F16, emulated chip |
| A shorted PWM output never came back after the repair; a short pulse raised a false "no load" | the reading from before the trip was used again | reading forgotten at each start; no verdict without a reading | `s3` F12 |
| Output pair: one wire off, and one chip could carry the limit of both; with PWM an overload was never cut | only the sum was checked; the second chip was read in its off half | cut when one chip carries over 2/3 of the pair's limit; both pulse in step | `s3` F13 |
| The fault lamp stayed on after the faulty output was switched off in the settings | the value was never cleared | cleared | `s3` |
| PC tool over USB with nothing on CAN: reading all settings stopped after one | each message waited 10 ms for a CAN answer and the queue filled | no wait while nobody answers on CAN | `s6` U1-U4 |
| A dead temperature sensor: at start-up the board restarted for ever with all outputs off; while running the heat cut-off worked on an old number | start-up stopped on it; the last reading was kept for good | starts anyway; after 1 s without a reading the temperature inside the control chip is used (a few degrees warmer, so it acts early) | `s1` S5, `s6` C7, emulated chip |
| The temperature inside the control chip would have been nonsense on a real board | read from channel 16, where the older STM32F4 chips have it; the F446 has it on 18. Both simulators answered on both | channel 18; the simulators now answer only there | `s0`, `tools/verify_mcu.py`, emulated chip |
| One disturbance in the current measurement (ADC overrun) ended it for good: overloads were no longer seen | the driver stops and nothing started it again | seen within 10 ms, started again, one warning in the PC tool; a converter that is really dead keeps the board off | `s6` M1, M2 |
| A PC crash or a full disk while saving the project left half a file, and the old one was gone | the file was written over in place | written beside the old file, then put in its place | `ProjectFileDamageTests` |
| A damaged project file (a block lost, a number gone) opened anyway: later blocks moved up by one, or writing it to the boards ended in an error; "Save" could go over a file that never opened | nothing checked a file after reading it | refused as a whole in plain words, the open project stays | `ProjectFileDamageTests` (8 kinds of damage; 600 random ones tried) |
| One lost character on the USB cable, or a PC that was busy for 10 ms, showed battery 0 V and every output off for a moment | a cut-off line was read as a message of eight zeros | a line that is not whole is dropped, the next one counts | `SlcanDamageTests` (6 kinds of damage) |
| The output test in the PC tool: the cable came out or the PC stopped in the middle, and the output stayed on until power-off | only the PC could end the test | the board ends it itself, after 10 s at most; the page says so when a board has older firmware without this | `s6` T1-T7, `OutputTestTests` |
| Read All failed on all boards when 1 message in 500 got lost on the way | one lost message of about 880 per board started the whole read again, 3 times at most | only the values that are missing are asked for again; "OK" still needs the same check sum on both sides | `LostFramesTests`, `LostFramesLiveTests` |
| Output pair: switching the first output off in the settings left the load on. The second output broke away and ran on its own settings | the pair was only linked while its first output was enabled | a pair stays a pair: both go off | `s8` output pairs |
| Output pair that tripped for good: switching it off and on in the settings did not bring it back (a single output does) | the second output kept the fault and handed it back | the fault goes with the first output | `s8` output pairs |
| PWM switched off in the settings while the output is on: it dropped out for up to 2 ms, 100 times a second | the PWM timer ran on and pulled the output low each period | the timer lets go first | `s8` output pairs |
| CAN output, big-endian number: the message could be one byte too short (its last bits cut off) or too long | the length was worked out as for little-endian | worked out per byte order | `s8` CAN outputs |
| CAN input: a message shorter than the setting expects gave a number made of an earlier message's bytes | the chip leaves the missing bytes as they were; the simulator filled in zeros, so no test saw it | such a message does not count for that input; its time-out goes on | `s8` CAN inputs |
| Bit-mask test on a number above 65,535 looked at the lowest 16 bits only | 16-bit conversion | 32 bits; below 0 no bit is set | `s8` conditions |
| Wiper wash while the wiper was already on: the washer pump never ran | the washer output was only switched by the "wiper off" path | the washer follows the wash in every wiper position | `s3` F8 |
| Wiper switched off in its pause could leave the blade beside the park position | the motor coasts past the park switch; nothing looked again | the park switch is watched after the stop, and the motor goes on until it is parked | `s3` F8 with a motor that coasts |
| The one-wipe button did nothing with a real motor | the program saw "parked" before the blade had moved | it waits until the blade has left park | `s3` F8 |
| A broken park switch ran the wiper motor for ever | no time limit | stops after 10 s | `s3` F8 |
| Wiper block switched off in the settings in mid-wash left the washer running | the output was not cleared | cleared | `s3` F8 |
| Keypad with two dials: the dials never moved anything | the count was read from the wrong place, and never passed on | read as in the maker's manual; counts start again when the keypad restarts | `s3` F11 |
| Keypad with two dials: a brightness message drove the rings of lamps around the dials | that message number means something else on this model | the rings have their own message | `s3` F11 |
| The lamp of a keypad key stayed lit after the key was switched off in the settings | the lamp kept its last colour | goes out (Grayhill too) | `s3` F11 |
| **A setting could lock you out for good**: force-sleep on "always on" (or a reversed switch) put the board to sleep the moment it started, even with the PC plugged in | sleep was tested before anything else | the board stays up 3 s after a start and after the last word from the PC tool, and as long as USB is connected; the PC tool warns about such a setting | `s3` F15, `WarningTests` |
| An input changed in the settings (reversed, switched off, latching to momentary) did nothing until the switch moved | worked out only when the switch changed | worked out at once | `s3`, `s8` |
| A CAN input or keypad key switched off in the settings while on: its output stayed on for good | the last value was kept | 0 | `s3`, `s8` |
| One lost character on the USB cable, towards the board: the line was run as another message and could change another setting | the line length was not checked | only whole lines count | `s9_usb_line.py` |
| Messages with long (29-bit) numbers showed up on the PC as another, short number | the number was cut to 11 bits | shown in full | `s9_usb_line.py` |
| A CAN "please send" message (it has no data) was read with the data of the message before it, and could change a setting | nothing looked at the message kind | ignored | `s9_usb_line.py` |
| Three outputs set as one "pair": nobody watched the current of the second one (20 A through it, never cut) | both followed the first output, only the last was added to its sum | two outputs make a pair; a further one does not follow, and the PC tool says so for every pair the board refuses | `s3` F13, `PdmEngineTests` |
| A CAN message sent on a number that is taken: another board could read its bytes as a command, or two boards sending one number disturb each other. Nothing said so | the PC tool refused this only in its own editor, not for settings made by hand or in a file | the PC tool warns, and its editor refuses a number another board sends | `WarningTests` |
| With a current limit above what the board can measure (the setting goes to 100 A; 12-15 A on boards A, 41-90 A on B) a short was never cut, only the chip protected itself | the "top of the range" rule was only looked at once the current was over the limit | a reading at the top of its range is over any limit, in a pair too | `s3` F12 |
| A base ID near the top of the range (above 0x7D8) cut a board off for good: its command number did not exist, and its status went out as the most urgent messages on the bus | the setting was only checked for itself, not for the block of numbers that follows it | refused by the board | `s6` P3 |
| "Mute CAN" set to "always on" cut the PC tool off for good, with a USB cable too | a board without status messages counts as switched off, so the tool sends it nothing | the status goes on while a USB cable is in, and for 3 s after a word from the tool; the PC tool warns | `s3` F15, `WarningTests` |
| Output pair with PWM left on in the second output's own settings: its current was never read, so an overload through it was not cut | its own PWM setting decided when to read, but in a pair only the first one's counts | the first one's setting decides | `s3` F13, `s10` |
| Overload on a PWM output never seen, at some frequencies (board B: 100 Hz at 16 %, 200 and 250 Hz at 25 %): current can only be read inside the pulse | the main loop (2.0 ms) and the PWM run from one crystal and can stay in step, so every reading falls in the pause | while an output runs PWM each round waits 0 to 0.9 ms longer, at random | `s10` R5 |
| Soft start: a first pulse at full length | The ramp ran on while the output was off, so up to one switch-on in four began with one full pulse: just what soft start is there to prevent | No ramp while the output is off | s10_rules R6 |
| Soft start: a new duty or a dimmer was not followed | After the ramp a fixed duty changed in the settings did nothing until the next switch-on; a dimmer turned up from 1 % during a 0.4 s ramp needed 30 s to get to 80 % | The ramp goes to the duty asked for now, and after it every change is followed | s10_rules R6, and its random settings changed while everything runs |
| An overload or a dead short on a flashing output was never cut, when the flashes are shorter than the inrush window + the trip time (strobe 80 ms with the factory 100 + 50 ms; turn signal 350 ms with a 400 ms trip time) | Every flash started both times again | The time over the limit also adds up from flash to flash; three times what one switch-on may have = cut. A good lamp or motor with its inrush is never cut by it | s3 F12 |
| One output that tripped for good kept the board awake with the car parked: auto sleep never came, until the battery is flat | A tripped output counted as an output that is on | It counts as off; the wake-up gives it its next try | s3 F15 |
| A board with a wake-up switch to ground (10k pull-up on the input board) woke up the moment it fell asleep, each time: the car battery runs down | Falling asleep empties the input's small capacitor for a test; it fills again 0.13 ms later, and that edge counted as the switch. The simulator did not show it | 2 ms wait before the edges count; the simulator now has that edge | s0 wake input checks |
| A wake-up switch turned on in the 0.12 s in which the board falls asleep was missed: dark car with the key on | Edges only count once it sleeps | It compares the switches with 0.12 s before, and starts again when one changed | s0 wake input checks |
| A value the board does not take (an inrush limit of 150 A, say) was accepted on the screen; then writing all settings failed with only a line in the log | The PC tool did not know the boards' limits for a setting | It has the boards' own table now, and names the setting, its value and what the board takes before anything is written | PdmEngineTests, s0 |
| Auto sleep with the CAN filter on: the board fell asleep while the others talked, and their next message started it again, every 30 s with the key on | The filter hides messages meant for others, so the bus looked quiet | With auto sleep on the board hears everything | s3 F15 |
| A rule such as NOT IN9 where IN9 is on another board: the output came on by itself when that board was lost, and at every start until its first message | A lost switch reads as off, and the NOT was applied after that | The NOT is now part of reading the message, so a lost board counts as not met, with NOT too. A rule saved earlier is named on the PDM page | RandomPdmLiveSimTests (each board lost, and missing at power-up), PdmTriggersTests |
| Removing a counter (or another value) on the PDM page also took away the CAN input of an output's rule that reads the same switch of another board: that output never came on again | A value borrowed the CAN input of a rule or a link, and freed it with itself | A value borrows only from other values, and a CAN input is freed with its last reader | RandomEditsTests |
| A second wiper set up on a board: the outputs of the first one ran with the new one's switches | A board has one wiper, and the page did not look whether it was in use | The page asks first, and then the old outputs are let go | RandomEditsTests |
| A link that follows a condition, where the condition belonged to another output's rule or a level: removed with that rule, and the link's condition did nothing any more | The list offered the inside parts of other rules | The list offers inputs, the conditions set by hand, and levels as themselves | RandomEditsTests |
| An output that follows one signal (another output's fault, a keypad key) read back as set by hand; its flasher or timer was left behind, filling the board | The page knew single switches, but not single signals, on the way back | Read back as it was made, and freed with the output | RandomEditsTests |
| A level on one board vanished from the page when an output on another board was changed | The page compared variable numbers of different boards | Each board is compared with its own | RandomEditsTests |
| A keypad key that blinks and then turns to another colour (its output tripped): the blinking went on, mixed into the new colour | Only the colour was replaced, not the blinking | A colour that takes the place of another is plain, unless it blinks itself | s3 F14 (keys); all Blink key counts and LED places checked too |
| A PWM input set to inverted: 5 % read as 5 %, but 0 % as 100 % | Inverted was used for a steady wire, not for a running signal | Inverted both ways: 5 % reads 95 % | s3 F14 (signal stops, comes back, slow, inverted) |
| A project file opened and written to the boards: every keypad key and dial was wiped (switched off, no colour, no signal), on all three boards | The page showed the file's keys, and sent those of an empty keypad | What is sent are the file's keys | RandomSettingsFileTests: all 7,950 settings at random values, through a file and over the bus |
| On a PC set to decimal commas (most of Europe) a CAN file's 0.1 was read as 1: every value from it ten times too high | The number was read by the PC's own language | Read the same on every PC | DbcExportTests; the whole PC tool suite once in German |
| On a slow or busy PC the PDM page fell further and further behind: a click was answered later and later | The page asked for a new drawing ten times a second, also while the last one was not finished | A refresh that comes while one is being drawn is skipped | RandomClicksTests (busy for 1.5 s) |
| The page of a single board in the PC tool died as soon as it was opened ("An unhandled error has occurred") | A note for programmers inside a button's settings went to the browser as a setting with an impossible name. The tests without a browser did not notice | The note is out of the button | RazorTagTests; ui/tests/browser_clicks.js opens every page in a real browser |
| In a garage without internet the PC tool stays white until the PC gives up fetching a font | The page waited for a font from the internet (so does the original tool) | The font loads beside the page. With a font that fails after 9 s: first picture after 9.2 s before, 0.1 s now | RazorTagTests |
| Two windows that loaded the car setup at the same moment gave six boards, two of each ID: nothing was sent to any of them | Both cleared the list first, then both added three | One after the other | St185CarTests |
| The boards could stand in any order in the menu (A2, B, A1) | The list has no order of its own | Sorted by CAN ID: A1, A2, B | St185CarTests |
| With the key off, the page told the person to check power, wiring and bit rate while nothing was wrong, and Burn stayed off | 10 s after the key goes off the boards stop sending by design (auto sleep); the page knew only "offline" | With auto sleep set, the line first says: turn the key on. In the browser the boards were back 2 s after the key and Burn worked | `QuietBoardsWithAutoSleepAskForTheKeyFirst`, seen in a real browser |
| Save As wrote over another saved project without a warning | The warning looked at the name one letter ago (Quick Save), or only after a press on Validate (Custom Path), or never (Browse) | The warning looks at the very file that Save writes, on every tab | `AFileThatIsThereIsSaidBeforeItIsWrittenOver`, 5 cases |
| Save As put the project in another file than the screen showed | A path typed on one tab won over the tab on the screen | The tab on the screen counts | `TheTabOnTheScreenCounts` |
| After "No devices found in ..." the Save button wrote the project over that file | The file became the open project although nothing was taken from it | Only a file that gives boards becomes the open project | `AFileWithoutDevicesDoesNotBecomeTheProjectFile` |
| Work folder on a USB stick that is out: first page and Open window dead | The missing folder was made again without a guard | The list is empty and the tool goes on; a folder that cannot be made is refused in the settings | `AWorkFolderThatIsGoneStopsNothing`, `AFolderThatCannotBeMadeIsRefused` |
| A new work folder did not count until the page was loaded again | The settings window gave back "true", the toolbar waits for the folder | It gives back the full folder path | `ANewWorkFolderCountsAtOnce`, `AFolderNameAloneBecomesAFullPath` |
| Linux: every page dead at start when the last used adapter had no port to offer | The code asked if there was an adapter, then took the first port | It asks for a port | `ThePageOpensWithoutTheAdapterUsedLast`, 3 cases |
| When the PC tool itself stops, a white box without words came over the page | The box took the white letters of the dark page | Dark letters: "Rejoin failed... trying again" | `TheLostConnectionBoxCanBeRead`, seen in a real browser |
| Recording CAN to a file with the disk full or the stick out: every board looked offline | Each received message died on the write before it reached the page | The recording stops by itself and the page says why; messages go on | `ARecordingThatCannotBeWrittenDoesNotStopTheMessages`, `ARecordingFolderThatCannotBeMadeIsSaid` |
| The same for the log file of the tool: any part that wrote a log line failed with it; from a folder that may not be written the tool did not start | No guard around the file | The log file stops and says so, the tool goes on | `AMessageLogThatCannotBeWrittenStopsNothing` |
| A recording had lines that ran through each other | The send and the receive thread wrote at the same time | One at a time | `EveryMessageComesBackFromARecording`, 2,000 messages from 4 threads |
| A recording made on a PC that writes the time as 12.34.56 could not be played | The time was written in the style of the PC and read in the English one | Always written the same way | `EveryMessageComesBackFromARecording` (Finnish PC) |
| In the CAN list the oldest message of each number kept changing | The list and the totals shared one record | Each has its own | `TheListKeepsWhatEachMessageSaid` |
| A very short recording played in a loop ended the whole program | The player called itself after each round, without a pause, until the memory for calls was full | A plain loop with a short pause | `AShortRecordingInALoopDoesNotKillTheProgram` |
| A damaged recording was played up to the bad line without a word; a line with 200 data bytes was taken | Only the log file knew | The page says the line number; more than 8 bytes is a bad line | `ABadLineIsSaidWithItsNumber`, 3 cases |
| Values from a CAN description file landed on the wrong message | A long (29-bit) message number did not fit, and its values went to the message before it. Files made with Vector tools have such a block as a rule | Such a message is left out | `ALongMessageNumberDoesNotLandOnTheMessageBefore` |
| One impossible value in such a file, or a message shorter than it says, and the other values of that message stayed still | Reading it failed at each message | An impossible value is left out; missing bytes read as 0; a signed 64-bit value keeps its sign | `AValueThatCannotBeInTheMessageIsLeftOut`, `AShortMessageStillGivesItsOtherValues`, `ASigned64BitValueKeepsItsSign` |
| Emptying the path box in Open or Save As, to type another path, killed the page | The button "one folder up" asked for the folder above nothing | No path: the button is off | `AnEmptyOrWrongPathInTheBoxIsNoCrash`, found by `browser_clicks.js` |
| PC tool: a device's plot stood still after one minute of recording | the page counted the points it had drawn; the store holds one minute and then stays at the same count | the page asks for the points after the last one it drew, and keeps one minute on screen | `PlotAndSignalTests.ThePlotGoesOnWhenItsMemoryIsFull` |
| PC tool: adding or removing a line while a plot records could end the whole program | the recorder walked the list of lines while the page changed it | the list is replaced, never changed | `PlotAndSignalTests.LinesMayComeAndGoWhileItRecords` |
| PC tool: after removing a plot line and adding another, lines could show each other's values | the new line took the free place in the middle of the list, the chart put it last | a new line always comes last | `PlotAndSignalTests.ANewLineComesLastAlsoAfterOneWasTakenAway` |
| PC tool: adding the same signal to a plot twice shifted the values of the lines after it | the page drew a second line, the recorder kept one | a signal is added once | `PlotAndSignalTests.TheSameSignalIsDrawnOnce` |
| PC tool: a deleted device went on being recorded, and after File > New the old project's signals stayed in the plot | the recorder was not stopped, and clearing the list told nobody | deleting or clearing stops the recording and removes the signals | `PlotAndSignalTests.TheOldProjectIsGoneFromThePlotsAfterNew`, `ARemovedDeviceIsNoLongerRecorded` |
| PC tool: two signals with the same name ("Counter" in two messages) could not both be plotted | signals were told apart by name only | the second one carries its message number in its name | `PlotAndSignalTests.TwoSignalsWithOneNameCanBothBePlotted` |
| PC tool: adding a second CAN signal by hand changed the first one into it | the form kept writing into the signal it had just added | the form starts a new signal after each one | `PlotAndSignalTests.ASecondSignalMadeByHandLeavesTheFirstAlone` |
| PC tool: a typing mistake in an ID box set the ID to 0 | the text could not be read and 0 was used | the ID stays as it was; a new device is not made | `PlotAndSignalTests.ATypingMistakeKeepsTheId` |
| PC tool: an adapter without its driver (PCAN) was shown as connected; one that failed to start kept its port, so the next try said "access denied" | a connect that went wrong did not close the adapter again | every failed connect closes the adapter | `AdapterFaultTests.WithoutThePcanDriverTheToolSaysNotConnected`, `AnAdapterThatDoesNotStartIsClosedAgain` |
| PC tool: two connects at once (two windows, or Connect while the tool connects by itself), or Disconnect during a slow connect, left a second adapter open that nobody could close | the second connect started the first one's adapter | one connect at a time; Disconnect is looked at after each step | `AdapterFaultTests.TwoConnectsAtOnceLeaveOneAdapterOpen`, `DisconnectDuringASlowConnectLeavesNothingOpen` |
| PC tool: unplugging the adapter said "Unknown" was disconnected, and during an output test it said so many times | the name was read after the adapter was gone; the failing stop message reported the unplug again | said once, with the adapter's name | `AdapterFaultTests.UnpluggedDuringAnOutputTestIsSaidOnceWithItsName` |
| PC tool, PCAN adapter: a 29-bit message, a remote request or a bus error note could be read as a PDM message | the type of the message was not looked at | only 11-bit data counts, as with the other adapters | `AdapterFaultTests.OnlyElevenBitDataCountsOnPcan` |
| PC tool: a simulated keypad's dials did nothing on any board | sent without the keypad's own number in the message number | the number is added | `KeypadDeviceTests.ASimulatedDialIsSentUnderTheKeypadsOwnNumber` |
| PC tool: a CAN input made from a key of a Grayhill keypad never heard it | the keys were offered under message 0 instead of 0x180 plus the keypad's number | the real message | `KeypadDeviceTests.TheKeysOfAGrayhillKeypadAreOfferedUnderTheirRealMessage` |
| PC tool: a keypad's 2.5 V analog input was shown as 250 V, and every even backlight value as dark | the 0.01 V step was left out; one bit of the brightness was read | read as the board sends it | `KeypadDeviceTests.AnAnalogInputOfAKeypadIsShownInVolts`, `BrightnessIsShownAsTheBoardSendsIt` |
| PC tool: with the 6-key PKP-1600 the board listened to 2 keys only | the wrong model number was written to the board | the 6-key model; all 16 models checked | `KeypadDeviceTests.TheBoardGetsAsManyKeysAndDialsAsTheKeypadHas` |
| PC tool: changing the maker after picking a keypad model made a keypad without keys | the old model stayed in the form | the model is emptied, and a model of another maker is refused | `KeypadDeviceTests.AModelOfAnotherMakerIsRefused` |
| A wake-up switch that had 12 V on its wire when the board fell asleep was ignored for the whole sleep, also after it was let go and used again (input with a pull-up) | Every 2 s the sleeping board looks whether the 12 V is gone; it waited so long that its own pull-up looked like the battery, so the input stayed switched off | Looks sooner, and lets the pull-up settle before it listens for the switch | `s10_rules.py` (let go after 12 V, A1 and B) |
| Play app: one garbled line on the simulator link took the simulated boards away; the app stayed open with "Adapter: Disconnected" | The simulator bridge ended on a line it could not read | A garbled line is skipped; after any other fault the app can connect again | `ui/tests/bridge_check.py` |
| Play app: after the PC had slept, the simulated boards played back all the missed time at once (20 s of sleep: 5,060 messages in 3 s) | The bridge caught up with the wall clock, however far behind | More than 1 s behind: it goes on from there | `ui/tests/bridge_check.py` |
| Play app: a second simulator started from the same folder crashed the first one; the app stayed open with "Adapter: Disconnected" and nothing said why | Each start wrote its copies of the simulated firmware over the ones in use; the bridge's messages went to a window nobody sees | Copies are put in place as new files; the bridge keeps a log with the reason it ended | `ui/tests/bridge_check.py` |

The simulator build also had a fault of its own: when one file did not compile it used the old one without a word. It stops now. Two of the test programs (`s0`, `s1`) ended
with "all well" for a script that called them, whatever had failed; the printed counts were right. They now end with an error.

### Tried, and held

| Run | Result |
|---|---|
| The board clock running over its end (49.7 days awake), 0.7 to 8 s after power-up, through the whole feature, system, car-day, failure, logic-block and random-rule suites | 46 of 46 runs pass |
| Everything on at once on the emulated chip: every function block, 8 outputs at 400 Hz, 1,000 CAN frames a second in, 800 out | processor 37 % busy, control loop 3.1 ms (2.5 ms idle) |
| Dead short on one output, 72 cases of battery, feed wire and short place (`tools/verify_supply_dip.py`) | 70 pass; +12 V peak 31 V. With a cold weak battery on a thin feed a short on a 31 A output restarts all boards: outputs off, and again while the switch stays on |
| The PC cable pulled in the middle of writing all settings | the old settings stay, the load never blinks, the next write works |
| Two faults at once: a hidden first fault (nothing on the screen tells of it) plus any second one, 140,329 pairs on boards A and B, 4 cases each (`verify_single_faults.py --pairs`) | no output turns on by itself, nothing burns. 123 pairs put a chip pin over its limit: 117 on a board without power, by 1 V at 2 mA or less; 6 need a protection diode missing (D1, D9, D10) and a second fault on the same line |
| Messages lost between PC and boards, both ways, real firmware | 0.2 and 1 %: read, write and save all end right. 3 %: reading still works, writing may stop with "failed". Never "OK" with a setting that differs |
| Every logic block (conditions, timers, flashers, counters, switches, pairs, PWM, CAN inputs and outputs) against a second version written from the description, random settings and random inputs (`s8_blocks.py`) | 42 of 42 after the fixes above |
| Random settings on all outputs, pairs and PWM, random switches, shorts and heat, every pin edge held against plain safety rules (`s10_rules.py`): off means off, over the limit means cut, healthy means on | holds after the three fixes it led to |
| All checks at the end of this night | s0 97, s1 94, s3 181, s4 10, s5 34 + 31, s6 76, s8 42, s9 5, s10 24, emulated chip 41, PC tool 623: all pass. Memory checker clean, stacks fit, original firmware unchanged byte for byte |
| Random rules for every output made with the PDM page's own code and changed again, written to three simulated boards, 25 random switch positions each (`RandomPdmLiveSimTests`, 33 sets) | every output does what its rule says, whichever board the switch is on; a second PC reads the same rules |
| Every status message read with the published CAN file and compared with the board's own numbers; the two lamps on the board; one block alone | no fault |
| The board software broken on purpose: 432 single small changes in 12 files, all simulator suites run on each | 261 noticed. The rest were looked at one by one: the real gaps (keypad models, filter with all inputs, inverted PWM input) got a test, and two of those found a fault; the others change nothing that can be seen (limits nothing can reach, an output switched off twice, one step later) |
| The PDM page used at random (rules, links, functions, values made, changed and removed in any order; 22 sets of 300 steps), and random clicks with nonsense typed in on the real page (2,700 clicks) | holds after the fixes above: no crash, no number a board cannot hold, nothing left behind |
| The PC tool in a real browser with the three simulated boards connected: all 10 pages and their tabs, then 1,666 random steps in two windows at once, and 649 more on the last version (`ui/tests/browser_clicks.js`) | no error, after the fix of the single-board page |
| The one-board's small-signal circuit next to boards A, A and B (181, 181 and 247 parts) | the same part for part, so the two-fault result above holds for it too |
