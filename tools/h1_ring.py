"""Smaller bare copper ring at the screw hole beside a +12 V M6 power terminal: 5.7 -> 4.6 mm on every copper layer and both
solder-mask openings. Hole (3.2 mm) and every position stay as they are.

  <python with pcbnew 9> tools/h1_ring.py <board.kicad_pcb> [HOLE=TERMINAL ...]     default H1=J1 (boards A and B)
The one-board calls shrink() for H1001 / H2001 / H3001 (tools/one_board_pcb.py, PR 225). On boards A and B this is a trial stage,
NOT part of their builds until the owner says yes (question U1, ADR-2026-12-25-3board-h1-known-gap).

Why: the ring sits at heat-sink potential (standoff / screw / boss). At 5.7 mm it is 0.583 mm from the terminal's bare 10 x 10 body
(Wuerth 7461084); 4.6 mm gives 1.133, which meets the damp-dirt target of docs/enclosure-v2c.md 7e (0.8 mm in air, 1.10 along the
surface). Stops if the gap is still short. Idempotent: a ring that is already 4.6 passes.
"""
import re
import sys

RING_OLD, RING_D, GAP_MIN, TERM_BODY = 5.7, 4.6, 1.10, 10.0     # mm


def shrink(target, holes):
    """Text edit (no pcbnew objects, so a board can be loaded after it). holes = {hole ref: terminal ref}. Returns how many changed."""
    with open(target, encoding="utf-8") as fh:
        t = fh.read()

    def fp_at(ref):
        i = t.index('(property "Reference" "%s"' % ref)
        s0 = t.rindex("\n\t(footprint ", 0, i)
        m = re.search(r"\n\t\t\(at ([-\d.]+) ([-\d.]+)", t[s0:i])
        return i, float(m.group(1)), float(m.group(2))

    n = 0
    for h, j in holes.items():
        i, hx, hy = fp_at(h)
        _, jx, jy = fp_at(j)
        m = re.compile(r"\(pad \"1\" thru_hole circle\n\t\t\t\(at 0 0\)\n\t\t\t\(size ([\d.]+) ([\d.]+)\)\n\t\t\t\(drill 3\.2\)").search(t, i)
        if not m or "\n\t(footprint " in t[i:m.start()] or m.group(1) != m.group(2) or float(m.group(1)) not in (RING_OLD, RING_D):
            sys.exit("h1_ring: %s: the %.1f mm ring on a 3.2 mm hole was not found" % (h, RING_OLD))
        n += float(m.group(1)) != RING_D
        t = t[:m.start()] + m.group(0).replace("(size %s %s)" % m.groups(), "(size %s %s)" % (RING_D, RING_D)) + t[m.end():]
        dx = max(abs(hx - jx) - TERM_BODY / 2, 0.0)
        dy = max(abs(hy - jy) - TERM_BODY / 2, 0.0)
        gap = (dx * dx + dy * dy) ** 0.5 - RING_D / 2
        print("h1_ring: %s ring %.1f mm, %.3f mm to the body of %s" % (h, RING_D, gap, j))
        if gap < GAP_MIN:
            sys.exit("h1_ring: %s ring is %.3f mm from %s (need %.2f)" % (h, gap, j, GAP_MIN))
    with open(target, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(t)
    return n


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1].startswith("-"):
        raise SystemExit(__doc__)
    board = sys.argv[1]
    if shrink(board, dict(a.split("=") for a in sys.argv[2:]) or {"H1": "J1"}):
        import pcbnew
        b = pcbnew.LoadBoard(board)
        for z in b.Zones():
            z.UnFill()
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        b.Save(board)
    print("h1_ring: done")
