"""custom-pdm enclosure v2c - v2b rebuilt from our own sources, with the OUT1-4 riser clearance fix.
build123d (handbuilt-cad CAD venv, DansPC WSL). Usage: python build_v2c.py F1|F2   (run through run.sh)
  F1 = 2 x 30 mm Sunon fans embedded in the heat-sink envelope (fan bay at the east end, push west)  <- the pick (b2a)
  F2 = one Noctua NF-A6x15 blowing UP into a machined pocket in the fin field, swept radial fins (needs the Noctua STEP)
Inputs (no outside pack; Dan 2026-11-16 "you designed it"):
  BOARDS = board STEPs exported from this repo's KiCad boards by export_boards.ps1 (board-A / board-B / input-board.step)
  VENDOR = maker CAD downloaded per enclosure/v2c/vendor/README.md (licence-restricted: git-ignored)
  Both default (run.sh) to <repo root>/.claude/cache/enclosure/{boards,vendor}: git-ignored and outside every worktree.
World frame (unchanged since Grok TEST 2 / v2b): X east, Y north, Z up, Z=0 = heat-sink field, board north edges at Y=0. mm.
Changes vs v2b (geometry is v2b's except these):
  - OUT1-4 riser seats 8.5 mm from the terminal centre for all four (v2b: OUT2/OUT4 7.52, OUT1/OUT3 8.19): the M4 foot-screw
    head (dk 7.0) now clears the seat column by 1.0 mm, 0.5 mm with the modelled R0.5 column-root fillet (cutter corner radius)
  - board STEPs from our KiCad (main), no J3 / J6 bodies to strip (they are wire pads in the boards now); input-board J2
    = Molex 43045-1200 maker STEP (the KiCad 10 library has no Micro-Fit model)
  - TE panel nut 2411-001-2405 and lock washer 2414-001-2486 from TE's CAD (v2b: nut drawn, 6 mm assumed, no washer)
  - fan screws M3 x 12 horizontal into the fan wall (v2b drew M3 x 16 vertical); lid-screw counterbores dia 8.0 (DIN 974-1
    for M4 SHCS; v2b 7.5 left 0.25 mm round the head)
  - every part is its own STEP file named by its part number (product name = PN, description = what + material + rev) and
    the assembly STEP references those files (external references, one instance per placement) (Dan 2026-11-16)
Rev C (2026-11-20, job cadfetch): the last three drawn stand-ins replaced by maker CAD: Sunon MF30101V1 fan (DigiKey
  "Manufacturer Provided" STEP, 10.4 thick: fan-screw heads 0.4 further east), Phoenix 3240083 ring lug (phoenixcontact.com STEP:
  ring centre to barrel end 14, barrel OD 5.6; OUT1-4 wire ends follow), Amphenol LTW UC-00PMFY-SC7001 (amphenolltw.com STEP:
  round flange, nut moved out by the wall, FPC tail 47 to a Y-beam contact; the USB cable now starts at the tail end)
Rev D (2026-11-20, job cadfetch2): drawn bought stand-ins replaced by maker CAD (McMaster-Carr STEPs: 93655A360 / 93655A095
  M-F standoffs, 94669A096 hub spacer, 7566K204 tie mount); fan wall 3.0 -> 6.0 (grows west) so the fan screws (now M3 x 16)
  get 5.6 thread (>= 1.5 D); plus the revD restructure (feet split, gap pads, heat-sink subassembly file).
  revD fixes (job cadfetch3): the M-F standoffs' 4.7 studs reached only 2.93 into the sink's M3 bosses (board 1.77) -> F-F standoffs
  (McMaster 94868A178 / 94868A164, same 4.5 hex body and lengths) on McMaster DIN 916 M3 set screws (92015A107 x 12 deck /
  92015A106 x 10 carrier) driven 5.0 into the boss (1.67 D); tie mount 7566K204 (68 C) -> 7566K23 (82 C, V-0); ruthex
  RX-M4x8.1 from ruthex's own STEP (ruthex.de "CAD-Daten").
  revD fixes (job cadfetch4): board-mount boss tap 6.0 -> 6.5 deep (board screws M3 x 8 reach 6.23); tie mounts 7566K23
  (adhesive, 82 C) -> McMaster 1722N12 (screw-in, ETFE, 168 C, V-0) on ISO 7380-1 M3 x 6 into M3 taps 5 deep in the plate.
  revD (job cadfetch5, harness PR #121): sealed pass-through for the fan leads: McMaster 8183K5 M6 liquid-tight brass cord grip
  in an M6 x 1 through-tap in the plate, in the fan bay's dead corner south of the south fan (F1).
Rev E (2026-11-21, job wires): real round 3-D wires. The ribbon placeholders CPDM-HAR-202 / -203 are gone; the harness subassembly
  CPDM-HAR-200 holds one swept solid per wire ID of harness/enclosure-wire-list.csv (94 wires + 4 USB cables = 111 rows), from the
  one path table harness_paths_v2c.py (also used by fusion_v2c.py and for the wire-list lengths); wirecheck_v2c.py fails a wire
  that passes through a part. Boards: the 5 V module boards (re-exported STEPs).
ASSUMED = designer's choice, TBD = not confirmed by a primary source.
"""
import os, sys, json, math
from build123d import *
from OCP.gp import gp_Trsf, gp_Vec
VAR = sys.argv[1] if len(sys.argv) > 1 else "F1"
# Rev F (2026-11-21, jobs wires2-4): USB hub under X2 on 4 x ISO 4762 M2.5 x 12, right-angle USB-C plugs at the three boards; X1 / X2
#   wires end on the real TE cavity map (cavity_maps_v2c.json); the loom is laid by harness_comb_v2c.py (+ hand data) under the
#   reduced rules of wirecheck_v2c.py (wire-on-wire is counted, only gross pile-ups fail); wire-end parts: T5-T8 ring lugs,
#   Micro-Fit 43025-1200 / JST GHR-12V-S housings and splices (drawn best guesses), TE RNF-100 fan-lead sleeve.
# Rev H (2026-12-25; the one-board copy: rev D), from the faults Dan found in the drawing: deck windows clear of its screw holes, M3 thread inserts for
#   the input boards, one-piece male-female standoffs with sleeves (replace the set screws and female-female standoffs above) and the small-head
#   screw at board B H1 in both enclosures, fan and foot tap holes whole; checks fastener_check_v2c.py and standoff_check_v2c.py.
REV = "v2c"
BOARDS = os.environ["BOARDS"]; VENDOR = os.environ["VENDOR"]
OUT = os.path.join(os.environ.get("RUN_DIR", "/tmp/v2c"), VAR)
import shutil
for _d in ("Parts", "brep"):                                         # clear stale outputs so the checks see only this build
    shutil.rmtree(os.path.join(OUT, _d), ignore_errors=True); os.makedirs(os.path.join(OUT, _d), exist_ok=True)
from screwtool_twin import shcs, bhcs, standoff_mf, row as screw_row
class _BB:
    def __init__(self, b):
        self.xmin, self.ymin, self.zmin = b.min.X, b.min.Y, b.min.Z
        self.xmax, self.ymax, self.zmax = b.max.X, b.max.Y, b.max.Z
        self.xlen, self.ylen, self.zlen = b.size.X, b.size.Y, b.size.Z
def bbx(s): return _BB(s.bounding_box())
def isect(a, b):
    r = a.intersect(b)
    if isinstance(r, list): r = r[0] if len(r) == 1 else Compound(list(r))
    return r
def one(s):
    so = s.solids()
    return so[0] if len(so) == 1 else Compound(list(so))
IDENT = Location()
def L(x=0.0, y=0.0, z=0.0, rx=0.0, ry=0.0, rz=0.0): return Location((x, y, z), (rx, ry, rz))

# ---------------- part catalogue + placements (every part = its own file; Dan 2026-11-16) ----------------
from OCP.TopLoc import TopLoc_Location
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from build123d.topology import Shape
def bake(s):
    """part shapes carry no TopLoc (a located shape becomes an un-named, inline sub-product in the XCAF STEP writer):
    an identity location is dropped, a real one is baked into the geometry"""
    loc = s.wrapped.Location()
    if loc.IsIdentity(): return Shape.cast(s.wrapped.Located(TopLoc_Location()))
    return Shape.cast(BRepBuilderAPI_Transform(s.wrapped.Located(TopLoc_Location()), loc.Transformation(), True).Shape())
CAT = {}     # pn -> dict(shape (part's own frame), name, maker, desc, material, kind, source)
ITEMS = {}   # item (BREP / render name) -> dict(pn, locs, color)
import sr_fasteners as SRF
def part(pn, shape, name, desc, material, kind, maker="custom-pdm", source="", fastener=""):
    """kind: made | bought | bought-drawn (no maker CAD reachable: modelled from the maker's drawing) | board | harness.
    fastener: "sr" = SR Fasteners part (number from SRF.fields, no maker number) | "maker" = a fastener SR Fasteners does not offer
    (its maker's number goes in MFR P/N; handbuilt-cad DRAWING-RULES 104) | "" = not a fastener"""
    if pn in CAT: return pn
    CAT[pn] = dict(shape=bake(shape), name=name, maker=maker, desc=desc, material=material, kind=kind, source=source, fastener=fastener)
    return pn
def item(nm, pn, locs, color):
    ITEMS[nm] = dict(pn=pn, locs=list(locs), color=color)
def made(nm, pn, shape, color, name, desc, material, kind="made"):
    """a part built in the world frame (one instance, identity placement)"""
    part(pn, one(shape) if kind == "made" else shape, name, desc, material, kind); item(nm, pn, [IDENT], color)
def world(nm):
    it = ITEMS[nm]; s = CAT[it["pn"]]["shape"]
    if it["locs"] == [IDENT]: return s
    return Compound([s.moved(l) for l in it["locs"]])
SCREWS = []  # (size, L, Location) for the head-clearance check
SCR = {}     # (ISO key, use) -> [locs]; the key names the item (checks and drawing steps pick by it), SCR_PN gives its part number
SCR_PN = {}
def screw(size, Lg, loc, grp="", fam="4762"):
    """grp names the screw's use (fan / feet / lid / board ...): one item per PN + use, so subassemblies and install stages can
    pick them (revD). fam "4762" = ISO 4762 socket head cap screw, "7380" = ISO 7380-1 button head (revD tie-mount screws)."""
    sr = SRF.fields(fam, size, Lg); src = "ISO %s envelope (screw_dimensions.csv); SR Fasteners body in Fusion"
    if fam == "7380":
        part(sr["pn"], bhcs(size, Lg, (0, 0, 0)), sr["name"], "ISO 7380-1 dims (head-seat origin), simplified dome, cosmetic thread; " + sr["material"],
             sr["material"], "bought", maker="SR Fasteners", source=src % "7380-1", fastener="sr")
    else:
        part(sr["pn"], shcs(size, Lg, (0, 0, 0)), sr["name"], "ISO 4762 dims (head-seat origin), cosmetic thread; " + sr["material"],
             sr["material"], "bought", maker="SR Fasteners", source=src % "4762", fastener="sr")
    SCR_PN[f"ISO{fam}-{size}x{Lg:g}"] = sr["pn"]
    SCR.setdefault((f"ISO{fam}-{size}x{Lg:g}", grp), []).append(loc); SCREWS.append((size, Lg, loc, grp, fam))

# ---------------- driving dimensions ----------------
P = dict(
    gap_boards=2.0, ped_h=3.14, pad_t=0.86, plate_t=8.0,   # revD: Bergquist GAP PAD TGP 3000 0.040" (1.016 free) at 15 % compression = 0.86 between pedestal top 3.14 and board bottom 4.0 (Z_BOT unchanged; revC: ped 3.0 + pad 1.0 = 0 % compression)
    pad_free_t=1.016, foot_scr_r=8.0, foot_scr_turn=10.0,                         # foot_scr_r: 2 x M3 x 12 per foot at r 8 on the foot diagonal (revD feet are separate parts)
    fin_h=30.0, fin_t=2.0, fin_pitch=6.0, fin_edge=10.0,      # Grok's straight fins (F1)
    foot_h=10.0, foot_af=24.0, foot_web_t=4.0, foot_web_L=20.0,  # reinforced feet: hex AF24, 2 webs each, 10 below fin tips
    wall=3.0, edge_clear=10.0,
    lid_y0=-130.0,           # front (south) outer face of the skirt (v2b)
    terrace_top=30.0, collar_top=38.23,
    main_top=66.0,
    turret_d=62.0, turret_z=33.0, turret_bore=54.0, turret_len=24.0,
    usb_turret_d=46.0, usb_z=30.0,
    deck_t=3.0, in_boss=4.0, in_boss_d=7.6, deck_so=5.5, so_m3_len=25.0,
    gnd_relief=5.5,          # lid-post notches in the GND bar: radius about each lid screw post it passes (0 = none: the lid cannot be lowered, four
                             # dia 9 posts hit the bar edge by 2.0). R5.5 about the dia 9 posts = 1.0 gap (docs/enclosure-v2c.md 7f, 7g)
    gnd_relief_x=1.4,        # the same notches longer by this towards x+: the way the lid is shifted while it comes down (storyboard_v2c.py)
    gnd_ridge=0.7,           # shallow relief in the GND bar edge at the ridge inside the lid where its low and high halves meet (0 = none)
    lid_gap=1.0,             # smallest gap wanted between the printed lid and a rigid part it passes on its way down (7g: printed-lid tolerance)
    deck_x0=62.65, deck_x1=260.95,   # input deck side edges: x0 = OUT1-4 well wall 61.6 + 1.05, x1 = lid screw post 260.67 + 1.4 shift - 1.12
    carrier_trim=0.4,        # off both end faces (x) of the riser carrier: 0.6 -> 1.0 to the well wall in the lid; thinnest web 1.6 (min 1.52)
    bar_t=5.0, batt_w=20.0, batt_yc=-63.5, gnd_w=15.0, gnd_yc=-5.0,   # copper bars (C110) 20x5 / 15x5
    boss6_af=13.0, boss4_d=9.5, boss4_flats=8.0, lug_t=2.0,
    bay_floor_top=19.2,
    out_lug_t=1.0, out_lug_w=8.0, out_lug_L=14.0, out_barrel_d=5.6, out_barrel_L=6.0, out_wire_d=4.2,   # Phoenix 3240083 C-RC 6/M4 DIN: re-measured from the maker STEP in ring_lug_local() (revC; revB drew L 17.5 / barrel 6.0 from catalogue dims); 10 AWG GXL OD 4.2 ASSUMED
    out_seat_lo=19.0, out_seat_hi=29.0,                       # OUT1-4 lug seat tops: west pair low tier, east pair high tier (d1a / e1a)
    riser_r=4.0, riser_foot=4.0, pocket_d=5.0, ear_t=5.0, riser_d=8.5, riser_root_r=0.5, riser_foot_r=3.75,   # v2c: foot arm R3.75 (v2b R4): G10 web between neighbouring key slots 1.8 (was 1.3 < 1.52 composite minimum)   # v2c: seat 8.5 from the T centre (all four), R0.5 column-root fillet
    wireway_y0=-47.2, wireway_y1=-19.3,
    corner_r=14.0, draft_deg=6.0, shoulder_z=10.0, shoulder_in=2.0,
    ribbon_w=28.0, ribbon_t=4.0,
    lid_cb_d=8.0,            # v2c: M4 counterbore DIN 974-1 (v2b 7.5)
    nut_washer_t=2.28,       # TE 2414-001-2486 lock washer thickness (TE CAD: 2.28)
)
Z_BOT = P["ped_h"] + P["pad_t"]; T_PCB = 1.769872; Z_TOP = Z_BOT + T_PCB
X0 = {"B": 0.0}; X0["A1"] = 111.39 + P["gap_boards"]; X0["A2"] = X0["A1"] + 72.39 + P["gap_boards"]
def W(n, xk, yk): return (X0[n] + xk + 37.846, -(yk + 33.274))

# ---------------- boards (own STEP files from our KiCad, export_boards.ps1) ----------------
stepA = import_step(os.path.join(BOARDS, "board-A.step"))
stepB = import_step(os.path.join(BOARDS, "board-B.step"))
stepI = import_step(os.path.join(BOARDS, "input-board.step"))
def tall_near(s, cx0, cy0, rxy, zmin_keep):
    """v2b stripped the J3 DT15 / J6 Micro-Fit bodies from Grok's board STEPs; our boards have wire pads there (a1a / a2b),
    so nothing may stand there now: count what would have been stripped (expect 0)"""
    n = 0
    for so in s.solids():
        b = bbx(so); cx, cy = (b.xmin + b.xmax) / 2, (b.ymin + b.ymax) / 2
        if abs(cx - cx0) < rxy and abs(cy - cy0) < rxy and (b.zmax > zmin_keep or b.zmin < -0.5) and b.xlen < 70: n += 1
    return n
dA, dB = tall_near(stepA, 0.0, 0.0, 16.0, 6.0), tall_near(stepB, -1.5, 1.5, 4.5, 3.0)
part("CPDM-PCB-A", stepA, "Main board A (8 x 7.5 A outputs + inputs)", "dingoPDM v7.5 derived, J3 as wire pads (a1a); KiCad hardware/board-a, STEP by export_boards.ps1",
     "FR4 4-layer PCB assembly", "board", source="hardware/board-a/DingoPDM.kicad_pcb")
part("CPDM-PCB-B", stepB, "Main board B (4 x 31 A + 4 x 15 A outputs)", "dingoPDM-Max derived, J6 as wire pads (a2b); KiCad hardware/board-b-max, STEP by export_boards.ps1",
     "FR4 4-layer PCB assembly", "board", source="hardware/board-b-max/dingoPDM-Max.kicad_pcb")
# since 2026-11-24 the KiCad board carries J2's maker model too (hardware/input-board/Models/430451200.stp). J2 stays its own part here
# (vendor-J2, below), so take it out of the board or it is in the box twice.
_j2 = [s for s in stepI.solids() if s.bounding_box().max.Z > 8.0 and s.volume > 500]
assert len(_j2) <= 1 and all(abs(s.bounding_box().center().Y + 16.5) < 0.1 for s in _j2), ("input board: J2 body", len(_j2))      # none: a board file taken back from a release
if _j2: stepI = Compound([s for s in stepI.solids() if s.volume != _j2[0].volume or s.bounding_box().max.Z <= 8.0])
part("CPDM-PCB-IN", stepI, "Input board (8 inputs)", "KiCad hardware/input-board, STEP by export_boards.ps1; J2 Molex 43045-1200 placed as its own part",
     "FR4 PCB assembly", "board", source="hardware/input-board/input-board.kicad_pcb")
item("board-B", "CPDM-PCB-B", [L(X0["B"] + 37.846, -33.274, Z_BOT)], (0.1, 0.45, 0.15))
item("board-A1", "CPDM-PCB-A", [L(X0["A1"] + 37.846, -33.274, Z_BOT)], (0.1, 0.45, 0.15))
item("board-A2", "CPDM-PCB-A", [L(X0["A2"] + 37.846, -33.274, Z_BOT)], (0.1, 0.45, 0.15))
IN_X = {"IN3": 64.0, "IN1": 130.0, "IN2": 196.0}; IN_Y_N = -14.6               # Grok b input-board placement, unchanged
z_deck_bot = Z_TOP + P["so_m3_len"]; z_deck_top = z_deck_bot + P["deck_t"]; Z_IN = z_deck_top + P["in_boss"]
def in_hole(n, hx, hy): return (IN_X[n] + hy, IN_Y_N - 66.0 + hx)
for n, x in IN_X.items():
    item(f"input-board-{n}", "CPDM-PCB-IN", [L(x, IN_Y_N - 66.0, Z_IN, rz=90)], (0.1, 0.35, 0.55))
# input-board J2 = Molex 43045-1200 (maker STEP). Footprint at (10, 24) rot 90 on the input board (KiCad, pads 1-6 at local
# y 0, 7-12 at y 3, pitch 3 along x). Molex model: Y up from the board, +Z toward the mating face, pin rows at Z -8.92 / -11.92,
# pins at X -7.5..7.5 -> footprint 3-D frame (x, y up-screen, z up): (7.5 - X, Z + 8.92, Y); then rot 90 about z to (10, -24).
_t = gp_Trsf(); _t.SetValues(-1, 0, 0, 7.5, 0, 0, 1, 8.92, 0, 1, 0, 0)
M_MOLEX = L(10.0, -24.0, 1.51, rz=90) * Location(_t)
molex = import_step(os.path.join(VENDOR, "Molex_43045-1200", "430451200.stp"))
part("43045-1200", molex, "Molex Micro-Fit 3.0 header 2x6 right angle (input board J2)", "Molex 43045-1200, fitted on the input board by the PCB assembler",
     "PA (UL94V-0), tin contacts", "bought", maker="Molex", source="molex.com part 430451200, STEP AP242")
item("vendor-J2-Molex-43045-1200", "43045-1200", [L(x, IN_Y_N - 66.0, Z_IN, rz=90) * M_MOLEX for x in IN_X.values()], (0.15, 0.15, 0.15))

# ---------------- footprint ----------------
ec = P["edge_clear"]
LX0 = -ec; LX1 = X0["A2"] + 72.39 + ec; LY1 = ec; LY0 = P["lid_y0"]
pt = P["plate_t"]; zf0 = -pt - P["fin_h"]; zfoot = zf0 - P["foot_h"]
def box(x0, x1, y0, y1, z0, z1):
    x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1)); z0, z1 = sorted((z0, z1))
    return Solid.make_box(x1 - x0, y1 - y0, z1 - z0, Plane(origin=(x0, y0, z0)))
def cyl(d, p0, Lc, axis=(0, 0, 1)):
    return Solid.make_cylinder(d / 2, Lc, Plane(origin=p0, z_dir=axis))
def hexp(af, p0, Lh, axis=(0, 0, 1), rot=30.0):
    return extrude(Plane(origin=p0, z_dir=axis) * Rot(0, 0, rot) * RegularPolygon(af / 2 / math.cos(math.pi / 6), 6), amount=Lh).solid()
def dblock(x0, x1, y0, y1, z0, z1, r=8, draft=0.0, tf=0.0):
    w, h = x1 - x0, y1 - y0
    sk = Pos((x0 + x1) / 2, (y0 + y1) / 2, z0) * RectangleRounded(w, h, min(r, w / 2 - 0.5, h / 2 - 0.5))
    s = extrude(sk, amount=z1 - z0, taper=draft).solid()
    if tf: s = s.fillet(tf, s.faces().sort_by(Axis.Z)[-1].edges())
    return s
def dround(cx, cy, d, z0, z1, draft=0.0, tf=0.0):
    s = extrude(Pos(cx, cy, z0) * Circle(d / 2), amount=z1 - z0, taper=draft).solid()
    if tf: s = s.fillet(tf, s.faces().sort_by(Axis.Z)[-1].edges())
    return s
def tube(pts, d):
    """round wire/cable as a chain of cylinders + spheres through pts"""
    s = None
    for a, b in zip(pts[:-1], pts[1:]):
        a, b = Vector(*a), Vector(*b); Lt = (b - a).length
        c = Solid.make_cylinder(d / 2, Lt, Plane(origin=a, z_dir=(b - a).normalized())).fuse(Solid.make_sphere(d / 2).translate(b))
        s = c if s is None else s.fuse(c)
    return s.fuse(Solid.make_sphere(d / 2).translate(Vector(*pts[0])))
def ribbon(pts, w, t):
    """flat taped wire ribbon (width w horizontal, thickness t) through pts: chain of oriented boxes"""
    s = None
    for a, b in zip(pts[:-1], pts[1:]):
        a, b = Vector(*a), Vector(*b); d = b - a; Lr = d.length
        side = Vector(0, 0, 1).cross(d.normalized())
        if side.length < 1e-6: side = Vector(1, 0, 0)
        side = side.normalized(); up = d.normalized().cross(side)
        pl = Plane(origin=a - side * (w / 2) - up * (t / 2), x_dir=side, z_dir=d.normalized())
        seg = Solid.make_box(w, t, Lr + t, Plane(origin=pl.origin, x_dir=side, z_dir=d.normalized())).translate(-d.normalized() * (t / 2))
        s = seg if s is None else s.fuse(seg)
    return s
sink = dblock(LX0, LX1, LY0, LY1, -pt, 0, r=P["corner_r"])
PED = {"A": [(-1.905, 13.132, 11.379, 14.021), (-1.981, 10.922, -13.970, -11.227)],
       "B": [(-12.22, 12.32, 11.15, 14.07), (-12.22, 12.32, -14.07, -11.15), (53.623, 56.265, -27.415, 46.417)]}
pads = []
for n in ("B", "A1", "A2"):
    for (a, b, c, d) in PED["B" if n == "B" else "A"]:
        (xa, ya), (xb, yb) = W(n, a - 1.5, c - 1.5), W(n, b + 1.5, d + 1.5)
        sink = sink.fuse(box(xa, xb, ya, yb, 0, P["ped_h"])); pads.append((min(xa, xb), max(xa, xb), min(ya, yb), max(ya, yb)))
HOLES_AB = {"H1": (-33.02, 21.59), "H2": (26.67, -21.59), "H3": (-21.082, -21.59), "H4": (26.67, 21.59)}
HOLES_B = {"H5": (69.044, -10.684), "H6": (69.044, 35.896)}
BOSS = []
for n in ("B", "A1", "A2"):
    hs = dict(HOLES_AB); hs.update(HOLES_B if n == "B" else {})
    for h, (x, y) in hs.items(): BOSS.append((n, h, W(n, x, y)))
for n, h, (X, Y) in BOSS: sink = sink.fuse(cyl(6.0, (X, Y, 0), Z_BOT))
# revD (cadfetch4): board-mount boss M3 tap 6.0 -> 6.5 deep (drill 2.5 x 8 unchanged, modelled at tap-drill size): the board
# screws M3 x 8 reach 8 - 1.77 board = 6.23 below the boss face (0.23 past the old 6.0 tap); 6.5 keeps 0.27 thread beyond the
# tip and leaves 1.5 = 0.5 D unthreaded drill below it (CNC-THREAD-RELIEF). Engagement 6.23 = 2.08 D (CNC-THREAD-DEPTH >= 1.5 D).
BOSS_TAP, BOSS_DRILL, BOARD_SCREW_L = 6.5, 8.0, 8.0
for n, h, (X, Y) in BOSS: sink = sink.cut(cyl(2.5, (X, Y, Z_BOT - BOSS_DRILL), BOSS_DRILL + 0.01))
BOSS_INFO = dict(tap=BOSS_TAP, drill=BOSS_DRILL, board_screw_thread=round(BOARD_SCREW_L - T_PCB, 3), relief=BOSS_DRILL - BOSS_TAP)
assert 1.5 * 3 <= BOARD_SCREW_L - T_PCB <= BOSS_TAP and BOSS_DRILL - BOSS_TAP >= 0.5 * 3 - 1e-9, ("board screw vs boss tap", BOSS_INFO)

# ---------------- feet (reinforced): hex AF24 posts with two webs along the plate edges ----------------
FEET = [(LX0 + 14, LY0 + 14, 1, 1), (LX0 + 14, LY1 - 14, 1, -1), (LX1 - 14, LY0 + 14, -1, 1), (LX1 - 14, LY1 - 14, -1, -1)]
feet = None; foot_keepout = []; FOOTSOL = []
for (X, Y, sx, sy) in FEET:
    f = hexp(P["foot_af"], (X, Y, zfoot), -zfoot - pt + 0.01)
    f = f.fuse(box(X, X + sx * P["foot_web_L"], Y - P["foot_web_t"] / 2, Y + P["foot_web_t"] / 2, zf0, -pt))
    f = f.fuse(box(X - P["foot_web_t"] / 2, X + P["foot_web_t"] / 2, Y, Y + sy * P["foot_web_L"], zf0, -pt))
    feet = f if feet is None else feet.fuse(f); FOOTSOL.append(isect(f, box(X - 40, X + 40, Y - 40, Y + 40, zfoot - 1, -pt)))   # revD: each foot's region (below the plate underside) -> its own part
    foot_keepout.append(box(X - 15 * sx, X + sx * (P["foot_web_L"] + 3), Y - 15 * sy, Y + sy * (P["foot_web_L"] + 3), zf0 - 1, -pt))
# ---------------- fins + fans ----------------
fe = P["fin_edge"]; fan_info = {}; PRE_SCR = []
if VAR == "F1":
    # Grok's straight east-west fins, stopped at a fan bay at the east end; 2 x Sunon 30x30x10 inside the outline, push west
    bay_x0 = LX1 - fe - 18.0
    fins = []
    y = LY0 + fe
    while y + P["fin_t"] <= LY1 - fe + 1e-6:
        fins.append(box(LX0 + fe + 16, bay_x0 + 1.0, y, y + P["fin_t"], zf0, -pt)); y += P["fin_pitch"]   # v2c: fins run into the fan wall (v2b left a 1 mm slot, narrower than any cutter)
    finf = Compound(fins)
    fan_y = [(LY0 + LY1) / 2 - 16, (LY0 + LY1) / 2 + 16]
    fan_z = zf0 + 14.5   # v2c: 0.5 lower than v2b, so the upper M3 fan-screw heads (dk 5.5 at +12) clear the plate underside by 0.75 (head rule; was 0.25)
    wall_x = bay_x0 + 1.0                                         # 3 mm fan wall (part of the sink), fans bolt to its east face
    # revD (fan-screw engagement, CNC-THREAD-DEPTH): the wall grows 3 mm WEST (its east face, the fans and the fan screws' heads
    # stay put), 3.0 -> 6.0 thick, so the M3 taps run 6.0 through: M3 x 16 gives 5.6 thread (1.87 D >= 1.5 D) and ends 0.4 short
    # of the west face; a through tap needs no blind-hole relief. Local bosses / columns were rejected: behind a 3-axis cut from
    # the fin tips the lower-corner bosses leave an undercut or close whole fin channels at the fan holes. The fins just meet
    # the wall 3 mm further west; the air holes and notches run through the full 6.0, cutting the fin ends inside them.
    FW_T = P.get("fan_wall_t", 6.0); FW_X0 = wall_x + 3.0 - FW_T
    fwall = box(FW_X0, wall_x + 3.0, LY0 + fe + 8, LY1 - fe - 8, zf0, -pt)
    for fy in fan_y:
        hole = cyl(28.0, (FW_X0 - 1, fy, fan_z), FW_T + 2.0, (1, 0, 0)).fuse(box(FW_X0 - 1, wall_x + 4, fy - 6, fy + 6, zf0 - 1, fan_z - 10))   # revD: notch top fan_z - 10 (was - 13, which left a 0.35 sliver under the bore at the notch edges, circle at y +/-6 is fan_z - 12.65); v2c: 12 wide notch from the fin tips into the hole (v2b left a 0.5 / 1.0 bridge under it); the screw corners keep >= 1.25
        fwall = fwall.cut(hole); finf = finf.cut(isect(hole, box(FW_X0, wall_x + 4, LY0, LY1, zf0 - 2, 0)))   # fins cut only inside the wall: their ends stay flush with its west face
    finf = finf.fuse(fwall)
    for fy in fan_y:                                              # rev H / D: cut after the fins are on. Cut from the wall alone, a fin end that runs into the wall filled half of the south fan's four holes again (3 mm deep)
        for dy in (-12, 12):
            for dz in (-12, 12): finf = finf.cut(cyl(2.5, (FW_X0 - 1, fy + dy, fan_z + dz), FW_T + 2.0, (1, 0, 0)))   # M3 tap drill 2.5, tapped through 6.0 (Sunon hole pitch 24)
    fan_info = dict(kind="2 x Sunon MF30101V1-1000U-A99", x=(wall_x + 3.0, wall_x + 13.0), y=fan_y, z=fan_z)
else:
    FCX, FCY = 150.0, -52.0
    ft = 2.5; r0 = 31.0
    xs0, xs1, ys0, ys1 = LX0 + fe, LX1 - fe, LY0 + fe, LY1 - fe
    fins = []
    def spiral_dense(theta0, rstart, step=2.0):
        pts = []; r = rstart
        while True:
            th = theta0 + 0.55 * math.log(r / r0)
            x, y = FCX + r * math.cos(th), FCY + r * math.sin(th)
            if not (xs0 + 1 < x < xs1 - 1 and ys0 + 1 < y < ys1 - 1): break
            pts.append((x, y)); r += step
        return pts
    def fin_from(pts):
        c = Spline(*[Vector(x, y, -pt) for (x, y) in pts])
        w2 = Wire([c]).offset_2d(ft / 2, kind=Kind.ARC, side=Side.BOTH, closed=False)
        sol = Solid.extrude(Face(w2), Vector(0, 0, zf0 + pt))
        try:
            sol = sol.fillet(1.0, sol.faces().sort_by(Axis.Z)[0].edges())
        except Exception:
            pass
        return sol
    N = 24; fin_len = 0.0
    for i in range(N):
        p = spiral_dense(2 * math.pi * i / N, r0)
        if len(p) > 3: fins.append(fin_from(p)); fin_len += sum(math.dist(a_, b_) for a_, b_ in zip(p[:-1], p[1:]))
        p = spiral_dense(2 * math.pi * (i + 0.5) / N, 62.0)
        if len(p) > 3: fins.append(fin_from(p)); fin_len += sum(math.dist(a_, b_) for a_, b_ in zip(p[:-1], p[1:]))
    fan_info["fin_len_total_mm"] = round(fin_len, 1); fan_info["fin_t"] = ft; fan_info["N"] = N
    psi = math.atan(0.55)
    fan_info["min_channel_mm"] = round(min(r0 * 2 * math.pi / N * math.cos(psi), 62.0 * math.pi / N * math.cos(psi)) - ft, 2)
    finf = Compound(fins)
    pocket = dblock(FCX - 31.5, FCX + 31.5, FCY - 31.5, FCY + 31.5, zf0 - 1, zf0 + 18.0, r=4.0)
    fan_info.update(kind="1 x Noctua NF-A6x15 PWM", c=(FCX, FCY), z_bottom=zf0 + 2.0, z_top=zf0 + 18.0)
finf = finf.cut(*foot_keepout) if foot_keepout else finf
sink = sink.fuse(finf, feet)
if VAR == "F2":
    sink = sink.cut(pocket)
    for dx in (-25, 25):
        for dy in (-25, 25):
            sink = sink.fuse(cyl(8.0, (FCX + dx, FCY + dy, zf0 + 18.0), -pt - zf0 - 18.0))
            sink = sink.cut(cyl(2.5, (FCX + dx, FCY + dy, zf0 + 17.9), 8.0))
    z_apex = fan_info["z_top"] + 1.5; Hc = -pt - z_apex; Rc = 29.0; rt = 1.0
    prof = [(Rc - (Rc - rt) * math.cos(ph), z_apex + Hc * math.sin(ph)) for ph in [math.pi / 2 * i / 24 for i in range(25)]]
    sp = Spline(*[Vector(FCX + r_, FCY, z_) for (r_, z_) in prof])
    wr = Wire([Line((FCX, FCY, z_apex), (FCX + rt, FCY, z_apex)), sp,
               Line((FCX + Rc, FCY, -pt), (FCX, FCY, -pt)), Line((FCX, FCY, -pt), (FCX, FCY, z_apex))])
    cone = revolve(Face(wr), Axis((FCX, FCY, 0), (0, 0, 1)), 360).solid()
    try:
        cone = cone.fillet(0.9, cone.faces().sort_by(Axis.Z)[0].edges())
    except Exception:
        pass
    cone = cone.cut(cyl(4.0, (FCX, FCY, -pt - 4.2), 4.3))
    sink = sink.cut(cyl(3.4, (FCX, FCY, -pt - 0.1), pt + 0.2))
    sink = sink.cut(Solid.make_cone(3.4 / 2, 6.6 / 2, 1.6, Plane(origin=(FCX, FCY, -1.6))))
    flow_cone = cone
    fan_info.update(cone=dict(profile="reverse velocity stack, quarter-ellipse concave flare", R=Rc, tip_r=rt, H=round(Hc, 2), apex_gap=1.5, z_apex=round(z_apex, 2)))
for (X, Y, sx, sy) in FEET:
    sink = sink.cut(cyl(6.6, (X, Y, zfoot - 1), -zfoot + 2))           # M6 clearance, bolt-through mounting
LID_SCREWS = []
nx = 5
for i in range(nx):
    X = LX0 + 30 + i * (LX1 - LX0 - 60) / (nx - 1); LID_SCREWS += [(X, LY1 - 5.0)]
LID_SCREWS += [(X, LY0 + 5.0) for X in (20.0, 66.0, 147.0, 222.0, LX1 - 20.0)]
LID_SCREWS += [(LX0 + 5.0, (LY0 + LY1) / 2), (LX1 - 5.0, (LY0 + LY1) / 2)]
for (X, Y) in LID_SCREWS:
    sink = sink.cut(cyl(4.5, (X, Y, -pt - 1), pt + 2)); sink = sink.cut(cyl(P["lid_cb_d"], (X, Y, -pt - 1), 5.0))   # counterbore to Z -4
# ---------------- revD: feet split off the sink as their own parts (Dan 2026-11-20: they cover the 4 corner lid screws) ----------------
# Each foot keeps its revC shape and place (hex AF24 post + 2 webs, M6 bolt-through hole; the SE foot keeps the 1 mm lid-screw
# counterbore pocket). Feet are 180-deg pairs: SW / NE = CPDM-ENC-112, SE / NW = CPDM-ENC-113 (webs mirror each other, so one
# part number cannot serve all four; the NW instance gets the SE pocket as a dummy 1 mm recess). Each foot: 2 x M3 x 12 ISO 4762
# from below (head seat 7.5 below the plate: cbore 6.5, clearance 3.4) into M3 taps in the plate (4.5 = 1.5 D thread + 1.5
# relief, 2 mm floor), on the foot diagonal at r foot_scr_r (CPDM-ENC-112: 10 deg off it, see below); the M6 hole stays for the car mount.
foot_w = [isect(sink, fs) for fs in FOOTSOL]
sink = sink.cut(Compound(FOOTSOL))
FOOT_H = -pt - (12.0 - 4.5); FOOT_SCREWS = []
for i, (X, Y, sx, sy) in enumerate(FEET):
    # rev H / D: the pair of CPDM-ENC-112 (SW / NE) is turned 10 deg off the diagonal: the NE foot's inner tap was 2.70 from the tap of board A2 hole
    # H2's boss above it (0.2 between the two drills, both 2 mm deep into the same plate zone); now 4.09, 1.59 between them
    a_ = math.radians(45.0 - (P["foot_scr_turn"] if i in (0, 3) else 0.0)); u = (sx * math.cos(a_), sy * math.sin(a_))
    for sgn in (1, -1):
        x, y = X + sgn * P["foot_scr_r"] * u[0], Y + sgn * P["foot_scr_r"] * u[1]
        sink = sink.cut(cyl(2.5, (x, y, -pt - 0.01), 6.01))                              # M3 tap drill 2.5 x 6 (thread 4.5)
        foot_w[i] = foot_w[i].cut(cyl(3.4, (x, y, zfoot - 1), -pt - zfoot + 2)).cut(cyl(6.5, (x, y, zfoot - 1), FOOT_H - zfoot + 1))
        FOOT_SCREWS.append((i, x, y)); screw("M3", 12.0, L(x, y, FOOT_H, rx=180), "feet")
# revD (cadfetch4): the cable-tie mounts are screwed on (McMaster-Carr 1722N12, ETFE, -59..168 C; see "tie mounts" below) with
# ISO 7380-1 M3 x 6 button screws: seat on the mount floor 1.27 above the plate, so 6 - 1.27 = 4.73 thread in the plate (1.58 D).
# Blind M3 tap 5.0 deep from the plate top, drill 2.5 x 6.5 (relief 1.5 = 0.5 D; drill >= 1.25 x tap; 1.5 plate floor left
# above the fin channels), modelled at tap-drill size.
# revF: the east mount moves from x 140 to x 90 (board A1's right-angle USB-C plug now sits at x 131..143, y -98..-109).
TIE_PTS = [(60.0, -110.5), (90.0, -110.5)]; TIE_FLOOR = 1.27; TIE_SCREW_L = 6.0; TIE_TAP = 5.0; TIE_DRILL = 6.5
for (x, y) in TIE_PTS: sink = sink.cut(cyl(2.5, (x, y, -TIE_DRILL), TIE_DRILL + 0.01))
assert 1.5 * 3 <= TIE_SCREW_L - TIE_FLOOR <= TIE_TAP and TIE_DRILL - TIE_TAP >= 0.5 * 3 and TIE_DRILL >= 1.25 * TIE_TAP and pt - TIE_DRILL >= 0.762, "tie-mount tap"
# revF (job wires2): the USB hub (Adafruit 5997) moves from the west end (it stood 1.5 mm in front of board B's USB-C socket) to
# the front strip under X2: PCB long side along x, upstream USB-C socket to the east, so a straight plug + cable fits towards the
# bulkhead and the three board sockets are free for right-angle plugs. HUB_AT = world x of the PCB's west edge, y of its north
# edge, z of its underside (on the 4 mm spacers). It is now screwed down: 4 x ISO 4762 M2 x 10 through the hub's 2.5 mm holes and
# the spacers into blind M2.5 taps (drill 2.05 x 7.2, tap 6.5; 6.43 thread = 2.6 D; 0.8 plate left). wires4: M2.5 to suit the
# hub's 2.5 mm holes and the M2.5 spacers; the ISO 4762 M2.5 row was added to screw_dimensions.csv (wires2 used M2).
import harness_paths_v2c as HP
HUB_AT = (152.0, -103.0, 4.0); HUB_F = HP.hub_frame(dict(HUBF=HUB_AT)); HUB_SCREW_L = 12.0; HUB_TAP = 6.5; HUB_DRILL = 7.2
for (x, y) in HUB_F["holes"]: sink = sink.cut(cyl(2.05, (x, y, -HUB_DRILL), HUB_DRILL + 0.01))
assert 2 * 2.5 <= HUB_SCREW_L - 1.57 - HUB_AT[2] <= HUB_TAP and pt - HUB_DRILL >= 0.762 and min(math.dist(h, q) for h in HUB_F["holes"] for q in TIE_PTS + list(globals().get("LID_SCREWS", []))) > 6.0, "hub screw holes"
# revD (cadfetch5, coordinator / harness PR #121): sealed pass-through for the two fans' leads (2 x 28 AWG UL1571 per fan) from
# the fin bay into the box: McMaster-Carr 8183K5 liquid-tight brass cord grip M6 (cord 0.08-0.13 in = 2.0-3.3 mm, IP68 / IP69K,
# -18..99 C, UL 94 V-0; the smallest metric cord grip McMaster lists, 2026-11-20), the 4 leads bundled in adhesive-lined heat
# shrink to a round 2.0-3.3 mm where the seal grips (harness item). It screws from the box side into an M6 x 1 thread tapped
# THROUGH the 8 mm plate (drill 5.0 through; a through tap needs no relief), O-ring on the flat plate top; the supplied locknut
# is not fitted (the 4.85 thread is shorter than the plate). Spot: the dead corner of the fan bay south of the south fan (no fin
# channel and no fan inlet face is crossed; the leads come up beside the fan frame): x centred between the fan wall's east face
# and the SE foot's web; y = -101.1, between board A2's south edge inside the box (y -95.25 at x 250: the gland, r 4.4 over its
# hex corners, keeps 1.25 from it; cadfetch5 distance scan of the placed breps) and the SE foot's hex under the plate (vertex
# towards +y; the hole edge keeps 1.4 from it). The gland goes in with the heat-sink subassembly, before the boards, so its
# spanner never meets board A2.
GLAND = None
def _hex_gap(px, py, cx, cy, af, rot=30.0):
    """distance from (px, py) to the outline of hexp(af) centred (cx, cy) (vertices at rot + 60 k, circumradius af / sqrt 3)"""
    R = af / math.sqrt(3); V = [(cx + R * math.cos(math.radians(rot + 60 * k)), cy + R * math.sin(math.radians(rot + 60 * k))) for k in range(6)]
    def seg(a, b):
        ab = (b[0] - a[0], b[1] - a[1]); t = max(0.0, min(1.0, ((px - a[0]) * ab[0] + (py - a[1]) * ab[1]) / (ab[0] ** 2 + ab[1] ** 2)))
        return math.dist((px, py), (a[0] + t * ab[0], a[1] + t * ab[1]))
    return min(seg(V[k], V[(k + 1) % 6]) for k in range(6))
if VAR == "F1":
    sef = FEET[2]                                                     # SE foot (X, Y, sx, sy): web along y at x X +/- web_t/2
    GX = round(((wall_x + 3.0) + (sef[0] - P["foot_web_t"] / 2)) / 2, 3); GY = -101.1
    GLAND = dict(pn="8183K5", at=(GX, GY), thread="M6x1 tapped through the 8.0 plate", drill=5.0, cord_od=(2.03, 3.30), rating_c=(-18, 99),
                 gaps_mm=dict(fan_wall=round(GX - 2.5 - (wall_x + 3.0), 2), foot_web=round(sef[0] - P["foot_web_t"] / 2 - GX - 2.5, 2),
                              fan_frame=round((fan_y[0] - 15.0) - GY - 2.5, 2), foot_hex=round(_hex_gap(GX, GY, sef[0], sef[1], P["foot_af"]) - 2.5, 2),
                              nearest_hole_centre=round(min(math.dist((GX, GY), q) for q in [(x, y) for _, x, y in FOOT_SCREWS] + TIE_PTS + LID_SCREWS), 2)))
    # wall to the nearest foot / tie / lid-screw hole, taking the largest of them (lid-screw counterbore r 4.0) for every one
    GLAND["gaps_mm"]["nearest_hole_wall_min"] = round(GLAND["gaps_mm"]["nearest_hole_centre"] - 2.5 - P["lid_cb_d"] / 2, 2)
    assert min(GLAND["gaps_mm"][k] for k in ("fan_wall", "foot_web", "fan_frame", "foot_hex", "nearest_hole_wall_min")) >= 1.0, ("fan-lead gland spot", GLAND)
    sink = sink.cut(cyl(5.0, (GX, GY, -pt - 0.01), pt + 0.02))         # M6 x 1 tap drill 5.0 through (thread modelled at drill size)
FOOT_PN = {0: ("CPDM-ENC-112", 0.0), 3: ("CPDM-ENC-112", 180.0), 2: ("CPDM-ENC-113", 0.0), 1: ("CPDM-ENC-113", 180.0)}
FOOT_VOL = {i: round(one(f).volume, 2) for i, f in enumerate(foot_w)}
for i, pn_ in ((0, "CPDM-ENC-112"), (2, "CPDM-ENC-113")):
    X, Y = FEET[i][:2]
    part(pn_, one(foot_w[i]).moved(Location((-X, -Y, pt))), f"Foot {'SW / NE' if i == 0 else 'SE / NW'} (heat sink)",
         "hex AF24 x 40 post + 2 webs 4 x 20, M6 bolt-through (car mount), 2 x M3 cbore 6.5 for the foot screws" + ("; 1 mm lid-screw pocket" if i == 2 else ""), "6061-T6 aluminium", "made")
for pn_, nm_ in (("CPDM-ENC-112", "heat-sink-foot-112"), ("CPDM-ENC-113", "heat-sink-foot-113")):
    item(nm_, pn_, [L(FEET[i][0], FEET[i][1], -pt, rz=rz) for i, (p_, rz) in FOOT_PN.items() if p_ == pn_], (0.62, 0.62, 0.68))
made("heat-sink", f"CPDM-ENC-101-{VAR}", sink, (0.72, 0.72, 0.76), f"Heat sink / base {VAR}",
     "3-axis machined base: plate 8, fins + fan wall, 7 pedestals 3.14 high under the switch footprints (gap pads on top), "
     "14 x dia 6 x 4 mm heat sink bosses under the boards (M3 tap 6.5 deep, drill 2.5 x 8), 12 lid-screw counterbores, 4 x M6 + 8 x M3 foot mounts (feet CPDM-ENC-112 / -113 separate), "
     "2 x M3 tap 5 deep (drill 2.5 x 6.5) for the screw-on tie mounts" + ("; M6 x 1 tapped through (drill 5.0) for the fan-lead cord grip" if GLAND else ""), "6061-T6 aluminium")
if VAR == "F2":
    made("flow-cone-PA12", "CPDM-ENC-111", flow_cone, (0.22, 0.22, 0.25), "Flow cone (F2)", "reverse-velocity-stack flare, M3 heat-set insert", "MJF PA12")
    screw_csk = Solid.make_cone(1.5, 3.0, 1.5, Plane(origin=(0, 0, -1.5))).fuse(cyl(3.0, (0, 0, -12.0), 10.5))
    part("ISO10642-M3x12", screw_csk, "Countersunk socket screw ISO 10642 M3 x 12", "envelope", "18-8 stainless steel", "bought", maker="ISO 10642")
    item("screws_CSK-M3-0.5_x_12_(ISO_10642)", "ISO10642-M3x12", [L(FCX, FCY, 0)], (0.35, 0.35, 0.38))
# revD: gap pads = one part number per pedestal outline (7 pads, 4 outlines), modelled flat as installed (0.86 = 15 % compression of
# Bergquist GAP PAD TGP 3000, 0.040" / 1.016 mm, 3.0 W/m-K, > 3000 VAC; TGP 3000 data sheet; deflection range: Parker
# Chomerics THERM-A-GAP guide "typical deflection ... approximately 5-20%" (no TGP 3000 deflection data published: ASSUMED 15 %))
# 2026-12-24 (ADR-2026-12-24-gap-pad-overhang): every pad is cut LARGER than its pedestal and sits centred on it, so the live
# copper just past the pedestal edges (T1-T4 solder pads 0.90 away, masked copper 0.825) faces the pad and not bare aluminium.
# The squeezed contact on the pedestal is unchanged. PAD_CUT: pedestal outline -> cut size; symmetric, so a pad cannot go on the
# wrong way round. PAD_TOL = half of Bergquist's cut tolerance at 0.040 in (+/-0.035 in on length / width, selection guide);
# PAD_PLACE = hand placement (ASSUMED). The build stops if, with both used up, uncovered copper could come nearer than PAD_AIR
# to a pedestal, a T1-T4 solder pad is not covered, or a pad could ride up on a board boss (that would lift the board).
PAD_CUT = {(27.54, 5.92): (35.0, 15.0), (5.64, 76.83): (11.5, 83.0), (18.04, 5.64): (24.0, 11.5), (15.9, 5.74): (22.0, 11.5)}
PAD_TOL, PAD_PLACE, PAD_AIR, CU_T = round(0.035 * 25.4 / 2, 3), 0.45, 2.0, 0.035   # mm
pad_need = math.sqrt(PAD_AIR ** 2 - (P["pad_t"] - CU_T) ** 2)                            # sideways, copper face to pedestal top edge
OUT_PADS = [W("B", sx * 12 + dx, sy * 4.75 + dy) for sx in (1, -1) for sy in (1, -1) for dx in (2.935, -2.935) for dy in (2.935, -2.935)]   # 74650074R solder pads dia 3.2
PADPN = {}; PAD_INFO = {}
for (x0_, x1_, y0_, y1_) in pads:
    k = (round(x1_ - x0_, 2), round(y1_ - y0_, 2)); cx_, cy_ = (x0_ + x1_) / 2, (y0_ + y1_) / 2; (w_p, h_p) = PAD_CUT[k]
    if k not in PADPN: PADPN[k] = (f"CPDM-ENC-110-{len(PADPN) + 1}", [])
    PADPN[k][1].append(L(cx_, cy_, P["ped_h"]))
    over = (round((w_p - (x1_ - x0_)) / 2, 3), round((h_p - (y1_ - y0_)) / 2, 3)); slack = PAD_TOL + PAD_PLACE
    near = [q for q in OUT_PADS if math.dist(q, (min(max(q[0], x0_), x1_), min(max(q[1], y0_), y1_))) - 1.6 < pad_need]
    boss_gap = min(math.dist((X, Y), (min(max(X, cx_ - w_p / 2), cx_ + w_p / 2), min(max(Y, cy_ - h_p / 2), cy_ + h_p / 2))) - 3.0 for _, _, (X, Y) in BOSS)
    cover = min([min(w_p / 2 - abs(q[0] - cx_), h_p / 2 - abs(q[1] - cy_)) - 1.6 for q in near], default=None)   # pad past the solder pads
    assert min(over) - slack >= pad_need and (cover is None or cover >= PAD_TOL) and boss_gap >= slack, ("gap pad overhang", k, over, cover, boss_gap)
    PAD_INFO.setdefault(PADPN[k][0], []).append(dict(pedestal=k, cut=(w_p, h_p), past_edge=over, solder_pads_covered=len(near), past_solder_pads=None if cover is None else round(cover, 3), to_board_boss=round(boss_gap, 3)))
assert sum(d_["solder_pads_covered"] for v_ in PAD_INFO.values() for d_ in v_) == 8, "the 8 T1-T4 solder pads beside the pedestals"
print("gap pads", round(pad_need, 3), PAD_INFO)
for k, (pn_, locs_) in PADPN.items():
    (w_p, h_p), (ox, oy) = PAD_CUT[k], PAD_INFO[pn_][0]["past_edge"]
    part(pn_, box(-w_p / 2, w_p / 2, -h_p / 2, h_p / 2, 0, P["pad_t"]), f"Gap pad {w_p:g} x {h_p:g}",
         f"Bergquist GAP PAD TGP 3000 0.040 in, sheet GP3000S30-0.040-02-0816 (1.016 free, {P['pad_t']:g} on the pedestal = 15 % compression), cut {w_p:g} x {h_p:g}, centred on the {k[0]:g} x {k[1]:g} pedestal; "
         f"hangs {ox:.2f} / {oy:.2f} over its edges as insulation under live copper: do not trim",
         "Bergquist GAP PAD TGP 3000 (silicone + fiberglass, 3.0 W/m-K, insulating)", "made")
    item(f"gap-pads-{pn_[9:]}", pn_, locs_, (0.95, 0.5, 0.6))

# ---------------- vendor models ----------------
def vstep(rel): return import_step(os.path.join(VENDOR, rel))
if VAR == "F1":
    # Sunon MF30101V1-1000U-A99: maker STEP (DigiKey models/10441405 "Manufacturer Provided", Sunon Creo export
    # MF3010_K201004120G, DigiKey CAD model agreement accepted 2026-11-20). It is a solid envelope (frame outline, 4 x dia 3.2
    # through holes at 24 pitch, no bore / blades): fit only, not for flow. Maker frame: axis +y, faces y 0 / 10.4, centre
    # x = z = 0. Part frame (unchanged): face at x 0 on the fan wall, axis +x, centre (0, 0, 0): maker y -> x, x -> -y.
    f = vstep("Sunon_MF30101V1-1000U-A99/Sunon_MF30101V1-1000U-A99_259_Doc-0175505-7-0.stp")
    f = f.moved(Plane(origin=(0, 0, 0), x_dir=(0, -1, 0), z_dir=(0, 0, 1)).location)
    fb = bbx(f); assert abs(fb.ylen - 30) < 0.05 and abs(fb.zlen - 30) < 0.05 and abs(fb.xmin) < 0.01, ("Sunon STEP frame", fb.xmin, fb.ylen, fb.zlen)
    FAN_T = round(fb.xlen, 3)                                       # 10.4 in the maker STEP (spec nominal 10)
    fan_info["x"] = (wall_x + 3.0, wall_x + 3.0 + FAN_T); fan_info["t_maker_step"] = FAN_T
    part("MF30101V1-1000U-A99", f, "Sunon fan 30 x 30 x 10, 12 V", "Sunon maker STEP (solid envelope, no bore / blades; fit only)",
         "PBT frame", "bought", maker="Sunon", source="digikey.com/en/models/10441405 Manufacturer Provided STEP (259_Doc-0175505-7-0.stp)")
    item("fans-Sunon-MF30101V1", "MF30101V1-1000U-A99", [L(fan_info["x"][0], fy, fan_z) for fy in fan_info["y"]], (0.1, 0.1, 0.1))
    for fy in fan_info["y"]:
        for dy in (-12, 12):
            for dz in (-12, 12):
                if (dy, dz) == (-12, -12): continue   # maker STEP: this corner (maker +x / -z) holds the lead-wire retainer, its hole is partly blocked -> 3 screws per fan (the wall keeps its 4th tapped hole, unused)
                screw("M3", 16.0, L(fan_info["x"][1], fy + dy, fan_z + dz, ry=90), "fan")   # horizontal, head on the fan's east face; revD: M3 x 16 through the maker fan (10.4) -> 5.6 thread in the 6.0 wall (revC: M3 x 12, 1.6 in 3.0)
    fan_info["fan_screw"] = dict(size="M3x16", wall_t=FW_T, thread_mm=round(16.0 - FAN_T, 2), min_thread_mm=4.5)
    assert 16.0 - FAN_T >= 4.5 and 16.0 - FAN_T < FW_T, ("fan screw engagement", 16.0 - FAN_T, FW_T)
else:
    nf = vstep("noctua_NF-A6x15/NF-A6x15_Public-CAD.stp")
    b = bbx(nf.rotate(Axis.X, 90))
    part("NF-A6x15-PWM", nf, "Noctua NF-A6x15 PWM fan", "Noctua public CAD (rendering / integration only)", "", "bought", maker="Noctua")
    item("vendor-fan-Noctua-NF-A6x15", "NF-A6x15-PWM",
         [L(fan_info["c"][0] - (b.xmin + b.xmax) / 2, fan_info["c"][1] - (b.ymin + b.ymax) / 2, fan_info["z_bottom"] - b.zmin, rx=90)], (0.55, 0.35, 0.25))
# X1 / X2 receptacles + mating plugs: TE customer view models, axis local +Z = mating face; local Z -> world -Y, local Y -> world Z
TZ = P["turret_z"]; WALL_IN = LY0 + P["wall"]
YOFF = WALL_IN - 26.16                                               # world Y of the connector local z=0 (mating face)
CONN = {"X1": 108.0, "X2": 186.0}; USB_X = 246.0
TE = {"X1": ("HD34-24-21SN", "HD34-24-21SN/c-hd34-24-21sn-p1-3d.stp", "TE DEUTSCH HD30 receptacle, shell 24, 21 way, sockets, panel nut mount (X1, outputs)"),
      "X2": ("HDP24-24-47SE-L017", "HDP24-24-47SE-L017/c-hdp24-24-47se-l017-b-3d.stp", "TE DEUTSCH HDP20 receptacle, shell 24, 47 way, sockets, panel nut mount (X2, signals / CAN)")}
PLUG = {"X1": ("HD36-24-21PN", "HD36-24-21PN/c-hd36-24-21pn-d1-3d.stp", "TE DEUTSCH HD30 plug, shell 24, 21 way, pins (X1 mate; harness side)"),
        "X2": ("HDP26-24-47PE-L015", "HDP26-24-47PE-L015/c-hdp26-24-47pe-l015-c-3d.stp", "TE DEUTSCH HDP20 plug, shell 24, 47 way, pins (X2 mate; harness side)")}
SHELL = {"X1": "aluminum shell", "X2": "thermoplastic shell"}         # HD30 (X1): te.com product pages HD34-24-21SN / HD36-24-21PN "21P, AL"; HDP20 (X2) is plastic
xc = {}
for k, (pn, f, desc) in TE.items():
    s = vstep(f); part(pn, s, desc.split(" (")[0], desc, SHELL[k], "bought", maker="TE Connectivity", source=f"te.com CVM_{pn} STEP")
    loc = L(CONN[k], YOFF, TZ, rx=90); xc[k] = s.moved(loc)
    item(f"vendor-{k}-{pn}", pn, [loc], (0.6, 0.6, 0.62) if k == "X1" else (0.1, 0.1, 0.1))
for k, (pn, f, desc) in PLUG.items():                              # mated position APPROXIMATE (plug +Z end 16 mm in from the mating face)
    s = vstep(f); part(pn, s, desc.split(" (")[0], desc + "; mated position approximate", SHELL[k], "bought", maker="TE Connectivity", source=f"te.com CVM_{pn} STEP")
    b = bbx(s.rotate(Axis.X, -90))
    item(f"vendor-plug-{pn}", pn, [L(CONN[k], YOFF + 16.0 - b.ymax, TZ, rx=-90)], (0.25, 0.25, 0.27))
# panel nut 2411-001-2405 + lock washer 2414-001-2486 (TE spec 0425-021-0000), TE CAD: nut axis z, z -6.35..0; washer axis y, +/-1.14
nut = vstep("2411-001-2405/c-2411-001-2405-h-3d.stp"); wsh = vstep("2414-001-2486/c-2414-001-2486-99-3d.stp")
part("2411-001-2405", nut, "TE panel nut, shell 24", "TE 2411-001-2405 jam nut for HD30 / HDP20 shell 24 receptacles", "aluminium / zinc (TE)", "bought", maker="TE Connectivity", source="te.com CVM_2411-001-2405 STEP", fastener="maker")
part("2414-001-2486", wsh, "TE lock washer, shell 24", "TE 2414-001-2486 lock washer, between panel and nut (spec 0425-021-0000)", "steel (TE)", "bought", maker="TE Connectivity", source="te.com CVM_2414-001-2486 STEP", fastener="maker")
wt_ = P["nut_washer_t"]
item("panel-washers-2414-001-2486", "2414-001-2486", [L(X, LY0 - wt_ / 2, TZ) for X in CONN.values()], (0.5, 0.5, 0.52))
item("panel-nuts-2411-001-2405", "2411-001-2405", [L(X, LY0 - wt_, TZ, rx=-90) for X in CONN.values()], (0.12, 0.12, 0.12))
# USB-C bulkhead. revC used Amphenol LTW UC-00PMFY-SC7001 (cut-out 20.8 / flat 19.4, FPC + 44-pin Y-beam tail).
# revD (Dan 2026-11-20 14:30): the LTW UC-00PMFY-SC7001 (FPC + Y-beam tail) is dropped for Dan's own CnLinko
# LP-16-C05SX-02-101: silver jam-nut USB-C to USB-C bulkhead; model from Dan ("it's correct"), copied unchanged from
# models\st185_vendor-parts_1101\cnlinko\. Panel cut-out (Dan): dia 18.5 between two horizontal flats 16.5 apart.
# The model is ONE solid (body, silicone tether ring, dust cap on its tether, hex jam nut). Measured on the model (job
# cadfetch2, sections every 0.25 along the axis): axis = maker y (outside = -y, dust cap at y -43.6..-17), centre x 0 / z 0;
# flange dia 23.4 at y -3.0..-0.2; silicone ring (the ring behind the flange that the cap tether joins: dia 23.4, the tether
# strap runs into it at z -15.4..-13.7) y 0.0..2.1 -> uncompressed 2.1; thread major dia 17.8 with flats 16.1 apart (z),
# crests repeat every 1.5 on one side (pitch 1.5), thread ends at y 9.0 (dia 16.2 behind it to 10.4); hex jam nut AF 22 x 4.0
# (y 2.6..6.6); rear stub dia 7.5 to y 14.8. Flange face = y 0.0 (the face in front of the ring).
# Wall check: the limit for this part is Dan's "The connector wall can be 3mm Max." (Dan, 2026-11-21, answer b3): max panel
# 3.0 at the cut-out, which replaces the 2-spare-thread rule for the CnLinko bulkhead. The thread rule's figure (thread from the
# flange face 9.0 - ring 2.1 - nut 4.0 - 2 x pitch 3.0 = -0.1) and the spare threads at the wall stay in meta.json for the record.
w_ = P["wall"]
CN = dict(flange_face=0.0, ring=2.1, thread_end=9.0, pitch=1.5, nut0=2.6, nut1=6.6, nut_af=22.0)
CN["thread_len"] = CN["thread_end"] - CN["flange_face"]; CN["nut_t"] = round(CN["nut1"] - CN["nut0"], 2)
CN["max_wall_thread_rule"] = round(CN["thread_len"] - CN["ring"] - CN["nut_t"] - 2 * CN["pitch"], 2); CN["wall"] = w_
CN["max_wall"] = 3.0; CN["max_wall_source"] = "Dan, 2026-11-21 (b3): connector wall 3 mm max"
CN["spare_threads_at_wall"] = round((CN["thread_len"] - CN["ring"] - CN["nut_t"] - w_) / CN["pitch"], 2)
CN["wall_ok"] = w_ <= CN["max_wall"] + 0.01
cnm = vstep("CnLinko_LP-16-C05SX-02-101/LP-16-C05SX-02-101.step")
cnm = Solid(max(cnm.solids()[0].shells(), key=lambda sh_: bbx(sh_).ylen))   # outer skin only: the model's solid also holds 6 tiny inner void shells (< 10 mm3, inside the body at y 1.6..5.6) that make every boolean return nothing
cb = bbx(cnm); assert abs(cb.ymax - 14.8) < 0.05 and abs(cb.xmax - 12.47) < 0.05, ("CnLinko STEP frame", cb.ymax, cb.xmax)
# The jam nut is fused to the thread in Dan's model (one outer shell: the slab y 2.6..6.6 is a solid hex disc), and booleans
# against the thread return nothing, so the as-mounted copy (Dan's file is not changed) is: Dan's model minus that slab
# + the thread core in the slab drawn from the measured sizes (dia 17.8, flats 16.1) + the jam nut drawn from the measured
# sizes (hex AF 22 x 4.0, bore 17.8) moved onto the wall inner face.
cn_slabz = box(-20, 20, CN["nut0"] - 0.05, CN["nut1"] + 0.05, -20, 20)
cn_body = cnm.cut(cn_slabz)
assert 5000 < cn_body.volume < 6000, ("CnLinko body minus nut slab", cn_body.volume)
cn_core = isect(cyl(17.8, (0, CN["nut0"] - 0.05, 0), CN["nut_t"] + 0.1, (0, 1, 0)), box(-10, 10, CN["nut0"] - 0.1, CN["nut1"] + 0.1, -8.05, 8.05))
cn_nut = hexp(CN["nut_af"], (0, 0, 0), CN["nut_t"], (0, 1, 0))
if bbx(cn_nut).xlen < bbx(cn_nut).zlen: cn_nut = cn_nut.rotate(Axis.Y, 30)   # corners on x, flats on z, as in the model
cn_nut = cn_nut.cut(cyl(17.8, (0, -1, 0), CN["nut_t"] + 2, (0, 1, 0)))
assert abs(bbx(cn_nut).xlen - 25.4) < 0.1 and abs(bbx(cn_nut).zlen - 22.0) < 0.05, ("CnLinko nut", bbx(cn_nut).xlen, bbx(cn_nut).zlen)
ub = Compound(list(cn_body.solids()) + list(cn_core.solids()) + list(cn_nut.moved(L(0, CN["ring"] + w_, 0)).solids()))
ub = ub.moved(L(0, -(CN["ring"] + w_), 0))                           # part frame: wall inner face y 0, outside -y, axis x 0 / z 0, flats horizontal
U_TAIL = round(bbx(ub).ymax, 3)                                      # rear USB-C end, from the wall inner face
part("LP-16-C05SX-02-101", ub, "CnLinko USB-C to USB-C bulkhead, jam nut, IP-sealed, silver",
     "CnLinko LP-16-C05SX-02-101 (Dan's part); model from Dan; its fused jam-nut slab redrawn from measured sizes (hex AF 22 x 4.0) and set on the wall inner face (as mounted); cut-out 18.5 / flats 16.5",
     "metal shell, silicone ring and cap", "bought", maker="CnLinko", source="Dan's model models\\st185_vendor-parts_1101\\cnlinko\\LP-16-C05SX-02-101.step")
item("usbc-bulkhead-LP-16-C05SX-02-101", "LP-16-C05SX-02-101", [L(USB_X, WALL_IN, P["usb_z"])], (0.75, 0.75, 0.78))
hub = vstep("adafruit_5997_5997-CH334F-4-Port-Hub.step")
HUB_Z = HUB_AT[2]
part("5997", hub, "Adafruit 5997 CH334F 4-port USB hub", "Adafruit_CAD_Parts STEP (MIT)", "PCB assembly", "bought", maker="Adafruit", source="github.com/adafruit/Adafruit_CAD_Parts")
hub_loc = L(HUB_AT[0], HUB_AT[1], HUB_Z, rz=-90)                      # revF: local +y (upstream socket) -> world +x
item("vendor-hub-Adafruit-5997", "5997", [hub_loc], (0.1, 0.1, 0.4))
hb = bbx(hub.moved(hub_loc))
assert abs(hb.xmin - HUB_AT[0]) < 0.02 and abs(hb.ymax - HUB_AT[1]) < 0.02 and abs(hb.xmax - HUB_F["sock"][0]) < 0.02 and abs(hb.zmin - HUB_Z) < 0.02, ("hub frame", hb.xmin, hb.xmax, hb.ymax, hb.zmin)
# revD: McMaster-Carr 94669A096 aluminium unthreaded spacer for M2.5, OD 4.5 x 4 (ID 2.7), maker STEP (mcmaster.com/94669A096,
# "3-D STEP"); maker frame centred on z 0 -> bottom face moved to z 0. Replaces the drawn CPDM-BUY-303 (dia 5 x 4, PN TBD).
sp = vstep("McMaster_94669A096/94669A096.STEP"); sb = bbx(sp); sp = sp.moved(L(-(sb.xmin + sb.xmax) / 2, -(sb.ymin + sb.ymax) / 2, -sb.zmin))
assert abs(bbx(sp).zlen - HUB_Z) < 0.01, ("94669A096 length", bbx(sp).zlen)
part("94669A096", sp, "Unthreaded spacer M2.5, OD 4.5 x 4", "McMaster-Carr 94669A096 round spacer under the USB hub (M2.5 hub screw passes through)",
     "aluminium", "bought", maker="McMaster-Carr", source="mcmaster.com/94669A096 3-D STEP")
item("hub-standoffs-M2.5x4", "94669A096", [L(x, y, 0.0) for (x, y) in HUB_F["holes"]], (0.3, 0.3, 0.33))
for (x, y) in HUB_F["holes"]: screw("M2.5", HUB_SCREW_L, L(x, y, HUB_F["top"]), "hub")

# ---------------- terminals: copper bosses (v3b) on board B J1/J3 and T1-T4; copper bars to A1/A2 ----------------
M6TOP = Z_BOT + max(bbx(so).zmax for so in stepB.solids() if abs(bbx(so).xlen - 10) < 0.6)
TTOP = Z_BOT + 4.73
FEED = {"BATT+": W("B", -24.638, 27.178), "GND": W("B", -30.48, -27.178)}
FEED_A = {n: {"BATT+": W(n, -24.638, 27.178), "GND": W(n, -30.48, -27.178)} for n in ("A1", "A2")}
OUTT = {"OUT1": W("B", 12, 4.75), "OUT3": W("B", 12, -4.75), "OUT2": W("B", -12, 4.75), "OUT4": W("B", -12, -4.75)}
T58 = {f"T{i}": W("B", 68.394, y) for i, y in zip((5, 6, 7, 8), (-23.584, -0.294, 22.996, 46.286))}
ZB0, ZB1 = M6TOP, M6TOP + P["bar_t"]
DX0, DX1 = P["deck_x0"], P["deck_x1"]; DY1, DY0 = IN_Y_N + 4.0, IN_Y_N - 66.0 - 4.0
SO = [(n, h, (X, Y)) for (n, h, (X, Y)) in BOSS if DX0 + 3 < X < DX1 - 3 and DY0 + 3 < Y < DY1 - 3]
ANCH = [W("B", 26.67, -21.59), W("B", 26.67, 21.59)]                 # board B H2, H4 (carrier standoffs)
def bar(points_x, yc, w, end_pts):
    xa, xb = min(points_x) - 8.5, max(points_x) + 10.0
    b_ = dblock(xa, xb, yc - w / 2, yc + w / 2, ZB0, ZB1, r=4.0)
    for (X, Y) in end_pts: b_ = b_.cut(cyl(6.6, (X, Y, ZB0 - 1), P["bar_t"] + 2))   # M6 clearance at each terminal
    for (n, h, (X, Y)) in SO:
        if xa < X < xb and yc - w / 2 - 6 < Y < yc + w / 2 + 6:
            b_ = b_.cut(cyl(11.0, (X, Y, ZB0 - 1), P["bar_t"] + 2))                   # standoff pass-through: 11 dia (insulating sleeve)
    for (X, Y) in ANCH: b_ = b_.cut(cyl(11.0, (X, Y, ZB0 - 1), P["bar_t"] + 2))       # carrier standoff pass-through
    return b_
def lid_relief(b_, r, s):
    """notches in the edge of a bar for the lid's screw posts, straight through: radius r about each post, `s` longer towards x+ (the lid
    comes down shifted that way), the outside corners rounded 1.0"""
    if not r: return b_, []
    bb = bbx(b_); at = [(X, Y) for (X, Y) in LID_SCREWS if bb.xmin - r < X < bb.xmax + r and bb.ymin - r < Y < bb.ymax + r]; ends = [(X + d, Y) for (X, Y) in at for d in (0, s)]
    for (X, Y) in at:
        b_ = b_.cut(cyl(2 * r, (X, Y, ZB0 - 1), P["bar_t"] + 2)).cut(cyl(2 * r, (X + s, Y, ZB0 - 1), P["bar_t"] + 2)).cut(box(X, X + s, Y - r, Y + r, ZB0 - 1, ZB1 + 1))
    lip = [e for e in b_.edges().filter_by(Axis.Z) if abs(e.center().Y - bb.ymax) < 0.01 and any(abs(math.dist((e.center().X, e.center().Y), q) - r) < 0.01 for q in ends)]
    assert len(lip) == 2 * len(at), ("notch corners", len(lip), at)
    return one(b_.fillet(1.0, lip)), at
def ridge_relief(b_, d):
    """GND bar: 1.0 to two places inside the lid that come nearer than its flat wall. The ridge at x 63, where the round inner corners of the
    low and the high half of the lid meet: one R12 cut, `d` deep. The lid's inner corner at the bar's west end: bar corner R5 (was R4)"""
    if not d: return b_
    bb = bbx(b_); xr = ((TX1 + 10 - P["wall"]) + (TX1 - 8 + P["wall"])) / 2; x_, y_ = bb.xmin, bb.ymax
    b_ = b_.cut(cyl(24.0, (xr, y_ + 12.0 - d, ZB0 - 1), P["bar_t"] + 2))
    return one(b_.cut(box(x_ - 1, x_ + 5, y_ - 5, y_ + 1, ZB0 - 1, ZB1 + 1).cut(cyl(10.0, (x_ + 5, y_ - 5, ZB0 - 2), P["bar_t"] + 4))))
bp = [FEED["BATT+"], FEED_A["A1"]["BATT+"], FEED_A["A2"]["BATT+"]]
gp = [FEED["GND"], FEED_A["A1"]["GND"], FEED_A["A2"]["GND"]]
made("copper-bar-BATT", "CPDM-ENC-104", bar([p[0] for p in bp], P["batt_yc"], P["batt_w"], bp), (0.85, 0.45, 0.2), "Copper bar BATT+",
     f"{P['batt_w']:g} x {P['bar_t']:g} bar, B J1 -> A1 J1 -> A2 J1; insulating film under, sleeves at standoffs", "C110 copper")
TX1 = 62.0                                                          # where the low half of the lid meets the high half
gbar, GND_RELIEF = lid_relief(ridge_relief(bar([p[0] for p in gp], P["gnd_yc"], P["gnd_w"], gp), P["gnd_ridge"]), P["gnd_relief"], P["gnd_relief_x"])
made("copper-bar-GND", "CPDM-ENC-105", gbar, (0.6, 0.35, 0.2), "Copper bar GND",
     f"{P['gnd_w']:g} x {P['bar_t']:g} bar, B J3 -> A1 J2 -> A2 J2" + (f"; {len(GND_RELIEF)} notches R{P['gnd_relief']:g} x {2 * P['gnd_relief'] + P['gnd_relief_x']:g} long so the lid's screw posts pass, one R12 relief {P['gnd_ridge']:g} deep at the lid's inner ridge" if GND_RELIEF else ""), "C110 copper")
L6 = P["collar_top"] + 1.0 - ZB1                                    # boss top 1 mm above the collar top
bo = hexp(P["boss6_af"], (0, 0, 0), L6).cut(cyl(5.0, (0, 0, L6 - 12), 12.1)).cut(cyl(5.0, (0, 0, -0.1), 10.1))   # M6 tap drill 5.0 both ends
part("CPDM-ENC-106", bo, "Copper terminal post M6 (BATT+ / GND)", f"hex AF{P['boss6_af']:g} x {L6:.2f}, M6 female both ends, from hex bar", "C110 copper", "made")
item("copper-boss-M6-BATT-GND", "CPDM-ENC-106", [L(X, Y, ZB1) for (X, Y) in FEED.values()], (0.85, 0.5, 0.25))
# M6 joints into the Wurth 7461084 terminals (data sheet: M6, 9.0 min thread, blind; the maker STEP's full-width bore is 11.52 deep):
# stud and bar screws both go 9.0 in (ADR-2026-12-23-m6-depth; were 8.0 and 11.0). The stud BelMetric S6X20FSS (stainless
# A2-70) stays uncut and sits 9.0 deep, so its top stays 11.0 above the terminal, 1.0 below the lug screw in the boss.
T6_THREAD, T6_BORE, STUD6_L, BAR_SCREW_L, LUG6_L = 9.0, 11.52, 20.0, 14.0, 10.0
part("S6X20FSS", cyl(6.0, (0, 0, 0), STUD6_L), "Threaded stud M6 x 20", "BelMetric S6X20FSS (M6 x 1 x 20, DIN 976, fully threaded), uncut; stud from the board B M6 terminal (9.0 in) into the copper boss; plain cylinder, cosmetic thread",
     "stainless steel A2-70", "bought", maker="BelMetric", source="belmetric.com M6 full thread stud DIN 976 stainless, SKU S6X20FSS (read 2026-12-23); envelope", fastener="maker")
item("screws_M6_stud_20_(threaded_rod)", "S6X20FSS", [L(X, Y, M6TOP - T6_THREAD) for (X, Y) in FEED.values()], (0.35, 0.35, 0.38))
M6_JOINT = dict(terminal_thread_min=T6_THREAD, terminal_bore=T6_BORE, stud_in_terminal=T6_THREAD, stud_in_boss=round(STUD6_L - T6_THREAD - P["bar_t"], 3),
                stud_to_lug_screw=round(L6 - (LUG6_L - P["lug_t"]) - (STUD6_L - T6_THREAD - P["bar_t"]), 3), bar_screw_in_terminal=round(BAR_SCREW_L - P["bar_t"], 3),
                clear_below_tip=round(T6_BORE - max(T6_THREAD, BAR_SCREW_L - P["bar_t"]), 3))
assert M6_JOINT["bar_screw_in_terminal"] >= T6_THREAD and M6_JOINT["clear_below_tip"] >= 1.0 and M6_JOINT["stud_to_lug_screw"] >= 0.9 and M6_JOINT["stud_in_boss"] >= 6.0, ("M6 terminal joints", M6_JOINT)
print("M6 terminal joints", M6_JOINT)
for (X, Y) in FEED.values(): screw("M6", LUG6_L, L(X, Y, ZB1 + L6 + P["lug_t"]))
for n in ("A1", "A2"):
    for (X, Y) in FEED_A[n].values(): screw("M6", BAR_SCREW_L, L(X, Y, ZB1))
# ---- OUT1-4: copper OFFSET RISERS held in ONE G10 carrier (Dan d1a / c1b, e1a 2026-11-13) ----
# Riser = C110 foot arm (R4 x 4 thick) on board B T1-T4 (Wurth REDCUBE 74650074R, M4, max 1.2 N*m) + seat column dia 8.
# v2c: every seat sits P["riser_d"] = 8.5 from its T centre, so the M4 foot-screw head (dk 7.0) clears the column by 1.0
# (0.5 next to the modelled R0.5 column-root fillet = the cutter corner radius); v2b had 7.52 (OUT2 / OUT4) and 8.19.
# Seat directions keep e1a's layout: OUT2 / OUT4 seats moved 1.95 east (x 28.9 -> 30.85), OUT1 / OUT3 0.2 west / 0.3 out.
Z_CB = Z_TOP + 8.0                                   # carrier bottom = top of the M3 x 8 standoffs
Z_L, Z_U = P["out_seat_lo"], P["out_seat_hi"]
RD_ = P["riser_d"]; RR = P["riser_r"]
ANG = {"OUT2": -53.95, "OUT4": 53.95, "OUT1": -140.08, "OUT3": 140.08}   # direction T -> seat (deg)
SEAT = {}
for k, a in ANG.items():
    tx, ty = OUTT[k]; SEAT[k] = (round(tx + RD_ * math.cos(math.radians(a)), 3), round(ty + RD_ * math.sin(math.radians(a)), 3), Z_L if k in ("OUT2", "OUT4") else Z_U)
LUGANG = {"OUT2": 172.0, "OUT4": 188.0, "OUT1": 166.0, "OUT3": 194.0}   # e1a
LANE = {"OUT2": -43.3, "OUT1": -37.8, "OUT3": -28.7, "OUT4": -23.2}   # e1a; insulated wire may touch plastic (Dan 2026-11-13)
def obround(p, q, r, z0, z1):
    a_, b_ = Vector(p[0], p[1], 0), Vector(q[0], q[1], 0); d = b_ - a_; Lo = d.length; ang = math.degrees(math.atan2(d.Y, d.X)); m = (a_ + b_) * 0.5
    return extrude(Pos(m.X, m.Y, z0) * Rot(0, 0, ang) * SlotCenterToCenter(Lo, 2 * r), amount=z1 - z0).solid()
def slot_along(x, y, ang, wd, Ls, z0, z1):
    pl = Plane(origin=(x, y, z0), x_dir=(math.cos(math.radians(ang)), math.sin(math.radians(ang)), 0), z_dir=(0, 0, 1))
    return extrude(pl * Pos(Ls / 2, 0) * Rectangle(Ls, wd), amount=z1 - z0).solid()
def riser_local(H):
    """riser in its own frame: T centre at the origin, seat on +X at riser_d, z 0 = REDCUBE top"""
    ft_ = P["riser_foot"]
    RF = P["riser_foot_r"]
    foot = obround((0, 0), (RD_, 0), RF, 0, ft_); col = cyl(2 * RR, (RD_, 0, 0), H)
    # column-root fillet R0.5 (= cutter corner radius) where the column meets the foot-arm top: built as a concave ring
    # (revolved quarter-round profile r 4..4.5) clipped to the foot outline (OCC's fillet fails where the column and the arm end are tangent)
    rf = P["riser_root_r"]; e_ = 0.05                       # ring reaches 0.05 into the column and the arm so the fuse is volumetric
    prof = Wire([Line((RD_ + RR - e_, 0, ft_ - e_), (RD_ + RR + rf, 0, ft_ - e_)), Line((RD_ + RR + rf, 0, ft_ - e_), (RD_ + RR + rf, 0, ft_)),
                 CenterArc((RD_ + RR + rf, 0, ft_ + rf), rf, 270, -90).rotate(Axis((RD_ + RR + rf, 0, ft_ + rf), (1, 0, 0)), 90),
                 Line((RD_ + RR, 0, ft_ + rf), (RD_ + RR - e_, 0, ft_ + rf)), Line((RD_ + RR - e_, 0, ft_ + rf), (RD_ + RR - e_, 0, ft_ - e_))])
    ring = revolve(Face(prof), Axis((RD_, 0, 0), (0, 0, 1)), 360).solid()
    ring = isect(ring, obround((0, 0), (RD_, 0), RF, ft_ - e_, ft_ + rf + 0.01))
    rb = foot.fuse(col, ring)                                # one 3-way fuse, no .clean(): fusing in two steps or cleaning leaves an invalid solid
    if not rb.is_valid: rb = rb.fix()
    print("riser H", round(H, 2), "valid", rb.is_valid, "solids", len(rb.solids()), flush=True)
    rb = rb.cut(cyl(4.5, (0, 0, -0.1), ft_ + 0.2))                                                     # M4 clearance at the foot
    z_td = H - 10.0 if H - 10.0 >= 1.5 else -0.1          # v2c: the low riser (10.27) left a 0.27 floor under a 10-deep drill: drill it through
    rb = rb.cut(cyl(3.3, (RD_, 0, z_td), H - z_td + 0.1))                                              # M4 tap drill 3.3 (lug screw, tap 8 deep)
    assert rb.is_valid, f"riser H {H} invalid"
    return one(rb)
part("CPDM-ENC-107", riser_local(Z_L - TTOP), "Copper offset riser, low (OUT2 / OUT4)", f"foot arm R3.75 x 4 + seat column dia 8 at {RD_:g} from the foot hole, height {Z_L - TTOP:.2f}, M4 tap 8 (drill 3.3 through), R0.5 root", "C110 copper", "made")
part("CPDM-ENC-108", riser_local(Z_U - TTOP), "Copper offset riser, high (OUT1 / OUT3)", f"foot arm R3.75 x 4 + seat column dia 8 at {RD_:g} from the foot hole, height {Z_U - TTOP:.2f}, M4 tap 8 (drill 3.3 x 10), R0.5 root", "C110 copper", "made")
item("copper-risers-OUT1-4-low", "CPDM-ENC-107", [L(OUTT[k][0], OUTT[k][1], TTOP, rz=ANG[k]) for k in ("OUT2", "OUT4")], (0.85, 0.5, 0.25))
item("copper-risers-OUT1-4-high", "CPDM-ENC-108", [L(OUTT[k][0], OUTT[k][1], TTOP, rz=ANG[k]) for k in ("OUT1", "OUT3")], (0.85, 0.5, 0.25))
# M4 joints into the Wurth 74650074R terminals T1-T8 (ADR-2026-12-23-m4-terminal-screws; docs/enclosure-v2c.md 7c): the thread runs
# 2.5 right through the brass block (data sheet drawing, product table Tl 2.5) and the whole 2.5 must be used; the board has a
# 4.3 hole below it, so a screw tip looks straight at the grounded heat sink and must stay M4_AIR away from it.
T4_THREAD, M4_FOOT_L, M4_LUG58_L, M4_AIR = 2.5, 8.0, 6.0, 2.0          # M4_AIR = 0.8 electrical (IEC 60664-1, pollution degree 3) + 1.2 mechanical
for k, (sx, sy, sz) in SEAT.items():
    tx, ty = OUTT[k]
    screw("M4", M4_FOOT_L, L(tx, ty, TTOP + P["riser_foot"]))              # foot screw: 4.0 in = the full 2.5 REDCUBE thread, max 1.2 N*m; tip inside the board hole
    screw("M4", 8.0, L(sx, sy, sz + P["out_lug_t"]))                        # lug screw into the copper seat (7 mm engagement)
CX0, CXM, CX1, CY0, CY1 = 20.0, 36.5, 58.0, -53.4, -13.14   # e1a carrier outline
ZCL, ZCU = Z_L + P["pocket_d"], Z_U + P["pocket_d"]
CTR = P["carrier_trim"]                              # the well in the lid keeps CX0 / CX1; only the carrier gets shorter
car = dblock(CX0 + CTR, CXM + 1.0, CY0, CY1, Z_CB, ZCL, r=3)
car = car.fuse(dblock(CXM, CX1 - CTR, CY0 + 1.5, CY1 - 1.5, Z_CB, ZCU, r=3))
for (X, Y) in ANCH:
    yA, yB = (CY1 - 8, Y + 6) if Y > CY1 - 3 else (Y - 6, CY0 + 8)
    car = car.fuse(dblock(X - 14, X + 6, min(yA, yB), max(yA, yB), Z_CB, Z_CB + P["ear_t"], r=3))
for k, (sx, sy, sz) in SEAT.items():
    tx, ty = OUTT[k]
    car = car.cut(obround((tx, ty), (sx, sy), P["riser_foot_r"] + 0.1, Z_CB - 1, 80)).cut(cyl(2 * (RR + 0.1), (sx, sy, Z_CB - 1), 81))   # key slot = riser outline + 0.1
    car = car.cut(cyl(11.0, (sx, sy, sz), 40)).cut(slot_along(sx, sy, LUGANG[k], P["out_lug_w"] + 1.0, 40.0, sz, 80))   # lug ring pocket + tongue slot
for (X, Y) in ANCH:
    car = car.cut(cyl(3.4, (X, Y, Z_CB - 1), 20)).cut(cyl(6.5, (X, Y, Z_CB + P["ear_t"] - 3.2), 10))
    screw("M3", 6.0, L(X, Y, Z_CB + P["ear_t"] - 3.2))   # revD: M3 x 6 (was x 8); 4.2 into the 5.0 female thread of the carrier standoff (1.8 ear floor)
made("carrier-G10-OUT1-4", "CPDM-ENC-109", car, (0.75, 0.78, 0.55), "OUT1-4 riser carrier",
     "3-axis machined: keys the 4 risers, solid walls between the lugs, takes lug torque; bolted to M3 x 8 standoffs on board B H2/H4 (M3 x 6 screws)", "G10 / FR4 glass-epoxy")
# Male-female standoffs in BOTH enclosures (Dan 2026-12-24, N3 b, one-board; Dan 2026-12-25: "I didn't ask for threaded posts I asked for male female
# standoffs", 3-board too: ADR-2026-12-25-mf-standoffs-3board). One part per place: its own stud goes through the board into the raised boss of the heat
# sink; no set screw, no separate stud. Input deck x6: Keystone 24294 (hex 5.0, body 25, stud 8.0, female 8.0). Carrier x2: Ettinger 005.13.908
# (hex 5.5, body 8, stud 8.0 with undercut, female 5.0). Stud 8.0 - board 1.77 = 6.23 in the boss, as the M3 x 8 board screws.
# No maker CAD can be had without a sign-up (Keystone: e-mail form) or at all (Ettinger), so both are DRAWN from the makers' published sizes
# ("bought-drawn", bomcheck_v2c.py). Frame: shoulder face at z 0, body up, stud down.
MF_STUD = 8.0; MF_THREAD = MF_STUD - T_PCB
assert 1.5 * 3 <= MF_THREAD <= BOSS_TAP and BOSS_DRILL - BOSS_TAP >= 0.5 * 3 - 1e-9, ("standoff stud in the heat sink boss", MF_THREAD)
def mf_standoff(af, Lb, female, undercut):
    """hex body with 30 deg end chamfers (round seat = the across-flats size), M3 stud at nominal diameter with a 0.4 tip chamfer,
    female hole at tap-drill size, thread depth only (the drill run-out is not published). undercut: (diameter, width) or None"""
    b = hexp(af, (0, 0, 0), Lb); e = af * (2 / 3 ** 0.5 - 1) / 2 * 0.57735; R = af / 3 ** 0.5
    prof = Polyline((0, 0), (af / 2, 0), (R + 0.01, e), (R + 0.01, Lb - e), (af / 2, Lb), (0, Lb), close=True)
    b = b & revolve(Plane.XZ * make_face(prof), Axis.Z)
    s = cyl(3.0, (0, 0, -MF_STUD), MF_STUD); s = s.chamfer(0.4, None, s.edges().sort_by(Axis.Z)[:1])
    if undercut:
        d_, w_ = undercut; s = s.cut(cyl(4.0, (0, 0, -w_), w_).cut(cyl(d_, (0, 0, -w_), w_)))
    b = b.cut(cyl(2.5, (0, 0, Lb - female), female + 0.01)).fuse(s)
    return one(b)
assert 1.4 * 3 <= 5.0 - 0.5, "carrier screw M3 x 6 goes 4.2 into the 5.0 female thread"
part("005.13.908", mf_standoff(5.5, 8.0, 5.0, (2.2, 1.25)), "M3 x 8 hex standoff male-female AF5.5, stud 8",
     "Ettinger 005.13.908: M3 stud 8.0 with undercut, female M3 x 5.0 (carrier standoffs, through board B H2 / H4 into the heat sink bosses); DRAWN from the maker's data sheet, "
     "BEST-GUESS FROM DATASHEET (undercut 2.2 x 1.25 per the maker's DIN 76-1 table; end chamfers ASSUMED); the maker publishes no CAD",
     "1.4305 (303) stainless steel", "bought-drawn", maker="Ettinger", source="ettinger.de 005.13.908 product page, data sheet and sketch; no maker CAD published", fastener="maker")
item("standoffs-M3x8-MF-carrier", "005.13.908", [L(X, Y, Z_TOP) for (X, Y) in ANCH], (0.8, 0.7, 0.3))
M6_EXT_TOP = P["collar_top"] + 1.0; M4_EXT_TOP = Z_U
# OUT1-4 ring lugs (Phoenix Contact 3240083 = C-RC 6/M4 DIN, M4, 6 mm2 / 10 AWG) from the maker STEP (phoenixcontact.com product
# page, Downloads > CAD data, pxc_3240083_00_00_C-RC-6-M4-DIN_3D.stp "simplified 3D model", 2023-11-23, sha256 7a7b9f8f...).
# Maker frame: tongue z 0..1, ring (hole dia 4.3, OD 8) centre at (4, 14), barrel (OD 5.6, bottom flush with the tongue
# underside) toward -y, overall 18. Part frame (unchanged): ring centre at the origin, barrel along +x, tongue z 0..1.
def ring_lug_local():
    s = vstep("Phoenix_3240083/pxc_3240083_00_00_C-RC-6-M4-DIN_3D.stp")
    hole = [f.center() for f in s.faces() if f.geom_type.name == "CYLINDER" and abs(f.radius - 2.15) < 0.01]
    cx, cy = sum(c.X for c in hole) / len(hole), sum(c.Y for c in hole) / len(hole)
    b = bbx(s); bar = max(f.radius for f in s.faces() if f.geom_type.name == "CYLINDER" and f.radius < 3.5)
    t = min(f.center().Z for f in s.faces() if f.geom_type.name == "PLANE" and abs(f.normal_at().Z) > 0.99 and f.center().Z > 0.5)
    P.update(out_lug_L=round(cy - b.ymin, 3), out_barrel_d=round(2 * bar, 3), out_lug_t=round(t, 3), out_lug_w=round(b.xlen, 3))
    assert abs(P["out_lug_L"] - 14.0) < 0.1 and abs(P["out_barrel_d"] - 5.6) < 0.1 and abs(P["out_lug_t"] - 1.0) < 0.05 and abs(P["out_lug_w"] - 8.0) < 0.05, P
    return s.moved(Plane(origin=(cy, -cx, 0), x_dir=(0, 1, 0), z_dir=(0, 0, 1)).location)
part("3240083", ring_lug_local(), "Phoenix Contact ring cable lug C-RC 6/M4 DIN", "M4 ring lug, 6 mm2 (10 AWG), non-insulated; Phoenix Contact maker STEP (simplified)",
     "copper, tin plated", "bought", maker="Phoenix Contact", source="phoenixcontact.com 3240083 Downloads > CAD data (pxc_3240083_00_00_C-RC-6-M4-DIN_3D.stp)")
item("ring-lugs-OUT1-4", "3240083", [L(sx, sy, sz, rz=LUGANG[k]) for k, (sx, sy, sz) in SEAT.items()], (0.85, 0.6, 0.3))
XE = LX0 - 15.0
owires = []
for k, (sx, sy, sz) in SEAT.items():
    d = Vector(math.cos(math.radians(LUGANG[k])), math.sin(math.radians(LUGANG[k])), 0)
    e = Vector(sx, sy, sz + P["out_barrel_d"] / 2) + d * P["out_lug_L"]; wz = sz + P["out_barrel_d"] / 2
    owires.append(tube([(e.X, e.Y, wz), (min(e.X - 6.0, 20.0), LANE[k], wz), (XE, LANE[k], wz)], P["out_wire_d"]))
made("wires-OUT1-4-10AWG", "CPDM-HAR-201", Compound(owires), (0.75, 0.1, 0.1), "OUT1-4 wires (4 x 10 AWG GXL)",
     "31 A each, two tiers out through the lid wire-way to the west edge; routing ASSUMED, OD 4.2 ASSUMED", "10 AWG GXL copper / XLPE", kind="harness")
for k, (X, Y) in T58.items(): screw("M4", M4_LUG58_L, L(X, Y, TTOP + P["out_lug_t"]))   # T5-T8 ring lugs (1.0 tongue) + M4 screws, wires to X1
def m4_joint(Lg, under, pts):
    """screw length Lg with `under` mm between its head and the terminal top: thread used, tip height, true 3-D gap tip to heat sink"""
    z = TTOP + under - Lg
    return dict(screw=Lg, under_head=round(under, 3), in_terminal=round(Lg - under, 3), thread_used=round(min(T4_THREAD, Lg - under), 3), tip_z=round(z, 3),
                tip_to_sink=round(min(sink.distance_to(cyl(4.0, (X, Y, z), Lg)) for (X, Y) in pts), 3))
M4_JOINT = dict(terminal_thread=T4_THREAD, air_min=M4_AIR, lugs_T5_T8=m4_joint(M4_LUG58_L, P["out_lug_t"], T58.values()),
                riser_feet_T1_T4=m4_joint(M4_FOOT_L, P["riser_foot"], OUTT.values()))
for j_ in ("lugs_T5_T8", "riser_feet_T1_T4"):
    assert M4_JOINT[j_]["thread_used"] >= T4_THREAD and M4_JOINT[j_]["tip_to_sink"] >= M4_AIR, ("M4 terminal joints", j_, M4_JOINT)
print("M4 terminal joints", M4_JOINT)
# revF: the T5-T8 ring lugs are placed (same Phoenix 3240083 as OUT1-4): barrel to the south-west, T8 to the south, as the wires leave
T58_ANG = HP.T58_ANG
item("ring-lugs-T5-8", "3240083", [L(X, Y, TTOP, rz=T58_ANG[k]) for k, (X, Y) in T58.items()], (0.85, 0.6, 0.3))

# ---------------- input deck + standoffs (Grok b, unchanged) ----------------
deck = dblock(DX0, DX1, DY0, DY1, z_deck_bot, z_deck_top, r=6)
# Windows (rev H / D, ADR-2026-12-25-deck-holes): each one stops P["deck_so"] short of the middle of every standoff screw. Up to rev G / C they were a
# fixed 46 x 48: two of the six standoffs stood in the open window and three holes at or through its edge. The boards fix the holes, so the windows give way.
DECK_WIN = {}
for n, x in IN_X.items():
    wx0, wx1, wy0_, wy1_ = x + 9, x + 55, IN_Y_N - 58, IN_Y_N - 10; m_ = P["deck_so"]
    for _, _, (X, Y) in SO:
        if wx0 - m_ < X < wx1 + m_ and wy0_ - m_ < Y < wy1_ + m_: wx0, wx1 = (max(wx0, X + m_), wx1) if X < (x + 9 + x + 55) / 2 else (wx0, min(wx1, X - m_))
    DECK_WIN[n] = [round(v, 3) for v in (wx0, wx1, wy0_, wy1_)]
    deck = deck.cut(dblock(wx0, wx1, wy0_, wy1_, z_deck_bot - 1, z_deck_top + 1, r=5))
print("deck windows", DECK_WIN)
in_pts = []
for n in IN_X:
    for (hx, hy) in [(4, 60), (62, 4)]:
        X, Y = in_hole(n, hx, hy); in_pts.append((X, Y)); deck = deck.fuse(cyl(P["in_boss_d"], (X, Y, z_deck_top), P["in_boss"]))
for (X, Y) in in_pts: deck = deck.cut(cyl(4.0, (X, Y, z_deck_bot - 1), P["deck_t"] + P["in_boss"] + 2))    # ruthex RX-M3x5.7: 4.0 hole, at least 6.7 deep, blind or through; here through, 7.0
for n, h, (X, Y) in SO: deck = deck.cut(cyl(3.4, (X, Y, z_deck_bot - 1), P["deck_t"] + 2))
made("input-deck", "CPDM-ENC-103", deck, (0.3, 0.3, 0.33), "Input deck", "frame for the 3 input boards on M3 x 25 standoffs; 6 x M3 heat-set insert RX-M3x5.7 in the 4.0 through bores", "MJF PA12")
part("24294", mf_standoff(5.0, P["so_m3_len"], 8.0, None), "M3 x 25 hex standoff male-female AF5, stud 8",
     "Keystone 24294: M3 stud 8.0, female M3 x 8.0 (input-deck standoffs, through the board into the heat sink bosses); DRAWN from the maker's product page, "
     "BEST-GUESS FROM DATASHEET (end chamfers ASSUMED); swap in the maker STEP (keyelco.com, sent by e-mail) when it is at hand",
     "stainless steel", "bought-drawn", maker="Keystone Electronics", source="keyelco.com/product.cfm/product_id/4526 and catalogue K75 p.87; maker STEP not fetched (e-mail form)", fastener="maker")
item("standoffs-M3x25-MF", "24294", [L(X, Y, Z_TOP) for (n, h, (X, Y)) in SO], (0.8, 0.7, 0.3))
# insulating sleeve on all 6 long standoffs of both enclosures (question N4, default taken 2026-12-24, ADR-2026-12-24-n4-standoff-sleeve): two of them stand
# beside the bare +12 V M6 terminals. Shrunk on at the bench, trimmed flush with the stud end; the top 6 stays bare for the nut driver.
# Drawn with the full free-recovered wall 0.30 (stretched over the hex it is thinner), so the gaps in the model are the smallest ones.
SLV_L, SLV_W = 19.0, 0.30
slv_ = hexp(5.0 + 2 * SLV_W, (0, 0, 0), SLV_L) & cyl(2 * (5.0 / 3 ** 0.5 + SLV_W), (0, 0, 0), SLV_L)
part("HSTTK25-48-Q", one(slv_.cut(hexp(5.0, (0, 0, -1), SLV_L + 2))), "Heat-shrink sleeve 6.4 / 3.2 clear, cut 19 (M3 x 25 standoffs)",
     "Panduit HSTTK25-48-Q Dry-Shrink Kynar thin wall: 2:1, expanded ID 6.4 min, recovered ID 3.2 max, wall 0.30 nominal, -55..175 C, sold as 48 in pieces (all 6 come from one); "
     "shrink on the hex, trim to 19 flush with the stud end, top 6 bare. DRAWN on the hex at full wall, BEST-GUESS FROM DATASHEET (a shrunk sleeve has no maker model)",
     "cross-linked PVDF", "bought-drawn", maker="Panduit", source="panduit.com HSTTK25-48-Q product page (specifications table), read 2026-12-24")
item("standoff-sleeves-M3x25", "HSTTK25-48-Q", [L(X, Y, Z_TOP) for (n, h, (X, Y)) in SO], (0.85, 0.9, 0.95))
for n, h, (X, Y) in SO: screw("M3", 8.0, L(X, Y, z_deck_top))
so_set = {(n, h) for (n, h, _) in SO} | {("B", "H2"), ("B", "H4")}   # carrier standoffs replace these board screws
for n, h, (X, Y) in BOSS:
    # board B H1 (default, ADR-2026-12-24-bh1-small-head-screw; the 3-board too since 2026-12-25): the 5.5 head of the normal M3 x 8 is 0.68 from the
    # bare +12 V M6 terminal. One stainless small-head screw there; it is not an SR Fasteners part, so it stays out of SCREWS (fusion_v2c.py puts an SR
    # body on every SCREWS row); standoff_check_v2c.py checks its gap, thread and key access.
    if (n, h) not in so_set | {("B", "H1")}: screw("M3", 8.0, L(X, Y, Z_TOP), "board")
sh_ = cyl(4.5, (0, 0, 0), 3.0); sh_ = sh_.fillet(0.24, sh_.edges().sort_by(Axis.Z)[-1:])
sh_ = one(sh_.cut(hexp(2.5, (0, 0, 1.7), 1.4)))
sk_ = cyl(3.0, (0, 0, -8.0), 8.0); sk_ = sk_.chamfer(0.3, None, sk_.edges().sort_by(Axis.Z)[:1])
part("SNSS-M3-8-SD", one(sh_.fuse(sk_)), "M3 x 8 socket head cap screw, small head 4.5",
     "NBK SNSS-M3-8-SD: head dia 4.5 x 3.0, hex 2.5, A2-70; board B H1 only, beside the +12 V terminal; DRAWN from the maker's table, "
     "BEST-GUESS FROM DATASHEET (socket depth 1.3 and edge radius ASSUMED as ISO 4762 M3; cosmetic thread); the maker's CAD needs a sign-in",
     "SUSXM7 stainless steel (A2-70)", "bought-drawn", maker="NBK", source="nbk1560.com SNSS-M3-SD product page (specs table), read 2026-12-24", fastener="maker")
item("screws_SNSS-M3x8_board", "SNSS-M3-8-SD", [L(X, Y, Z_TOP) for n, h, (X, Y) in BOSS if (n, h) == ("B", "H1")], (0.35, 0.35, 0.38))
for (X, Y) in in_pts: screw("M3", 8.0, L(X, Y, Z_IN + 1.51))
# M3 inserts under the input-board screws (rev H / D, ADR-2026-12-25-deck-holes): the bores were sized for them since v2b, but no insert was ever in the
# model or the parts list. Drawn from the ruthex RX data sheet of 2022-08-15 (d1 4.6, d2 3.9, L 5.7, hole d3 4.0, wall W 1.6 min, hole L + 1 min).
def rx_insert(d1, d2, L_, tap):
    """flush end at z 0, pilot down: two knurl bands d1 with a relief groove d2 between them, pilot d2, thread at tap-drill size"""
    b_ = cyl(d2, (0, 0, -L_), L_).fuse(cyl(d1, (0, 0, -0.40 * L_), 0.40 * L_)).fuse(cyl(d1, (0, 0, -0.85 * L_), 0.35 * L_))
    return one(b_.cut(cyl(tap, (0, 0, -L_ - 0.01), L_ + 0.02)))
assert P["in_boss"] + P["deck_t"] >= 5.7 + 1.0 and (P["in_boss_d"] - 4.0) / 2 >= 1.6, "ruthex RX-M3x5.7: hole depth and wall"
part("RX-M3x5.7", rx_insert(4.6, 3.9, 5.7, 2.5), "ruthex heat-set insert M3 x 5.7", "ruthex RX-M3x5.7 (GE-M3x57-001), flush in the 4.0 bores of the input deck, under the input-board screws; DRAWN from the maker's data sheet, "
     "BEST-GUESS FROM DATASHEET (knurl band and groove lengths ASSUMED; swap in the maker STEP when it is at hand)", "lead-free brass", "bought-drawn", maker="ruthex", source="ruthex RX series data sheet, 2022-08-15 (size table and drawing); maker STEP not fetched", fastener="maker")
item("heat-set-inserts-M3-deck", "RX-M3x5.7", [L(X, Y, Z_IN) for (X, Y) in in_pts], (0.8, 0.65, 0.25))

# ---------------- wiring: revE real round wires (Dan 2026-11-21), ONE path table = harness_paths_v2c.py ----------------
# The revD ribbon placeholders CPDM-HAR-202 (flat taped ribbons) and CPDM-HAR-203 (USB cable tubes + the drawn plug block) are
# replaced by the harness subassembly CPDM-HAR-200: one swept round solid per wire of harness/enclosure-wire-list.csv, named by
# its wire ID, bends at 3 x OD, colour from the wire list; one round cable per USB cable U1-U4 (their cores are the CSV rows).
# CPDM-HAR-201 (the four OUT1-4 10 AWG wires, car-harness side, not in the wire list) stays as it was: round tubes already.
HPN = "CPDM-HAR-200"; HTAB = {}; HSOL = {}; HEND = {}; WIRE_ENDS = {}
if VAR == "F1":
    # revF: wires end on the real X1 / X2 cavity faces (cavity_maps_v2c.json), the hub frame goes to the path table
    HEND = dict(REAR={k: round(bbx(xc[k]).ymax, 3) for k in CONN}, USB_REAR=round(WALL_IN + U_TAIL, 3), CAVY={k: round(YOFF + HP.CAV_Z[k], 3) for k in CONN}, HUBF=list(HUB_AT))
    HG = dict(Z_TOP=Z_TOP, X0=X0, CONN=CONN, TZ=TZ, REAR=HEND["REAR"], CAVY=HEND["CAVY"], IN_X=IN_X, Z_IN=Z_IN, GLAND=GLAND["at"], HUBF=HUB_AT,
              T58=T58, TTOP=TTOP, FAN=fan_info, USB_X=USB_X, USB_Z=P["usb_z"], USB_REAR=HEND["USB_REAR"])
    HDRAFT = os.environ.get("HARNESS_DRAFT") == "1"                 # draft: the rules' first paths, for harness_comb_v2c.py to build the loom on (never released)
    HTAB = HP.table(HG, strict=not HDRAFT, use_routes=not HDRAFT)
    for w_, d_ in ([] if HDRAFT else HTAB.items()):                 # a draft build has no harness solids: only the parts, for the router
        s_ = HP.solid(d_); s_.label = w_; s_.color = Color(*d_["rgb"]); HSOL[w_] = s_
    if HSOL: part(HPN, Compound(list(HSOL.values())), "Internal harness (wires + USB cables)",
         f"harness subassembly: {sum(d_['kind'] == 'wire' for d_ in HTAB.values())} wires + {sum(d_['kind'] == 'cable' for d_ in HTAB.values())} USB cables (with their plug bodies) = "
         f"{sum(len(d_['rows']) for d_ in HTAB.values())} rows of harness/enclosure-wire-list.csv, one solid per wire ID, bends >= 3 x OD (cables 4 x OD); paths harness_paths_v2c.py + "
         "harness_routes_v2c.json; X1 / X2 cavities from TE 0425-014-2400 rev H; 28 AWG OD 0.9, USB cable OD 4.0 / 3.0 and the USB plug bodies ASSUMED", "GXL / M22759/16 / 28 AWG wire, USB cable (wire list)", "harness")
    if HSOL: item("harness-" + HPN, HPN, [IDENT], (0.80, 0.10, 0.10))
    print("harness", HPN, len(HSOL), "solids", sum(len(d_["rows"]) for d_ in HTAB.values()), "rows", "total length", round(sum(d_["length"] for d_ in HTAB.values())), "mm",
          "DRAFT" if HDRAFT else "routed", flush=True)
    # ---- revF wire ends (parts of the box build, each its own file in Parts) ----
    # Micro-Fit receptacle housing on each input board's J2 header (Molex 43025-1200). The maker STEP could not be fetched in this
    # job (molex.com answers scripts with an error page), so it is DRAWN as a labelled best guess: the part of the housing that
    # stands out of the 43045-1200 header, 20.9 x 6.9 x 8.9, 12 cavities dia 2.2 on the header's pin grid (3.0 x 3.0). The wires
    # end on its rear face (9.0 behind the header face), each in its own cavity.
    ZI_ = Z_IN + 1.51
    mf = box(-10.45, 10.45, 0.0, 8.9, -3.45, 3.45)
    for i_ in range(6):
        for zz_ in (-1.5, 1.5): mf = mf.cut(cyl(2.2, (-7.5 + 3.0 * i_, -1.0, zz_), 11.0, (0, 1, 0)))
    part("43025-1200", one(mf), "Molex Micro-Fit 3.0 receptacle housing 2x6 (input board J2 plug)", "Molex 43025-1200; DRAWN best guess (outside part of the mated housing, cavities on the 3.0 grid); "
         "BEST-GUESS FROM DATASHEET (pin grid 3.0 x 3.0; outer envelope ASSUMED); maker STEP not reachable from this job: swap in molex.com 430251200 STEP", "PA (UL94V-0)", "bought-drawn", maker="Molex",
         source="Molex Micro-Fit 3.0 43025 series, molex.com/en-us/products/part-detail/430251200; pin grid: KiCad footprint Molex_Micro-Fit_3.0_43045-1200_2x06; envelope ASSUMED")
    item("microfit-housings-43025-1200", "43025-1200", [L(x_ + 16.5, -88.5, ZI_ + 4.32) for x_ in IN_X.values()], (0.12, 0.12, 0.12))
    # JST GH receptacle housings GHR-12V-S on the six GH links' ends (board A J6, board B J7, input board J1). DRAWN best guess: a
    # block, width B = 16.25 (JST GH catalogue table, GHR-12V-S: A 13.75, B 16.25), depth 4.05 and thickness 2.0 ASSUMED; the
    # headers are not in the board STEPs. Local frame: row along x, the wires leave towards -y, 1.5 behind the wire ends.
    gh_ = box(-8.125, 8.125, -1.5, 2.55, -1.0, 1.0)
    part("GHR-12V-S", one(gh_), "JST GH receptacle housing 12 way (GH link plug)", "JST GHR-12V-S; DRAWN best guess (block 16.25 x 4.05 x 2.0; width from the JST GH catalogue table, depth and "
         "thickness ASSUMED), BEST-GUESS FROM DATASHEET; swap in the maker model when one is at hand", "PA 66 (UL94V-0)", "bought-drawn", maker="JST",
         source="JST GH connector catalogue eGH (mouser.com/datasheet/2/564/eGH-3476810.pdf): GHR-12V-S A 13.75 / B 16.25; depth and thickness ASSUMED")
    item("gh-housings-GHR-12V-S", "GHR-12V-S", [Pos(X0[n_] + 1.9, -31.774, Z_TOP + 1.0) * Rot(0, 0, -90) for n_ in ("A1", "A2")] + [Pos(76.144, -77.874, Z_TOP + 6.3) * Rot(0, 0, 90) * Rot(-90, 0, 0)]
         + [Pos(x_ + 24.0, -16.5, ZI_ + 1.0) * Rot(0, 0, 180) for x_ in IN_X.values()], (0.92, 0.92, 0.88))
    # CAN splices SP1 / SP2 (TE Raychem D-436-37 sealed crimp splice) and fan splices SP3 / SP4 (solder splice + adhesive heat
    # shrink): simple bought parts, DRAWN as labelled best-guess cylinders (no maker model fetched); positions from the path table.
    SPL = HP.SPLICE
    part("D-436-37", cyl(SPL["d"], (-SPL["L"] / 2, 0, 0), SPL["L"], (1, 0, 0)), "TE Raychem D-436-37 sealed crimp splice (CAN SP1 / SP2)",
         f"DRAWN best guess: cylinder dia {SPL['d']:g} x {SPL['L']:g}; 20-16 AWG, 2 wires per side (harness/enclosure-connectors.csv); BEST-GUESS FROM DATASHEET (envelope ASSUMED: confirm on TE drawing D-436-0037)", "nylon / crimp barrel", "bought-drawn",
         maker="TE Connectivity (Raychem)", source="TE Raychem D-436-37, te.com (customer drawing D-436-0037 not read in this job); harness/enclosure-connectors.csv SP1 / SP2; envelope ASSUMED")
    item("splices-CAN-D-436-37", "D-436-37", [L(SPL["x"], y_, SPL["z"]) for y_ in SPL["y"].values()], (0.75, 0.15, 0.15))
    part("GENERIC-SOLDER-SPLICE", cyl(SPL["fan_d"], (0, 0, 0), SPL["fan_z"][1] - SPL["fan_z"][0]), "Solder splice + adhesive heat shrink (fan SP3 / SP4)",
         f"DRAWN best guess: cylinder dia {SPL['fan_d']:g} x {SPL['fan_z'][1] - SPL['fan_z'][0]:g}; Dan's library part (2 x 28 AWG fan leads + 1 x 20 AWG); BEST-GUESS FROM DATASHEET does not apply (generic part, no maker sheet): envelope ASSUMED", "solder sleeve, polyolefin", "bought-drawn",
         maker="generic (Dan's library part)", source="harness/enclosure-connectors.csv SP3 / SP4; envelope ASSUMED")
    item("splices-fan-solder", "GENERIC-SOLDER-SPLICE", [L(GLAND["at"][0] + s_ * SPL["fan_dx"], GLAND["at"][1], SPL["fan_z"][0]) for s_ in (-1, 1)], (0.3, 0.3, 0.32))
    # fan-lead sleeve (BACKLOG 2026-11-20: the UL1571 80 C leads lie in the fin bay of the 85 C sink -> a >= 125 C sleeve from the
    # cord grip to the fans): TE Raychem RNF-100 polyolefin tubing, -55..135 C, size 3/16 (4.8 supplied, 2.4 recovered, wall 0.51;
    # TE RNF-100 data sheet), shrunk loosely over the lead bundle (2.4 across): drawn ID 3.0 / OD 4.02, two cut lengths under the plate.
    sl_, slL_ = HP.sleeve_solids(HG)
    part(HP.SLEEVE["pn"], Compound(sl_), "TE Raychem RNF-100 3/16 heat-shrink sleeve over the fan leads", f"RNF-100-3/16-0-SP, -55..135 C, two cut lengths = {slL_:g} mm (fan 2 leads between the fans; all four leads to the cord grip), "
         "drawn ID 3.0 / OD 4.02 (wall 0.51 recovered), BEST-GUESS FROM DATASHEET (a shrunk sleeve has no maker model)", "radiation cross-linked polyolefin", "bought-drawn", maker="TE Connectivity (Raychem)", source="TE RNF-100 data sheet (size 3/16: 4.8 / 2.4 / 0.51; -55..135 C)")
    item("fan-lead-sleeve", HP.SLEEVE["pn"], [IDENT], (0.05, 0.05, 0.05))
    assert bbx(Compound(sl_)).zmin > -P["plate_t"] - P["fin_h"] - P["foot_h"], "fan-lead sleeve below the feet"
    WIRE_ENDS = dict(microfit="43025-1200 x 3 (drawn)", can_splices=dict(pn="D-436-37", at=[(SPL["x"], y_, SPL["z"]) for y_ in SPL["y"].values()]), fan_splices="GENERIC-SOLDER-SPLICE x 2",
                     t58_lugs="3240083 x 4", sleeve=dict(pn=HP.SLEEVE["pn"], length_mm=slL_, rating_c=[-55, 135]), usb_plugs="part of the cable solids U1-U4 (best guess, USB Type-C spec envelope)",
                     gh_housings="GHR-12V-S x 6 (drawn best guess)")
# revD tie mounts: cadfetch3 had McMaster-Carr 7566K23 (adhesive, PPE, 0-82 C; replaced 7566K204, 68 C: plate top fans-on worst
# case 70.9 C mean / 74.7 C max, docs/heat-analysis.md section 2). The ribbon over the mounts stays at z 9.7.
# revD (cadfetch4): 7566K23 (0-82 C) is below the 85 C sink target and a fan failure (passive 90-136 C) exceeds it -> screw-on
# McMaster-Carr 1722N12 chemical-resistant cable-tie mount: ETFE (Tefzel), -75..335 F (-59..168 C), UL 94 V-0, UL 62275 Type 21,
# two-way, 5/8 x 7/16 x 1/4 in, ties to 0.22 x 0.06 in (5.6 x 1.5), for a No. 8 screw (hole 0.18 in; mcmaster.com/1722N12,
# 2026-11-20). The highest-rated screw-in mounts McMaster lists (filter "250 F or greater": 1722N11-N14) are all ETFE / PEEK
# for No. 8 / No. 10; none for No. 4 / M3. 1722N12 (ETFE, V-0) over 1722N11 (PEEK, -59..238 C, only V-2). Maker STEP (one solid,
# SolidWorks AP214): 16.0 long on maker x, 6.99 high on maker y (base y -3.493), 10.8 wide on maker z; screw hole dia 4.44
# through a 1.27 floor (seat at maker y -2.223), head pocket dia 8.25 up to y 0.444 (2.67 deep), open above the screw (driver
# path clear). -> rx 90: base z 0, up +z, 16 along x, 10.8 along y. Screw: ISO 7380-1 M3 x 6 button head (dk 5.7, k 1.65: fits
# the 8.25 x 2.67 pocket; an ISO 4762 head (k 3.0) would stand into the tie channel). Same spots as 7566K23 (y -110.5: the
# 10.8 width now leaves 5.6 to the USB cables' edge at y -101).
tm = vstep("McMaster_1722N12/1722N12.STEP")
tm = tm.moved(L(0, 0, 0, rx=90)); tb = bbx(tm); tm = tm.moved(L(-(tb.xmin + tb.xmax) / 2, -(tb.ymin + tb.ymax) / 2, -tb.zmin))
assert abs(bbx(tm).xlen - 16.0) < 0.05 and abs(bbx(tm).ylen - 10.8) < 0.05 and abs(bbx(tm).zlen - 6.986) < 0.05, ("1722N12 frame", bbx(tm).xlen, bbx(tm).ylen, bbx(tm).zlen)
assert len(tm.solids()) == 1
part("1722N12", tm, "Cable tie mount, screw-in, two-way, ETFE, V-0", "McMaster-Carr 1722N12 on the sink field (k1a), ties up to 5.6 x 1.5, -59..168 C, No. 8 hole (M3 x 6 ISO 7380-1 used)",
     "ETFE (Tefzel)", "bought", maker="McMaster-Carr", source="mcmaster.com/1722N12 3-D STEP")
item("tie-points", "1722N12", [L(x, y, 0.0) for (x, y) in TIE_PTS], (0.2, 0.35, 0.7))
for (x, y) in TIE_PTS: screw("M3", TIE_SCREW_L, L(x, y, TIE_FLOOR), "tie", fam="7380")
TIE_INFO = dict(pn="1722N12", pts=TIE_PTS, floor=TIE_FLOOR, screw=f"ISO7380-M3x{TIE_SCREW_L:g}", thread_in_plate=round(TIE_SCREW_L - TIE_FLOOR, 3),
                tap=TIE_TAP, drill=TIE_DRILL, rating_c=[-59, 168], flammability="UL 94 V-0")
# revD (cadfetch5) fan-lead cord grip (spot + hole: see GLAND above). McMaster-Carr 8183K5 maker STEP (SolidWorks AP214, 5 solids,
# axis z, dome up): seal insert, O-ring (OD 7.5, 1.5 thick, z -6.453..-4.953), body (hex 7.87 AF, M6 thread z -11.303..-6.453),
# dome cap nut (to z 4.953), locknut (10 AF, z -9.128..-6.628). Fitted: the locknut is removed (not fitted, see above); the
# O-ring underside (maker z -6.453) sits on the plate top z 0, so 4.85 of thread is in the plate and the dome stands 11.41 above it.
if GLAND:
    gl = vstep("McMaster_8183K5/8183K5.STEP"); gs = gl.solids()
    assert len(gs) == 5, ("8183K5 solids", len(gs))
    nut = [s_ for s_ in gs if bbx(s_).xlen > 10.5 and bbx(s_).zmax < -6.5]
    assert len(nut) == 1, ("8183K5 locknut", [(round(bbx(s_).xlen, 2), round(bbx(s_).zmax, 2)) for s_ in gs])
    gl = Compound([s_ for s_ in gs if s_ is not nut[0]]); gb = bbx(gl)
    assert abs(gb.zmin + 11.303) < 0.01 and abs(gb.zmax - 4.953) < 0.01 and gb.xlen < 8.0, ("8183K5 frame", gb.zmin, gb.zmax, gb.xlen)
    GLAND.update(seat_z_maker=-6.453, thread_in_plate=round(11.303 - 6.453, 3), top_above_plate=round(4.953 + 6.453, 3))
    part("8183K5", gl, "Cord grip M6, liquid-tight, nickel-plated brass", "McMaster-Carr 8183K5 for the 4 fan leads (bundled in adhesive heat shrink to 2.0-3.3), "
         "IP68 / IP69K, 0..210 F, UL 94 V-0; threads into the M6 x 1 through-tap in the sink plate, O-ring on the plate top; supplied locknut not fitted",
         "nickel-plated brass, rubber seal, rubber O-ring", "bought", maker="McMaster-Carr", source="mcmaster.com/8183K5 3-D STEP (locknut solid removed: not fitted)")
    item("fan-lead-gland", "8183K5", [L(GLAND["at"][0], GLAND["at"][1], 6.453)], (0.78, 0.72, 0.45))

# ---------------- lid (MJF PA12): Grok b form, front turrets for X1/X2/USB ----------------
w = P["wall"]; dr = P["draft_deg"]; R = P["corner_r"]
zs, si = P["shoulder_z"], P["shoulder_in"]
outer = dblock(LX0, LX1, LY0, LY1, 0.0, zs + 0.01, r=R)
outer = outer.fuse(dblock(LX0 + si, TX1 + 10, LY0 + si, LY1 - si, zs, P["terrace_top"], r=R - si, draft=dr, tf=4))
outer = outer.fuse(dblock(TX1 - 8, LX1 - si, LY0 + si, LY1 - si, zs, P["main_top"], r=R - si, draft=dr, tf=12))
inner = dblock(LX0 + w, LX1 - w, LY0 + w, LY1 - w, -1.0, zs + 0.02, r=R - w)
inner = inner.fuse(dblock(LX0 + si + w, TX1 + 10 - w, LY0 + si + w, LY1 - si - w, zs, P["terrace_top"] - w, r=R - si - w, draft=dr, tf=1))
inner = inner.fuse(dblock(TX1 - 8 + w, LX1 - si - w, LY0 + si + w, LY1 - si - w, zs, P["main_top"] - w, r=R - si - w, draft=dr, tf=9))
TURRETS = [(CONN["X1"], TZ, P["turret_d"]), (CONN["X2"], TZ, P["turret_d"]), (USB_X, P["usb_z"], P["usb_turret_d"])]
for (X, Zc, d) in TURRETS:
    t = extrude(Plane(origin=(X, LY0, Zc), z_dir=(0, 1, 0)) * Circle(d / 2), amount=P["turret_len"], taper=-3).solid()
    t = t.fillet(3.0, t.faces().sort_by(Axis.Y)[0].edges())
    t = isect(t, box(LX0, LX1, LY0, LY1, 0.0, P["main_top"]))
    outer = outer.fuse(t)
    inner = inner.fuse(isect(cyl(min(P["turret_bore"], d - 2 * w - 2), (X, WALL_IN, Zc), P["turret_len"] + 10, (0, 1, 0)), box(LX0, LX1, LY0, LY1, 0.2, 200)))
for k, (X, Y) in FEED.items():
    outer = outer.fuse(dround(X, Y, 26.0, 20.0, P["collar_top"], draft=10, tf=1.5))
lid = outer.cut(inner)
for k, (X, Y) in FEED.items(): lid = lid.cut(cyl(16.0, (X, Y, 10), 40))
wl = dblock(CX0 - 0.6, CX1 + 0.6, CY0 - 0.6, CY1 + 0.6, ZCL - 2.0, P["terrace_top"] + 5, r=3.5)
liner = dblock(CX0 - 0.6 - w, CX1 + 0.6 + w, CY0 - 0.6 - w, CY1 + 0.6 + w, max(ZCL - 2.0, ZB1 + 0.3), P["terrace_top"] - 0.5, r=3.5 + w)
lid = lid.fuse(liner).cut(wl)
wy0, wy1 = P["wireway_y0"], P["wireway_y1"]; wff = Z_L - 0.5
ww_liner = box(LX0 + 0.5, CX0 - 0.6, wy0 - w, wy1 + w, wff - w, P["terrace_top"] - 0.5)
lid = lid.fuse(ww_liner.cut(box(LX0 - 5, CX0 + 2, wy0, wy1, wff, 200)))
lid = lid.cut(box(LX0 - 5, CX0 + 2.0, wy0, wy1, wff, P["terrace_top"] + 20))
for k, (X, Y) in FEED.items(): lid = lid.cut(cyl(16.0, (X, Y, 10), 40))
DFLAT = {}
for k, X in CONN.items():
    zlow = bbx(isect(xc[k], box(X - 30, X + 30, LY0, WALL_IN, TZ - 30, TZ))).zmin
    fl = min(43.08 / 2, max(41.45 - 43.08 / 2, TZ - zlow + 0.2)); DFLAT[k] = round(fl, 2)
    dh = cyl(43.08, (X, LY0 - 1, TZ), w + 2, (0, 1, 0)).cut(box(X - 30, X + 30, LY0 - 2, LY0 + w + 2, TZ - 40, TZ - fl))
    lid = lid.cut(dh)
USB_CUT_D, USB_CUT_FLATS = 18.5, 16.5                               # revD (Dan): CnLinko LP-16 cut-out, dia 18.5 between horizontal flats 16.5 apart
uh = isect(cyl(USB_CUT_D, (USB_X, LY0 - 1, P["usb_z"]), w + 2, (0, 1, 0)), box(USB_X - 15, USB_X + 15, LY0 - 2, LY0 + w + 2, P["usb_z"] - USB_CUT_FLATS / 2, P["usb_z"] + USB_CUT_FLATS / 2))
lid = lid.cut(uh)
for i in range(6):
    X = LX0 + 40 + i * (LX1 - LX0 - 80) / 5
    for side, (Y0_, Y1_) in (("S", (LY0 - 2.0, LY0 + 2.0)), ("N", (LY1 - 2.0, LY1 + 2.0))):
        if side == "S" and any(abs(X - tx_) < d / 2 + 6 for (tx_, _, d) in TURRETS): continue
        lid = lid.fuse(dblock(X - 5, X + 5, Y0_, Y1_, 0.0, 16.0, r=1.5, tf=1.5))
for i in range(7):
    X = 120 + i * 18.0
    lid = lid.cut(dblock(X - 2, X + 2, LY1 - 54, LY1 - 24, P["main_top"] - 1.2, P["main_top"] + 5, r=1.9))
for (X, Y) in LID_SCREWS:
    lid = lid.fuse(isect(cyl(9.0, (X, Y, 0), 11.0), dblock(LX0, LX1, LY0, LY1, 0, 11, r=R)))
for (X, Y) in LID_SCREWS:
    lid = lid.cut(cyl(5.6, (X, Y, -0.5), 10.5))
    screw("M4", 12.0, L(X, Y, -pt + 4.0, rx=180), "lid")
wl = bbx(isect(lid, box(USB_X - 0.05, USB_X + 0.05, LY0 - 5, LY0 + 15, P["usb_z"] + USB_CUT_FLATS / 2 + 0.5, P["usb_z"] + USB_CUT_FLATS / 2 + 0.6)))
CN["wall_at_hole"] = round(wl.ylen, 2); CN["wall_outer_y"] = round(wl.ymin, 2); CN["wall_ok"] = CN["wall_at_hole"] <= CN["max_wall"] + 0.01
assert CN["wall_ok"], ("USB-C wall at the cut-out over Dan's 3.0 max (2026-11-21)", CN["wall_at_hole"])
CN["cutout"] = dict(d=USB_CUT_D, flats=USB_CUT_FLATS)
made("lid", "CPDM-ENC-102", lid, (0.18, 0.18, 0.2), "Lid", "walls 3.0, draft 6; front turrets for X1/X2/USB-C; OUT1-4 well + wire-way; M4 heat-set inserts", "MJF PA12")
# revD (cadfetch3): ruthex's own STEP (ruthex.de product page "CAD-Daten" -> "Daten M4x8,1 herunterladen",
# cdn.shopify.com/.../ruthex_RX-M4x8.1.step, sha256 427544ec...). Maker frame: flush (knurled, OD 6.3) end at z 0, pilot down to
# z -8.1 -> rx 180: flush end at the boss face (z 0 of the part frame), pilot up. The knurl (OD 6.3) melts into the 5.6 bore.
rx_ = vstep("ruthex_RX-M4x8.1/ruthex_RX-M4x8.1.step").moved(L(0, 0, 0, rx=180))
assert abs(bbx(rx_).xlen - 6.3) < 0.05 and abs(bbx(rx_).zmax - 8.1) < 0.01, ("ruthex frame", bbx(rx_).xlen, bbx(rx_).zmin, bbx(rx_).zmax)
part("RX-M4x8.1", rx_, "ruthex heat-set insert M4 x 8.1", "ruthex RX-M4x8.1 heat-set insert (maker STEP), in the 5.6 lid boss bores", "brass", "bought", maker="ruthex",
     source="ruthex.de RX-M4x8.1 product page, CAD-Daten (ruthex_RX-M4x8.1.step)")
item("heat-set-inserts-M4", "RX-M4x8.1", [L(X, Y, 0.5) for (X, Y) in LID_SCREWS], (0.8, 0.65, 0.25))
for (key, grp), locs in SCR.items():
    item("screws_" + key + ("_" + grp if grp else ""), SCR_PN[key], locs, (0.35, 0.35, 0.38))
# revD: heat-sink subassembly (Dan 2026-11-20): the machined sink and what is fitted to it before anything else. The feet and
# their screws are NOT in it: they go on after the lid screws (they cover the corner lid screws), so they sit in the top assembly
SUBASM = {f"CPDM-ENC-120-{VAR}": dict(name=f"Heat-sink subassembly {VAR}", desc="heat sink + gap pads + fans + fan screws + cable-tie anchors" + (" + fan-lead cord grip" if GLAND else ""),
          items=[nm for nm in ITEMS if nm == "heat-sink" or nm.startswith(("gap-pads-", "fans-", "fan-lead-gland", "tie-points", "screws_ISO4762-M3x16_fan", "screws_ISO7380-M3x6_tie"))])}

# ---------------- export ----------------
# 1) one STEP per part number (parts/<PN>.stp, in the part's own frame) + the assembly STEP that references them (external
#    references, one instance per placement): STEPCAFControl multi-file mode. PRODUCT name = PN, description = name | what |
#    material | maker | rev (written into the STEP PRODUCT entity after export).
import re, csv
from OCP.TDocStd import TDocStd_Document
from OCP.TCollection import TCollection_ExtendedString
from OCP.XCAFDoc import XCAFDoc_DocumentTool, XCAFDoc_ColorGen
from OCP.TDataStd import TDataStd_Name
from OCP.STEPCAFControl import STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_AsIs
from OCP.IFSelect import IFSelect_RetDone
from OCP.Quantity import Quantity_Color, Quantity_TOC_RGB
ASM = f"CPDM-ENC-100-{VAR}"
def ascii_(s): return re.sub(r"[^\x20-\x7e]", "-", s).replace("'", "")
def full_desc(pn):
    c = CAT[pn]
    return ascii_(f"{c['name']} | {c['desc']} | material: {c['material'] or '-'} | maker: {c['maker']} | {c['kind']} | rev {REV}")
used = {it["pn"] for it in ITEMS.values()}
INVALID = [pn for pn, c in CAT.items() if c["kind"].startswith("made") and not all(s.is_valid for s in c["shape"].solids())]
print("invalid made parts:", INVALID or "none", flush=True)
for pn in list(CAT):
    if pn not in used: print("WARN part defined but not placed:", pn); del CAT[pn]
doc = TDocStd_Document(TCollection_ExtendedString("XmlXCAF"))
st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()); ct = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
asm = st.NewShape(); TDataStd_Name.Set_s(asm, TCollection_ExtendedString(ASM))
lab = {}
(SPN, SA), = SUBASM.items()                                          # revD: the heat-sink subassembly is its own product / file
# OCC's multi-file writer keeps a nested assembly inline in the top file, so the subassembly is placed in the top assembly as
# one product (its world geometry, written to Parts/<SPN>.stp) and that file is then replaced by the real subassembly file,
# written from its own document (components referencing sibling part files)
def _xdoc(): d = TDocStd_Document(TCollection_ExtendedString("XmlXCAF")); return d, XCAFDoc_DocumentTool.ShapeTool_s(d.Main()), XCAFDoc_DocumentTool.ColorTool_s(d.Main())
def _label(st_, ct_, lab_, pn, color):
    if pn not in lab_:
        l_ = st_.AddShape(Solid.make_box(1, 1, 1 + 0.001 * len(lab_)).wrapped, False); TDataStd_Name.Set_s(l_, TCollection_ExtendedString(pn)); lab_[pn] = l_
        ct_.SetColor(l_, Quantity_Color(*color, Quantity_TOC_RGB), XCAFDoc_ColorGen)
    return lab_[pn]
for nm, it in ITEMS.items():
    if nm in SA["items"]: continue
    for loc in it["locs"]: st.AddComponent(asm, _label(st, ct, lab, it["pn"], it["color"]), loc.wrapped)
sub_l = st.AddShape(Solid.make_box(2, 1, 1).wrapped, False); TDataStd_Name.Set_s(sub_l, TCollection_ExtendedString(SPN))
st.AddComponent(asm, sub_l, IDENT.wrapped)
st.UpdateAssemblies()
doc2, st2, ct2 = _xdoc(); sub2 = st2.NewShape(); TDataStd_Name.Set_s(sub2, TCollection_ExtendedString(SPN)); lab2 = {}
for nm in SA["items"]:
    for loc in ITEMS[nm]["locs"]: st2.AddComponent(sub2, _label(st2, ct2, lab2, ITEMS[nm]["pn"], ITEMS[nm]["color"]), loc.wrapped)
st2.UpdateAssemblies()
XO = os.path.join(OUT, "xref"); shutil.rmtree(XO, ignore_errors=True); os.makedirs(os.path.join(XO, "Parts"))
cwd = os.getcwd(); os.chdir(XO)
wr = STEPCAFControl_Writer(); wr.SetNameMode(True); wr.SetColorMode(True)
assert wr.Transfer(doc, STEPControl_AsIs, "Parts/"), "STEP transfer failed"
AFILE = f"custom-pdm-enclosure-{REV}-{VAR}-assembly.step"
assert wr.Write(AFILE) == IFSelect_RetDone, "STEP write failed"
XS = os.path.join(OUT, "xsub"); shutil.rmtree(XS, ignore_errors=True); os.makedirs(XS); os.chdir(XS)
wr2 = STEPCAFControl_Writer(); wr2.SetNameMode(True); wr2.SetColorMode(True)
assert wr2.Transfer(doc2, STEPControl_AsIs, ""), "subassembly STEP transfer failed"
assert wr2.Write(SPN + ".stp") == IFSelect_RetDone, "subassembly STEP write failed"
os.chdir(cwd)
shutil.copyfile(os.path.join(XS, SPN + ".stp"), os.path.join(XO, "Parts", SPN + ".stp")); shutil.rmtree(XS, ignore_errors=True)
# OCC's multi-file writer puts most of the session's model into EVERY external file (about 140 MB each here), so the part
# files are rewritten one by one from the part's own shape (same name, same frame); the assembly keeps its references. So the writer
# gets a small stand-in box per part (the real shapes took over 13 GB of memory here): only names, places and references come from it.
for pn, c in CAT.items():
    s = c["shape"]; s.label = pn; s.color = Color(*next(it["color"] for it in ITEMS.values() if it["pn"] == pn))
    export_step(s, os.path.join(XO, "Parts", pn + ".stp"))
if HSOL:                                                            # the harness file: one named, coloured product per wire ID under CPDM-HAR-200
    export_step(Compound(children=list(HSOL.values()), label=HPN), os.path.join(XO, "Parts", HPN + ".stp"))
    json.dump(HTAB, open(os.path.join(OUT, "harness_paths.json"), "w"), indent=0)
DESC = {pn: full_desc(pn) for pn in CAT}; DESC[ASM] = ascii_(f"custom-pdm enclosure {REV} {VAR} assembly | external references to Parts/*.stp (subassembly + parts) | rev {REV}")
DESC.update({w_: ascii_(d_['desc'] + f" | OD {d_['od']:g} | L {d_['length']:g} mm") for w_, d_ in HTAB.items()})
DESC[SPN] = ascii_(f"{SA['name']} | {SA['desc']} | external references to its sibling part files | rev {REV}")
# Dan 2026-11-20: top assembly STEP at the root, every part AND subassembly STEP in Parts\ beside it (the subassembly file's
# references are sibling part files)
assert "NEXT_ASSEMBLY_USAGE_OCCURRENCE" in open(os.path.join(XO, "Parts", SPN + ".stp"), encoding="latin-1").read(), "subassembly file is not an assembly"
assert f"'Parts/{SPN}.stp'" in open(os.path.join(XO, AFILE), encoding="latin-1").read(), "top assembly does not reference the subassembly file"
def set_desc(path):
    t = open(path, encoding="latin-1").read()
    t = re.sub(r"PRODUCT\('([^']*)',\s*'([^']*)',\s*'[^']*'", lambda m: f"PRODUCT('{m.group(1)}','{m.group(1)}','{DESC.get(m.group(1), '')}'", t)
    open(path, "w", encoding="latin-1").write(t)
for f in [os.path.join(XO, AFILE)] + [os.path.join(XO, "Parts", g) for g in os.listdir(os.path.join(XO, "Parts"))]: set_desc(f)
print("subassembly file", SPN + ".stp", os.path.getsize(os.path.join(XO, "Parts", SPN + ".stp")), "bytes; top", os.path.getsize(os.path.join(XO, AFILE)), flush=True)
# 2) world-placed BREP per item (checks, renders) + a flat single-file copy of the assembly for viewers (convenience only)
kids = []
for nm, it in ITEMS.items():
    s = world(nm); s.label = nm.replace(" ", "_"); s.color = Color(*it["color"]); kids.append(s)
    export_brep(s, os.path.join(OUT, "brep", nm.replace(" ", "_") + ".brep"))
export_step(Compound(children=kids, label=f"custom-pdm-enclosure-{REV}-{VAR}-flat"), os.path.join(OUT, f"custom-pdm-enclosure-{REV}-{VAR}-assembly-flat.step"))
# buying notes by part number: the screws at the board power terminals must be stainless property class 70 (ADR-2026-12-23-terminal-
# screws-a270). SR's number and description say 18-8 and no class, so the class is asked for here and on the drawing, never in them.
# M4 x 8 is one BOM row for the riser feet (terminals T1-T4) and the riser seats, so the whole row is ordered as A2-70.
A270 = [SCR_PN[k] for k in ("ISO4762-M6x14", "ISO4762-M4x6", "ISO4762-M4x8")]
BUY = {pn: "ORDER ALL AS STAINLESS CLASS A2-70 (ISO 3506-1), not plain 18-8" for pn in A270}
BUY["S6X20FSS"] = "Stainless class A2-70 (ISO 3506-1); use uncut, 9.0 into the terminal"
# 3) BOM from the placements
qty = {}
for it in ITEMS.values(): qty[it["pn"]] = qty.get(it["pn"], 0) + len(it["locs"])
order = {"made": 0, "made-set": 1, "harness": 2, "board": 3, "bought": 4, "bought-drawn": 5}
bom = sorted(CAT, key=lambda pn: (order.get(CAT[pn]["kind"], 9), pn))
with open(os.path.join(OUT, f"BOM-{REV}-{VAR}.csv"), "w", newline="") as fh:
    cw = csv.writer(fh); cw.writerow(["part_number", "qty", "name", "maker", "kind", "material", "description", "file", "model_source", "fastener_source", "note"])
    for pn in bom:
        c = CAT[pn]; cw.writerow([pn, qty[pn], c["name"], c["maker"], c["kind"], c["material"], c["desc"], f"Parts/{pn}.stp", c["source"], c["fastener"], BUY.get(pn, "")])
def mat4(loc):
    t = loc.wrapped.Transformation()
    return [round(t.Value(r, c), 9) for r in (1, 2, 3) for c in (1, 2, 3, 4)] + [0, 0, 0, 1]
def loc_info(loc):
    p0 = Vertex(0, 0, 0).moved(loc).center(); p1 = Vertex(0, 0, 1).moved(loc).center(); a = p1 - p0
    return [round(p0.X, 4), round(p0.Y, 4), round(p0.Z, 4)], [round(a.X, 6), round(a.Y, 6), round(a.Z, 6)]
bb = bbx(Compound([world(nm) for nm in ITEMS if not nm.startswith("vendor-plug")]))
lb = bbx(world("lid")); sb = bbx(world("heat-sink"))
meta = dict(variant=VAR, rev=REV, P=P, Z_BOT=Z_BOT, Z_TOP=Z_TOP, X0=X0, M6TOP=M6TOP, TTOP=TTOP, M6_EXT_TOP=M6_EXT_TOP, M4_EXT_TOP=M4_EXT_TOP,
            OUT_SEAT=SEAT, OUT_LUGANG=LUGANG, OUT_RISER_ANG=ANG, CARRIER=dict(x=(CX0 + CTR, CXM, CX1 - CTR), y=(CY0, CY1), z=(Z_CB, ZCL, ZCU), anchors=ANCH),
            footprint=(LX0, LX1, LY0, LY1), lid_bbox=(lb.xmin, lb.xmax, lb.ymin, lb.ymax, lb.zmin, lb.zmax),
            sink_bbox=(sb.xmin, sb.xmax, sb.ymin, sb.ymax, sb.zmin, sb.zmax), overall_no_plugs=(bb.xmin, bb.xmax, bb.ymin, bb.ymax, bb.zmin, bb.zmax),
            CONN=CONN, USB_X=USB_X, FEED=FEED, OUTT=OUTT, T58=T58, fan=fan_info, usb_bulkhead=CN, feet=FEET, lid_screws=LID_SCREWS,
            would_strip=dict(A_J3=dA, B_J6=dB), d_flat_below_centre=DFLAT, hub_bbox=[hb.xmin, hb.xmax, hb.ymin, hb.ymax], hub=dict(at=HUB_AT, holes=HUB_F["holes"], socket=HUB_F["sock"], screw=f"ISO4762-M2.5x{HUB_SCREW_L:g}", tap=HUB_TAP, drill=HUB_DRILL), standoffs=[(n, h) for n, h, _ in SO],
            colors={k: it["color"] for k, it in ITEMS.items()}, items={k: dict(pn=it["pn"], n=len(it["locs"])) for k, it in ITEMS.items()},
            parts={pn: dict(qty=qty[pn], name=c["name"], maker=c["maker"], kind=c["kind"], material=c["material"], desc=DESC[pn], source=c["source"], solids=len(c["shape"].solids())) for pn, c in CAT.items()},
            sr_fasteners=SRF.USED, sr_source=SRF.SOURCE,
            foot_vol=FOOT_VOL, foot_screws=FOOT_SCREWS, subassemblies=SUBASM, gap_pads=PAD_INFO,
            assembly=dict(file=f"xref/{AFILE}", name=ASM), screws=[dict(size=s, L=Lg, grp=g, fam=fm, at=loc_info(l)[0], axis=loc_info(l)[1]) for (s, Lg, l, g, fm) in SCREWS],
            placements={nm: dict(pn=it["pn"], m=[mat4(l) for l in it["locs"]]) for nm, it in ITEMS.items()},   # 4x4 row-major, mm (Fusion insert)
            invalid_made_parts=INVALID, n_fins=len(fins), riser_d={k: round(math.dist(SEAT[k][:2], OUTT[k]), 3) for k in SEAT},
            board_boss=BOSS_INFO, m6_joint=M6_JOINT, m4_joint=M4_JOINT, a270=A270, tie_mounts=TIE_INFO, fan_lead_gland=GLAND, harness_ends=HEND,
            harness=dict(pn=HPN, solids=len(HSOL), wires=sum(d_["kind"] == "wire" for d_ in HTAB.values()), cables=sum(d_["kind"] == "cable" for d_ in HTAB.values()),
                         rows=sum(len(d_["rows"]) for d_ in HTAB.values()), total_length_mm=round(sum(d_["length"] for d_ in HTAB.values()), 1), ids=sorted(HTAB),
                         bend_below_min={w_: d_["r_over_od"] for w_, d_ in HTAB.items() if d_["r_over_od"] < d_["rmul"] - 1e-6}, wire_ends=WIRE_ENDS) if HTAB else None)
json.dump(meta, open(os.path.join(OUT, "meta.json"), "w"), indent=1, default=str)
print("done", VAR, len(ITEMS), "items", len(CAT), "part numbers", "overall(no plugs)", [round(v, 1) for v in meta["overall_no_plugs"]], "would-strip", dA, dB)
