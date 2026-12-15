"""Itemized parts list + prices for ONE lean PDM build (ADR-2026-12-07-lean-build).

Reads docs/parts-audit.csv (prices as read there, see its *_read columns) and writes
docs/lean-build-bom.csv: one row per MPN for one PDM (2 x A, 1 x B, 3 x input), the
cheapest in-stock source per line (LCSC lines get the ASSUMED 35 % duty), and a
'spark_stock' flag on cheap generic 0603/0805 resistors and capacitors that Spark
may already hold (c8 rule: confirm with Spark; bought if not on hand).

Usage: python tools/lean_bom.py [--check]
"""
import csv, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'docs' / 'parts-audit.csv'
OUT = ROOT / 'docs' / 'lean-build-bom.csv'
LCSC_DUTY = 0.35  # ASSUMED, as docs/quotes-2026-11-30.md 4

PRICE = re.compile(r'^(LCSC|Mouser|Digi-Key)\s+\$([\d.]+)\s+\((\d+)\s+@\s+([\d.]+)\)(.*)$')


def parse(s):
    m = PRICE.match((s or '').strip())
    if not m:
        return None
    src, ext, qty, unit, rest = m.groups()
    alt = re.search(r'via approved alternate (\S+)', rest)
    return src, float(ext), int(qty), float(unit), (alt.group(1) if alt else '')


def build():
    rows = list(csv.DictReader(open(SRC, newline='', encoding='utf-8')))
    by = {}
    for x in rows:
        if x['dnp'] or not x['mpn']:
            continue
        e = by.setdefault(x['mpn'], {'x': x, 'refs': []})
        e['refs'].append(f"{x['board']}: {x['refs']}")
    out = []
    for mpn, e in by.items():
        x = e['x']
        p = parse(x['cheapest_instock_1set']) or parse(x['us_route_1set'])
        if not p:
            p = ('TBD', 0.0, int(x['mpn_qty_1set'] or 0), 0.0, '')
        src, ext, buy, unit, alt = p
        duty = round(ext * LCSC_DUTY, 2) if src == 'LCSC' else 0.0
        fp = x['footprint']
        generic = (re.match(r'^(R|C)_(0603|0805)_', fp) is not None and unit <= 0.05)
        out.append({
            'mpn': mpn, 'buy_part': alt or mpn, 'value': x['value'], 'footprint': fp,
            'qty_needed': x['mpn_qty_1set'], 'qty_bought': buy, 'source': src,
            'unit_usd': f'{unit:.4f}', 'ext_usd': f'{ext:.2f}', 'duty_usd': f'{duty:.2f}',
            'total_usd': f'{ext + duty:.2f}', 'spark_stock': 'maybe' if generic else '',
            'refs': ' | '.join(e['refs']), 'price_read': x.get('dist_read') or x.get('lcsc_read', ''),
        })
    out.sort(key=lambda r: -float(r['total_usd']))
    return out


def text(out):
    import io
    f = io.StringIO()
    w = csv.DictWriter(f, fieldnames=list(out[0].keys()), lineterminator='\n')
    w.writeheader(); w.writerows(out)
    return f.getvalue()


def main():
    out = build()
    t = text(out)
    if '--check' in sys.argv:
        ok = OUT.exists() and OUT.read_text(encoding='utf-8') == t
        print('lean-build-bom: same' if ok else 'lean-build-bom: STALE, re-run tools/lean_bom.py')
        sys.exit(0 if ok else 1)
    OUT.write_text(t, encoding='utf-8')
    tot = sum(float(r['total_usd']) for r in out)
    stock = sum(float(r['total_usd']) for r in out if r['spark_stock'])
    tbd = [r['mpn'] for r in out if r['source'] == 'TBD']
    print(f'lines {len(out)}  parts total ${tot:.2f}  spark-stock lines ${stock:.2f}  '
          f'without them ${tot - stock:.2f}  TBD {tbd}')


if __name__ == '__main__':
    main()
