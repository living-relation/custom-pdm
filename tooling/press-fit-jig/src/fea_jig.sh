#!/usr/bin/env bash
# Quick FEA (handbuilt-cad tools/quick_fea.py, Gmsh + CalculiX) of the parts in the press load path at F_DESIGN = 2500 N.
# Support block CPDM-JIG-106 (6061-T6): bottom fixed (stands on the base plate), 2500 N down on (a) the whole top,
#   (b) only the pin field (+0.5 mm patch: the board carries the load next to the pins, worst case).
# Cap CPDM-JIG-103 (6061-T6): pocket floor annulus fixed (sits on the terminal top), 2500 N down on the top annulus.
# 6061-T6: E 68900 MPa, yield 276 MPa (Aerospace Specification Metals data sheet "Aluminum 6061-T6; 6061-T651"); nu 0.33.
# The printed nest carries no press load (the blocks stand on the base through its pockets). The earlier printed-boss
# variant (PETG, E 1700, yield 39, Prusament PETG V0 TDS v1.0) gave SF 1.30 peak / 1.86 at 99.9 % (run r1): rejected.
set -euo pipefail
QF="$CAD_HOME/tools/quick_fea.py"; PY="$SIM_VENV/bin/python"; R="$RUN_DIR"; O="$R/fea"; mkdir -p "$O"
AL="--E 68900 --nu 0.33 --yield 276"
for sz in 1.0 0.7; do      # 0.5 runs over 6 min a case on DansPC; 1.0 -> 0.7 is the mesh check
  $PY "$QF" "$R/fea_block.step" --fix z:min --load z:16 --force 0,0,-2500 $AL --size $sz --out "$O/block_top_s$sz"
  $PY "$QF" "$R/fea_block_pinfield.step" --fix z:min --load z:16.5 --force 0,0,-2500 $AL --size $sz --out "$O/block_pinfield_s$sz"
done
for sz in 0.8 0.5; do
  $PY "$QF" "$R/fea_cap.step" --fix z:5 --load z:max --force 0,0,-2500 $AL --size $sz --out "$O/cap_s$sz"
done
$PY - "$O" <<'EOF'
import json, sys, glob, os
rows = {os.path.basename(os.path.dirname(f)): json.load(open(f)) for f in sorted(glob.glob(sys.argv[1] + "/*/summary.json"))}
json.dump(rows, open(sys.argv[1] + "/fea_summary.json", "w"), indent=1)
for k, v in rows.items():
    print(f"{k:24s} nodes {v['nodes']:7d} load_nodes {v['load_nodes']:5d} peak {v['peak_von_mises_MPa']:7.2f} p99.9 {v['von_mises_99_9pct_MPa']:7.2f} SF {v['safety_factor']:.2f} / {v['safety_factor_99_9pct']:.2f} dmax {v['max_displacement_mm']:.4f}")
EOF
