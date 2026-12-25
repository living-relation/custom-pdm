"""Enclosure copy for the one-board PCB (Dan 2026-12-18: keep the 3-board enclosure unchanged; the big board gets its own
modified copy; nothing on the outside or the look of the enclosure changes).

This is NOT a second copy of the enclosure source: it reads enclosure/v2c/src/build_v2c.py (the released 3-board build,
never edited from here), swaps the three main boards for the one-board PCB and the 8 set-screw standoffs for standoffs with a
built-in stud (Dan 2026-12-24, N3 b), gives the build its own assembly and heat-sink subassembly numbers, and runs it (run_one.sh gives it its own RUN_DIR, so the v2c checks run on it unchanged). Every other part, the outside, the lid, the sink, the bars, the deck with the 3 input boards and
the wiring stay byte-for-byte what v2c builds. Box fit (docs/one-board-plan.md): the one-board outline is the three
outlines plus the two 1.75 mm seams; the seams cross nothing in the box (GH cables pass 0.5 mm above them, the board
bosses below them are supports), so no enclosure part moves.

usage (WSL): bash enclosure/one-board/run_one.sh   (build + every v2c check, own RUN_DIR)
board-ONE.step: kicad-cli pcb export step of hardware/one-board/one-board.kicad_pcb with the A / B model folders (as
export_boards.ps1 does for board A / B), placed like board B (same KiCad frame).
"""
import os
import sys

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "v2c", "src")
text = open(os.path.join(SRC, "build_v2c.py"), encoding="utf-8").read()


def swap(old, new, count=1):
    global text
    n = text.count(old)
    assert n == count, (old[:60], n)
    text = text.replace(old, new)


swap('ASM = f"CPDM-ENC-100-{VAR}"', 'ASM = f"CPDM-ENC-200-{VAR}"')
# its own assembly file name and description (never the 3-board assembly's; every shared part file keeps its name and description)
swap('AFILE = f"custom-pdm-enclosure-{REV}-{VAR}-assembly.step"', 'AFILE = f"custom-pdm-enclosure-one-board-{VAR}-assembly.step"')
swap('f"custom-pdm enclosure {REV} {VAR} assembly |', 'f"custom-pdm enclosure one-board {VAR} assembly (one main PCB, 3 MCUs) |')
swap('custom-pdm-enclosure-{REV}-{VAR}-flat"', 'custom-pdm-enclosure-one-board-{VAR}-flat"')
swap('custom-pdm-enclosure-{REV}-{VAR}-assembly-flat.step"', 'custom-pdm-enclosure-one-board-{VAR}-assembly-flat.step"')
swap('stepI = import_step(os.path.join(BOARDS, "input-board.step"))',
     'stepI = import_step(os.path.join(BOARDS, "input-board.step"))\n'
     'stepONE = import_step(os.path.join(BOARDS, "board-ONE.step"))')
swap('part("CPDM-PCB-IN",',
     'part("CPDM-PCB-ONE", stepONE, "One-board main PCB (boards A1 + A2 + B on one PCB, 3 MCUs)", '
     '"one-board track (docs/one-board-plan.md); KiCad hardware/one-board, STEP of one-board.kicad_pcb", '
     '"FR4 4-layer PCB assembly", "board", source="hardware/one-board/one-board.kicad_pcb")\n'
     'part("CPDM-PCB-IN",')
swap('item("board-B", "CPDM-PCB-B", [L(X0["B"] + 37.846, -33.274, Z_BOT)], (0.1, 0.45, 0.15))',
     'item("board-ONE", "CPDM-PCB-ONE", [L(X0["B"] + 37.846, -33.274, Z_BOT)], (0.1, 0.45, 0.15))\n'
     'CAT.pop("CPDM-PCB-A"); CAT.pop("CPDM-PCB-B")   # one-board: A / B are not in this box (every CAT part needs an item)')
swap('item("board-A1", "CPDM-PCB-A", [L(X0["A1"] + 37.846, -33.274, Z_BOT)], (0.1, 0.45, 0.15))\n', '')
swap('item("board-A2", "CPDM-PCB-A", [L(X0["A2"] + 37.846, -33.274, Z_BOT)], (0.1, 0.45, 0.15))\n', '')

# ---- standoffs with a built-in stud (Dan, card N3 b, 2026-12-24; ADR-2026-12-24-n3-stud-standoffs): the 8 M3 set screws of the 3-board
# build go; one male-female standoff per place screws through the board into the heat-sink post. One-board only.
# Deck x6: Keystone 24294 (hex 5.0, body 25, stud 8.0, female 8.0). Carrier x2: Ettinger 005.13.908 (hex 5.5, body 8, stud 8.0 with
# undercut, female 5.0). Stud 8.0 - board 1.77 = 6.23 in the post, as the M3 x 8 board screws: the 1.5 D rule holds, no exception.
# No maker CAD can be had without a sign-up (Keystone: e-mail form) or at all (Ettinger), so both are DRAWN from the makers'
# published sizes ("bought-drawn", bomcheck_v2c.py). Frame: shoulder face at z 0, body up, stud down.
MF_CODE = '''MF_STUD = 8.0; MF_THREAD = MF_STUD - T_PCB
assert 1.5 * 3 <= MF_THREAD <= BOSS_TAP and BOSS_DRILL - BOSS_TAP >= 0.5 * 3 - 1e-9, ("standoff stud in the sink post", MF_THREAD)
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
'''
CARRIER_NEW = MF_CODE + '''assert 1.4 * 3 <= 5.0 - 0.5, "carrier screw M3 x 6 goes 4.2 into the 5.0 female thread"
part("005.13.908", mf_standoff(5.5, 8.0, 5.0, (2.2, 1.25)), "M3 x 8 hex standoff male-female AF5.5, stud 8",
     "Ettinger 005.13.908: M3 stud 8.0 with undercut, female M3 x 5.0 (carrier standoffs, through board B H2 / H4 into the sink posts); DRAWN from the maker's data sheet, "
     "BEST-GUESS FROM DATASHEET (undercut 2.2 x 1.25 per the maker's DIN 76-1 table; end chamfers ASSUMED); the maker publishes no CAD",
     "1.4305 (303) stainless steel", "bought-drawn", maker="Ettinger", source="ettinger.de 005.13.908 product page, data sheet and sketch; no maker CAD published", fastener="maker")
item("standoffs-M3x8-MF-carrier", "005.13.908", [L(X, Y, Z_TOP) for (X, Y) in ANCH], (0.8, 0.7, 0.3))
'''
DECK_NEW = '''part("24294", mf_standoff(5.0, P["so_m3_len"], 8.0, None), "M3 x 25 hex standoff male-female AF5, stud 8",
     "Keystone 24294: M3 stud 8.0, female M3 x 8.0 (input-deck standoffs, through the board into the sink posts); DRAWN from the maker's product page, "
     "BEST-GUESS FROM DATASHEET (end chamfers ASSUMED); swap in the maker STEP (keyelco.com, sent by e-mail) when it is at hand",
     "stainless steel", "bought-drawn", maker="Keystone Electronics", source="keyelco.com/product.cfm/product_id/4526 and catalogue K75 p.87; maker STEP not fetched (e-mail form)", fastener="maker")
item("standoffs-M3x25-MF", "24294", [L(X, Y, Z_TOP) for (n, h, (X, Y)) in SO], (0.8, 0.7, 0.3))
# insulating sleeve on all 6 long standoffs (question N4, default taken 2026-12-24, ADR-2026-12-24-n4-standoff-sleeve): two of them stand
# beside the bare +12 V M6 terminals. Shrunk on at the bench, trimmed flush with the stud end; the top 6 stays bare for the nut driver.
# Drawn with the full free-recovered wall 0.30 (stretched over the hex it is thinner), so the gaps in the model are the smallest ones.
SLV_L, SLV_W = 19.0, 0.30
slv_ = hexp(5.0 + 2 * SLV_W, (0, 0, 0), SLV_L) & cyl(2 * (5.0 / 3 ** 0.5 + SLV_W), (0, 0, 0), SLV_L)
part("HSTTK25-48-Q", one(slv_.cut(hexp(5.0, (0, 0, -1), SLV_L + 2))), "Heat-shrink sleeve 6.4 / 3.2 clear, cut 19 (M3 x 25 standoffs)",
     "Panduit HSTTK25-48-Q Dry-Shrink Kynar thin wall: 2:1, expanded ID 6.4 min, recovered ID 3.2 max, wall 0.30 nominal, -55..175 C, sold as 48 in pieces (all 6 come from one); "
     "shrink on the hex, trim to 19 flush with the stud end, top 6 bare. DRAWN on the hex at full wall, BEST-GUESS FROM DATASHEET (a shrunk sleeve has no maker model)",
     "cross-linked PVDF", "bought-drawn", maker="Panduit", source="panduit.com HSTTK25-48-Q product page (specifications table), read 2026-12-24")
item("standoff-sleeves-M3x25", "HSTTK25-48-Q", [L(X, Y, Z_TOP) for (n, h, (X, Y)) in SO], (0.85, 0.9, 0.95))
'''


def swap_block(first, last, new):
    """replace everything from the one place `first` stands through the end of the line that starts with `last`"""
    global text
    assert text.count(first) == 1 and text.count("\n" + last) == 1, (first[:60], text.count(first), last[:60], text.count("\n" + last))
    i = text.index(first)
    j = text.index("\n", text.index("\n" + last) + 1) + 1
    assert i < j, (first[:60], last[:60])
    text = text[:i] + new + text[j:]


swap_block("STUD_E = 5.0\n", 'item("standoff-studs-M3x10-carrier"', CARRIER_NEW)
# board B H1 (default, 2026-12-24, ADR-2026-12-24-bh1-small-head-screw): the 5.5 head of the normal M3 x 8 is 0.68 from the bare +12 V M6
# terminal J3001. One stainless small-head screw there; it is not an SR Fasteners part, so it stays out of SCREWS (fusion_v2c.py puts an
# SR body on every SCREWS row); standoff_check_one.py checks its gap, thread and key access.
swap('if (n, h) not in so_set: screw("M3", 8.0, L(X, Y, Z_TOP), "board")\n', '''if (n, h) not in so_set | {("B", "H1")}: screw("M3", 8.0, L(X, Y, Z_TOP), "board")
sh_ = cyl(4.5, (0, 0, 0), 3.0); sh_ = sh_.fillet(0.24, sh_.edges().sort_by(Axis.Z)[-1:])
sh_ = one(sh_.cut(hexp(2.5, (0, 0, 1.7), 1.4)))
sk_ = cyl(3.0, (0, 0, -8.0), 8.0); sk_ = sk_.chamfer(0.3, None, sk_.edges().sort_by(Axis.Z)[:1])
part("SNSS-M3-8-SD", one(sh_.fuse(sk_)), "M3 x 8 socket head cap screw, small head 4.5",
     "NBK SNSS-M3-8-SD: head dia 4.5 x 3.0, hex 2.5, A2-70; board B H1 only, beside the +12 V terminal; DRAWN from the maker's table, "
     "BEST-GUESS FROM DATASHEET (socket depth 1.3 and edge radius ASSUMED as ISO 4762 M3; cosmetic thread); the maker's CAD needs a sign-in",
     "SUSXM7 stainless steel (A2-70)", "bought-drawn", maker="NBK", source="nbk1560.com SNSS-M3-SD product page (specs table), read 2026-12-24", fastener="maker")
item("screws_SNSS-M3x8_board", "SNSS-M3-8-SD", [L(X, Y, Z_TOP) for n, h, (X, Y) in BOSS if (n, h) == ("B", "H1")], (0.35, 0.35, 0.38))
''')
swap_block('assert 4.5 <= stud_in_standoff("92015A107")', 'item("standoff-studs-M3x12-deck"', DECK_NEW)
# the heat-sink subassembly loses the set screws, so it is another part: its own number, as 200 stands beside 100
swap('SUBASM = {f"CPDM-ENC-120-{VAR}"', 'SUBASM = {f"CPDM-ENC-220-{VAR}"')
swap('dict(name=f"Heat-sink subassembly {VAR}"', 'dict(name=f"Heat-sink subassembly {VAR}, one-board"')
swap(' + cable-tie anchors + standoff set screws"', ' + cable-tie anchors"')
swap('"screws_ISO7380-M3x6_tie", "standoff-studs-")', '"screws_ISO7380-M3x6_tie")')

# rev B (2026-12-24, ADR-2026-12-24-lid-post-scallops): the lid could not be lowered past the GND bar. R5.5 about the dia 9 posts = 1.0 gap,
# 1.4 longer towards x+: the lid comes down shifted that way (storyboard_v2c.py step 19), so the 1.0 holds on the whole way down
swap("    gnd_relief=0.0, ", "    gnd_relief=5.5, ")
swap("    gnd_relief_x=0.0, ", "    gnd_relief_x=1.4, ")
swap("import harness_paths_v2c as HP\n", "import harness_paths_v2c as HP; HP.USE_NEXT = True   # rev B: W039 no longer runs through itself\n")

if __name__ == "__main__":
    if "--check" in sys.argv:          # only prove the swaps still apply to the current build_v2c.py
        print("one-board enclosure swaps: OK")
        sys.exit(0)
    sys.path.insert(0, SRC)
    os.chdir(SRC)
    g = {"__name__": "__main__", "__file__": os.path.join(SRC, "build_v2c.py")}
    exec(compile(text, g["__file__"], "exec"), g)
