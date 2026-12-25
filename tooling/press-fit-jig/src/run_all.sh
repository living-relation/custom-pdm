#!/usr/bin/env bash
# Build, check, FEA and draw the press-fit hand press CPDM-JIG-100 (WSL, handbuilt-cad env).
# Usage: bash run_all.sh [build|check|cnc|fea|draw|all] ; RUN_DIR defaults to ~/cad-parts/press-jig_1130/runs/<stamp>
# Board STEPs for the check: powershell -File enclosure\v2c\src\export_boards.ps1 -Out <folder>; BOARD_STEPS=<that folder in WSL>.
# Also set: SR_TOOLS=<sr-tools checkout> (fastener numbers and sizes); DRAWING_INITIALS=<initials of who asked for the change> (draw).
set -euo pipefail
HERE="${HERE:-$(cd "$(dirname "$0")" && pwd)}"
JOB=press-jig_1130
export RUN_DIR="${RUN_DIR:-$HBCAD_PARTS_HOME/$JOB/runs/$(date +%Y%m%d-%H%M)}"
export BOARD_STEPS="${BOARD_STEPS:-}"   # check and draw steps: folder from enclosure/v2c/src/export_boards.ps1 -Out (board-A.step, board-B.step)
mkdir -p "$RUN_DIR"
what="${1:-all}"
cd "$HERE"
if [[ $what == build || $what == all ]]; then $CAD_PY build_jig.py; fi
if [[ $what == check || $what == all ]]; then $CAD_PY check_jig.py; fi
if [[ $what == cnc || $what == all ]]; then tr -d '\r' < cnc_jig.sh | bash; fi
if [[ $what == fea || $what == all ]]; then tr -d '\r' < fea_jig.sh | bash; fi
if [[ $what == draw || $what == all ]]; then $CAD_PY draw_jig.py; $CAD_PY draw_parts.py; fi
echo "RUN_DIR=$RUN_DIR"
