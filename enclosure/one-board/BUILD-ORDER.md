# Build order of the one-board enclosure

Made by `python enclosure/v2c/src/storyboard_v2c.py <run>/F1/meta.json`: change the steps there, never here. `order_check_v2c.py` moves
every part in along its path with everything earlier in place; the drawing's step sheets come from the same list.

| Step | Fits | How |
|---|---|---|
| 1 | Gap pads, tie mounts | Gap pads centered on the raised blocks within 0.4, tackier side down, clear of the heat sink bosses; edges hang over on purpose, do not trim or fold (see the drawing notes). Tie mounts on M3 x 6 button screws |
| 2 | Cord grip, fans | Cord grip into the plate, fans on the fan wall with M3 x 16, then the fan leads up through the sleeve and the grip |
| 3 | X1 wires into the main board (on the bench) | W001 to W015, the 7.5 A outputs. Solder these and the wires of the next two steps in now: the back cannot be reached once the board is in. The threaded power terminals are already in the board |
| 4 | X2 input wires into the main board (on the bench) | W020 to W025, two inputs per board section |
| 5 | CAN and fan supply wires into the main board (on the bench) | CAN pairs W051 to W058 with their two splices, fan supply W059 |
| 6 | Main board on the gap pads | Board screws M3 x 8 into the heat sink bosses, max 0.3 N·m. The one with the small head (4.5) goes beside the +12 V terminal of board section B, nowhere else |
| 7 | USB hub and its three cables | Cables U2 to U4 (P/N TBD) are soldered to the hub on the bench; hub on its spacers with M2.5 x 12, then plug the cables into the board |
| 8 | Lugs and wires on terminals T5 to T8 | Before the copper bars: the bars cover two of the screws. M4 x 6, not longer (heat sink below): lubricate, max 1.2 N·m, no impact driver |
| 9 | Standoffs | Male-female standoffs, one piece each: the stud goes through the board into the heat sink boss. Shrink the sleeves on the six 25 mm ones first, flush with the stud end, top 6 bare. Turn by the hex, max 0.3 N·m |
| 10 | Ribbon cables into the main board | Before the copper bars: one bar covers half of one plug. One cable per board section, lower plug now; the top ends hang free until step 18 |
| 11 | OUT1-4 risers | Before the copper bars: the bars cover the ends of the carrier that holds the risers. M4 x 8 into terminals T1 to T4: lubricate, max 1.2 N·m, no impact driver |
| 12 | Carrier | Over the four risers, M3 x 6 into the short standoffs |
| 13 | M6 studs and copper bars | Studs 9.0 into the BATT+ and GND terminals, 11.0 proud; then the two bars over them, down onto the terminals |
| 14 | Copper terminal posts and M6 screws | Tighten the copper terminal posts now, by the 13 mm hex: no tool reaches them once the lid is on. M6 x 14: lubricate, max 3.9 N·m, no impact driver |
| 15 | Thread inserts into the input deck (on the bench) | Six M3 inserts pressed in hot from above, flush with the top of the round bosses |
| 16 | Input deck | M3 x 8 into the six tall standoffs. The ribbon cables pass outside its edges, not through the windows |
| 17 | Three input boards | M3 x 8 into the thread inserts of the deck |
| 18 | Plugs of the left input board | W040 to W050: micro-fit plug in from the connector side, ribbon plug in from the other side |
| 19 | Plugs of the middle input board | W026 to W032: micro-fit plug in from the connector side, ribbon plug in from the other side |
| 20 | Plugs of the right input board, fan splices | W033 to W039, W060: micro-fit plug in from the connector side, ribbon plug in from the other side. Then splice the fan leads |
| 21 | Thread inserts into the lid (on the bench) | Twelve M4 inserts pressed in hot from below |
| 22 | X1, X2 and the USB socket into the lid (on the bench) | X1 and X2 from inside, flange against the wall, lock washers and panel nuts outside. USB socket from outside, its nut inside |
| 23 | Contacts into X1 and X2, USB cable U1 | Hold the lid 45 to 50 mm above its place: the wires reach, no farther. All contacts in from inside, plug in cable U1 (P/N TBD) |
| 24 | Lid | Hold it 1.4 mm towards the fan side until 15 mm up, slide it back, then straight down. Twelve M4 x 12 from below, before the feet: the feet cover the corner screws |
| 25 | Feet | M3 x 12 from below |
| 26 | OUT1-4 lugs and wires, through the lid | Lugs crimped on the wires on the bench. Lower two lugs and screws first: the upper ones cover them. M4 x 8 into the risers: lubricate, max 1.2 N·m, no impact driver |
| 27 | In the car | Battery and ground cable lugs on the copper terminal posts with M6 x 10, mating plugs into X1 and X2 |
