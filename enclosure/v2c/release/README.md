# enclosure v2c release records (F1)

> **DO NOT BUILD rev F and its drawings F.01 to F.05 (found 2026-12-24).** The lid cannot be fitted: four screw posts inside the lid's back wall hit the edge of the ground copper bar (CPDM-ENC-105) by 2.0 mm on the way down (measured on the rev F model; lid, bar and posts are the same shapes as in the one-board enclosure rev A). Rev G will fix it.

The releases themselves (STEPs, drawings, checks) are in the OneDrive models folder `custom-pdm-enclosure-rev<current>\rev<letter>\` (now `custom-pdm-enclosure-revF`, holding revF with its clerical revF.01-revF.05 and the previous revE) (see `docs/enclosure-v2c.md`). Kept here, and locked in `VERIFIED.lock`:

| Rev | Date | Manifest copy (sha256 of every released file) | BOM generated from the assembly placements (`build_v2c.py`) |
|---|---|---|---|
| B | 2026-11-20 | `MANIFEST-revB.sha256` | `BOM-v2c-F1.csv` |
| C | 2026-11-20 | `MANIFEST-revC.sha256` | `BOM-v2c-F1-revC.csv` (maker CAD for the Sunon fan, Phoenix 3240083 lug, LTW UC-00PMFY-SC7001 bulkhead; 125 components) |
| D | 2026-11-21 | `MANIFEST-revD.sha256` | `BOM-v2c-F1-revD.csv` (separate feet, gap pads, heat-sink subassembly CPDM-ENC-120-F1, CnLinko USB-C, set-screw studs, screw-on tie mounts, fan-lead cord grip 8183K5; 51 part numbers, 155 components) |
| E | 2026-11-21 | `MANIFEST-revE.sha256` | `BOM-v2c-F1-revE.csv` (real round wires: harness subassembly CPDM-HAR-200) |
| F | 2026-11-22 | `MANIFEST-revF.sha256` | `BOM-v2c-F1-revF.csv` (hub under X2 on M2.5 screws, wire-end parts, loom re-laid; 56 part numbers, 175 components) |
| F.01 | 2026-11-30 | `MANIFEST-revF.01.sha256` | clerical, drawing only (folder `revF.01`): BOM no longer over the title block (items 45-56 on new BOM sheet 4), step subtitles wrapped; model = revF (rebuilt, geometry identical) |
| F.02 | 2026-11-30 | `MANIFEST-revF.02.sha256` | clerical, drawing only (folder `revF.02`, supersedes F.01): BOM continuation right after sheet 1 (sheet 2: items 45-56), install steps on sheets 3-4, every sheet number in the notes resolved from an anchor; model = revF (rebuilt, 57 part STEPs geometry identical, BOM identical) |
| F.03 | 2026-12-18 | `MANIFEST-revF.03.sha256` | clerical, drawing only (folder `revF.03`, supersedes F.02; not in `VERIFIED.lock`, unlocked per Dan E3 b): rev-log dates from the release record `CPDM-ENC-100-F1.RELEASES.json` (A 13/11/26, B 20/11/26, C 20/11/26, D 21/11/26, E 21/11/26, F 22/11/26), revision triangles B to F, SOURCE box = assembly STEP name; model = revF (rebuilt, 57 part STEPs geometry identical, BOM identical) |
| F.04 | 2026-12-21 | `MANIFEST-revF.04.sha256` | clerical, drawing only (folder `revF.04`, supersedes F.03; not in `VERIFIED.lock`, unlocked per Dan E3 b): units mm from the model (Dan 2026-12-21 "Same units as the model"; ISO 2768-m block), install steps split into 12 part groups in assembly order (leader crossings 0), current handbuilt-cad template (MFR P/N column, continuation strip on sheets 2-5); 5 sheets; model = revF (rebuilt, 57 part STEPs geometry identical, BOM identical) |
| F.05 | 2026-12-21 | `MANIFEST-revF.05.sha256` | clerical, drawing only (folder `revF.05`, supersedes F.04; not in `VERIFIED.lock`, unlocked per Dan E3 b): front / top / right size views moved from sheet 1 to the BOM sheet 2 at 1:4 (was 1:10; Dan 2026-12-21), title-block company box blank (Dan K2 a, 2026-12-22); 5 sheets; model = revF (rebuilt, 57 part STEPs geometry identical, BOM identical) |

All are generated outputs: change `enclosure/v2c/src/build_v2c.py`, rebuild, re-release as a new rev letter with new file names; never edit or overwrite these.
