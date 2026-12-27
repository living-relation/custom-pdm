"""The build order of the enclosure, as data: which pieces each step fits and the line each one goes in along. Two readers:
  - order_check_v2c.py moves every piece along its line past everything fitted before it (fails on a hit), and proves tool access;
  - the assembly drawing (step_views.py) draws the same steps, so the drawing cannot show an order the check did not pass.
The table in enclosure/v2c/BUILD-ORDER.md is printed from here (storyboard_v2c.py --table). Lengths in mm, model axes: z up from the heat
sink, y - towards the connector wall, x to the fan side.

A step: key, title, text, and fit = [(selector, vec, line)]: selector(Piece) -> bool, vec = how far it is lifted off in the view, line = 'axis'
draws the dotted line along the way in. path (optional 4th entry) = the way in for the check, far to near, when it is not simply vec.
Most lifts are just short enough for the view to fit its sheet at 1:1 (DRAWING-RULES 44a: standard scales only, the next one down is 1:1.5); their
path keeps the longer way in for the check.
base = the part the build starts from. again = pieces fitted earlier that move in this step as one group (the board with its wires, the
lid with its connectors); a path of [] means the group is held where it is drawn.
fine = True: many wires side by side, drawn in medium lines so they stay readable. balloon = selector: a moved group part that gets its number.
allow = [(part, other, mm3, why)]: an overlap on the way in that is meant.
Steps number themselves in the order they stand here; a text names another step as {step:<key>}. Work with many
wires is split by what the wires go to, so each wire can be followed. The drawing shows these steps in groups: views(), at the end.
Wires (WIRES) are flexible: a rigid part may meet one on its way in only where the step says who holds it aside (hold=True)."""
import re

W = lambda a, b: {f"W{i:03d}" for i in range(a, b + 1)}
BOARD_WIRES = W(1, 15) | W(20, 25) | W(51, 59)          # soldered into the board's plated holes
LUG_WIRES = W(16, 19)                                    # T5-T8 to X1, crimped on their ring lugs
X1_WIRES, X2_WIRES, CAN_FAN_WIRES = W(1, 15), W(20, 25), W(51, 59)          # the same wires by where they go
INPUT_WIRES = {"IN3": W(40, 50), "IN1": W(26, 32), "IN2": W(33, 39) | {"W060"}}  # Micro-Fit plug of each input board to X2 (W060: fan return)
INPUT_X = {"IN3": (64, 130), "IN1": (130, 196), "IN2": (196, 262)}                # x range of each input board, west to east
FAN_WIRES = W(61, 64)                                    # the fans' own leads
RIBBONS = W(65, 94)                                      # GH cables, main board to input boards
HUB_CABLES = {"U2", "U3", "U4"}; PANEL_CABLE = {"U1"}
WIRES = re.compile(r"^(W\d{3}|U\d|splices-|fan-lead-sleeve|wires-)")


def nm(*pre): return lambda p: p.nm.startswith(pre)
def wire(ids): return lambda p: p.key in ids
def both(*f): return lambda p: any(g(p) for g in f)
def low(p): return p.c[2] < 25.5                          # OUT1-4: lower lug tier (seat z 19), upper tier seat z 29
def flexible(p): return bool(WIRES.match(p.key))


DECK = nm("input-deck", "heat-set-inserts-M3-deck")
LID = both(nm("lid"), nm("heat-set-inserts-M4"), nm("vendor-X", "usbc-", "panel-"))
BOARD = both(nm("board-"), wire(BOARD_WIRES), nm("splices-CAN"))
LOOSE = both(wire(BOARD_WIRES), nm("splices-CAN"))
HARNESS = lambda p: flexible(p) and not p.key.startswith("wires-")
HEAD_M4X8_FOOT = lambda p: p.nm == "screws_ISO4762-M4x8" and p.c[2] < 15
DECK_SCREW = lambda p: p.nm == "screws_ISO4762-M3x8" and p.lo[2] < 28.5      # tips at z 25.8; the input-board screws end at 31.3
IN_SCREW = lambda p: p.nm == "screws_ISO4762-M3x8" and not DECK_SCREW(p)
GH_LOW = lambda p: p.nm.startswith("gh-housings") and p.c[2] < 25
GH_FLAT = lambda p: GH_LOW(p) and p.hi[2] - p.lo[2] < 3   # side-entry socket: down beside it, then in towards x+
GH_UP = lambda p: GH_LOW(p) and not GH_FLAT(p)            # top-entry socket: straight down
GH_TOP = lambda p: p.nm.startswith("gh-housings") and p.c[2] >= 25
SOLDERED = {"WIRES OF STEPS {step:solder-x1} TO {step:solder-can}": LOOSE}
def at_input(k): return lambda p: INPUT_X[k][0] < p.c[0] < INPUT_X[k][1]


def steps(items):
    """items = the item names of this build (the 3-board and the one-board enclosure share the order)"""
    has = lambda pre: any(n.startswith(pre) for n in items); one = has("board-ONE")
    S = [
        dict(key="pads", title="GAP PADS, TIE MOUNTS",
             text="GAP PADS CENTERED ON THE RAISED BLOCKS WITHIN 0.4, TACKIER SIDE DOWN, CLEAR OF THE HEAT SINK BOSSES; EDGES HANG OVER ON PURPOSE, DO NOT TRIM OR FOLD ({note:pads}). TIE MOUNTS ON M3 x 6 BUTTON SCREWS",
             base=lambda p: p.nm == "heat-sink", fit=[(nm("gap-pads-"), (0, 0, 25), "axis"), (nm("tie-points"), (0, 0, 25), None), (nm("screws_ISO7380-M3x6_tie"), (0, 0, 42), "axis")]),
        dict(key="fans", title="CORD GRIP, FANS", text="CORD GRIP INTO THE PLATE, FANS ON THE FAN WALL WITH M3 x 16, THEN THE FAN LEADS UP THROUGH THE SLEEVE AND THE GRIP",
             fit=[(nm("fan-lead-gland"), (0, 0, 35), "axis"), (both(nm("fans-", "fan-lead-sleeve"), wire(FAN_WIRES)), (45, 0, 0), None), (nm("screws_ISO4762-M3x16_fan"), (75, 0, 0), "axis")]),
        dict(key="solder-x1", title="X1 WIRES INTO THE MAIN BOARD" + ("" if one else "S") + " (ON THE BENCH)",
             text="W001 TO W015, THE 7.5 A OUTPUTS. SOLDER THESE AND THE WIRES OF THE NEXT TWO STEPS IN NOW: THE BACK CANNOT BE REACHED ONCE THE " + ("BOARD IS IN. THE THREADED POWER TERMINALS ARE ALREADY IN THE BOARD" if one else "BOARDS ARE IN. THE THREADED POWER TERMINALS ARE ALREADY IN THE BOARDS"),
             only=lambda p: False, where="HEAT SINK", fine=True, fit=[(nm("board-"), (0, 0, 0), None), (wire(X1_WIRES), (0, 0, 28), None)]),
        dict(key="solder-x2", title="X2 INPUT WIRES INTO THE MAIN BOARD" + ("" if one else "S") + " (ON THE BENCH)", text="W020 TO W025, TWO INPUTS PER BOARD" + (" SECTION" if one else ""),
             only=both(nm("board-"), wire(X1_WIRES)), where="HEAT SINK", fine=True, fit=[(wire(X2_WIRES), (0, 0, 28), None)]),
        dict(key="solder-can", title="CAN AND FAN SUPPLY WIRES INTO THE MAIN BOARD" + ("" if one else "S") + " (ON THE BENCH)", text="CAN PAIRS W051 TO W058 WITH THEIR TWO SPLICES, FAN SUPPLY W059",
             only=both(nm("board-"), wire(X1_WIRES | X2_WIRES)), where="HEAT SINK", fine=True, fit=[(both(wire(CAN_FAN_WIRES), nm("splices-CAN")), (0, 0, 28), None)]),
        dict(key="board", title="MAIN BOARD" + ("" if one else "S") + " ON THE GAP PADS", text="BOARD SCREWS M3 x 8 INTO THE HEAT SINK BOSSES, MAX 0.3 N·m" +
             ". THE ONE WITH THE SMALL HEAD (4.5) GOES BESIDE THE +12 V TERMINAL OF BOARD " + ("SECTION " if one else "") + "B, NOWHERE ELSE",
             hold=True, hide=dict(SOLDERED), again=[(nm("board-"), (0, 0, 26), None, [(0, 0, 40)])], balloon=nm("board-"), fit=[(nm("screws_ISO4762-M3x8_board", "screws_SNSS"), (0, 0, 46), "axis", [(0, 0, 62)])]),
        dict(key="hub", title="USB HUB AND ITS THREE CABLES", text="CABLES U2 TO U4 (P/N TBD) ARE SOLDERED TO THE HUB ON THE BENCH; HUB ON ITS SPACERS WITH M2.5 x 12, THEN PLUG THE CABLES INTO THE BOARD" + ("" if one else "S"),
             hold=True, hide=dict(SOLDERED), fit=[(nm("hub-standoffs"), (0, 0, 18), None), (both(nm("vendor-hub"), wire(HUB_CABLES)), (0, 0, 36), None), (nm("screws_ISO4762-M2.5x12_hub"), (0, 0, 60), "axis")]),
        dict(key="t5-t8", title="LUGS AND WIRES ON TERMINALS T5 TO T8", text="BEFORE THE COPPER BARS: THE BARS COVER TWO OF THE SCREWS. M4 x 6, NOT LONGER (HEAT SINK BELOW): LUBRICATE, MAX 1.2 N·m, NO IMPACT DRIVER",
             hold=True, hide=dict(SOLDERED), fit=[(both(nm("ring-lugs-T5-8"), wire(LUG_WIRES)), (0, 0, 26), None), (nm("screws_ISO4762-M4x6"), (0, 0, 45), "axis")]),
        dict(key="standoffs", title="STANDOFFS", text="MALE-FEMALE STANDOFFS, ONE PIECE EACH: THE STUD GOES THROUGH THE BOARD INTO THE HEAT SINK BOSS. SHRINK THE SLEEVES ON THE SIX 25 mm ONES FIRST, FLUSH WITH THE STUD END, TOP 6 BARE. TURN BY THE HEX, MAX 0.3 N·m",
             hold=True, hide=dict(SOLDERED), fit=[(nm("standoffs-"), (0, 0, 45), "axis")] + [(nm("standoff-sleeves-"), (0, 0, 45), None)]),
        dict(key="ribbons", title="RIBBON CABLES INTO THE MAIN BOARD" + ("" if one else "S"), text="BEFORE THE COPPER BARS: ONE BAR COVERS HALF OF ONE PLUG. ONE CABLE PER BOARD" + (" SECTION" if one else "") + ", LOWER PLUG NOW; THE TOP ENDS HANG FREE UNTIL STEP {step:plugs-IN3}",
             fine=True, hold=True, hide=dict(SOLDERED), fit=[(both(GH_UP, wire(RIBBONS)), (0, 0, 25), None), (GH_FLAT, (-3, 0, 25), None, [(-3, 0, 0)])]),
        dict(key="risers", title="OUT1-4 RISERS", text="BEFORE THE COPPER BARS: THE BARS COVER THE ENDS OF THE CARRIER THAT HOLDS THE RISERS. M4 x 8 INTO TERMINALS T1 TO T4: LUBRICATE, MAX 1.2 N·m, NO IMPACT DRIVER",
             hold=True, hide=dict(SOLDERED), fit=[(nm("copper-risers"), (0, 0, 28), None, [(0, 0, 32)]), (HEAD_M4X8_FOOT, (0, 0, 50), "axis", [(0, 0, 55)])]),
        dict(key="carrier", title="CARRIER", text="OVER THE FOUR RISERS, M3 x 6 INTO THE SHORT STANDOFFS", hold=True, hide=dict(SOLDERED), fit=[(nm("carrier-"), (0, 0, 30), None), (nm("screws_ISO4762-M3x6"), (0, 0, 45), "axis")]),
        dict(key="bars", title="M6 STUDS AND COPPER BARS", text="STUDS 9.0 INTO THE BATT+ AND GND TERMINALS, 11.0 PROUD; THEN THE TWO BARS OVER THEM, DOWN ONTO THE TERMINALS",
             hold=True, hide=dict(SOLDERED), fit=[(nm("screws_M6_stud"), (0, 0, 12), "axis", [(0, 0, 30)]), (nm("copper-bar"), (0, 0, 25), None, [(0, 0, 55)])]),
        dict(key="posts", title="COPPER TERMINAL POSTS AND M6 SCREWS", text="TIGHTEN THE COPPER TERMINAL POSTS NOW, BY THE 13 mm HEX: NO TOOL REACHES THEM ONCE THE LID IS ON. M6 x 14: LUBRICATE, MAX 3.9 N·m, NO IMPACT DRIVER",
             hold=True, hide=dict(SOLDERED), fit=[(nm("copper-boss"), (0, 0, 12.5), "axis", [(0, 0, 32)]), (nm("screws_ISO4762-M6x14"), (0, 0, 32), "axis")]),
        dict(key="deck-inserts", title="THREAD INSERTS INTO THE INPUT DECK (ON THE BENCH)", text="SIX M3 INSERTS PRESSED IN HOT FROM ABOVE, FLUSH WITH THE TOP OF THE ROUND BOSSES", only=lambda p: False, where="THE BOX BUILT SO FAR",
             allow=[("heat-set-inserts", "input-deck", 40.0, "pressed in hot: the plastic flows around the knurl")],
             fit=[(nm("input-deck"), (0, 0, 0), None), (nm("heat-set-inserts-M3-deck"), (0, 0, 20), "axis", [(0, 0, 30)])]),
        dict(key="deck", title="INPUT DECK", text="M3 x 8 INTO THE SIX TALL STANDOFFS. THE RIBBON CABLES PASS OUTSIDE ITS EDGES, NOT THROUGH THE WINDOWS", hold=True, hide=dict(SOLDERED), balloon=nm("input-deck"), again=[(DECK, (0, 0, 35), None)], fit=[(DECK_SCREW, (0, 0, 55), "axis")]),
        dict(key="inputs", title="THREE INPUT BOARDS", text="M3 x 8 INTO THE THREAD INSERTS OF THE DECK", hold=True, hide=dict(SOLDERED), allow=[("screws_", "heat-set-inserts", float("inf"), "the screw turns into its own thread")], fit=[(nm("input-board", "vendor-J2"), (0, 0, 20), None, [(0, 0, 30)]), (IN_SCREW, (0, 0, 39), "axis", [(0, 0, 50)])]),
        *[dict(key=f"plugs-{k}", title=f"PLUGS OF THE {w} INPUT BOARD" + (", FAN SPLICES" if k == "IN2" else ""),
               text=f"{ids}: MICRO-FIT PLUG IN FROM THE CONNECTOR SIDE, RIBBON PLUG IN FROM THE OTHER SIDE" + (". THEN SPLICE THE FAN LEADS" if k == "IN2" else ""), fine=True, hold=True, hide=dict(SOLDERED),
               fit=[(lambda p, k=k: p.key in INPUT_WIRES[k] or (p.nm.startswith("microfit-housings") and at_input(k)(p)), (0, -14, 0), None, [(0, -28, 0)]), (lambda p, k=k: GH_TOP(p) and at_input(k)(p), (0, 3, 22), None, [(0, 3, 0)])]
               + ([(nm("splices-fan"), (0, 0, 0), None)] if k == "IN2" else []))
          for k, w, ids in (("IN3", "LEFT", "W040 TO W050"), ("IN1", "MIDDLE", "W026 TO W032"), ("IN2", "RIGHT", "W033 TO W039, W060"))],
        dict(key="inserts", title="THREAD INSERTS INTO THE LID (ON THE BENCH)", text="TWELVE M4 INSERTS PRESSED IN HOT FROM BELOW", only=lambda p: False, where="THE BOX BUILT SO FAR", view="under",
             allow=[("heat-set-inserts", "lid", 5.0, "pressed in hot: the plastic flows around the knurl")],
             fit=[(nm("lid"), (0, 0, 0), None), (nm("heat-set-inserts-M4"), (0, 0, -20), "axis", [(0, 0, -30)])]),
        dict(key="panel", title="X1, X2 AND THE USB SOCKET INTO THE LID (ON THE BENCH)", text="X1 AND X2 FROM INSIDE, FLANGE AGAINST THE WALL, LOCK WASHERS AND PANEL NUTS OUTSIDE. USB SOCKET FROM OUTSIDE, ITS NUT INSIDE",
             only=both(nm("lid"), nm("heat-set-inserts-M4")), where="THE BOX BUILT SO FAR", view="under",
             allow=[("usbc-", "lid", 1e9, "the maker model has the socket and its inside nut as one part; its 17.8 x 16.1 body clears the 18.5 x 16.5 hole"),
                    ("vendor-X2", "lid", 5.0, "its three coupling ramps are dia 43.18 in the maker model, the hole 43.08: a 0.05 rub in a 3 mm printed wall"),
                    ("panel-nuts", "vendor-X", 30.0, "the panel nut on its own thread")],
             fit=[(nm("vendor-X"), (0, 60, 0), "axis"), (nm("usbc-"), (0, -46, 0), "axis", [(0, -70, 0)]), (nm("panel-washers"), (0, -20, 0), None, [(0, -30, 0)]), (nm("panel-nuts"), (0, -38, 0), None, [(0, -50, 0)])]),
        dict(key="contacts", title="CONTACTS INTO X1 AND X2, USB CABLE U1", text="HOLD THE LID 45 TO 50 mm ABOVE ITS PLACE: THE WIRES REACH, NO FARTHER. ALL CONTACTS IN FROM INSIDE, PLUG IN CABLE U1 (P/N TBD)",
             hold=True, again=[(LID, (0, 0, 48), None, [])], fit=[(wire(PANEL_CABLE), (0, 0, 0), None)]),
        dict(key="lid", title="LID", text="HOLD IT 1.4 mm TOWARDS THE FAN SIDE UNTIL 15 mm UP, SLIDE IT BACK, THEN STRAIGHT DOWN. TWELVE M4 x 12 FROM BELOW, BEFORE THE FEET: THE FEET COVER THE CORNER SCREWS",
             allow=[("screws_", "heat-set-inserts", float("inf"), "the screw turns into its own thread")],
             strict=True, balloon=nm("lid"), again=[(LID, (1.4, 0, 60), None, [(1.4, 0, 16), (0, 0, 13)])], fit=[(nm("screws_ISO4762-M4x12_lid"), (0, 0, -40), "axis")]),
        dict(key="feet", title="FEET", text="M3 x 12 FROM BELOW", view="under", fit=[(nm("heat-sink-foot"), (0, 0, -30), None), (nm("screws_ISO4762-M3x12_feet"), (0, 0, -85), "axis")]),
        dict(key="out-lugs", title="OUT1-4 LUGS AND WIRES, THROUGH THE LID", text="LUGS CRIMPED ON THE WIRES ON THE BENCH. LOWER TWO LUGS AND SCREWS FIRST: THE UPPER ONES COVER THEM. M4 x 8 INTO THE RISERS: LUBRICATE, MAX 1.2 N·m, NO IMPACT DRIVER",
             fit=[(lambda p: p.nm.startswith(("ring-lugs-OUT", "wires-OUT")) and low(p), (0, 0, 40), None), (lambda p: p.nm == "screws_ISO4762-M4x8" and 15 <= p.c[2] < 25.5, (0, 0, 55), "axis"),
                  (lambda p: p.nm.startswith(("ring-lugs-OUT", "wires-OUT")) and not low(p), (0, 0, 75), None), (lambda p: p.nm == "screws_ISO4762-M4x8" and p.c[2] >= 25.5, (0, 0, 90), "axis")]),
        dict(key="car", title="IN THE CAR", text="BATTERY AND GROUND CABLE LUGS ON THE COPPER TERMINAL POSTS WITH M6 x 10, MATING PLUGS INTO X1 AND X2", fit=[(nm("screws_ISO4762-M6x10"), (0, 0, 35), "axis"), (nm("vendor-plug"), (0, -60, 0), "axis")]),
    ]
    num = {s["key"]: i for i, s in enumerate(S, 1)}; assert len(num) == len(S), "two steps with one key"
    ref = lambda x: re.sub(r"\{step:([^}]+)\}", lambda m: str(num[m[1]]), x)
    for s in S:
        s["no"] = s["sheet"] = num[s["key"]]; s["text"] = ref(s["text"])
        if "hide" in s: s["hide"] = {ref(w): f for w, f in s["hide"].items()}
    return S


def views(items):
    """The drawing's step views: the checked steps above, grouped so the box can be read from a few sheets (Dan 2026-12-25: the 3-board drawing F.03,
    two to four step views to a sheet, was right; 26 sheets with one step each were not). A view names the checked steps it covers, in their order, and
    fits exactly their pieces; proved by check_views. Only the lifts are its own: parts of several steps hang over one another in one view.
    `step` numbers here are the drawing's; BUILD-ORDER.md keeps the fine ones. `page` = the step sheet a view stands on: step 1 and the bench wiring
    have sheets of their own at 1:1, the wires split by where they go, so each one can be followed (H.01 / D.01, 2026-12-26).
    A lift of (0, 0, 0) = drawn where it ends up, in heavy lines with its number. The wires of a harness are one row of the parts list, and an exploded view
    never pulls pieces of a row apart (DRAWING-RULES 25a), so wires and what hangs on their ends (fans, lugs, plugs) stay in place; other parts lift off. The four OUT wires are a whole row: they lift as one."""
    has = lambda pre: any(n.startswith(pre) for n in items); one = has("board-ONE"); s_ = "" if one else "S"
    loose = {"WIRES OF STEPS 2 TO 4": both(LOOSE)}; ribs = {"RIBBON CABLES": both(wire(RIBBONS), GH_LOW)}; later = {**loose, **ribs}
    V = [
        dict(key="sink", page=1, steps=("pads", "fans"), title="HEAT SINK: GAP PADS, TIE MOUNTS, CORD GRIP, FANS",
             text="PADS ON THE RAISED BLOCKS, TACKIER SIDE DOWN, CLEAR OF THE HEAT SINK BOSSES ({note:pads}). TIE MOUNTS WITH M3 x 6. CORD GRIP. FANS WITH M3 x 16, THEIR LEADS UP THROUGH THE SLEEVE AND THE GRIP",
             base=lambda p: p.nm == "heat-sink", fit=[(nm("gap-pads-"), (0, 0, 25), "axis"), (nm("tie-points"), (0, 0, 25), None), (nm("screws_ISO7380-M3x6_tie"), (0, 0, 42), "axis"),
             (nm("fan-lead-gland"), (0, 0, 35), "axis"), (both(nm("fans-", "fan-lead-sleeve"), wire(FAN_WIRES)), (0, 0, 0), None), (nm("screws_ISO4762-M3x16_fan"), (40, 0, 0), "axis")]),
        dict(key="solder-x1", page=2, steps=("solder-x1",), title=f"X1 WIRES SOLDERED INTO THE MAIN BOARD{s_} (ON THE BENCH)",
             text="W001 TO W015, THE 7.5 A OUTPUTS. SOLDER THE WIRES OF STEPS 2 TO 4 NOW: THE BACK CANNOT BE REACHED ONCE THE BOARD" + (" IS IN" if one else "S ARE IN"),
             only=lambda p: False, where="HEAT SINK", fine=True, fit=[(nm("board-"), (0, 0, 0), None), (wire(X1_WIRES), (0, 0, 0), None)]),
        dict(key="solder-x2", page=3, steps=("solder-x2",), title="X2 INPUT WIRES (ON THE BENCH)", text="W020 TO W025, TWO INPUTS PER BOARD" + (" SECTION" if one else ""),
             only=nm("board-"), where="HEAT SINK, WIRES OF STEP 2", fine=True, fit=[(wire(X2_WIRES), (0, 0, 0), None)]),
        dict(key="solder-can", page=4, steps=("solder-can",), title="CAN AND FAN SUPPLY WIRES (ON THE BENCH)", text="CAN PAIRS W051 TO W058 WITH THEIR TWO SPLICES, FAN SUPPLY W059",
             only=nm("board-"), where="HEAT SINK, WIRES OF STEPS 2 AND 3", fine=True, fit=[(both(wire(CAN_FAN_WIRES), nm("splices-CAN")), (0, 0, 0), None)]),
        dict(key="boards", page=5, steps=("board", "hub"), title=f"MAIN BOARD{s_} AND USB HUB", text=f"BOARD{s_} DOWN ON THE GAP PADS, M3 x 8 INTO THE HEAT SINK BOSSES, MAX 0.3 N·m; THE SMALL-HEAD SCREW GOES BESIDE THE +12 V TERMINAL OF BOARD "
             + ("SECTION " if one else "") + "B. THEN THE HUB ON ITS SPACERS WITH M2.5 x 12, AND ITS THREE CABLES", hide=dict(loose), again=[(nm("board-"), (0, 0, 26), None)], balloon=nm("board-"),
             fit=[(nm("screws_ISO4762-M3x8_board", "screws_SNSS"), (0, 0, 50), "axis"), (nm("hub-standoffs"), (0, 0, 18), None), (nm("vendor-hub"), (0, 0, 40), None), (wire(HUB_CABLES), (0, 0, 0), None), (nm("screws_ISO4762-M2.5x12_hub"), (0, 0, 64), "axis")]),
        dict(key="standoffs", page=5, steps=("t5-t8", "standoffs"), title="LUGS ON T5 TO T8, STANDOFFS", text="LUGS WITH M4 x 6, NOT LONGER: LUBRICATE, MAX 1.2 N·m, NO IMPACT DRIVER. MALE-FEMALE STANDOFFS, ONE PIECE EACH: THE STUD GOES THROUGH THE BOARD INTO THE "
             "HEAT SINK BOSS ({sheet:step:@JOINTS}, SECTION C-C). SHRINK THE HEAT-SHRINK SLEEVE ON EACH LONG ONE FIRST, FLUSH WITH THE STUD END, TOP 6 BARE. MAX 0.3 N·m", hide=dict(loose),
             fit=[(both(nm("ring-lugs-T5-8"), wire(LUG_WIRES)), (0, 0, 0), None), (nm("screws_ISO4762-M4x6"), (0, 0, 24), "axis"), (nm("standoffs-"), (0, 0, 56), "axis"),
                  (nm("standoff-sleeves-"), (0, 0, 56), None)],   # each sleeve comes down ON its standoff, as it goes in; hung above it, it read as a second standoff (Dan 2026-12-26)
             tips=[(nm("standoffs-M3x25"), (-6.0, 0.0)), (nm("standoff-sleeves-"), (-19.0, 0.0))]),   # both balloons on one unit: one on the bare top of the hex, one on the sleeve
        dict(key="risers", page=6, steps=("ribbons", "risers", "carrier"), title="RIBBON CABLES, RISERS, CARRIER", text="BEFORE THE COPPER BARS, WHICH COVER THEM. LOWER RIBBON PLUGS IN, TOP ENDS HANG FREE. RISERS ON T1 TO T4 WITH M4 x 8: LUBRICATE, MAX 1.2 N·m, NO IMPACT DRIVER. "
             "CARRIER OVER THE RISERS, M3 x 6 INTO THE SHORT STANDOFFS", fine=True, hide=dict(loose),
             fit=[(both(GH_LOW, wire(RIBBONS)), (0, 0, 0), None), (nm("copper-risers"), (0, 0, 24), None), (HEAD_M4X8_FOOT, (0, 0, 44), "axis"), (nm("carrier-"), (0, 0, 66), None), (nm("screws_ISO4762-M3x6"), (0, 0, 84), "axis")]),
        dict(key="bars", page=6, steps=("bars", "posts"), title="COPPER BARS AND COPPER TERMINAL POSTS", text="STUDS 9.0 INTO THE BATT+ AND GND TERMINALS, 11.0 PROUD; BARS OVER THEM. TIGHTEN THE COPPER TERMINAL POSTS NOW, BY THE 13 mm HEX: NO TOOL REACHES THEM ONCE THE LID IS ON. "
             "M6 x 14: LUBRICATE, MAX 3.9 N·m, NO IMPACT DRIVER", hide=dict(later), fit=[(nm("screws_M6_stud"), (0, 0, 14), "axis"), (nm("copper-bar"), (0, 0, 32), None), (nm("copper-boss"), (0, 0, 48), "axis"), (nm("screws_ISO4762-M6x14"), (0, 0, 56), "axis")]),
        dict(key="deck", page=7, steps=("deck-inserts", "deck", "inputs"), title="INPUT DECK AND THREE INPUT BOARDS", text="FIRST PRESS THE SIX M3 THREAD INSERTS HOT INTO THE DECK FROM ABOVE, FLUSH. DECK ON THE SIX TALL STANDOFFS WITH M3 x 8. "
             "INPUT BOARDS WITH M3 x 8 INTO THE THREAD INSERTS. RIBBON CABLES PASS OUTSIDE THE DECK", hide=dict(later),
             fit=[(nm("input-deck"), (0, 0, 24), None), (nm("heat-set-inserts-M3-deck"), (0, 0, 38), "axis"), (DECK_SCREW, (0, 0, 46), "axis"), (nm("input-board", "vendor-J2"), (0, 0, 70), None), (IN_SCREW, (0, 0, 88), "axis")]),
        dict(key="plugs", page=7, steps=("plugs-IN3", "plugs-IN1", "plugs-IN2"), title="PLUGS OF THE INPUT BOARDS", text="LEFT BOARD W040-W050, MIDDLE W026-W032, RIGHT W033-W039 AND W060: MICRO-FIT PLUG FROM THE CONNECTOR SIDE, RIBBON PLUG FROM THE OTHER SIDE. THEN SPLICE THE FAN LEADS",
             fine=True, hide=dict(loose), fit=[(lambda p: p.key in set().union(*INPUT_WIRES.values()) or p.nm.startswith("microfit-housings"), (0, 0, 0), None), (GH_TOP, (0, 0, 0), None), (nm("splices-fan"), (0, 0, 0), None)]),
        dict(key="lid-bench", page=8, steps=("inserts", "panel"), title="LID (ON THE BENCH), SEEN FROM BELOW", text="TWELVE M4 THREAD INSERTS PRESSED IN HOT. X1 AND X2 FROM INSIDE, LOCK WASHERS AND PANEL NUTS OUTSIDE. USB SOCKET FROM OUTSIDE, ITS NUT INSIDE", only=lambda p: False,
             where="THE BOX BUILT SO FAR", view="under", fit=[(nm("lid"), (0, 0, 0), None), (nm("heat-set-inserts-M4"), (0, 0, -20), "axis"), (nm("vendor-X"), (0, 60, 0), "axis"), (nm("usbc-"), (0, -46, 0), "axis"), (nm("panel-washers"), (0, -20, 0), None), (nm("panel-nuts"), (0, -38, 0), None)]),
        dict(key="lid", page=8, steps=("contacts", "lid"), title="CONTACTS, THEN THE LID", text="HOLD THE LID 45 TO 50 mm UP: ALL CONTACTS INTO X1 AND X2 FROM INSIDE, CABLE U1 IN. LOWER IT 1.4 mm TOWARDS THE FAN SIDE UNTIL 15 mm UP, SLIDE IT BACK, THEN STRAIGHT DOWN. "
             "TWELVE M4 x 12 FROM BELOW, BEFORE THE FEET", balloon=nm("lid"), again=[(LID, (0, 0, 60), None)], fit=[(wire(PANEL_CABLE), (0, 0, 0), None), (nm("screws_ISO4762-M4x12_lid"), (0, 0, -55), "axis")]),
        dict(key="feet", page=9, steps=("feet",), title="FEET, SEEN FROM BELOW", text="M3 x 12 FROM BELOW", view="under", fit=[(nm("heat-sink-foot"), (0, 0, -30), None), (nm("screws_ISO4762-M3x12_feet"), (0, 0, -85), "axis")]),
        dict(key="outside", page=9, steps=("out-lugs", "car"), title="OUT1-4 WIRES, THEN IN THE CAR", text="OUT1-4 LUGS THROUGH THE LID, LOWER TWO FIRST, M4 x 8: LUBRICATE, MAX 1.2 N·m, NO IMPACT DRIVER. IN THE CAR: BATTERY AND GROUND LUGS ON THE COPPER TERMINAL POSTS WITH M6 x 10, PLUGS INTO X1 AND X2",
             fit=[(nm("ring-lugs-OUT", "wires-OUT"), (0, 0, 45), None), (lambda p: p.nm == "screws_ISO4762-M4x8" and p.c[2] >= 15, (0, 0, 65), "axis"),
                  (nm("screws_ISO4762-M6x10"), (0, 0, 35), "axis"), (nm("vendor-plug"), (0, -60, 0), "axis")]),
    ]
    for i, v in enumerate(V, 1): v["no"] = i; v["sheet"] = v.pop("page"); v["text"] = v["text"].replace("@JOINTS", str(len(V) + 1))
    return V


def check_views(views_, steps_, pieces_):
    """the grouped views follow the checked order: every step in one view, in order; every piece in the view of its own step"""
    assert [k for v in views_ for k in v["steps"]] == [s["key"] for s in steps_], "the drawing's views do not follow the checked build order"
    at = {}
    for s in steps_:
        for g in s.get("fit", []): at.update({p.key: s["key"] for p in pieces_ if g[0](p)})
    for v in views_:
        got = {p.key for g in v["fit"] for p in pieces_ if g[0](p)}; want = {k for k, s in at.items() if s in v["steps"]}
        assert got == want, f"view {v['no']} {v['title']}: {sorted(got ^ want)[:6]}"

def plain(s):
    """capitals of the drawing -> sentence case; names (USB, X1, T5, M3, BATT+), units and single letters stay as written"""
    import re
    keep = lambda w: any(c.isdigit() for c in w) or w.strip("().,:;") in ("USB", "CAN", "GND", "BATT+", "P/N", "TBD") or (len(w.strip("().,:;")) == 1 and w.strip("().,:;") != "A")
    s = " ".join(w if keep(w) or not w.isupper() else w.lower() for w in s.replace("({note:pads})", "(see the drawing notes)").split(" "))
    s = re.sub(r"(\d) a\b", r"\1 A", s)                                       # 7.5 A stays ampere
    return re.sub(r"(^|\. )([a-z])", lambda m: m[1] + m[2].upper(), s)


if __name__ == "__main__":
    import json, sys
    m = json.load(open(sys.argv[-1])); sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    one = any(n.startswith("board-ONE") for n in m["placements"])
    print(f"# Build order of the {'one-board' if one else '3-board'} enclosure\n\nMade by `python enclosure/v2c/src/storyboard_v2c.py <run>/F1/meta.json`: change the steps there, never here. `order_check_v2c.py` moves"
          "\nevery part in along its path with everything earlier in place; the drawing's step sheets come from the same list.\n\n| Step | Fits | How |\n|---|---|---|")
    for s in steps(m["placements"]): print(f"| {s['no']} | {plain(s['title'])} | {plain(s['text'])} |")
