"""Bare-board netlist test from the ORDER FILES: rebuild every electrical connection from the Gerber copper layers and
the plated drill file (geometry only, the net names inside the Gerbers are not used) and compare it with the
SCHEMATIC. It is what a board house's flying-probe test does, against the drawing of the circuit instead of the PCB file.

usage (repo root): <KiCad 9 python with shapely> tools/verify_gerber_netlist.py [A B IN ONE] [--kicad-cli <kicad-cli 10>]
For every pad: its copper island comes from the Gerbers; islands on different layers join only through a plated hole.
Pad positions come from the .kicad_pcb, pin -> net from the schematic (kicad-cli netlist export).
FAIL: short = two schematic nets on one copper group (a jumper drawn as bridged is allowed); open = one schematic net on two or more groups; a pad with no
copper; an SMD pad with no opening in the solder mask. Exit code 1 on any FAIL.
"""
import argparse
import collections
import math
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

from shapely import STRtree
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOARDS = {"A": ("hardware/board-a/DingoPDM", "board-a"), "B": ("hardware/board-b-max/dingoPDM-Max", "board-b"),
          "IN": ("hardware/input-board/input-board", "input-board"), "ONE": ("hardware/one-board/one-board", "one-board")}
ARC = 16                                              # segments per quarter circle


def macro_shape(body, args):
    """Aperture macro -> polygon. Primitives KiCad writes: 1 circle, 4 outline, 20 vector line."""
    def num(e):
        e = re.sub(r"\$(\d+)", lambda m: f"({args[int(m.group(1)) - 1] if int(m.group(1)) <= len(args) else 0})", e)
        if not re.fullmatch(r"[-+*/().\dxXeE]*", e):
            raise SystemExit(f"macro expression not understood: {e}")
        return float(eval(e.replace("x", "*").replace("X", "*"), {"__builtins__": {}}))
    parts = []
    for prim in body:
        if prim.startswith("0 ") or not prim:
            continue
        f = [num(x) for x in prim.split(",")]
        if f[0] == 1:
            parts.append(Point(f[3], f[4]).buffer(f[2] / 2, ARC))
        elif f[0] == 4:
            n = int(f[2]); pts = f[3:3 + 2 * (n + 1)]; rot = f[3 + 2 * (n + 1)]
            c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
            parts.append(Polygon([(x * c - y * s, x * s + y * c) for x, y in zip(pts[::2], pts[1::2])]).buffer(0))
        elif f[0] == 20:
            parts.append(LineString([(f[3], f[4]), (f[5], f[6])]).buffer(f[2] / 2, cap_style="flat"))
        else:
            raise SystemExit(f"macro primitive {f[0]:.0f} not supported")
    return unary_union(parts)


def gerber(path):
    """Dark shapes of one KiCad Gerber layer (mm, Y up)."""
    from shapely.affinity import translate
    text = open(path).read()
    macros, aps, shapes = {}, {}, []
    x = y = 0.0
    cur, region, pts = None, False, []
    for tok in re.findall(r"%[^%]*%|[^%*]+\*", text):
        if tok.startswith("%"):
            t = tok.strip("%").replace("\n", "")
            if t.startswith("AM"):
                name, *body = t[2:].rstrip("*").split("*")
                macros[name] = body
            elif t.startswith("ADD"):
                m = re.match(r"ADD(\d+)([A-Za-z_]\w*),?(.*)\*$", t)
                d, k, p = int(m.group(1)), m.group(2), [float(v) for v in m.group(3).split("X") if v]
                if k == "C":
                    aps[d] = (Point(0, 0).buffer(p[0] / 2, ARC) if p[0] else None, p[0])
                elif k == "R":
                    aps[d] = (box(-p[0] / 2, -p[1] / 2, p[0] / 2, p[1] / 2), None)
                elif k == "O":
                    w, h = p[0], p[1]; r = min(w, h) / 2; dx, dy = w / 2 - r, h / 2 - r
                    aps[d] = (LineString([(-dx, -dy), (dx, dy)]).buffer(r, ARC) if dx or dy else Point(0, 0).buffer(r, ARC), None)
                else:
                    aps[d] = (macro_shape(macros[k], p), None)
            elif t.startswith("LPC"):
                raise SystemExit(f"{path}: clear polarity not supported")
            continue
        t = tok.strip().rstrip("*")
        if t == "G36":
            region, pts = True, []
            continue
        if t == "G37":
            if len(pts) > 2:
                shapes.append(Polygon(pts).buffer(0))
            region = False
            continue
        if re.match(r"G0[23]", t):
            raise SystemExit(f"{path}: arcs not supported")
        if re.fullmatch(r"D[1-9]\d+", t):
            cur = int(t[1:])
            continue
        m = re.fullmatch(r"(?:X(-?\d+))?(?:Y(-?\d+))?D0([123])", t)
        if not m:
            continue
        nx = int(m.group(1)) / 1e6 if m.group(1) else x
        ny = int(m.group(2)) / 1e6 if m.group(2) else y
        op = m.group(3)
        if region:
            if op == "2" and len(pts) > 2:
                shapes.append(Polygon(pts).buffer(0))
            pts = [(nx, ny)] if op == "2" else pts + [(nx, ny)]
        elif op == "3" and aps[cur][0] is not None:
            shapes.append(translate(aps[cur][0], nx, ny))
        elif op == "1" and aps[cur][1]:
            shapes.append((LineString([(x, y), (nx, ny)]) if (nx, ny) != (x, y) else Point(x, y)).buffer(aps[cur][1] / 2, 8))
        x, y = nx, ny
    return shapes


def drills(path):
    tools, cur, out = {}, None, []
    for ln in open(path):
        ln = ln.strip()
        if m := re.fullmatch(r"T(\d+)C([\d.]+)", ln):
            tools[m.group(1)] = float(m.group(2))
        elif m := re.fullmatch(r"T(\d+)", ln):
            cur = m.group(1)
        elif m := re.fullmatch(r"X(-?[\d.]+)Y(-?[\d.]+)(?:G85X(-?[\d.]+)Y(-?[\d.]+))?", ln):
            a = (float(m.group(1)), float(m.group(2)))
            b = (float(m.group(3)), float(m.group(4))) if m.group(3) else a
            out.append((a, b, tools[cur]))
    return out


class Islands:
    def __init__(s, shapes):
        u = unary_union(shapes)
        s.geo = list(u.geoms) if u.geom_type == "MultiPolygon" else [u]
        s.tree = STRtree(s.geo)

    def at(s, g):
        return [int(i) for i in s.tree.query(g, predicate="intersects")]


def check(key, cli, keep):
    import pcbnew
    src, fab = BOARDS[key]
    gdir = os.path.join(ROOT, "hardware", "fab", fab, "gerber")
    layers = {}
    for f in sorted(os.listdir(gdir)):
        if m := re.search(r"-(F|In1|In2|B)_Cu\.", f):
            layers[m.group(1)] = Islands(gerber(os.path.join(gdir, f)))
    masks = {m.group(1): Islands(gerber(os.path.join(gdir, f))) for f in os.listdir(gdir) if (m := re.search(r"-(F|B)_Mask\.", f))}
    parent = {}

    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    pth = drills(next(os.path.join(gdir, f) for f in os.listdir(gdir) if f.endswith("-PTH.drl")))
    for a, b, d in pth:                                # the barrel touches every island its wall passes through
        wall = (Point(a) if a == b else LineString([a, b])).buffer(d / 2 + 0.01)
        hit = [(ly, i) for ly, isl in layers.items() for i in isl.at(wall)]
        for h in hit[1:]:
            parent[find(h)] = find(hit[0])
    xml = os.path.join(keep, f"{fab}.xml")
    subprocess.run([cli, "sch", "export", "netlist", "--format", "kicadxml", "-o", xml, os.path.join(ROOT, src + ".kicad_sch")],
                   check=True, capture_output=True, text=True)
    net_of = {(n.get("ref"), n.get("pin")): net.get("name") for net in ET.parse(xml).getroot().iter("net") for n in net.iter("node")}
    brd = pcbnew.LoadBoard(os.path.join(ROOT, src + ".kicad_pcb"))
    bridged = [frozenset(net_of.get((f.GetReference(), p.GetNumber())) for p in f.Pads()) for f in brd.GetFootprints()
               if "Bridged" in f.GetFPIDAsString()]     # solder jumper closed in copper on purpose (JP1, power LED)
    group_nets, net_groups, bad, seen, n_pads, n_mask = collections.defaultdict(set), collections.defaultdict(set), [], set(), 0, 0
    for fp in brd.GetFootprints():
        for p in fp.Pads():
            num = p.GetNumber()
            cu = [k for k, la in (("F", pcbnew.F_Cu), ("B", pcbnew.B_Cu)) if p.IsOnLayer(la)]
            if not num or not cu:
                continue
            n_pads += 1
            pos = p.ShapePos() if hasattr(p, "ShapePos") and not hasattr(pcbnew, "PADSTACK") else p.GetPosition()
            c = Point(pcbnew.ToMM(pos.x), -pcbnew.ToMM(pos.y))
            ref = (fp.GetReference(), num)
            probe = c.buffer(p.GetDrillSize().x / 2e6 + 0.05) if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH else c
            hits = {find((ly, i)) for ly in cu for i in layers[ly].at(probe)}
            if len(hits) != 1:
                bad.append(f"pad {ref[0]}.{num}: {len(hits)} copper groups under it")
                continue
            for ly in cu:
                la = pcbnew.F_Mask if ly == "F" else pcbnew.B_Mask
                if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and p.IsOnLayer(la):
                    n_mask += 1
                    if not masks[ly].at(c):
                        bad.append(f"pad {ref[0]}.{num}: no solder-mask opening")
            net = net_of.get(ref)
            seen.add(ref)
            name = net if net and not net.startswith("unconnected-") else f"<no net {ref[0]}.{num}>"
            g = hits.pop()
            group_nets[g].add(name)
            net_groups[name].add(g)
    missing = sorted(r for r in net_of if r not in seen)
    shorts = [sorted(v) for v in group_nets.values() if len(v) > 1 and frozenset(v) not in bridged]
    opens = [k for k, v in net_groups.items() if len(v) > 1 and not k.startswith("<")]
    print(f"{key:3} copper islands {', '.join(f'{k} {len(v.geo)}' for k, v in layers.items())}; plated holes {len(pth)}; pads {n_pads}; "
          f"schematic pins {len(net_of)}; nets {len({v for v in net_of.values()})}")
    ok = True
    for what, lst in (("shorts (two circuits joined)", shorts), ("opens (one circuit in pieces)", opens), ("pads without copper / mask opening", bad),
                      ("schematic pins with no pad", [".".join(m) for m in missing])):
        print(f"{'PASS' if not lst else 'FAIL'}  {key:3} {what}: {len(lst)}{'  ' + str(lst[:12]) if lst else ''}")
        ok &= not lst
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("boards", nargs="*", default=list(BOARDS))
    ap.add_argument("--kicad-cli", default=os.environ.get("KICAD_CLI10") or os.path.expandvars(r"%LOCALAPPDATA%\Programs\KiCad\10.0\bin\kicad-cli.exe"))
    ap.add_argument("--keep", default=os.path.join(tempfile.gettempdir(), "gerber-netlist"))
    a = ap.parse_args()
    os.makedirs(a.keep, exist_ok=True)
    ok = [check(k.upper(), a.kicad_cli, a.keep) for k in a.boards]
    print("RESULT", "PASS" if all(ok) else "FAIL")
    sys.stdout.flush()
    os._exit(0 if all(ok) else 1)                      # pcbnew can crash at interpreter exit after two LoadBoard calls


if __name__ == "__main__":
    main()
