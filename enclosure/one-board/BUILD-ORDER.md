# Build order of the one-board enclosure

Made by `python enclosure/v2c/src/storyboard_v2c.py <run>/F1/meta.json`: change the steps there, never here. `order_check_v2c.py` moves
every part in along its path with everything earlier in place; the drawing's step sheets come from the same list.

| Step | Fits | How |
|---|---|---|
| 1 | Gap pads, tie mounts | Gap pads centered on the raised blocks within 0.4, tackier side down, clear of the posts; edges hang over on purpose, do not trim or fold (see the drawing notes). Tie mounts on M3 x 6 button screws |
| 2 | Cord grip, fans | Cord grip into the plate, fans on the fan wall with M3 x 16, then the fan leads up through the sleeve and the grip |
| 3 | Wires into the main board (on the bench) | Solder the X1, X2, CAN and fan wires into the plated holes before the board goes in: the back cannot be reached later. The threaded power terminals are already in the board |
| 4 | Main board on the gap pads | Board screws M3 x 8 into the heat sink posts, max 0.3 N·m. The one with the small head (4.5) goes beside the +12 V terminal of board section B, nowhere else |
| 5 | USB hub and its three cables | Cables U2 to U4 are soldered to the hub on the bench; hub on its spacers with M2.5 x 12, then plug the cables into the board |
| 6 | Lugs and wires on terminals T5 to T8 | Before the copper bars: the bars cover two of the screws. M4 x 6, not longer (heat sink below): lubricate, max 1.2 N·m, no impact driver |
| 7 | Standoffs | Shrink the sleeves on the 25 mm standoffs first: flush with the stud end, top 6 bare. Standoffs through the board into the heat sink posts, turn by the hex, max 0.3 N·m |
| 8 | Ribbon cables into the main board | Before the copper bars: one bar covers half of one plug. One cable per board section, lower plug now; the top ends hang free until step 15 |
| 9 | OUT1-4 risers | Before the copper bars: the bars cover the ends of the carrier that holds the risers. M4 x 8 into terminals T1 to T4: lubricate, max 1.2 N·m, no impact driver |
| 10 | Carrier | Over the four risers, M3 x 6 into the short standoffs |
| 11 | M6 studs and copper bars | Studs 9.0 into the BATT+ and GND terminals, 11.0 proud; then the two bars over them, down onto the terminals |
| 12 | Copper posts and M6 screws | Tighten the posts now, by the 13 mm hex: no tool reaches them once the lid is on. M6 x 14: lubricate, max 3.9 N·m, no impact driver |
| 13 | Input deck | M3 x 8 into the tall standoffs. Pass the ribbon cables up through the deck |
| 14 | Three input boards | M3 x 8 into the deck |
| 15 | Input board plugs, fan splices | Micro-fit plugs in from the connector side, ribbon plugs in from the other side, then splice the fan leads |
| 16 | Thread inserts into the lid (on the bench) | Twelve M4 inserts pressed in hot from below |
| 17 | X1, X2 and the USB socket into the lid (on the bench) | X1 and X2 from inside, flange against the wall, lock washers and panel nuts outside. USB socket from outside, its nut inside |
| 18 | Contacts into X1 and X2, USB cable U1 | Hold the lid 45 to 50 mm above its place: the wires reach, no farther. All contacts in from inside, plug in cable U1 |
| 19 | Lid | Lower it 1.4 mm towards the fan side until 15 mm up, then straight down. Twelve M4 x 12 from below, before the feet: the feet cover the corner screws |
| 20 | Feet | M3 x 12 from below |
| 21 | OUT1-4 lugs and wires, through the lid | Lugs crimped on the wires on the bench. Lower two lugs and screws first: the upper ones cover them. M4 x 8 into the risers: lubricate, max 1.2 N·m, no impact driver |
| 22 | In the car | Battery and ground cable lugs on the copper posts with M6 x 10, mating plugs into X1 and X2 |
