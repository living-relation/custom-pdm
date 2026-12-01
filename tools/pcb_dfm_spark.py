"""Spark hand-build DFM stage (KiCad 9 python): small-part vias out of pads + reference designators on the silkscreen.

usage: python tools/pcb_dfm_spark.py <board.kicad_pcb> [--report <file.json>]

Why (Wesley, Spark SMT line, 2026-11-30; Dan A1 a / A3 a / F1 a, 2026-11-30):
  1. A via inside an SMD pad has to be ordered epoxy-filled and capped (ADR-2026-11-20-hwprotect c), an expensive
     fab option. The vias in the pads of small parts (resistors, caps, connectors, diodes, the op-amp) only carry a
     signal or GND, so each one is moved just outside its pad and joined to it by a short track on the pad's layer.
     The exposed-pad thermal vias of the PROFET switches (BTS*) and the TI 5 V module (LMZM*) stay: they carry the
     supply and the heat (data sheets). They become plain vias, tented on the back (no fill).
  2. Hand / small-batch assembly needs the reference designators printed: every footprint's reference is shown on
     its side's silkscreen, placed next to the part clear of pads, other silk and the board edge (1.02 mm text,
     on the part body where nothing else fits; a label with no clear spot stays hidden and is listed).
A via move is only made when the moved via, the moved track ends and the new stub all clear every other-net pad,
track and via by the board's minimum clearance + 0.05 mm (then exactly the minimum, then as a 0.6 / 0.3 mm via, if needed), keep hole-to-hole spacing, and stay inside the board.
A move must not raise the unconnected count (a moved track can split a pour). Vias that cannot be moved are
listed and left (they stay in the fab notes as via-in-pad). Idempotent.
"""
import json
import math
import sys

import pcbnew

mm = pcbnew.FromMM
KEEP = ("BTS", "LMZM")          # value prefixes whose exposed-pad thermal vias stay
MASK_GAP = mm(0.10)             # via ring edge to pad edge (outside the pad's mask opening)
EXTRA = mm(0.05)                # margin on top of the board's minimum clearance
EDGE = mm(0.30)                 # copper to board edge
STEP = mm(0.05)
SMALL_VIA = (mm(0.6), mm(0.3))  # last-resort via size (diameter, drill) for a tight pin row


def same_pos(a, b, tol=mm(0.001)):
    return abs(a.x - b.x) <= tol and abs(a.y - b.y) <= tol


def pad_rect_pts(p, grow):
    """Points on the pad's outline grown by `grow` (pad frame), every STEP, in board coordinates."""
    sz = p.GetSize(pcbnew.F_Cu) if hasattr(p, "GetSize") else p.GetSize()
    w, h = sz.x / 2 + grow, sz.y / 2 + grow
    ang = p.GetOrientation().AsRadians()
    c = p.GetPosition()
    pts = []
    per = 4 * (w + h)
    n = max(8, int(per / STEP))
    for i in range(n):
        t = per * i / n
        if t < 2 * w:
            x, y = -w + t, -h
        elif t < 2 * w + 2 * h:
            x, y = w, -h + (t - 2 * w)
        elif t < 4 * w + 2 * h:
            x, y = w - (t - 2 * w - 2 * h), h
        else:
            x, y = -w, h - (t - 4 * w - 2 * h)
        xr = x * math.cos(ang) + y * math.sin(ang)
        yr = -x * math.sin(ang) + y * math.cos(ang)
        pts.append(pcbnew.VECTOR2I(int(c.x + xr), int(c.y + yr)))
    return pts


def edge_dist(segs, q):
    """Distance from q to the nearest board-outline segment."""
    best = None
    for (ax, ay, bx, by) in segs:
        dx, dy = bx - ax, by - ay
        L = dx * dx + dy * dy
        t = 0 if L == 0 else max(0.0, min(1.0, ((q.x - ax) * dx + (q.y - ay) * dy) / L))
        d = math.hypot(q.x - ax - t * dx, q.y - ay - t * dy)
        best = d if best is None or d < best else best
    return best


def outline_segs(poly):
    segs = []
    for i in range(poly.OutlineCount()):
        for ch in [poly.COutline(i)] + [poly.CHole(i, h) for h in range(poly.HoleCount(i))]:
            n = ch.PointCount()
            for k in range(n):
                a, c = ch.CPoint(k), ch.CPoint((k + 1) % n)
                segs.append((a.x, a.y, c.x, c.y))
    return segs


class Board:
    def __init__(self, b):
        self.b = b
        ds = b.GetDesignSettings()
        self.clr = ds.m_MinClearance + EXTRA
        self.h2h = ds.m_HoleToHoleMin
        self.cu = [l for l in b.GetEnabledLayers().CuStack()]
        self.outline = pcbnew.SHAPE_POLY_SET()
        b.GetBoardPolygonOutlines(self.outline)
        self.segs = outline_segs(self.outline)
        self.pads = [p for fp in b.GetFootprints() for p in fp.Pads()]

    def inside(self, pos, r):
        if not self.outline.Contains(pcbnew.VECTOR2I(pos)):
            return False
        return edge_dist(self.segs, pos) >= r + EDGE

    def hits(self, item, layer, skip, net):
        """True if `item` on `layer` comes within the clearance of any other-net copper (or any SMD pad for vias)."""
        s = item.GetEffectiveShape(layer)
        bb = item.GetBoundingBox()
        bb.Inflate(self.clr + mm(1))
        for t in self.b.GetTracks():
            if t in skip or not t.IsOnLayer(layer) or t.GetNetCode() == net:
                continue
            if not bb.Intersects(t.GetBoundingBox()):
                continue
            if s.Collide(t.GetEffectiveShape(layer), self.clr):
                return True
        isvia = item.GetClass() == "PCB_VIA"
        for p in self.pads:
            if not p.IsOnLayer(layer) or not bb.Intersects(p.GetBoundingBox()):
                continue
            if p.GetNetCode() == net and not (isvia and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD):
                continue
            c = self.clr if p.GetNetCode() != net else MASK_GAP
            if s.Collide(p.GetEffectiveShape(layer), c):
                return True
        return False

    def unconnected(self):
        pcbnew.ZONE_FILLER(self.b).Fill(self.b.Zones())
        self.b.BuildConnectivity()
        return self.b.GetConnectivity().GetUnconnectedCount(True)

    def connected_ok(self):
        """A move must not leave any pad or pour island unconnected (it can split a pour)."""
        return self.unconnected() <= self.base

    def hole_ok(self, v, skip):
        r = v.GetDrillValue() / 2
        pos = v.GetPosition()
        for t in self.b.GetTracks():
            if t in skip or t.GetClass() != "PCB_VIA":
                continue
            d = math.hypot(t.GetPosition().x - pos.x, t.GetPosition().y - pos.y)
            if d - r - t.GetDrillValue() / 2 < self.h2h:
                return False
        for p in self.pads:
            if p.GetDrillSize().x > 0:
                d = math.hypot(p.GetPosition().x - pos.x, p.GetPosition().y - pos.y)
                if d - r - p.GetDrillSize().x / 2 < self.h2h:
                    return False
        return True


def vias_in_pads(b):
    vias = [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA"]
    out = []
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            bb = p.GetBoundingBox()
            for v in vias:
                if bb.Contains(v.GetPosition()) and p.HitTest(v.GetPosition()):
                    out.append((fp, p, v))
    return out


def move_via(B, fp, p, v):
    b = B.b
    net = v.GetNetCode()
    old = pcbnew.VECTOR2I(v.GetPosition())
    vw = v.GetWidth(pcbnew.F_Cu)
    padlayer = pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu
    ends = [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK" and t.GetNetCode() == net
            and (same_pos(t.GetStart(), old) or same_pos(t.GetEnd(), old))]
    far = [t for t in ends if t.GetLayer() != padlayer]          # leave the via on other layers: follow it
    stubw = max([t.GetWidth() for t in ends] + [mm(0.25)])
    stubw = min(stubw, mm(0.4))
    cands = []
    for k in range(0, 30):
        cands += pad_rect_pts(p, vw // 2 + MASK_GAP + k * STEP)
    cands.sort(key=lambda q: (q.x - old.x) ** 2 + (q.y - old.y) ** 2)
    tries = 0
    for q in cands:
        if not B.inside(q, vw // 2):
            continue
        v.SetPosition(q)
        if not B.hole_ok(v, [v]) or any(B.hits(v, l, [v], net) for l in B.cu):
            continue
        saved = []
        ok = True
        for t in far:
            s0, e0 = pcbnew.VECTOR2I(t.GetStart()), pcbnew.VECTOR2I(t.GetEnd())
            saved.append((t, s0, e0))
            if same_pos(s0, old):
                t.SetStart(q)
            else:
                t.SetEnd(q)
            if B.hits(t, t.GetLayer(), [v] + far, net):
                ok = False
        stub = pcbnew.PCB_TRACK(b)
        stub.SetLayer(padlayer)
        stub.SetStart(p.GetPosition())
        stub.SetEnd(q)
        stub.SetWidth(stubw)
        stub.SetNetCode(net)
        if ok and B.hits(stub, padlayer, [v] + far, net):
            ok = False
        if ok:
            b.Add(stub)
            if B.connected_ok():
                return q
            B.stale.append(stub)           # KiCad 9: BOARD.Remove() mid-run corrupts item lists; removed once at the end
            stub.SetEnd(stub.GetStart())
            tries += 1
            if tries >= 6:
                for t, s0, e0 in saved:
                    t.SetStart(s0)
                    t.SetEnd(e0)
                break
        for t, s0, e0 in saved:
            t.SetStart(s0)
            t.SetEnd(e0)
    v.SetPosition(old)
    return None


def place_refs(b):
    """Show every reference on its side's silkscreen, clear of pads, placed labels and the edge."""
    outline = pcbnew.SHAPE_POLY_SET()
    b.GetBoardPolygonOutlines(outline)
    segs = outline_segs(outline)
    padboxes = {pcbnew.F_SilkS: [], pcbnew.B_SilkS: []}
    for fp in b.GetFootprints():
        for p in fp.Pads():
            bb = p.GetBoundingBox()
            bb.Inflate(mm(0.15))
            if p.IsOnLayer(pcbnew.F_Cu):
                padboxes[pcbnew.F_SilkS].append(bb)
            if p.IsOnLayer(pcbnew.B_Cu):
                padboxes[pcbnew.B_SilkS].append(bb)
    placed = {pcbnew.F_SilkS: [], pcbnew.B_SilkS: []}
    # keep other silk (board texts / shapes, footprint outlines and pin-1 marks) as obstacles
    def add_obstacle(d):
        if d.GetLayer() in placed and d.GetClass() in ("PCB_TEXT", "PCB_TEXTBOX", "PCB_SHAPE"):
            bb = d.GetBoundingBox()
            bb.Inflate(mm(0.1))
            placed[d.GetLayer()].append(bb)
    for d in b.GetDrawings():
        add_obstacle(d)
    for f in b.GetFootprints():
        for d in f.GraphicalItems():
            add_obstacle(d)
        val = f.Value()
        if val.IsVisible() and val.GetLayer() in placed:      # visible value text (e.g. SW1 'BOOT')
            bb = val.GetBoundingBox()
            bb.Inflate(mm(0.1))
            placed[val.GetLayer()].append(bb)
    fps = sorted(b.GetFootprints(), key=lambda f: -f.GetBoundingBox(False).GetArea())
    stats = {"shown": 0, "outside": 0, "on_body": 0, "skipped": []}
    for fp in fps:
        ref = fp.Reference()
        name = ref.GetText()
        lib = str(fp.GetFPID().GetLibItemName())
        if name.startswith("#") or "MountingHole" in lib or "Logo" in lib or "logo" in lib or not fp.Pads():
            stats["skipped"].append(name)
            continue
        layer = pcbnew.B_SilkS if fp.IsFlipped() else pcbnew.F_SilkS
        ref.SetLayer(layer)
        ref.SetMirrored(fp.IsFlipped())
        ref.SetVisible(True)
        body = fp.GetBoundingBox(False)
        done = False
        for size, mode in ((1.02, "outside"), (1.02, "on_body")):     # >= the board's 1.016 / 0.1524 mm text rule
            ref.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
            ref.SetTextThickness(mm(0.16))
            c = body.GetCenter()
            hw, hh = body.GetWidth() / 2, body.GetHeight() / 2
            g = mm(size * 0.7)
            if mode == "on_body":
                spots = [(c.x, c.y, 0), (c.x, c.y, 90)]
            else:
                spots = [(c.x, c.y - hh - g, 0), (c.x, c.y + hh + g, 0),
                         (c.x - hw - g, c.y, 90), (c.x + hw + g, c.y, 90),
                         (c.x - hw - g, c.y, 0), (c.x + hw + g, c.y, 0)]
                for k in (1, 2, 3, 4):
                    d = k * mm(0.5)
                    spots += [(c.x, c.y - hh - g - d, 0), (c.x, c.y + hh + g + d, 0),
                              (c.x - hw - g - d, c.y, 90), (c.x + hw + g + d, c.y, 90)]
                    for sx in (-1, 1):
                        for sy in (-1, 1):
                            spots.append((c.x + sx * (hw + g + d), c.y + sy * (hh + g), 0))
                            spots.append((c.x + sx * hw, c.y + sy * (hh + g + d - mm(0.5)), 0))     # slid along a side
                            spots.append((c.x + sx * (hw + g + d - mm(0.5)), c.y + sy * hh, 90))
            for x, y, a in spots:
                ref.SetTextAngle(pcbnew.EDA_ANGLE(a, pcbnew.DEGREES_T))
                ref.SetPosition(pcbnew.VECTOR2I(int(x), int(y)))
                tb = ref.GetBoundingBox()
                corners = [pcbnew.VECTOR2I(tb.GetX(), tb.GetY()), pcbnew.VECTOR2I(tb.GetRight(), tb.GetBottom()),
                           pcbnew.VECTOR2I(tb.GetX(), tb.GetBottom()), pcbnew.VECTOR2I(tb.GetRight(), tb.GetY())]
                if not all(outline.Contains(q) and edge_dist(segs, q) >= mm(0.3) for q in corners):
                    continue
                if any(tb.Intersects(o) for o in padboxes[layer]) or any(tb.Intersects(o) for o in placed[layer]):
                    continue
                placed[layer].append(tb)
                stats[mode] += 1
                done = True
                break
            if done:
                break
        if not done:                       # nothing clear: hidden (it would print on a pad), listed for the build doc
            ref.SetVisible(False)
            stats.setdefault("hidden", []).append(name)
            continue
        stats["shown"] += 1
    return stats


def main(path, report=None):
    b = pcbnew.LoadBoard(path)
    B = Board(b)
    B.base = B.unconnected()
    B.stale = []
    moved, kept, failed = [], 0, []
    for fp, p, v in vias_in_pads(b):
        if fp.GetValue().upper().startswith(KEEP):
            kept += 1
            v.SetBackTentingMode(pcbnew.TENTING_MODE_TENTED)
            continue
        old = (pcbnew.ToMM(v.GetPosition().x), pcbnew.ToMM(v.GetPosition().y))
        q = move_via(B, fp, p, v)
        if q is None:                              # second try at exactly the board's minimum clearance (still DRC-clean)
            B.clr -= EXTRA
            q = move_via(B, fp, p, v)
            if q is None and v.GetWidth(pcbnew.F_Cu) > SMALL_VIA[0]:   # third try: a 0.6 / 0.3 mm via (JLCPCB standard)
                w0, d0 = v.GetWidth(pcbnew.F_Cu), v.GetDrillValue()
                v.SetWidth(SMALL_VIA[0])
                v.SetDrill(SMALL_VIA[1])
                q = move_via(B, fp, p, v)
                if q is None:
                    v.SetWidth(w0)
                    v.SetDrill(d0)
            B.clr += EXTRA
        tag = f"{fp.GetReference()}.{p.GetNumber()} ({p.GetNetname()})"
        if q is None:
            failed.append(tag)
        else:
            moved.append({"pad": tag, "from": old, "to": (pcbnew.ToMM(q.x), pcbnew.ToMM(q.y))})
    refs = place_refs(b)
    for t in B.stale:
        b.Remove(t)
    b.Save(path)
    b = pcbnew.LoadBoard(path)                    # fresh lists after the one Remove pass, then refill the pours
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(path)
    print(f"vias in small-part pads moved out: {len(moved)}; not movable: {len(failed)} {failed}; "
          f"thermal vias kept (BTS / LMZM, back tented): {kept}")
    print(f"refs shown: {refs['shown']} (next to the part {refs['outside']}, on the body {refs['on_body']}); "
          f"hidden (no clear spot) {len(refs.get('hidden', []))} {refs.get('hidden', [])}")
    if report:
        json.dump({"moved": moved, "failed": failed, "kept": kept, "refs": refs}, open(report, "w"), indent=1)


if __name__ == "__main__":
    a = sys.argv[1:]
    rep = a[a.index("--report") + 1] if "--report" in a else None
    main(a[0], rep)
