# Drawing an enclosure assembly drawing from released files (Linux: cloud session or WSL)

Used for drawings H.02 and D.02 (2026-12-27, cloud session). Heavy draws run in the cloud first, on DansPC only when the cloud cannot, never on the work PC (ADR-2026-12-27-drawing-boards-plain).

- Inputs per drawing (`$IN/<three|one>/F1`): `meta.json`, `BOM-v2c-F1.csv`, `order_check.json`, `xref/Parts/*.stp`, plus `$IN/<three|one>.sha256` over them. They are rebuilt from a released rev with `enclosure/one-board/run_from_release.py`; the filed assembly STEP is read from the models home (`$MODELS`).
- Python: the handbuilt-cad venv (`uv --no-config sync --frozen --no-install-project --project <plugin>`), given as `CAD_PY`. `SR_TOOLS` points at a read-only clone of sr-tools.
- `start-one.sh <three|one> precheck`: step and parts-list checks without drawing (about 3 minutes).
- `start-one.sh <three|one> draw`: the full draw; prints the engine's DRAWING READY / NOT READY lines. Set `DRAWING_REV` in the script for a new issue. About 2.5 hours per drawing in a cloud session from an empty view cache, about 1 hour when the step views are cached. Empty the cache (`$HOME/scratch/encl-bl/<k>/cache`) after a drawing-template change: it does not notice one.
- A NOT READY result is fixed in the scripts under `enclosure/v2c/src`, never with an `accepted` exception and never by changing the build order.
