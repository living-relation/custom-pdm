"""Room study for the one-board track: where small parts could still go on the merged PCB.

usage (repo root, KiCad 9 python): python tools/one_board_room.py [png]
A 0.25 mm grid cell is taken when it lies outside the board or within 0.25-0.5 mm of: a courtyard on that side, a pad
on that side or any drilled pad, a track on that side's copper, any via, or a filled pour of a net that is not the
free net of that side (top: GND pour; bottom: the +3V3 pours, the rest of B.Cu is the +12V feed or output copper,
and the 4 mm gap to the heat sink allows only small parts). Prints the free area per section and the largest
rectangles that fit; with a png path, draws the map.
"""
import os
import sys

import numpy as np
import pcbnew
from PIL import Image, ImageDraw
from scipy.ndimage import binary_dilation

PCB = "hardware/one-board/one-board.kicad_pcb"
X0, Y0, X1, Y1, S = -38.1, -34.9, 222.4, 62.0, 4           # merged outline box (mm), 4 px per mm
SECTIONS = {"B": (-38.1, 73.5), "A1": (75.3, 147.9), "A2": (149.7, 222.3)}
SIDES = {"top": (pcbnew.F_Cu, pcbnew.F_CrtYd, False, lambda n: n == "GND", 2),
         "bottom": (pcbnew.B_Cu, pcbnew.B_CrtYd, True, lambda n: n.endswith("+3V3"), 1)}
SIZES = [(10, 10), (12, 12), (15, 8), (16, 10), (20, 10), (28, 24)]   # 28 x 24 = board B input circuit, tightest rows


def grid(b, side):
    cu, crt, flipped, free_net, grow = SIDES[side]
    W, H = int((X1 - X0) * S), int((Y1 - Y0) * S)
    P = lambda x, y: ((x / 1e6 - X0) * S, (y / 1e6 - Y0) * S)
    occ = Image.new("L", (W, H), 0); d = ImageDraw.Draw(occ)
    inside = Image.new("L", (W, H), 0)
    so = pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(so); o = so.Outline(0)
    ImageDraw.Draw(inside).polygon([P(o.CPoint(k).x, o.CPoint(k).y) for k in range(o.PointCount())], fill=255)
    poly = lambda o: [P(o.CPoint(k).x, o.CPoint(k).y) for k in range(o.PointCount())]
    for z in b.Zones():
        if z.GetIsRuleArea() or not z.IsOnLayer(cu) or free_net(z.GetNetname()):
            continue
        f = z.GetFilledPolysList(cu)
        for i in range(f.OutlineCount()):
            d.polygon(poly(f.Outline(i)), fill=255)
    for fp in b.GetFootprints():
        c = fp.GetCourtyard(crt)
        if fp.IsFlipped() == flipped:
            for i in range(c.OutlineCount()):
                d.polygon(poly(c.Outline(i)), fill=255)
        for p in fp.Pads():
            if p.IsOnLayer(cu) or p.GetDrillSizeX() > 0:
                bb = p.GetBoundingBox(); d.rectangle([P(bb.GetLeft(), bb.GetTop()), P(bb.GetRight(), bb.GetBottom())], fill=255)
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            r = t.GetWidth(cu) / 2; c = t.GetPosition(); d.ellipse([P(c.x - r, c.y - r), P(c.x + r, c.y + r)], fill=255)
        elif t.GetLayer() == cu:
            d.line([P(t.GetStart().x, t.GetStart().y), P(t.GetEnd().x, t.GetEnd().y)], fill=255,
                   width=max(1, int(t.GetWidth() / 1e6 * S)))
    A = (np.array(occ) > 0) | (np.array(inside) == 0)
    return binary_dilation(A, iterations=grow)


def fits(A, w, h):
    I = np.pad(A.astype(np.int32).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    W, H = int(w * S), int(h * S)
    return (I[H:, W:] - I[:-H, W:] - I[H:, :-W] + I[:-H, :-W]) == 0


def main():
    b = pcbnew.LoadBoard(PCB)
    maps = {}
    for side in SIDES:
        A = grid(b, side); maps[side] = A
        for n, (a, c) in SECTIONS.items():
            i0, i1 = int((a - X0) * S), int((c - X0) * S)
            ok = [f"{w}x{h}" for w, h in SIZES if fits(A, w, h)[:, i0:max(i0 + 1, i1 - int(w * S))].any()]
            print(f"{side:6s} {n:2s} free {round((~A[:, i0:i1]).sum() / S / S):5d} mm2; rectangles that fit: {', '.join(ok) or 'none'}")
    if len(sys.argv) > 1:
        rows = []
        for side, A in maps.items():
            im = np.zeros(A.shape + (3,), np.uint8); im[~A] = (60, 200, 60); im[A] = (55, 55, 55)
            rows.append(Image.fromarray(im))
        out = Image.new("RGB", (rows[0].width, sum(r.height for r in rows) + 8), (255, 255, 255)); y = 0
        for r in rows:
            out.paste(r, (0, y)); y += r.height + 8
        out.save(sys.argv[1])


main()
os._exit(0)
