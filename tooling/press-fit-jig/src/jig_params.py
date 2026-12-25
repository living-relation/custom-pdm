"""Parameters of the custom-pdm press-fit hand press CPDM-JIG-100 (one source for build, checks, FEA, drawing).
Board facts are read from our KiCad files (hardware/board-a/DingoPDM.kicad_pcb, hardware/board-b-max/dingoPDM-Max.kicad_pcb):
both boards share the left edge (KiCad x min) and the top edge (KiCad y min), and J1 / J2 (A) sit at the same place
as J1 / J3 (B) measured from those two edges, so one nest serves both boards.
Terminal facts: Wurth 7461084 data sheet rev 001.003 (2025-06-18), Wurth REDCUBE PRESS-FIT design guide, and Wurth's
STEP 7461084 (rev1) (hardware/board-b-max/Models/). Units mm. Frames:
  board-local (u right, v down, KiCad);  nest frame (p = u, q = -v, z up, z = 0 at the nest bottom = base top);
  jig frame (origin on the screw axis at the base top, X = p - p_t, Y = q - q_t for the terminal t under the screw)."""

# --- boards (KiCad, edge line centres) ---
# presfit-edge (2026-12-01, Dan H2, tools/pcb_presfit_edge.py): both outlines grew 0.25 to the left and 1.55 to the top so
# every press-fit hole wall keeps Wurth's 3 mm to the edge; parts kept their KiCad coordinates, so every u / v below moved
# by (+0.25, +1.55) against the old 72.39 / 111.39 x 95.25 outline. The top edge carries arc notches r 5.0 for the lid-screw
# bosses (A: 4, two of them on the top corners; B: 2): the stops stay straight walls, the board bears on the straight rest
# of its top edge and on its left edge (check_jig.py check 7).
X0, Y0 = -38.096, -34.824            # KiCad coords of the board top-left corner (both boards)
BOARD_W = {"A": 72.64, "B": 111.64}  # u size
BOARD_H = 96.80                      # v size (both)
T_PCB = 1.6                          # fab-notes.md thickness (the KiCad stackup sums 1.77; the fab order is 1.6)
TERM = {"J1": (13.458, 62.002),      # board A J1 / board B J1 (u, v)
        "J2": (7.616, 7.646)}        # board A J2 / board B J3
PIN_DU = (-3.81, -1.27, 1.27, 3.81)  # pad offsets from the footprint centre (footprint M6_Hole_8Pin_7461084)
PIN_DV = (-3.81, 3.81)

# --- terminal 7461084 (Wurth STEP rev1 / data sheet) ---
H_BODY = 13.5          # body bottom to top face (STEP)
PIN_BELOW = 3.5        # pin length below the body (data sheet 3.5 +-0.2)
TOP_OD, TOP_ID = 10.0, 6.24   # flat top face annulus (STEP: circle r 5.0, countersink edge r 3.12)
GAP = 0.2              # target body-to-board gap at the stop (design guide: about 0.1 mm, never pressed onto the board)

# --- Wurth press numbers ---
SUPPORT_HOLE = 1.75    # support-matrix holes 1.75 -0/+0.1 (data sheet), drilled 1.75 (1.80 leaves a 0.74 web at the
#                        2.54 pitch, under the 0.762 CNC wall floor; 1.75 leaves 0.79)
F_PIN_MAX = 250.0      # N per pin: ENIG, 1.6 mm board, hole 1.425 (smallest in +-0.05) -> 140-250 N (design guide table)
N_PINS = 8
F_REQ = F_PIN_MAX * N_PINS          # 2000 N worst case per terminal
F_DESIGN = 2500.0                   # +25 % margin: every part is checked at this load with SF >= 2

# --- nest (printed) ---
SLAB = 8.0             # solid slab under everything
ZS = 16.0              # support plane (board bottom) above the base top: 8 mm relief under the board
WALL_UP = 1.0          # edge stops stand 1.0 above the support plane (0.6 below the board top)
WALL_T = 6.0
EDGE_CL = 0.2          # board edge to stop face
BOSS_HALF = 8.0        # square aluminium support block (CPDM-JIG-106) around each terminal centre, 16 x 16 x ZS:
#   it stands on the base plate through a pocket in the nest, so the press load never goes through the print
#   (a printed PETG boss reached SF 1.30 peak / 1.86 at the 99.9 % stress in the quick FEA at 2500 N: below 2)
#   The nest pocket is the block size (light press; scrape the print to fit).
PAD_D = 10.0
PADS = [(66.25, 7.55), (66.25, 90.55), (106.25, 22.85), (106.25, 69.55)]  # extra support pads (u, v); the u 106.25 pads sit
#   between board B's REDCUBE THR pin fields (bottom leads at u 102.95-109.95, v 7.75-14.75 / 31.05-38.05 / 54.35-61.35 / 77.65-84.65)
HOLE_DEPTH = 6.0       # support holes (pins stick out about 1.7 below the board)
NEST_P = (-WALL_T, 114.65)         # p range
NEST_Q = (-(BOARD_H + 4.0), 12.0)  # q range
DOWEL = [(6.0, (45.0, 12.0)), (8.0, (45.0, -30.0))]  # (dia, jig XY) of the two base dowels; two sizes = one way only
DOWEL_HOLE_CL = 0.1    # nest dowel holes dia + 0.1 (ream)
DOWEL_DEPTH = 6.0      # nest blind dowel hole depth (from below)
DOWEL_BASE_DEPTH = 12.0

# --- frame (stock sizes Spark can buy) ---
BASE_X, BASE_Y, BASE_T = (-55.0, 145.0), (-100.0, 80.0), 19.05      # 6061-T6 plate 3/4 in
ROD_X = (-35.0, 125.0)                                               # M12 rods on Y = 0
ROD_D, ROD_TAP = 12.0, 10.2
ROD_L = 145.0          # base bottom to 3 mm above the top nut
DOWEL_L, DOWEL_UP = 16.0, 5.5                                        # dowel length, height above the base top
CROSS_Z0, CROSS_H, CROSS_W = 85.0, 25.4, 50.8                        # 1018 flat bar 1 x 2 in
SCREW_D, SCREW_TAP, SCREW_P = 16.0, 14.0, 2.0                        # M16 x 2 press screw, tapped through the crosshead
ROD_CLEAR = 13.0
SCREW_L = 100.0        # press screw length under the head, thread to the head
NUT_R_M12 = 12.0       # washer OD 24 / 2 on the base top (largest round thing at each rod foot)

# --- cap (stamp) and gauge ---
CAP_D, CAP_H = 17.0, 20.0
CAP_POCKET_D, CAP_POCKET_H = 14.4, 5.0        # clears the body diagonal (10 x 10 -> 14.14)
CAP_RELIEF_D, CAP_RELIEF_H = 6.8, 1.0         # keeps the cap off the thread countersink (dia 6.24)
CSK_D = 9.0                                   # 90 deg seat for the ball, in the cap top and in the screw end
BALL_D = 10.0
GAUGE_D = 14.0
GAUGE_H = T_PCB + GAP + H_BODY                # 15.3: stands in for board + gap + terminal when the stop is set
GAUGE_PARK = (120.0, -80.0)


def z_term_top():
    return ZS + T_PCB + GAP + H_BODY          # terminal top face when pressed (= gauge top on a bare boss)


def term_pq(name):
    u, v = TERM[name]
    return u, -v
