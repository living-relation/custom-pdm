#!/usr/bin/env python3
"""Writes ui/dingoConfig/domain/CustomPdm/PdmParamRanges.Table.cs: the smallest and largest value boards A and B take for each setting, read from
the firmware's own table (a simulator build). The PC tool uses it to say which setting a board would refuse, before it writes.
usage: python3 firmware/tools_custom/param_ranges.py <sim out dir> [--check]      (--check: exit 1 when the file is not up to date; s0 runs it)"""
import ctypes, os, struct, sys
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../ui/dingoConfig/domain/CustomPdm/PdmParamRanges.Table.cs')
def table(so):
    L = ctypes.CDLL(so); o = (ctypes.c_uint32 * 5)(); rows = {}
    for n in range(L.sim_param_row(1 << 30, o)):
        L.sim_param_row(n, o); i, s, t, a, b = o
        f = (lambda u: f"{struct.unpack('<f', struct.pack('<I', u))[0]:.9g}") if t == 6 else (lambda u: str(u - (1 << 32) if u >> 31 and t in (1, 3, 5) else u))
        rows.setdefault((s, f(a), f(b)), []).append(i)
    out = []
    for (s, a, b), ix in rows.items():                                                # blocks of the same kind: first to last index
        ix.sort(); start = prev = ix[0]
        for i in ix[1:] + [None]:
            if i != prev + 1: out.append((start, prev, s, a, b)); start = i
            prev = i
    return [f'{x:X} {y:X} {s} {a} {b}' for x, y, s, a, b in sorted(out)]
def text(folder):
    t = {k: table(f'{folder}/custompdm_{k}_unit1.so') for k in 'ab'}
    return ('// Written by firmware/tools_custom/param_ranges.py from the firmware settings table; do not edit by hand.\n'
            '// One line: first and last index (hex), sub index, smallest and largest value\nnamespace domain.CustomPdm;\n\npublic static partial class PdmParamRanges\n{\n'
            + '\n'.join(f'    private const string Board{k.upper()} = """\n' + '\n'.join('        ' + x for x in t[k]) + '\n        """;\n' for k in 'ab') + '}\n')
def main(folder, check):
    new = text(folder); old = open(OUT, encoding='utf-8').read() if os.path.exists(OUT) else ''
    if check: return new == old
    open(OUT, 'w', encoding='utf-8', newline='\n').write(new); return True
if __name__ == '__main__': sys.exit(0 if main(sys.argv[1], '--check' in sys.argv) else 1)
