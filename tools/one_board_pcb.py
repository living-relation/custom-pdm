"""One-board redesign (parallel track, Dan 2026-12-15): merge the finished board A (twice) and board B into ONE PCB.

Reads hardware/board-a, hardware/board-b-max (never changed) and the merged schematic netlist from
tools/one_board_sch.py; writes hardware/one-board/one-board.kicad_pcb (+ .kicad_dru, DRC exclusions in .kicad_pro).

Placement = the enclosure's (enclosure/v2c/src/build_v2c.py: X0 B 0, A1 111.39 + 2, A2 A1 + 72.39 + 2), in board B's
KiCad frame: A1 = board A moved +113.39 mm in x, A2 = +187.78 mm; y unchanged. Every part, track, via, zone and
press-fit / M6 terminal keeps its place relative to the enclosure, so studs, copper bars, pedestals and screws line up.

Per copy (same scheme as one_board_sch.py so the schematic links and exclusions carry over):
- UUIDs remapped uuid5(prefix + old); footprint paths get the board sheet in front; sheet names / files prefixed;
- references offset (A1 +1000, A2 +2000, B +3000);
- nets renamed from the merged schematic netlist, pad by pad (each source net must map to ONE new net, else stop).
Outline: one rectangle over the three boards (the 1.75 mm gaps filled) with the 5 lid-boss notches (r 5.0 about each
lid screw, centre y -38.274), as the boards have them now. A's spare notches (the ones only the other slot uses) go away.

Run with KiCad 9 python (the .kicad_pcb must stay KiCad 9 format: Fusion import, hardware.md).
Silk: references are 2-3 characters longer (R22 -> R3022); each is narrowed to its old length where the stroke allows,
and with --kicad-cli the few that still overlap silk or pads (DRC silk_overlap / silk_over_copper) are hidden on silk
(they stay on the Fab layer and in the assembly drawing). The hidden list is printed.
Usage: python tools/one_board_pcb.py <net.xml from the merged schematic> [out_dir] [--kicad-cli <kicad-cli 10>]
"""
import json
import os
import re
import sys
import tempfile
import uuid
import xml.etree.ElementTree as ET

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from one_board_sch import BOARDS, NS, PROJECT, REF_RE, UUID_RE, blocks, ref_offset, sheet_uuid, map_key  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB = {"hardware/board-a": "DingoPDM.kicad_pcb", "hardware/board-b-max": "dingoPDM-Max.kicad_pcb"}
DX = {"A1": 113.39, "A2": 187.78, "B": 0.0}          # mm, enclosure X0 differences (gap_boards 2.0)
BASE = "B"                                            # stackup, setup and title come from board B's file
# merged outline (B frame, mm): B left edge .. A2 right edge, top / bottom as both boards (presfit-edge outline)
X_L, X_R, Y_T, Y_B = -38.096, 34.544 + 187.78, -34.824, 61.976
BOSS_X = [-17.846, 37.197, -21.151 + DX["A1"], 33.892 + DX["A1"], 14.544 + DX["A2"]]   # 5 lid screws (A1 right = A2 left)
BOSS_Y, BOSS_R = -38.274, 5.0
SRC_RECT = {"hardware/board-a": (-38.096, -34.824, 34.544, 61.976), "hardware/board-b-max": (-38.096, -34.824, 73.544, 61.976)}
# Screw-hole rings beside a +12 V M6 terminal (2026-12-24): the bare ring sits at heat-sink potential (standoff / screw / boss)
# and at 5.7 mm it is 0.583 mm from the terminal's bare 10 x 10 body (Wuerth 7461084). 4.6 mm gives 1.13 mm, which meets the
# enclosure's damp-dirt target (docs/enclosure-v2c.md 7e: 0.8 mm in air, 1.10 mm along the surface). Hole and position unchanged.
H1_RING = {"H1001": "J1001", "H2001": "J2001", "H3001": "J3001"}   # hole -> the terminal beside it
H1_RING_D, H1_GAP_MIN, TERM_BODY = 4.6, 1.10, 10.0                  # mm
MIN_TEXT = (1.0, 0.15)   # board A's minimum text height / thickness (B: 1.016 / 0.1524, all of B's text passes 1.0 / 0.15)


def clip_zones(t, rect):
    """Clip every zone outline to its own board's outline rectangle and drop the old fill (refilled after the merge).
    Stock zone outlines reach past the board edge (fill clipped by the edge); on one board they would reach into the
    neighbour's copper (zones_intersect) and pour over the 1.75 mm seam."""
    from shapely.geometry import Polygon, box
    r = box(*rect)
    out, last = [], 0
    for s0, e0 in blocks(t, "\n\t(zone\n"):
        s0 += 1                                   # top-level zones only (footprint zones, e.g. logos, stay)
        z = t[s0:e0]
        for fs, fe in reversed(list(blocks(z, "\t\t(filled_polygon"))):
            z = z[:fs].rstrip("\t") + z[fe:].lstrip("\n")
        m = re.search(r"\(polygon\s*\(pts\s*((?:\((?:xy|arc)[^()]*(?:\([^()]*\)[^()]*)*\)\s*)*)\)\s*\)", z)
        if "(arc" in m.group(1):
            raise SystemExit("zone outline with an arc: not handled")
        pts = [(float(a), float(b)) for a, b in re.findall(r"\(xy ([-\d.]+) ([-\d.]+)\)", m.group(1))]
        g = Polygon(pts).buffer(0).intersection(r)
        if g.is_empty:
            out += [t[last:s0]]
            last = e0
            continue
        if g.geom_type != "Polygon":
            g = max(getattr(g, "geoms", [g]), key=lambda x: x.area)
        xy = " ".join("(xy %.6f %.6f)" % c for c in list(g.exterior.coords)[:-1])
        z = z[:m.start()] + "(polygon\n\t\t\t(pts\n\t\t\t\t%s\n\t\t\t)\n\t\t)" % xy + z[m.end():]
        out += [t[last:s0], z]
        last = e0
    return "".join(out) + t[last:]


def area_zone(name, rect):
    """A rule area (no keepouts) over one board's place, so that board's own DRC rules apply only there."""
    x0, y0, x1, y1 = rect
    return ('(zone\n\t\t(net 0)\n\t\t(net_name "")\n\t\t(layers "*.Cu" "*.SilkS" "*.Mask" "*.Fab" "*.CrtYd" "Edge.Cuts")\n'
            '\t\t(uuid "%s")\n\t\t(name "%s")\n\t\t(hatch edge 0.5)\n\t\t(connect_pads\n\t\t\t(clearance 0)\n\t\t)\n'
            '\t\t(min_thickness 0.25)\n\t\t(filled_areas_thickness no)\n\t\t(keepout\n\t\t\t(tracks allowed)\n\t\t\t(vias allowed)\n'
            '\t\t\t(pads allowed)\n\t\t\t(copperpour allowed)\n\t\t\t(footprints allowed)\n\t\t)\n'
            '\t\t(placement\n\t\t\t(enabled no)\n\t\t\t(sheetname "")\n\t\t)\n\t\t(fill\n\t\t\t(thermal_gap 0.5)\n\t\t\t(thermal_bridge_width 0.5)\n\t\t)\n'
            '\t\t(polygon\n\t\t\t(pts\n\t\t\t\t(xy %.4f %.4f) (xy %.4f %.4f) (xy %.4f %.4f) (xy %.4f %.4f)\n\t\t\t)\n\t\t)\n\t)'
            % (uuid.uuid5(NS, "area:" + name), name, x0, y0, x1, y0, x1, y1, x0, y1))


def board_rect(prefix):
    src = next(b[1] for b in BOARDS if b[0] == prefix)
    x0, y0, x1, y1 = SRC_RECT[src]
    return (x0 + DX[prefix] - 0.5, y0 - 6.0, x1 + DX[prefix] + 0.5, y1 + 1.0)   # covers the board + its edge items


def netlist_map(xml_path):
    """(ref, pad) -> new net name, from the merged schematic netlist."""
    root = ET.parse(xml_path).getroot()
    out = {}
    for n in root.find("nets"):
        for node in n:
            out[(node.get("ref"), node.get("pin"))] = n.get("name")
    return out


def prep_copy(prefix, src, newnets, tmpdir):
    """Text pass (UUIDs, references, paths, sheet names) then pcbnew pass (nets, move). Returns the temp file."""
    off = next(b[3] for b in BOARDS if b[0] == prefix)
    with open(os.path.join(REPO, src, PCB[src]), encoding="utf-8") as fh:
        t = fh.read()
    t = UUID_RE.sub(lambda m: m.group(0) if m.group(0) == "00000000-0000-0000-0000-000000000000"
                    else str(uuid.uuid5(NS, prefix + ":" + m.group(0))), t)
    pwr, old_refs = {}, {}

    def newref(m):
        r = ref_offset(m.group(1), off, pwr)
        old_refs[r] = m.group(1)
        return '(property "Reference" "%s"' % r
    t = re.sub(r'\(property "Reference" "([^"]+)"', newref, t)
    t = t.replace('(path "/', '(path "/%s/' % sheet_uuid(prefix))
    t = re.sub(r'\(sheetname "/', '(sheetname "/%s/' % prefix, t)
    t = re.sub(r'\(sheetfile "([^"]+)"', lambda m: '(sheetfile "%s_%s"' % (prefix, m.group(1)), t)
    t = clip_zones(t, SRC_RECT[src])
    p1 = os.path.join(tmpdir, prefix + "_text.kicad_pcb")
    with open(p1, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(t)
    b = pcbnew.LoadBoard(p1)
    # nets: old -> new from the pads
    ren = {}
    for fp in b.GetFootprints():
        for pad in fp.Pads():
            old = pad.GetNetname()
            if not old or not pad.GetNumber():
                continue
            new = newnets.get((fp.GetReference(), pad.GetNumber()))
            if new is None:
                continue
            if ren.setdefault(old, new) != new:
                raise SystemExit("%s: net %s maps to %s and %s" % (prefix, old, ren[old], new))
    for ni in list(b.GetNetInfo().NetsByName().values()):
        name = ni.GetNetname()
        if name and name not in ren:
            if name.startswith("unconnected-"):
                ren[name] = name.replace("unconnected-(", "unconnected-(%s:" % prefix, 1)
            else:
                ren[name] = "%s_%s" % (prefix, name.lstrip("/"))   # copper-only net (no pad in the netlist)
                print("  %s: net %r has no schematic pad, kept as %r" % (prefix, name, ren[name]))
    for ni in list(b.GetNetInfo().NetsByName().values()):
        if ni.GetNetname() in ren:
            ni.SetNetname(ren[ni.GetNetname()])
    # longer references (R22 -> R3022): narrow the silk text so it keeps its old length (no new silk overlaps)
    for fp in b.GetFootprints():
        ref = fp.Reference()
        new, old = fp.GetReference(), old_refs.get(fp.GetReference())
        if old and len(new) > len(old) and ref.IsVisible():
            sz = ref.GetTextSize()
            # KiCad clamps the stroke to a quarter of the glyph width: keep width >= 4 x stroke (no thinner text)
            w = max(int(sz.x * len(old) / len(new)), 4 * ref.GetTextThickness())
            ref.SetTextSize(pcbnew.VECTOR2I(min(w, sz.x), sz.y))
    # move
    d = pcbnew.VECTOR2I(pcbnew.FromMM(DX[prefix]), 0)
    for it in list(b.GetFootprints()) + list(b.GetTracks()) + list(b.Zones()) + list(b.GetDrawings()):
        it.Move(d)
    p2 = os.path.join(tmpdir, prefix + ".kicad_pcb")
    b.Save(p2)
    return p2, ren


HEAD_KINDS = ("version", "generator", "generator_version", "general", "paper", "title_block", "layers", "setup", "property")


def children(t):
    """Top-level children of a .kicad_pcb text, in order: [(kind, text)]."""
    out = []
    for s, e in blocks(t, "\n\t("):
        if t[s - 1:s] == "\t":
            continue
        k = re.match(r"\n\t\(([a-z_]+)", t[s:]).group(1)
        out.append((k, t[s + 2:e]))
    return out


def text_merge(files, target):
    """Join the moved copies as text: header and setup from the base board, one net table (by name), every item of
    every copy with its net code remapped. Keeps each item's (mapped) UUID; pcbnew's append would renew them all
    and lose the DRC exclusion keys."""
    order = [BASE] + [p for p in files if p != BASE]
    nets, out_items, head = {"": 0}, [], None
    for prefix in order:
        with open(files[prefix], encoding="utf-8") as fh:
            ch = children(fh.read())
        local = {}
        for k, txt in ch:
            if k == "net":
                m = re.match(r'\(net (\d+) "((?:[^"\\]|\\.)*)"\)', txt)
                local[m.group(1)] = nets.setdefault(m.group(2), len(nets))
        if head is None:
            head = [txt for k, txt in ch if k in HEAD_KINDS]
        for k, txt in ch:
            if k in HEAD_KINDS or k in ("net", "embedded_fonts"):
                continue
            out_items.append(re.sub(r"\(net (\d+)", lambda m: "(net %d" % local[m.group(1)], txt))
    names = sorted(nets, key=nets.get)
    body = ["(kicad_pcb"] + ["\t" + h for h in head]
    body += ['\t(net %d "%s")' % (nets[n], n) for n in names]
    body += ["\t" + it for it in out_items]
    body += ["\t" + area_zone("ONEBOARD_" + p, board_rect(p)) for p in order]
    body += ["\t(embedded_fonts no)", ")"]
    with open(target, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(body) + "\n")


def outline(board):
    """Replace every Edge.Cuts item by the merged outline: 4 straight edges, the top edge broken by 5 r 5.0 notch arcs."""
    for d in [d for d in board.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]:
        board.Remove(d)
    w = pcbnew.FromMM(0.05)

    def seg(x0, y0, x1, y1):
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(w)
        s.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(x0), pcbnew.FromMM(y0)))
        s.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(x1), pcbnew.FromMM(y1)))
        board.Add(s)

    def arc(x0, y0, xm, ym, x1, y1):
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_ARC)
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(w)
        s.SetArcGeometry(*[pcbnew.VECTOR2I(pcbnew.FromMM(a), pcbnew.FromMM(b)) for a, b in ((x0, y0), (xm, ym), (x1, y1))])
        board.Add(s)

    dy = Y_T - BOSS_Y                                    # 3.45: notch arc meets the top edge at +- half chord
    hc = (BOSS_R ** 2 - dy ** 2) ** 0.5
    x = X_L
    for bx in sorted(BOSS_X):
        seg(x, Y_T, bx - hc, Y_T)
        arc(bx + hc, Y_T, bx, BOSS_Y + BOSS_R, bx - hc, Y_T)
        x = bx + hc
    seg(x, Y_T, X_R, Y_T)
    seg(X_R, Y_T, X_R, Y_B)
    seg(X_R, Y_B, X_L, Y_B)
    seg(X_L, Y_B, X_L, Y_T)


def dru(out):
    """Merged custom rules: board B's stock rules for the whole board, each board's own custom-pdm rules with its
    references offset and its rule names prefixed (rule names must be unique)."""
    parts = ["(version 1)\n# Generated by tools/one_board_pcb.py from the board A / B rule files; do not edit.\n"]
    for prefix, src, root, off, *_ in BOARDS:
        with open(os.path.join(REPO, src, root.replace(".kicad_sch", ".kicad_dru")), encoding="utf-8") as fh:
            t = fh.read()
        t = re.sub(r"^\(version \d+\)\s*", "", t)
        t = re.sub(r"'([A-Za-z_]+\d+[A-Za-z]?)'", lambda m: "'%s'" % ref_offset(m.group(1), off, {}) if REF_RE.match(m.group(1)) else m.group(0), t)
        t = re.sub(r'\(rule "([^"]+)"', lambda m: '(rule "%s: %s"' % (prefix, m.group(1)), t)
        t = scope_rules(t, "ONEBOARD_" + prefix)
        parts.append("\n# ---- %s (from %s) ----\n%s" % (prefix, src, t))
    with open(os.path.join(out, PROJECT + ".kicad_dru"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("".join(parts))


def scope_rules(t, area):
    """Limit every rule to its board's area: B's stock rules (e.g. PTH to track 0.33 mm) must not reach A's copper."""
    out, last = [], 0
    for s0, e0 in blocks(t, "(rule "):
        r = t[s0:e0]
        if "(condition " in r:
            r = re.sub(r'\(condition "(.*?)"\)', lambda m: "(condition \"(%s) && A.intersectsArea('%s')\")" % (m.group(1), area), r, count=1, flags=re.S)
        else:
            r = r[:-1].rstrip() + "\n\t(condition \"A.intersectsArea('%s')\"))" % area
        out += [t[last:s0], r]
        last = e0
    return "".join(out) + t[last:]


def drc_exclusions(out):
    """Each board's DRC exclusions: UUIDs remapped, x shifted by the copy's move."""
    path = os.path.join(out, PROJECT + ".kicad_pro")
    with open(path, encoding="utf-8") as fh:
        pro = json.load(fh)
    ex = []
    for prefix, src, root, *_ in BOARDS:
        with open(os.path.join(REPO, src, root.replace(".kicad_sch", ".kicad_pro")), encoding="utf-8") as fh:
            sp = json.load(fh)
        if prefix == BASE:
            pro["board"]["design_settings"] = sp["board"]["design_settings"]
            pro["board"]["design_settings"]["rules"]["min_text_height"] = MIN_TEXT[0]
            pro["board"]["design_settings"]["rules"]["min_text_thickness"] = MIN_TEXT[1]
        src_ex = sp["board"].get("drc_exclusions") or sp["board"]["design_settings"].get("drc_exclusions", [])
        for e in src_ex:
            e = e if isinstance(e, list) else [e]
            f = map_key(e[0], prefix).split("|")
            f[1] = str(int(f[1]) + int(round(DX[prefix] * 1e6)))
            ex.append(["|".join(f)] + e[1:])
    pro["board"]["drc_exclusions"] = ex
    pro["board"]["design_settings"]["drc_exclusions"] = ex
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(pro, fh, indent=2)
        fh.write("\n")


def hide_clashing_refs(target, kcli):
    """Hide the silk reference of parts whose longer reference still clashes (found by kicad-cli DRC)."""
    import subprocess
    hidden = []
    for _ in range(3):
        with tempfile.TemporaryDirectory() as td:
            rpt = os.path.join(td, "drc.json")
            subprocess.run([kcli, "pcb", "drc", "--format", "json", "-o", rpt, target], check=True, capture_output=True)
            with open(rpt, encoding="utf-8") as fh:
                drc = json.load(fh)
        refs = set()
        for v in drc["violations"]:
            if v["type"] in ("silk_overlap", "silk_over_copper"):
                for it in v["items"]:
                    m = re.match(r"Reference field of (\S+)", it["description"])
                    if m:
                        refs.add(m.group(1))
        if not refs:
            break
        with open(target, encoding="utf-8") as fh:   # text edit: a second LoadBoard in one process is unsafe (hardware.md)
            t = fh.read()
        for r in refs:
            t, n = re.subn(r'(\(property "Reference" "%s"\n\t\t\t\(at [^)]*\)\n\t\t\t\(layer "[^"]*"\)\n)(?!\t\t\t\(hide yes\))' % re.escape(r),
                           lambda m: m.group(1) + "\t\t\t(hide yes)\n", t)
            if n != 1:
                raise SystemExit("could not hide the silk reference of %s" % r)
        with open(target, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(t)
        hidden += sorted(refs)
    print("one_board_pcb: silk references hidden (still on Fab): %s" % (", ".join(hidden) or "none"))


def shrink_h1_rings(target):
    """Smaller copper ring (all layers) at the three screw holes beside a +12 V terminal; stops if the gap is still short.
    Text edit before the board is loaded (hole and position stay as they are)."""
    with open(target, encoding="utf-8") as fh:
        t = fh.read()

    def fp_at(ref):
        i = t.index('(property "Reference" "%s"' % ref)
        s0 = t.rindex("\n\t(footprint ", 0, i)
        m = re.search(r"\n\t\t\(at ([-\d.]+) ([-\d.]+)", t[s0:i])
        return i, float(m.group(1)), float(m.group(2))

    for h, j in H1_RING.items():
        i, hx, hy = fp_at(h)
        _, jx, jy = fp_at(j)
        m = re.compile(r"\(pad \"1\" thru_hole circle\n\t\t\t\(at 0 0\)\n\t\t\t\(size 5\.7 5\.7\)\n\t\t\t\(drill 3\.2\)").search(t, i)
        if not m or "\n\t(footprint " in t[i:m.start()]:
            sys.exit("one_board_pcb: %s: the 5.7 mm ring on a 3.2 mm hole was not found" % h)
        t = t[:m.start()] + m.group(0).replace("(size 5.7 5.7)", "(size %s %s)" % (H1_RING_D, H1_RING_D)) + t[m.end():]
        dx = max(abs(hx - jx) - TERM_BODY / 2, 0.0)
        dy = max(abs(hy - jy) - TERM_BODY / 2, 0.0)
        gap = (dx * dx + dy * dy) ** 0.5 - H1_RING_D / 2
        print("one_board_pcb: %s ring %.1f mm, %.3f mm to the body of %s" % (h, H1_RING_D, gap, j))
        if gap < H1_GAP_MIN:
            sys.exit("one_board_pcb: %s ring is %.3f mm from %s (need %.2f)" % (h, gap, j, H1_GAP_MIN))
    with open(target, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(t)


def main():
    args = sys.argv[1:]
    kcli = None
    if "--kicad-cli" in args:
        i = args.index("--kicad-cli")
        kcli = args[i + 1]
        del args[i:i + 2]
    netxml = args[0]
    out = args[1] if len(args) > 1 else os.path.join(REPO, "hardware", "one-board")
    newnets = netlist_map(netxml)
    with tempfile.TemporaryDirectory() as td:
        files = {}   # noqa
        for prefix, src, *_ in BOARDS:
            files[prefix], _ = prep_copy(prefix, src, newnets, td)
        target = os.path.join(out, PROJECT + ".kicad_pcb")
        text_merge(files, target)
    shrink_h1_rings(target)
    board = pcbnew.LoadBoard(target)
    outline(board)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(target)
    with open(target, encoding="utf-8") as fh:
        t = fh.read()
    tb = ('\t(title_block\n\t\t(title "custom-pdm one-board (A1 + A2 + B)")\n'
          '\t\t(comment 1 "Generated by tools/one_board_pcb.py from hardware/board-a + board-b-max; do not edit")\n\t)\n')
    t = re.sub(r"\t\(title_block\n.*?\n\t\)\n", lambda m: tb, t, count=1, flags=re.S)
    with open(target, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(t)
    dru(out)
    drc_exclusions(out)
    if kcli:
        hide_clashing_refs(target, kcli)
    print("one_board_pcb: wrote %s" % target)


if __name__ == "__main__":
    main()
    sys.stdout.flush()
    os._exit(0)          # pcbnew can crash at interpreter exit after several LoadBoard calls; the work is saved
