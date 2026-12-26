#!/usr/bin/env bash
# Build the one-board enclosure copy and run every v2c check on it (WSL, DansPC or any PC with the handbuilt-cad venv).
# Own scratch + RUN_DIR (~/scratch/encl-one), so the released v2c runs and logs are never touched.
# Before: board-ONE.step in <repo root>/.claude/cache/enclosure/boards (export_one_board.ps1) beside the v2c board STEPs,
# and the vendor CAD in <repo root>/.claude/cache/enclosure/vendor (enclosure/v2c/vendor/README.md).
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
V2C="$(cd "$HERE/../v2c/src" && pwd)"
WT="$(cd "$HERE/../.." && pwd)"
case "$WT" in */.claude/worktrees/*) ROOT="${WT%%/.claude/worktrees/*}";; *) ROOT="$WT";; esac
export SCR="${SCR:-$HOME/scratch/encl-one}" WT
export RUN_DIR="$SCR/runs" BOARDS="${BOARDS:-$ROOT/.claude/cache/enclosure/boards}" VENDOR="${VENDOR:-$ROOT/.claude/cache/enclosure/vendor}"
export HANDBUILT_CAD="${HANDBUILT_CAD:-${CAD_HOME:-$HOME/projects/handbuilt-cad}}"
export CAD_PY="${CAD_PY:-$HOME/.venvs/handbuilt-cad/bin/python}" CAD_HOME="${CAD_HOME:-$HOME/projects/handbuilt-cad}" RENDER_DIR="$SCR/renders"
L="$SCR/logs"; mkdir -p "$L" "$RUN_DIR"
# 1) build: the released build_v2c.py, boards swapped (build_one.py); CR-stripped copy of the v2c src like run.sh
mkdir -p "$SCR/src"; for f in "$V2C"/*.py "$V2C"/*.csv "$V2C"/*.json; do tr -d '\r' < "$f" > "$SCR/src/$(basename "$f")"; done
mkdir -p "$SCR/v2c"; rm -rf "$SCR/v2c/src"; ln -s "$SCR/src" "$SCR/v2c/src"; mkdir -p "$SCR/one"; for f in "$HERE"/*.py; do tr -d '\r' < "$f" > "$SCR/one/$(basename "$f")"; done
( cd "$SCR/src" && PYTHONPATH="$SCR/src" "$CAD_PY" "$SCR/one/build_one.py" F1 ) > "$L/build_one_F1.log" 2>&1; echo "rc=$?" >> "$L/build_one_F1.log"
grep -a '^done\|rc=' "$L/build_one_F1.log"; grep -q '^rc=0' "$L/build_one_F1.log" || { tail -30 "$L/build_one_F1.log"; exit 1; }
# 2) every check of build_check_all.sh, unchanged scripts, on this RUN_DIR
R() { SCR="$SCR" bash "$V2C/run.sh" "$@" > /dev/null; }
NPROC="${NPROC:-12}" R clearance_v2c.py F1; R show_check.py F1; R lugcheck_v2c.py F1; R bomcheck_v2c.py F1; R access_v2c.py F1
NPROC="${NPROC:-12}" R wirecheck_v2c.py F1; R mass_v2c.py F1
tr -d '\r' < "$V2C/cnc_v2c.sh" > /tmp/cnc_one.sh && RUN_DIR="$RUN_DIR" bash /tmp/cnc_one.sh F1 > "$L/cnc_F1.log" 2>&1
echo "== one-board F1"; grep -v ' 0.0 mm3' "$L/show_check_F1.log" | head -60
grep -E 'head rule|lug_' "$L/lugcheck_v2c_F1.log"; tail -3 "$L/bomcheck_v2c_F1.log"; tail -2 "$L/access_v2c_F1.log"; tail -3 "$L/wirecheck_v2c_F1.log" | cut -c1-400; grep 'rc=' "$L/cnc_F1.log"
# 3) nothing but the boards differs from the 3-board enclosure: BASE = a finished 3-board run folder of the same source (<RUN_DIR>/F1)
if [ -n "${BASE:-}" ]; then "$CAD_PY" "$SCR/one/compare_outside.py" "$BASE" "$RUN_DIR/F1" > "$L/compare_outside_F1.log" 2>&1; echo "rc=$?" >> "$L/compare_outside_F1.log"; grep -a 'compared\|largest\|FAIL\|fails\|rc=' "$L/compare_outside_F1.log"; fi
# 3b) the standoffs with a built-in stud (Dan N3 b): hex at any turn, thread in the post, overlaps, driver room
"$CAD_PY" "$SCR/src/standoff_check_v2c.py" "$RUN_DIR/F1" > "$L/standoff_check_F1.log" 2>&1; echo "rc=$?" >> "$L/standoff_check_F1.log"; grep -a 'FAIL\|fails\|Error\|rc=' "$L/standoff_check_F1.log"
# 3b2) every screw, stud, standoff and insert has a thread to go into and a seat to stand on; every hole is whole, with wall round it
( cd "$SCR/src" && PYTHONPATH="$SCR/src" "$CAD_PY" fastener_check_v2c.py F1 "$RUN_DIR" ) > "$L/fastener_check_F1.log" 2>&1; echo "rc=$?" >> "$L/fastener_check_F1.log"; grep -a '^FAIL\|^KNOWN\|^fasteners\|Error\|rc=' "$L/fastener_check_F1.log"
# 3c) the build order (storyboard_v2c.py): every part goes in along its path, every screw can be reached. The drawing refuses a run that has not passed.
( cd "$SCR/src" && PYTHONPATH="$SCR/src" "$CAD_PY" order_check_v2c.py F1 "$RUN_DIR" ) > "$L/order_check_F1.log" 2>&1; echo "rc=$?" >> "$L/order_check_F1.log"; grep -a '^HIT\|^TOOL\|^assembly order\|Error\|rc=' "$L/order_check_F1.log"
"$CAD_PY" "$SCR/src/bar_drop_v2c.py" "$RUN_DIR/F1/xref/Parts" > "$L/bar_drop_F1.log" 2>&1; grep -a 'drop' "$L/bar_drop_F1.log"
# 4) the assembly drawing package (enclosure/one-board/asm_drawing_one.py)
( cd "$SCR/src" && PYTHONPATH="$SCR/src" "$CAD_PY" "$SCR/one/asm_drawing_one.py" F1 ) > "$L/asm_drawing_one_F1.log" 2>&1; echo "asm_drawing rc=$?"
echo ALLDONE
