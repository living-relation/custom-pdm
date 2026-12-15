"""Build the lean-build package for Spark (Wesley): one zip with everything needed to order and build one PDM.

Contents: per-board fab files (Gerber zip, fab notes, full BOM, CPL, refdes assembly map), the paste layers for the
one combined stencil, the itemized parts list with prices, the build / order docs, optional Fusion exports
(--fusion DIR: the .f3z / .f3d / .step / EAGLE .sch .brd files made on DansPC), build-info.txt and SHA256SUMS.txt.

Usage: python tools/make_lean_package.py --out DIR [--fusion DIR]
The zip name is custom-pdm-lean-build-package-<YYYY-MM-DD>-<sha>.zip. Needs a clean, committed checkout.
"""
import argparse, datetime, hashlib, shutil, subprocess, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOARDS = {'board-a': 'Board A (x2)', 'board-b': 'Board B (x1)', 'input-board': 'Input board (x3)'}
DOCS = ['docs/lean-build-plan.md', 'docs/lean-build-bom.csv', 'docs/spark-build.md', 'docs/order-checklist.md']

README = """# custom-pdm: lean build package for Spark ({date}, {sha})

One PDM = 2 x board A, 1 x board B, 3 x input board. Hand placement + paste + Spark's reflow oven; no
pick-and-place program. Plan and itemized prices: docs/lean-build-plan.md. Parts list: bom/lean-build-bom.csv.

| Folder | What |
|---|---|
| boards/<board>/ | <board>-gerber.zip (upload to JLCPCB), fab-notes.md (options + order remark), BOM (full, with MPNs and alternates), CPL (part positions), assembly SVG (every refdes) |
| stencil/ | the three top paste layers: ONE frameless 280 x 280 mm, 0.12 mm, electropolished stencil holding all three designs (JLCPCB 'combine designs on one stencil') |
| fusion/ | Autodesk Fusion files per board: .f3z (electronics design: schematic + board), 3D PCB .f3d and .step, EAGLE 9.X .sch / .brd, and the brdinfo.ulp count file |
| docs/ | build guide (spark-build.md: order of work, paste, oven, inspection, press-fit), order checklist, plan |

Build order (docs/spark-build.md): one input board first (practice), profile the oven on a spare bare board B,
then board A, then board B. Press-fit terminals (Wurth 7461084) go in after reflow with the hand press; never solder them.
Nothing in this package is ordered yet.
"""


def git(*a):
    return subprocess.run(['git', '-C', str(ROOT), *a], capture_output=True, text=True, check=True).stdout.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--fusion')
    ap.add_argument('--allow-dirty', action='store_true')
    a = ap.parse_args()
    if git('status', '--porcelain') and not a.allow_dirty:
        sys.exit('working tree not clean: commit first (or --allow-dirty for a trial)')
    sha = git('rev-parse', '--short', 'HEAD')
    date = datetime.date.today().isoformat()
    name = f'custom-pdm-lean-build-package-{date}-{sha}'
    out = Path(a.out).resolve(); stage = out / name
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)
    for b in BOARDS:
        src = ROOT / 'hardware' / 'fab' / b; dst = stage / 'boards' / b; dst.mkdir(parents=True)
        with zipfile.ZipFile(dst / f'{b}-gerber.zip', 'w', zipfile.ZIP_DEFLATED) as z:
            for f in sorted((src / 'gerber').iterdir()):
                z.write(f, f.name)
        for f in sorted(src.iterdir()):
            if f.is_file():
                shutil.copy2(f, dst / f.name)
        sd = stage / 'stencil'; sd.mkdir(exist_ok=True)
        for f in (src / 'gerber').glob('*-F_Paste.gtp'):
            shutil.copy2(f, sd / f'{b}-{f.name}')
    (stage / 'bom').mkdir()
    shutil.copy2(ROOT / 'docs' / 'lean-build-bom.csv', stage / 'bom')
    (stage / 'docs').mkdir()
    for d in DOCS:
        shutil.copy2(ROOT / d, stage / 'docs')
    if a.fusion:
        shutil.copytree(a.fusion, stage / 'fusion')
    (stage / 'README.md').write_text(README.format(date=date, sha=sha), encoding='utf-8')
    (stage / 'build-info.txt').write_text(f'repo custom-pdm\ncommit {git("rev-parse", "HEAD")}\ndate {date}\n'
                                          f'fusion {"included" if a.fusion else "NOT included"}\n', encoding='utf-8')
    sums = []
    for f in sorted(p for p in stage.rglob('*') if p.is_file()):
        sums.append(f'{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.relative_to(stage).as_posix()}')
    (stage / 'SHA256SUMS.txt').write_text('\n'.join(sums) + '\n', encoding='utf-8')
    zp = out / f'{name}.zip'
    with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sorted(p for p in stage.rglob('*') if p.is_file()):
            z.write(f, f'{name}/{f.relative_to(stage).as_posix()}')
    print(zp, f'{zp.stat().st_size / 1e6:.1f} MB', f'{len(sums)} files')


if __name__ == '__main__':
    main()
