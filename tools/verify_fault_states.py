"""What the boards do while no firmware runs, and while they sleep (docs/board-faults-2026-12.md).

  1. Every PROFET input (IN) of every STM32F446 on boards A, B and the one-board, read from the PCB file: is it off
     while the MCU is in reset, and while it runs ST's bootloader? The MCU has pull-ups on some pins then; the PROFET
     input only sinks a few uA. A pull-down resistor added to the board is found and counted.
  2. +3V3 while a board sleeps with inputs at battery level: ngspice, with and without the firmware's input hold
     (firmware/core/sleep.cpp SleepInputs), and with a chip that has no firmware.

usage (repo root): <KiCad 9 python> tools/verify_fault_states.py [--ngspice PATH]
Exit code 1 on any FAIL. Sources:
  STM32F446 DS10693 Rev 11: Table 56 RPU 30 / 40 / 50 kOhm; Table 13 VDD absolute maximum 4.0 V; pin table (JTDI PA15,
    NJTRST PB4, JTMS PA13: pulled up in and after reset); Table 27 STOP current 0.12 mA typ, 0.9 mA max at 25 C.
  ST AN2606 Rev 71 Table 94 (STM32F446xx system memory boot): pins in pull-up mode PB10, PB11, PC10, PC11, PB5, PB13.
  Infineon BTS7008-2EPA / BTS7004-1EPP / BTS70012-1ESP: VDI(TH) 0.8 / 1.3 / 2.0 V, IDI 2 / 10 / 25 uA (P_5.4.0.x).
  BAT54S Schottky and TLV1117LV33 body diode: behavioural. The deck has no chip breakdown: a voltage over 4.0 V only
    shows that nothing on the board stops the rise.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOARDS = {"board A": "hardware/board-a/DingoPDM.kicad_pcb", "board B": "hardware/board-b-max/dingoPDM-Max.kicad_pcb",
          "one-board": "hardware/one-board/one-board.kicad_pcb"}
PAD = {"50": "PA15", "56": "PB4", "46": "PA13", "29": "PB10", "51": "PC10", "52": "PC11", "57": "PB5", "34": "PB13"}
RESET_UP = {"PA15", "PB4", "PA13"}
BOOT_UP = RESET_UP | {"PB10", "PC10", "PC11", "PB5", "PB13"}   # the bootloader leaves the JTAG pins as reset sets them
VDD, VTH_MIN, IDI = 3.3, 0.8, (2e-6, 10e-6, 25e-6)
RPU = (30e3, 40e3, 50e3)
RES = []


def add(group, check, value, limit, ok):
    RES.append(("PASS" if ok else "FAIL", group, check, value, limit))


def ohms(text):
    m = re.match(r"\s*([\d.]+)\s*([kKmMrR]?)", text)
    return float(m.group(1)) * {"k": 1e3, "m": 1e6}.get(m.group(2).lower(), 1.0)


def vin(rpu, rser, rpd, idi):
    """PROFET IN voltage: RPU to VDD, optional pull-down on the MCU side, series resistor, constant sink current."""
    g = 1 / rpu + (1 / rpd if rpd else 0)
    return max(0.0, (VDD / rpu - idi) / g - idi * rser)


def profet_inputs(name, path):
    import pcbnew
    brd = pcbnew.LoadBoard(os.path.join(ROOT, path))
    nets, val = {}, {}
    for fp in brd.GetFootprints():
        val[fp.GetReference()] = fp.GetValue()
        for p in fp.Pads():
            if p.GetNumber():
                nets.setdefault(p.GetNetname(), set()).add((fp.GetReference(), p.GetNumber()))
    other = {}
    for n, ps in nets.items():
        for r, p in ps:
            other.setdefault(r, {})[p] = n
    n_in, off = 0, {"in reset, or never flashed": [], "in the USB bootloader": []}
    for u in sorted(r for r, v in val.items() if v.startswith("STM32F446")):
        for pad, net in sorted(other[u].items(), key=lambda x: int(x[0])):
            if not re.search(r"PF_IN\d", net):
                continue
            n_in += 1
            rs = {r: ohms(val[r]) for r, _ in nets[net] if re.match(r"R\d", r)}
            down = [v for r, v in rs.items() if any("GND" in x for x in other[r].values())]
            ser = [v for r, v in rs.items() if not any("GND" in x for x in other[r].values())]
            rpd = 1 / sum(1 / v for v in down) if down else None
            for state, up in zip(off, (RESET_UP, BOOT_UP)):
                if PAD.get(pad) in up:
                    v = [vin(r, ser[0], rpd, i) for r in RPU for i in IDI]
                    if max(v) > VTH_MIN:
                        off[state].append(f"{net.split('/')[-1]} on {PAD[pad]}: {min(v):.2f} / {vin(RPU[1], ser[0], rpd, IDI[1]):.2f} / {max(v):.2f} V")
    for state, bad in off.items():
        add("Outputs", f"{name}: all {n_in} outputs off {state}", "; ".join(bad) or "all off", f"IN <= {VTH_MIN} V", not bad)
    # NRST: 100 nF through the 30-50k pull-up to VIH(NRST) = 0.45 VDD + 0.3 V (DS Table 56), after the reset source lets go
    import math
    vih = 0.45 * VDD + 0.3
    print(f"info  {name}: reset lasts {', '.join(f'{r * 100e-9 * math.log(VDD / (VDD - vih)) * 1e3:.1f}' for r in RPU)} ms "
          "(RPU 30 / 40 / 50k, 100 nF on NRST), so an output that is on in reset is on that long at every start")
    return n_in


def rail(ng, keep, n, load, hold):
    """n inputs at 14.4 V -> 4.7k -> pin; BAT54S to +3V3 (20 uF, LDO that cannot sink, body diode to +5V, 50 uF)."""
    deck = f"""* +3V3, {n} inputs on, load {load}, hold {hold}
Vb b 0 14.4
R1 b in {4700 / n}
{'Rpin in 0 ' + str(50 / n) if hold else ''}
Dhi in r dbat
C1 r 0 20u ic=3.3
Bload r 0 I={load}*V(r)/3.3
Bldo 0 r I = V(r)<3.3 ? min(1,(3.3-V(r))*50) : 0
Dbody r five dsi
Vmod mod 0 5.0
Dor mod five dbat
C5 five 0 50u ic=4.7
R5 five 0 50k
.model dbat D(IS=2e-7 N=1 RS=2)
.model dsi D(IS=1e-12 N=1.1 RS=0.5)
.tran 1m 3 uic
.meas tran t4 when v(r)=4.0 rise=1
.meas tran vmax max v(r)
.end
"""
    p = os.path.join(keep, f"rail_{n}_{load}_{int(hold)}.cir")
    open(p, "w").write(deck)
    out = subprocess.run([ng, "-b", p], capture_output=True, text=True, timeout=120)
    m = {k: float(v) for k, v in re.findall(r"^\s*(\w+)\s*=\s*([-+0-9.eE]+)", out.stdout + out.stderr, re.M)}
    if "vmax" not in m:
        raise SystemExit("ngspice gave no result:\n" + out.stderr[-800:])
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ngspice", default=os.environ.get("NGSPICE") or shutil.which("ngspice") or shutil.which("ngspice_con"))
    ap.add_argument("--keep", default=os.path.join(tempfile.gettempdir(), "verify-fault-states"))
    a = ap.parse_args()
    for name, path in BOARDS.items():
        profet_inputs(name, path)
    if not a.ngspice:
        raise SystemExit("ngspice not found: install it or pass --ngspice / set NGSPICE")
    os.makedirs(a.keep, exist_ok=True)
    cases = [("asleep at 25 C (0.8 mA), firmware holds the inputs low", 0.8e-3, True, (1, 4, 10)),
             ("info: asleep at 25 C, inputs not held (firmware before 2026-12-24)", 0.8e-3, False, (1, 4, 10)),
             ("info: chip without firmware (about 6 mA, estimate)", 6e-3, False, (1, 2, 4, 10))]
    for name, load, hold, ns in cases:
        for n in ns:
            m = rail(a.ngspice, a.keep, n, load, hold)
            txt = f"{m['vmax']:.2f} V" + (f", over 4.0 V after {m['t4'] * 1e3:.1f} ms" if "t4" in m else "")
            if name.startswith("info"):
                print(f"info  +3V3, {name[6:]}, {n} input(s) at 14.4 V: {txt}")
            else:
                add("+3V3", f"{name}, {n} input(s) at 14.4 V", txt, "<= 3.6 V", m["vmax"] <= 3.6)
    for r in RES:
        print(f"{r[0]:4}  {r[1]:8} {r[2]}: {r[3]}  [{r[4]}]")
    n = sum(r[0] == "FAIL" for r in RES)
    print("RESULT", "PASS" if not n else f"FAIL ({n})")
    return 1 if n else 0


if __name__ == "__main__":
    sys.exit(main())
