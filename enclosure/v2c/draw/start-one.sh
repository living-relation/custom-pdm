#!/usr/bin/env bash
# start-one.sh <three|one> <draw|precheck>   run inside WSL. Set these four first (paths of this PC, /mnt/c/... form):
#   WT = checkout of custom-pdm on branch claude/encl-bom-leaders    HB = installed handbuilt-cad plugin folder (has drawing/ and tools/)
#   MODELS = the models home (holds custom-pdm-enclosure-revF)       IN = this handover folder
set -eu; : "${WT:?}" "${HB:?}" "${MODELS:?}" "${IN:?}"
k=$1; what=${2:-draw}; B=$HOME/scratch/encl-bl/$k; P=${CAD_PY:-$HOME/.venvs/handbuilt-cad/bin/python}
export WT HANDBUILT_CAD="$HB" CAD_HOME="$HB" DRAWING_INITIALS=DG PYTHONDONTWRITEBYTECODE=1
echo "template $(grep -m1 -oE '[0-9a-f]{12} [0-9-]+' "$HB/drawing/TEMPLATE-LOG.md")"
grep -q 'af47d9949fcb' "$HB/drawing/TEMPLATE-LOG.md" || { echo "plugin copy too old: needs af47d9949fcb or newer"; exit 9; }
if [ ! -f $B/draw/F1/.copied ]; then
  mkdir -p $B/draw $B/cache $B/logs $B/chk/F1; cp -r "$IN/$k/F1" $B/draw/; ( cd $B/draw/F1; tr -d '\r' < "$IN/$k.sha256" | sha256sum -c --quiet )
  touch $B/draw/F1/order_check.json      # the drawing wants it newer than meta.json; the pair is proven by its hashes
  mkdir -p $B/draw/F1/drawings; touch $B/draw/F1/.copied; fi
D=$B/dsrc; mkdir -p $D/v2c/src $D/one
for f in "$WT"/enclosure/v2c/src/*.py; do tr -d '\r' < "$f" > $D/v2c/src/$(basename "$f"); done; for f in "$WT"/enclosure/one-board/*.py; do tr -d '\r' < "$f" > $D/one/$(basename "$f"); done
export RUN_DIR=$B/draw VIEW_CACHE=$B/cache PYTHONPATH=$D/v2c/src
if [ $k = three ]; then export DRAWING_REV=H.02 ASM_STEP="$MODELS/custom-pdm-enclosure-revF/revH/custom-pdm-enclosure-v2c-F1-assembly.step"; A=$D/v2c/src/asm_drawing_v2c.py
else export DRAWING_REV=D.02 ASM_STEP="$MODELS/custom-pdm-enclosure-one-board-revA/revD/custom-pdm-enclosure-one-board-F1-assembly.step"; A=$D/one/asm_drawing_one.py; fi
test -f "$ASM_STEP"; cd $D/v2c/src
if [ "$what" = precheck ]; then
  for f in $B/draw/F1/*; do [ $(basename $f) = drawings ] || ln -sfn $f $B/chk/F1/$(basename $f); done; unset VIEW_CACHE; export RUN_DIR=$B/chk
  exec $P "$IN/scripts/precheck.py" $A F1; fi
set +e; $P -u $A F1 > $B/logs/draw.log 2>&1; echo "rc=$?"; grep -aE 'WARNING|NOTE|DRAWING|  - |Error|assert|fitted parts' $B/logs/draw.log | cut -c1-600 | tail -60
