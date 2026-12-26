"""Pull-down resistors on the output-switch inputs that a resetting or unprogrammed control chip would turn on
(docs/board-faults-2026-12.md fault 1; Dan's yes to U1, ADR-2026-12-26-board-change-u1; late stage of build_board_a / build_board_b.ps1).

  python               tools/pf_pulldown.py sch A|B                          (from the board folder, last schematic stage)
  python.exe (KiCad 9) tools/pf_pulldown.py pcb <board.kicad_pcb> <netlist.net> A|B       (last PCB stage)
The one-board gets them from boards A and B through tools/build_one_board.py.

Why: PA15 (board B OUT7) has the chip's own 30-50 kOhm pull-up in and after reset (JTDI, DS10693); PB10 (A OUT1, B OUT6) gets
one in the system bootloader (USART3_TX, AN2606). The PROFET input then sees 1.93 .. 3.23 V and turns on (VIH 2.0 V max).
Part: 4.7 kOhm 0805, the part both boards already use (LCSC C17673): 3.6 V / (30k || + 4.7k) = 0.43 V worst, below VIL
0.8 V. Driven high the pin gives 0.7 mA more (limit 25 mA). tools/verify_fault_states.py proves it on the finished board.
Schematic: MCU sheet, global label -> resistor -> GND. PCB: top side, beside the signal's own top track (SITES, checked:
courtyards, 0.215 mm clearance), one short track, GND pad solid on the top GND pour (no via: it would
pierce the +12 V feed planes, hardware.md; the current is 0.7 mA). No other part, pad
or track moves; a label the part would cover moves beside its own part (tools/board_semdiff.py proves it). Idempotent.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hw_protect as H  # noqa: E402

PART = ("4.7K", "Resistor_SMD:R_0805_2012Metric", "C17673", "", "UNI-ROYAL(Uniroyal Elec)", "0805W8F4701T5E", "", "")
NETS = {"A": ["PF_IN1"], "B": ["PF_IN6", "PF_IN7"]}
SITES = {("A", "PF_IN1"): ((6.89, 25.5, 180), (8.34, 25.5)),        # (x, y, rotation), point on the signal's top track
         ("B", "PF_IN6"): ((26.88, 30.55, 90), (27.23, 31.82)),
         ("B", "PF_IN7"): ((33.13, 38.24, 90), (33.31, 39.34))}


def _global_label(name, x, y):
    return (f'(global_label "{name}"\n\t\t(shape input)\n\t\t(at {H.fmt(x)} {H.fmt(y)} 90)\n\t\t(effects\n\t\t\t(font\n'
            f'\t\t\t\t(size 1.27 1.27)\n\t\t\t)\n\t\t\t(justify left)\n\t\t)\n\t\t(uuid "{H.u()}")\n\t)')


def sch(board):
    if not os.path.exists(H.ROOTS[board]):
        raise SystemExit("run from the board folder")
    t = H.rd("MCU.kicad_sch")
    if "pf_pulldown:" in t:
        print("pf_pulldown sch: already applied")
        return
    used = H.used_refs()
    s, e = H.symbol_by_ref(t, "R4" if board == "A" else "R10")       # BOOT0 10k on this sheet = the symbol template
    tpl = t[s:e]
    lib_id = re.search(r'\(lib_id "([^"]+)"\)', tpl).group(1)
    project = re.search(r'\(project "([^"]+)"', tpl).group(1)
    path = re.search(r'\(path "([^"]+)"', tpl).group(1)
    ds = H.get_prop(next(t2[a:z] for t2 in [H.rd("DigIn.kicad_sch")] for a, z in H.top_blocks(t2, "symbol")
                         if H.get_prop(t2[a:z], "MPN") == PART[5]), "Datasheet") or ""
    part = PART[:4] + (H.get_prop(tpl, "Manufacturer") or PART[4], PART[5], ds, PART[7])
    ox, oy = H.free_box(t, 38.1, 25.4)
    items, made = [], {}
    for k, net in enumerate(NETS[board]):
        ref = H.next_ref(used, "R")
        x, y = ox + 7.62 + 15.24 * k, oy + 15.24
        items.append(H.new_symbol(tpl, lib_id, x, y, ref, part, ["1", "2"], project, path))
        pe = H.pin_ends(H.lib_block(t, lib_id), x, y)
        top, bot = sorted(pe, key=lambda n: pe[n][1])
        if top != "1":
            raise SystemExit(f"{lib_id}: pin 1 is not the top pin")
        items += [_global_label(net, *pe[top]), H.gnd_symbol(t, *pe[bot], H.next_ref(used, "#PWR0"), project, path)]
        made[net] = ref
    items.append(H.text("pf_pulldown: " + ", ".join(f"{r} holds {n} low" for n, r in made.items())
                        + " while the chip is in reset, unprogrammed or in its bootloader.", ox, oy))
    H.wr("MCU.kicad_sch", H.insert_items(t, items))
    print("pf_pulldown sch:", made)


def clear_labels(b, fp, pcbnew, mm):
    """A reference label under the new part moves to the nearest clear spot beside its own part (silk text only)."""
    def box(it, grow=0.0):
        q = it.GetBoundingBox()
        q.Inflate(mm(grow))
        return q
    F_S = pcbnew.F_SilkS
    own = [p for p in fp.Pads()] + [g for g in fp.GraphicalItems() if g.GetLayer() == F_S]
    for o in b.GetFootprints():
        t = o.Reference()
        if o.GetReference() == fp.GetReference() or not t.IsVisible() or t.GetLayer() != F_S \
                or not any(box(t).Intersects(box(q, 0.1)) for q in own):
            continue
        c, half = o.GetPosition(), box(t)
        near = [f for f in b.GetFootprints() if (f.GetPosition() - c).EuclideanNorm() < mm(15)]
        block = [box(q, 0.15) for f in near for q in list(f.Pads()) + [g for g in f.GraphicalItems() if g.GetLayer() == F_S]]
        block += [box(f.Reference(), 0.15) for f in near if f.Reference().IsVisible() and f.GetReference() != o.GetReference()]
        block += [box(g, 0.15) for g in b.GetDrawings() if g.GetLayer() == F_S]
        old, best = t.GetPosition(), None
        for i in range(-30, 31):
            for j in range(-30, 31):
                d = pcbnew.VECTOR2I(mm(i * 0.1), mm(j * 0.1))
                q = pcbnew.BOX2I(half.GetPosition() + d, half.GetSize())
                r = (q.GetCenter() - c).EuclideanNorm()
                if (best is None or r < best[0]) and not any(q.Intersects(k) for k in block):
                    best = (r, d)
        if best is None:
            raise SystemExit(f"{o.GetReference()}: no clear spot for its label")
        t.SetPosition(old + best[1])
        print(f"  label {o.GetReference()} moved by ({pcbnew.ToMM(best[1].x):.1f}, {pcbnew.ToMM(best[1].y):.1f}) mm (text only)")


def pcb(path, netfile, board):
    import pcbnew
    import board_fix_pcb as F
    import netlist_pins
    mm, tomm = pcbnew.FromMM, pcbnew.ToMM

    def V(x, y):
        return pcbnew.VECTOR2I(mm(x), mm(y))

    comps = F.read_netlist(netfile)
    padnet = {(r, p): n for r, rows in netlist_pins.parse(netfile).items() for p, fn, n in rows}
    b = pcbnew.LoadBoard(path)
    edge = pcbnew.SHAPE_POLY_SET()
    b.GetBoardPolygonOutlines(edge)
    K = H.Copper(b, pcbnew, mm, tomm, V, edge)
    n_new = 0
    for net in NETS[board]:
        refs = [r for r in comps if padnet.get((r, "1")) == net and padnet.get((r, "2")) == "GND"]
        if len(refs) != 1:
            raise SystemExit(f"{net}: {len(refs)} pull-downs in the netlist (run pf_pulldown.py sch first)")
        ref = refs[0]
        if b.FindFootprintByReference(ref):
            print(f"  {ref} ({net}): already on the board")
            continue
        (x, y, rot), tap = SITES[(board, net)]
        fp = H.new_footprint(b, F, pcbnew, comps[ref], padnet, b.FindNet)
        fp.SetPosition(V(x, y))
        fp.SetOrientationDegrees(rot)
        fp.Reference().SetVisible(False)
        H.site_check(b, fp, pcbnew, tomm, edge)
        pads = {p.GetNumber(): (round(tomm(p.GetPosition().x), 4), round(tomm(p.GetPosition().y), 4)) for p in fp.Pads()}
        K._n = None
        if not any(t.GetClass() == "PCB_TRACK" and t.GetNetname() == net and t.GetLayer() == pcbnew.F_Cu and t.HitTest(V(*tap), 0)
                   for t in b.GetTracks()):
            raise SystemExit(f"{net}: no top track at {tap}")
        if abs(pads["1"][0] - tap[0]) + abs(pads["1"][1] - tap[1]) > 0.01:
            K.stub(net, pads["1"], tap)
        print(f"  {ref} ({net}) at ({x}, {y}) rot {rot}: signal pad {pads['1']} -> track at {tap}; GND pad {pads['2']} on the top GND pour")
        clear_labels(b, fp, pcbnew, mm)
        n_new += 1
    if n_new:
        for z in b.Zones():
            z.UnFill()
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        b.Save(path)
    print("pf_pulldown pcb: done")


if __name__ == "__main__":
    if sys.argv[1:2] == ["sch"] and len(sys.argv) == 3:
        sch(sys.argv[2])
    elif sys.argv[1:2] == ["pcb"] and len(sys.argv) == 5:
        pcb(*sys.argv[2:])
    else:
        raise SystemExit(__doc__)
