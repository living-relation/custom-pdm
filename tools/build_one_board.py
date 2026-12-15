"""Build the one-board PCB (parallel redesign track, Dan 2026-12-15; scope: one PCB, keep the 3 MCUs).

Reads the finished board A / board B files (never changes them) and writes hardware/one-board/:
  1. tools/one_board_sch.py   merged schematic (A1 + A2 + B sheets) + project file, ERC exclusions carried over
  2. kicad-cli 10              netlist of the merged schematic
  3. tools/one_board_pcb.py   merged PCB at the enclosure positions, one outline, rules, DRC exclusions
  4. tools/one_board_join.py  GND / +12V seam bridges, CAN A1-A2 tracks
  5. checks                    ERC, DRC with schematic parity and a kicad-cli 10 zone refill (expect 0 / 0 / 0)

Runs on Linux (cloud / WSL) and Windows. KiCad 9 python for the PCB stages (the .kicad_pcb stays KiCad 9 format),
kicad-cli 10 for netlist / ERC / DRC (the schematics are KiCad 10 format):
  python tools/build_one_board.py [--py9 <python with pcbnew 9>] [--kicad-cli <kicad-cli 10>] [--out DIR]
Defaults: Windows = the DansPC KiCad installs (as tools/build_board_a.ps1); Linux = this python and `kicad-cli`.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = os.path.join(REPO, "tools")


def defaults():
    if os.name == "nt":
        la = os.environ.get("LOCALAPPDATA", "")
        return (os.path.join(la, r"Programs\KiCad\9.0\bin\python.exe"), os.path.join(la, r"Programs\KiCad\10.0\bin\kicad-cli.exe"))
    return sys.executable, "kicad-cli"


def run(cmd):
    print("+", " ".join(cmd))
    p = subprocess.run(cmd, capture_output=True, text=True)
    out = "\n".join(l for l in (p.stdout + p.stderr).splitlines() if "Debug:" not in l and "memory leak" not in l)
    if out.strip():
        print(out)
    if p.returncode:
        sys.exit("build_one_board: step failed: %s" % " ".join(cmd))


def main():
    py9, kcli = defaults()
    ap = argparse.ArgumentParser()
    ap.add_argument("--py9", default=py9)
    ap.add_argument("--kicad-cli", default=kcli)
    ap.add_argument("--out", default=os.path.join(REPO, "hardware", "one-board"))
    a = ap.parse_args()
    out = a.out
    os.makedirs(out, exist_ok=True)
    pro = os.path.join(out, "one-board.kicad_pro")
    if os.path.exists(pro):
        os.remove(pro)                       # rebuilt from the source boards every time
    run([sys.executable, os.path.join(T, "one_board_sch.py"), out, "--kicad-cli", a.kicad_cli])
    with tempfile.TemporaryDirectory() as td:
        net = os.path.join(td, "net.xml")
        run([a.kicad_cli, "sch", "export", "netlist", "--format", "kicadxml", "-o", net, os.path.join(out, "one-board.kicad_sch")])
        run([a.py9, os.path.join(T, "one_board_pcb.py"), net, out, "--kicad-cli", a.kicad_cli])
    pcb = os.path.join(out, "one-board.kicad_pcb")
    run([a.py9, os.path.join(T, "one_board_join.py"), pcb])
    sys.exit(check(out, a.kicad_cli))


def check(out, kcli):
    """ERC 0, DRC 0 (refilled), 0 unconnected, 0 parity issues. Returns the exit code."""
    bad = 0
    with tempfile.TemporaryDirectory() as td:
        erc = os.path.join(td, "erc.json")
        subprocess.run([kcli, "sch", "erc", "--format", "json", "-o", erc, os.path.join(out, "one-board.kicad_sch")], check=True, capture_output=True)
        n = sum(len(s["violations"]) for s in json.load(open(erc, encoding="utf-8"))["sheets"])
        print("ERC violations: %d" % n)
        bad += n
        # refill on a copy: the check must not rewrite the committed board in KiCad 10 format
        for ext in (".kicad_pcb", ".kicad_pro", ".kicad_dru"):
            with open(os.path.join(out, "one-board" + ext), "rb") as s, open(os.path.join(td, "one-board" + ext), "wb") as d:
                d.write(s.read())
        for f in os.listdir(out):
            if f.endswith(".kicad_sch"):
                with open(os.path.join(out, f), "rb") as s, open(os.path.join(td, f), "wb") as d:
                    d.write(s.read())
        drc = os.path.join(td, "drc.json")
        subprocess.run([kcli, "pcb", "drc", "--schematic-parity", "--refill-zones", "--format", "json", "-o", drc,
                        os.path.join(td, "one-board.kicad_pcb")], check=True, capture_output=True)
        d = json.load(open(drc, encoding="utf-8"))
        for k in ("violations", "unconnected_items", "schematic_parity"):
            print("DRC %s: %d" % (k, len(d[k])))
            for v in d[k][:10]:
                print("   ", v["type"], [i["description"][:60] for i in v["items"]])
            bad += len(d[k])
    print("RESULT", "PASS" if not bad else "FAIL (%d)" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    main()
