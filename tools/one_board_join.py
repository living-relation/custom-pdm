"""One-board redesign: join the shared nets across the two seams of the merged board (after tools/one_board_pcb.py).

On three boards GND and +12V meet only through the copper bars and CAN through the X2 harness. On one board:
- GND: a bridge pour on In1.Cu (the GND plane layer of both boards) across each seam;
- +12V: a bridge pour on B.Cu (the +12V back pour of both boards) across each seam. The bars still carry the feed
  current (bar 20 x 5 mm vs 1 oz bottom copper: the board path takes a few % at most; heat model re-run is Phase 3);
- CAN_H / CAN_L: A1-to-A2 tracks between the CAN wire pads (J1003 -> J2003), routed by the
  repo's grid router (tools/route_board_a.py) on F.Cu only, never through a non-GND pour: In1 is the GND plane,
  In2 holds board B's +12V feed plane, B.Cu is the +12V back pour on the heat-sink pedestals. The track may cross
  the top GND pour. B's CAN (B_CAN_H / B_CAN_L) is NOT on copper: its pads sit in a pocket that board B's +12V feed
  pours close on every layer (F.Cu outputs / +12V, In2 feed plane, B.Cu back pour); a via there would pierce the
  feed. B joins the bus through its wire pads and the X2 harness, as on three boards.
Run with KiCad 9 python. Usage: python tools/one_board_join.py <one-board.kicad_pcb>
"""
import os
import sys
import uuid

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import route_board_a as R  # noqa: E402
from one_board_sch import NS, UUID_RE  # noqa: E402

SEAMS = [(73.544, 75.294), (147.934, 149.684)]   # B | A1, A1 | A2 (mm, B frame)
BRIDGE_Y = (-30.0, 58.0)                          # clear of the lid-boss notches and the south edge parts
BRIDGE_OVERLAP = 1.0                              # mm into each board's own pour
CAN_JOBS = [("CAN_H", ("J1003", "2"), ("J2003", "2")), ("CAN_L", ("J1003", "1"), ("J2003", "1"))]
WIN = (76.0, -34.6, 222.0, 61.7)                  # routing window: A1 + A2


def bridge(board, net, layer, x0, x1, prio, name):
    z = pcbnew.ZONE(board)
    z.SetLayer(board.GetLayerID(layer))
    z.SetNet(board.FindNet(net))
    z.SetZoneName(name)
    z.SetAssignedPriority(prio)
    ref = next(zz for zz in board.Zones() if zz.GetNetname() == net and zz.IsOnLayer(board.GetLayerID(layer)) and not zz.GetIsRuleArea())
    z.SetLocalClearance(ref.GetLocalClearance())
    z.SetMinThickness(ref.GetMinThickness())
    z.SetPadConnection(ref.GetPadConnection())
    z.SetThermalReliefGap(ref.GetThermalReliefGap())
    z.SetThermalReliefSpokeWidth(ref.GetThermalReliefSpokeWidth())
    o = z.Outline()
    o.NewOutline()
    for x, y in ((x0, BRIDGE_Y[0]), (x1, BRIDGE_Y[0]), (x1, BRIDGE_Y[1]), (x0, BRIDGE_Y[1])):
        o.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    board.Add(z)
    return ref.GetAssignedPriority()


FREE_ZONE_NETS = {"GND"}   # pours a CAN track may cross (the fill flows round it); every other pour is a wall


def zone_walls(board):
    """Make the grid router zone-aware: every non-GND copper pour (feed, outputs, +3V3 ...) on a routing layer is an
    obstacle (its outline grown by 0.5 mm), so a CAN track never cuts a power pour. route_board_a itself is unchanged."""
    import numpy as np
    from matplotlib.path import Path
    from shapely.geometry import Polygon
    walls = []
    for z in board.Zones():
        if z.GetIsRuleArea() or z.GetNetname() in FREE_ZONE_NETS:
            continue
        o = z.Outline().Outline(0)
        poly = Polygon([(pcbnew.ToMM(o.CPoint(k).x), pcbnew.ToMM(o.CPoint(k).y)) for k in range(o.PointCount())]).buffer(0.5)
        layers = [ly for ly in R.LAYERS + ["In1.Cu"] if z.IsOnLayer(board.GetLayerID(ly))]
        if layers and not poly.is_empty:
            for g in getattr(poly, "geoms", [poly]):
                walls.append((Path(np.array(g.exterior.coords)), g.bounds, layers))
    orig = R.build_dist

    def build_dist(net):
        D, H = orig(net)
        for path, (bx0, by0, bx1, by1), layers in walls:
            i0, i1 = max(0, int((bx0 - R.x0) / R.G)), min(R.NX, int((bx1 - R.x0) / R.G) + 2)
            j0, j1 = max(0, int((by0 - R.y0) / R.G)), min(R.NY, int((by1 - R.y0) / R.G) + 2)
            if i0 >= i1 or j0 >= j1:
                continue
            pts = np.column_stack([R.GX[j0:j1, i0:i1].ravel(), R.GY[j0:j1, i0:i1].ravel()])
            inside = path.contains_points(pts).reshape(j1 - j0, i1 - i0)
            for ly in layers:
                D[ly][j0:j1, i0:i1][inside] = 0.0
        return D, H
    R.build_dist = build_dist


def stable_uuids(pcb):
    """Items made here and in one_board_pcb.py (outline, seam pours, CAN tracks) get random UUIDs from KiCad, and
    KiCad's save order follows them. Give each new item a uuid5 of its own content, then order the top-level items
    of each kind by UUID, so a rebuild is byte-identical. Copied items already carry uuid5s."""
    from one_board_pcb import children
    with open(pcb, encoding="utf-8") as fh:
        t = fh.read()
    seen = {}

    def renew(kind, txt):
        m = UUID_RE.search(txt)
        if not m or m.group(0)[14] == "5":
            return txt
        body = UUID_RE.sub("", txt)
        key = kind + body
        seen[key] = seen.get(key, 0) + 1
        new = str(uuid.uuid5(NS, "one-board-new:%s:%d" % (key, seen[key])))
        return txt.replace(m.group(0), new, 1)
    ch = [(k, renew(k, x)) for k, x in children(t)]
    order, groups = [], {}
    for k, x in ch:
        if k not in groups:
            order.append(k)
            groups[k] = []
        groups[k].append(x)
    for k in order:
        if k not in ("net", "footprint") and k not in ("version", "generator", "generator_version", "general", "paper",
                                                       "title_block", "layers", "setup", "property", "embedded_fonts"):
            groups[k].sort(key=lambda x: (UUID_RE.search(x).group(0) if UUID_RE.search(x) else "", x))
    left = UUID_RE.findall("".join(x for k in order for x in groups[k]))
    if any(u[14] != "5" and u != "00000000-0000-0000-0000-000000000000" for u in left):
        sys.exit("one_board_join: a non-uuid5 UUID is left inside an item")
    with open(pcb, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("(kicad_pcb\n" + "\n".join("\t" + x for k in order for x in groups[k]) + "\n)\n")


def seg_key(t):
    return (t.GetClass(), t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y)


def main(pcb):
    b = pcbnew.LoadBoard(pcb)
    for k, (a, c) in enumerate(SEAMS):
        x0, x1 = a - BRIDGE_OVERLAP, c + BRIDGE_OVERLAP
        bridge(b, "GND", "In1.Cu", x0, x1, 5, "one-board GND seam %d" % (k + 1))
        bridge(b, "+12V", "B.Cu", x0, x1, 5, "one-board +12V seam %d" % (k + 1))
    # F.Cu only: the CAN wire pads are through-hole, so no via is needed; In1 (GND plane), In2 (board B's +12V
    # feed plane) and B.Cu (+12V back pour) are not touched; on F.Cu every non-GND pour is a wall (zone_walls)
    R.setup(b, WIN, layers=["F.Cu"])
    zone_walls(b)
    before = {seg_key(t) for t in b.GetTracks() if t.GetNetname() in ("CAN_H", "CAN_L") and t.GetLayer() == b.GetLayerID("B.Cu")}
    jobs = []
    for net, (r1, p1), (r2, p2) in CAN_JOBS:
        jobs.append((net, R.padpos(r1, p1) + (R.LAYERS,), R.padpos(r2, p2) + (R.LAYERS,)))
    if not R.run_jobs(jobs):
        sys.exit("one_board_join: CAN routing failed")
    after = {seg_key(t) for t in b.GetTracks() if t.GetNetname() in ("CAN_H", "CAN_L") and t.GetLayer() == b.GetLayerID("B.Cu")}
    if after - before:
        sys.exit("one_board_join: the CAN route used B.Cu (the +12V back pour); widen the window or reroute")
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(pcb)
    stable_uuids(pcb)
    print("one_board_join: seams bridged (GND In1, +12V B.Cu), CAN A1-A2 routed; saved %s" % pcb)


if __name__ == "__main__":
    main(sys.argv[1])
    sys.stdout.flush()
    os._exit(0)          # pcbnew can crash at interpreter exit after several boards; the work is saved
