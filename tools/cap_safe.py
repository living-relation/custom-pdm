"""Crack-safe ceramic capacitors on the +12 V side, ahead of any fuse (Dan U2 a, ADR-2027-01-01-board-change-u2).

usage (from the board folder, last stage of build_board_a / build_board_b.ps1):
    python ../../tools/cap_safe.py sch A|B          order fields in the schematic
    python ../../tools/cap_safe.py pcb <board.kicad_pcb> <netlist.net> A|B      the same on the board (KiCad 9 python)

Why: an ordinary ceramic capacitor that cracks (a bent board, a slipped tool) can fail as a short. Straight on +12 V nothing but the
main fuse stops that; from +12 V to an output switch's ground pin its 47 Ohm resistor cooks (docs/failure-campaign-2027-01.md).
The types below have a soft (conductive resin) layer in the end caps: it takes up the bending, and what gives way first is the end cap
(open), not the ceramic. The 100 nF and 47 nF are also two capacitors in series inside one body, so one crack is still not a short.
Same 0805 footprint, value, voltage and X7R as before. Only order fields change: no pad, net, track, value or position. Re-run safe.

Sources (read 2027-01-02): TDK delivery spec A-Serial-d (CEU: serial construction, internal code S = soft termination, 1.25 +0.25 mm
high); TDK CEU catalogue 2014-12 (catalogue code E = soft termination); KEMET C1013 (flexible termination) and its FF-CAP type Y
(floating electrode = two in series, + flexible termination; Digi-Key features of C0805Y473K5RACTU); Digi-Key pages
(all three active, soft termination; max height 1.50 / 0.88 / 1.50 mm); JLCPCB part search for the LCSC numbers and stock.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sch_bom_fields as S  # noqa: E402

FP = "Capacitor_SMD:C_0805_2012Metric"
# value -> (Manufacturer, MPN, LCSC, Digi-Key_PN, Alternates, Datasheet)
PARTS = {
    "100nF": ("TDK", "CEU4J2X7R1H104KT0Y0S", "C695378", "445-7856-1-ND",
              "TDK CEU4J2X7R1H104K125AE (same part, catalogue name; DK 445-7856-1-ND); KEMET C0805X104K5RACTU (soft termination; "
              "LCSC C2168430)", "https://docs.rs-online.com/b6ff/0900766b81533394.pdf"),
    "47nF": ("KEMET", "C0805Y473K5RAC7800", "C2173330", "399-C0805Y473K5RACTUCT-ND",
             "KEMET C0805Y473K5RACTU (same part, other reel code; DK 399-C0805Y473K5RACTUCT-ND); TDK CEU4J2X7R1H473M125AE (two in series + "
             "soft termination, 20 %; LCSC C2173321, DK 445-12031-1-ND); KEMET C0805X473K5RACTU (soft termination only; LCSC C2172168, "
             "DK 399-C0805X473K5RACTUCT-ND)", "https://www.digikey.com/en/products/detail/kemet/C0805Y473K5RACTU/2214258"),
    "4.7uF": ("TDK", "CGA4J1X7R1H475KT0Y0S", "C5159416", "445-181410-1-ND",
              "TDK CGA4J1X7R1H475K125AE (same part, catalogue name; DK 445-181410-1-ND); TDK C2012X7R1H475K125AE (soft termination, "
              "not AEC-Q200; LCSC C2182791, or C49296963 under its internal code C2012X7R1H475KT0A0S)",
              "https://www.digikey.com/en/products/detail/tdk/CGA4J1X7R1H475K125AE/9744776"),
}
SAFE_MPNS = {p[1] for p in PARTS.values()} | {"CEU4J2X7R1H104K125AE", "C0805X104K5RACTU", "C0805Y473K5RACTU", "C0805X473K5RACTU", "CEU4J2X7R1H473M125AE",
                                             "CGA4J1X7R1H475K125AE", "C2012X7R1H475K125AE", "C2012X7R1H475KT0A0S"}
# every capacitor on +12 V or behind only the 5 V module's 1 A diode; tools/verify_single_faults.py fails on one that is missing here
REFS = {"A": {"100nF": "C2 C23 C31 C33 C36", "47nF": "C10 C22 C30 C35", "4.7uF": "C3 C55 C56"},
        "B": {"100nF": "C2 C24 C28 C32 C36 C47 C48 C49 C50", "47nF": "C23 C27 C31 C35 C51 C52 C53 C54", "4.7uF": "C3 C66 C67"}}
FIELDS = ("Manufacturer", "MPN", "LCSC", "Digi-Key_PN", "Alternates", "Datasheet")


def wanted(board):
    return {r: v for v, refs in REFS[board].items() for r in refs.split()}


def sch(board):
    want, seen, n = wanted(board), set(), 0
    for fname in S.hierarchy(S.ROOTS[board]):
        t = S.rd(fname)
        out, pos = [], 0
        for m in re.finditer(r"\n\t\(symbol[\s(]", t):
            s = m.start() + 2
            e = S.block_end(t, s)
            b = t[s:e]
            refs = set(re.findall(r'\(reference "([^"]+)"\)', b))
            if not refs & set(want):
                continue
            val = S.get_prop(b, "Value")
            if not refs <= set(want) or {want[r] for r in refs} != {val} or S.get_prop(b, "Footprint") != FP:
                sys.exit("cap_safe: %s: %s %s is not what REFS expects" % (fname, sorted(refs), val))
            new = b
            for name, v in zip(FIELDS, PARTS[val]):
                new = S.set_prop(new, name, v)
            n += new != b
            seen |= refs
            out += [t[pos:s], new]
            pos = e
        out.append(t[pos:])
        if "".join(out) != t:
            S.wr(fname, "".join(out))
    if seen != set(want):
        sys.exit("cap_safe: not in the schematic: %s" % sorted(set(want) - seen))
    print("cap_safe sch %s: %d capacitors, %d symbols changed" % (board, len(seen), n))


def pcb(path, netfile, board):
    """KiCad 9 python. Copies the fields from the schematic's netlist; no zone refill, nothing else touched."""
    import pcbnew
    import board_fix_pcb as F
    comps, want = F.read_netlist(netfile), wanted(board)
    bad = [r for r, v in want.items() if r not in comps or comps[r]["value"] != v or comps[r]["footprint"] != FP
           or comps[r]["fields"].get("MPN") != PARTS[v][1]]
    if bad:
        sys.exit("cap_safe: not the crack-safe part in the netlist (run cap_safe.py sch first): %s" % bad)
    b = pcbnew.LoadBoard(path)
    log = F.sync_fields(b, {r: comps[r] for r in want}, FIELDS)
    if log:
        b.Save(path)
    print("cap_safe pcb %s: %d capacitors, %d field changes" % (board, len(want), len(log)))


if __name__ == "__main__":
    if sys.argv[1:2] == ["sch"] and len(sys.argv) == 3 and sys.argv[2] in REFS:
        sch(sys.argv[2])
    elif sys.argv[1:2] == ["pcb"] and len(sys.argv) == 5 and sys.argv[4] in REFS:
        pcb(*sys.argv[2:])
    else:
        raise SystemExit(__doc__)
