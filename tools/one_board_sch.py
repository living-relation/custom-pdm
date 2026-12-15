"""One-board redesign (parallel track, Dan 2026-12-15): build ONE schematic that holds board A twice (A1, A2) and board B.

The existing boards are not touched: this reads hardware/board-a and hardware/board-b-max (finished, generated) and writes
only hardware/one-board/. Each board becomes one sheet of a new root sheet; every file of a board is copied with a board
prefix (A1_MCU.kicad_sch ...), so A1 and A2 are separate copies, not two instances of one file.

Per copy:
- every UUID is remapped (uuid5 of prefix + old), so no UUID is shared between copies;
- instance paths start at the new root and the board's sheet (/<root>/<board sheet>/...);
- references get a per-board offset (A1 +1000, A2 +2000, B +3000: U8 -> U1008); #PWR / #FLG are renumbered in order;
- global labels and power nets get the board prefix (PF_OUT1 -> A1_PF_OUT1, +3V3 -> A1_+3V3), EXCEPT the nets the three
  boards really share: GND and +12V (the feed, joined today by the copper bars), and CAN_H / CAN_L between A1 and
  A2 (on copper). B's CAN stays B_CAN_H / B_CAN_L: its CAN wire pads sit in a pocket closed by board B's +12V feed
  pours on every layer, so B joins the bus by its wire pads and the harness, as today (tools/one_board_join.py).
  Hierarchical nets get the sheet path for free (/MCU/CAN_TX -> /A1/MCU/CAN_TX).

KiCad 10 schematic format (20260306), as the source boards. Plain text, no KiCad python needed.
Usage: python tools/one_board_sch.py [out_dir] [--kicad-cli <kicad-cli 10>]   (default hardware/one-board)
With --kicad-cli it also runs ERC and carries over the source boards' power-net exclusions (see erc_power_reps).
"""
import os
import re
import sys
import json
import subprocess
import tempfile
import uuid

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARGS = [a for a in sys.argv[1:]]
KCLI = ARGS[ARGS.index("--kicad-cli") + 1] if "--kicad-cli" in ARGS else None
if KCLI:
    del ARGS[ARGS.index("--kicad-cli"):ARGS.index("--kicad-cli") + 2]
OUT = ARGS[0] if ARGS else os.path.join(REPO, "hardware", "one-board")
PROJECT = "one-board"
SHARED = {"GND", "+12V"}                 # one net on all three sections
CAN_SHARED = {"CAN_H", "CAN_L"}          # one net on A1 + A2 (board-to-board copper); B keeps B_CAN_H / B_CAN_L
CAN_ON_COPPER = ("A1", "A2")             # B's CAN pads sit inside its +12V feed planes: B joins the bus by its wire pads
NS = uuid.UUID("6f6e6562-6f61-7264-2d63-7573746f6d70")   # fixed namespace: same input -> same output
ROOT_UUID = str(uuid.uuid5(NS, "root"))
# prefix, source folder, root file, reference offset, page offset, sheet position on the new root sheet
BOARDS = [
    ("A1", "hardware/board-a", "DingoPDM.kicad_sch", 1000, 100, (40.0, 50.0)),
    ("A2", "hardware/board-a", "DingoPDM.kicad_sch", 2000, 200, (110.0, 50.0)),
    ("B", "hardware/board-b-max", "dingoPDM-Max.kicad_sch", 3000, 300, (180.0, 50.0)),
]
UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
REF_RE = re.compile(r"^([A-Za-z_]+)(\d+)([A-Za-z]?)$")


def sheet_uuid(prefix):
    return str(uuid.uuid5(NS, "sheet:" + prefix))


def ref_offset(ref, off, pwr):
    """U8 -> U1008; #PWR / #FLG renumbered in first-seen order (#PWR01 and #PWR001 would clash after an offset)."""
    if ref.startswith("#"):
        if ref not in pwr:
            m = REF_RE.match(ref[1:])
            pwr[ref] = "#%s%d" % (m.group(1) if m else "PWR", off + len(pwr) + 1)
        return pwr[ref]
    m = REF_RE.match(ref)
    if not m:
        return ref          # unannotated property text (e.g. logo "G"); the instance reference carries the real one
    if int(m.group(2)) >= 1000:
        raise SystemExit("reference %r >= 1000: the offset scheme would clash" % ref)
    return "%s%d%s" % (m.group(1), off + int(m.group(2)), m.group(3))


def blocks(text, head):
    """Yield (start, end) of every s-expression that starts with head, e.g. '(symbol\\n'."""
    i = 0
    while True:
        i = text.find(head, i)
        if i < 0:
            return
        depth, j, instr = 0, i, False
        while j < len(text):
            c = text[j]
            if instr:
                if c == "\\":
                    j += 1
                elif c == '"':
                    instr = False
            elif c == '"':
                instr = True
            elif c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        yield i, j + 1
        i = j + 1


def sheet_files(src, root):
    """Root file plus every file reachable through Sheetfile properties."""
    seen, todo = [], [root]
    while todo:
        f = todo.pop()
        if f in seen:
            continue
        seen.append(f)
        with open(os.path.join(REPO, src, f), encoding="utf-8") as fh:
            todo += re.findall(r'\(property "Sheetfile" "([^"]+)"', fh.read())
    return seen


def net_name(prefix, name):
    if name in SHARED or (name in CAN_SHARED and prefix in CAN_ON_COPPER):
        return name
    return "%s_%s" % (prefix, name)


def convert(text, prefix, files, root, off, pageoff, pwr, is_root):
    src_root_uuid = UUID_RE.search(text).group(0) if is_root else None
    text = UUID_RE.sub(lambda m: str(uuid.uuid5(NS, prefix + ":" + m.group(0))), text)
    for f in files:
        text = text.replace('(property "Sheetfile" "%s"' % f, '(property "Sheetfile" "%s_%s"' % (prefix, f))
    text = re.sub(r'\(project "[^"]*"', '(project "%s"' % PROJECT, text)
    text = re.sub(r'\(reference "([^"]+)"\)', lambda m: '(reference "%s")' % ref_offset(m.group(1), off, pwr), text)
    text = re.sub(r'\(property "Reference" "([^"]+)"', lambda m: '(property "Reference" "%s"' % ref_offset(m.group(1), off, pwr), text)
    text = re.sub(r'\(page "(\d+)"\)', lambda m: '(page "%d")' % (int(m.group(1)) + pageoff), text)
    text = re.sub(r'\(global_label "([^"]+)"', lambda m: '(global_label "%s"' % net_name(prefix, m.group(1)), text)
    # power symbols placed on the sheet (not the lib_symbols definitions): prefix the Value = net name
    lib_end = next(blocks(text, "\t(lib_symbols"), (0, 0))[1]
    out, last = [], 0
    for s, e in blocks(text, "\t(symbol\n"):
        if s < lib_end:
            continue
        blk = text[s:e]
        if '(lib_id "power:' in blk:
            blk = re.sub(r'\(property "Value" "([^"]+)"', lambda m: '(property "Value" "%s"' % net_name(prefix, m.group(1)), blk, count=1)
        out += [text[last:s], blk]
        last = e
    text = "".join(out) + text[last:]
    return text, src_root_uuid


def main():
    os.makedirs(OUT, exist_ok=True)
    sheets = []
    for prefix, src, root, off, pageoff, at in BOARDS:
        files = sheet_files(src, root)
        pwr = {}
        mapped_root = str(uuid.uuid5(NS, prefix + ":" + root))   # placeholder, replaced below
        texts = {}
        for f in files:
            with open(os.path.join(REPO, src, f), encoding="utf-8") as fh:
                t, ru = convert(fh.read(), prefix, files, root, off, pageoff, pwr, f == root)
            if ru:
                mapped_root = str(uuid.uuid5(NS, prefix + ":" + ru))
            texts[f] = t
        for f, t in texts.items():
            # instance paths: /<old root>/... -> /<new root>/<board sheet>/...
            t = t.replace('(path "/%s' % mapped_root, '(path "/%s/%s' % (ROOT_UUID, sheet_uuid(prefix)))
            if f == root:   # the old root is a sub-sheet now: no sheet_instances block of its own
                s, e = next(blocks(t, "\t(sheet_instances"))
                t = t[:s] + t[e:].lstrip("\n").replace("\t(embedded_fonts", "\t(embedded_fonts", 1)
                t = t[:s].rstrip("\t") + "\t" + t[s:].lstrip("\t")
            with open(os.path.join(OUT, "%s_%s" % (prefix, f)), "w", encoding="utf-8", newline="\n") as fh:
                fh.write(t)
        sheets.append((prefix, "%s_%s" % (prefix, root), pageoff + 1, at))
    with open(os.path.join(OUT, PROJECT + ".kicad_sch"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(root_sheet(sheets))
    write_pro()
    if KCLI:
        erc_power_reps()
    print("one_board_sch: wrote %d sheets + root to %s" % (sum(len(sheet_files(b[1], b[2])) for b in BOARDS), OUT))


def map_key(key, prefix, src_root=None):
    """ERC / DRC exclusion key 'type|x|y|uuid|uuid[|sheet paths][|layer]': remap the UUIDs as the copy does;
    ERC sheet paths /<old root>/... become /<new root>/<board sheet>/..."""
    key = UUID_RE.sub(lambda m: m.group(0) if m.group(0) == "00000000-0000-0000-0000-000000000000"
                      else str(uuid.uuid5(NS, prefix + ":" + m.group(0))), key)
    if src_root:
        key = key.replace("/" + str(uuid.uuid5(NS, prefix + ":" + src_root)), "/%s/%s" % (ROOT_UUID, sheet_uuid(prefix)))
    return key


def write_pro():
    """Project file: board A's settings (ERC severities, rules) + every board's ERC exclusions, remapped per copy.
    DRC exclusions are added by tools/one_board_pcb.py (they need the PCB move)."""
    pros, roots = {}, {}
    for prefix, src, root, *_ in BOARDS:
        with open(os.path.join(REPO, src, root.replace(".kicad_sch", ".kicad_pro")), encoding="utf-8") as fh:
            pros[prefix] = json.load(fh)
        with open(os.path.join(REPO, src, root), encoding="utf-8") as fh:
            roots[prefix] = UUID_RE.search(fh.read()).group(0)
    pro = json.loads(json.dumps(pros["A1"]))
    pro["erc"]["erc_exclusions"] = []
    for prefix in pros:
        for e in pros[prefix]["erc"]["erc_exclusions"]:
            key = map_key(e[0], prefix, roots[prefix])
            pro["erc"]["erc_exclusions"].append([key] + e[1:])
            f = key.split("|")
            if len(f) >= 5 and f[4] != "00000000-0000-0000-0000-000000000000":
                # KiCad orders the two items of a key by UUID; the remap can swap that order
                g = f[:3] + [f[4], f[3]] + (f[5:7][::-1] + f[7:] if len(f) >= 7 else f[5:])
                pro["erc"]["erc_exclusions"].append(["|".join(g)] + e[1:])
    pro["meta"]["filename"] = PROJECT + ".kicad_pro"
    pro["sheets"] = []
    pro["board"]["drc_exclusions"] = []
    path = os.path.join(OUT, PROJECT + ".kicad_pro")
    if os.path.exists(path):   # keep what one_board_pcb.py added
        with open(path, encoding="utf-8") as fh:
            pro["board"]["drc_exclusions"] = json.load(fh)["board"].get("drc_exclusions", [])
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(pro, fh, indent=2)
        fh.write("\n")


def erc_power_reps():
    """A source board excludes 'power_pin_not_driven' once per power net (e.g. +12P, fed through the reverse-battery
    path, passive pins). KiCad reports such a net on ONE representative pin, and after the UUID remap it can pick
    another symbol of the same net. For each such report on a power symbol whose net the source board excluded,
    add the same exclusion (same comment) for the new representative. Nothing else is waived."""
    pro_path = os.path.join(OUT, PROJECT + ".kicad_pro")
    with tempfile.TemporaryDirectory() as td:
        rpt = os.path.join(td, "erc.json")
        subprocess.run([KCLI, "sch", "erc", "--format", "json", "-o", rpt, os.path.join(OUT, PROJECT + ".kicad_sch")],
                       check=True, capture_output=True)
        with open(rpt, encoding="utf-8") as fh:
            erc = json.load(fh)
    with open(pro_path, encoding="utf-8") as fh:
        pro = json.load(fh)
    texts = {f: open(os.path.join(OUT, f), encoding="utf-8").read() for f in os.listdir(OUT) if f.endswith(".kicad_sch")}
    def lib_of(u):
        for t in texts.values():
            i = t.find('(uuid "%s")' % u)
            if i >= 0:
                s = t.rfind("(lib_id ", 0, i)
                return t[s + 9:t.find('"', s + 9)]
        return None
    excluded = {}   # (prefix, lib_id) -> comment, from the remapped source exclusions
    for e in pro["erc"]["erc_exclusions"]:
        f = e[0].split("|")
        if f[0] == "power_pin_not_driven":
            lib = lib_of(f[3])
            if lib and lib.startswith("power:"):
                prefix = next((p for p, *_ in BOARDS if "/%s/%s" % (ROOT_UUID, sheet_uuid(p)) in e[0]), None)
                excluded[(prefix, lib)] = e[1] if len(e) > 1 else ""
    added = 0
    for sh in erc["sheets"]:
        prefix = sh["path"].strip("/").split("/")[0]
        for v in sh["violations"]:
            if v["type"] != "power_pin_not_driven" or len(v["items"]) != 1:
                continue
            it = v["items"][0]
            lib = lib_of(it["uuid"])
            if (prefix, lib) not in excluded:
                continue
            spath = sheet_uuid_path(texts, prefix, sh["path"])
            key = "power_pin_not_driven|%d|%d|%s|00000000-0000-0000-0000-000000000000|%s|%s|" % (
                round(it["pos"]["x"] * 10000), round(it["pos"]["y"] * 10000), it["uuid"], spath, spath)
            pro["erc"]["erc_exclusions"].append([key, excluded[(prefix, lib)] + " (one-board: same net, new representative pin)"])
            added += 1
    with open(pro_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(pro, fh, indent=2)
        fh.write("\n")
    print("one_board_sch: ERC power-net representatives carried over: %d" % added)


def sheet_uuid_path(texts, prefix, human):
    """'/A1/Power/' -> '/<root>/<A1 sheet>/<Power sheet uuid>' (walks Sheetname properties; single-instance sheets)."""
    names = human.strip("/").split("/")[1:]
    path, fname = "/%s/%s" % (ROOT_UUID, sheet_uuid(prefix)), next(b[1] for b in [(p, "%s_%s" % (p, r)) for p, _, r, *_ in BOARDS] if b[0] == prefix)
    for n in names:
        t = texts[fname]
        for s, e in blocks(t, "\t(sheet\n"):
            blk = t[s:e]
            if '(property "Sheetname" "%s"' % n in blk:
                path += "/" + UUID_RE.search(blk[blk.find("(uuid"):]).group(0)
                fname = re.search(r'\(property "Sheetfile" "([^"]+)"', blk).group(1)
                break
    return path


def root_sheet(sheets):
    parts = ['(kicad_sch\n\t(version 20260306)\n\t(generator "eeschema")\n\t(generator_version "10.0")\n'
             '\t(uuid "%s")\n\t(paper "A4")\n\t(title_block\n\t\t(title "custom-pdm one-board (A1 + A2 + B on one PCB)")\n'
             '\t\t(comment 1 "Generated by tools/one_board_sch.py from hardware/board-a and hardware/board-b-max; do not edit")\n'
             '\t)\n\t(lib_symbols)\n' % ROOT_UUID]
    for prefix, fname, page, (x, y) in sheets:
        parts.append(
            '\t(sheet\n\t\t(at %.2f %.2f)\n\t\t(size 50.8 25.4)\n\t\t(exclude_from_sim no)\n\t\t(in_bom yes)\n\t\t(on_board yes)\n'
            '\t\t(dnp no)\n\t\t(stroke\n\t\t\t(width 0)\n\t\t\t(type solid)\n\t\t)\n\t\t(fill\n\t\t\t(color 0 0 0 0)\n\t\t)\n'
            '\t\t(uuid "%s")\n'
            '\t\t(property "Sheetname" "%s"\n\t\t\t(at %.2f %.2f 0)\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t\t(justify left bottom)\n\t\t\t)\n\t\t)\n'
            '\t\t(property "Sheetfile" "%s"\n\t\t\t(at %.2f %.2f 0)\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t\t(justify left top)\n\t\t\t)\n\t\t)\n'
            '\t\t(instances\n\t\t\t(project "%s"\n\t\t\t\t(path "/%s"\n\t\t\t\t\t(page "%d")\n\t\t\t\t)\n\t\t\t)\n\t\t)\n\t)\n'
            % (x, y, sheet_uuid(prefix), prefix, x, y - 0.7, fname, x, y + 26.0, PROJECT, ROOT_UUID, page))
    parts.append('\t(sheet_instances\n\t\t(path "/"\n\t\t\t(page "1")\n\t\t)\n\t)\n\t(embedded_fonts no)\n)\n')
    return "".join(parts)


if __name__ == "__main__":
    main()
