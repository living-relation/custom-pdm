#!/usr/bin/env bash
# cnc-part-check for CPDM-JIG-100: STEP round-trip of every part file (solids, validity, volume vs meta.json within 0.1 %),
# then handbuilt-cad tools/cnc_check.py on the machined parts (metal wall floor 0.762 mm) and the printed nest
# (--process printed: no saved minimum wall yet, so printed walls are listed, not judged).
set -euo pipefail
R="$RUN_DIR"; O="$R/cnc"; mkdir -p "$O"
$CAD_PY - "$R" <<'EOF'
import json, sys, os
from build123d import import_step
R = sys.argv[1]; meta = json.load(open(os.path.join(R, "meta.json"))); out = {}
for pn, m in meta["parts"].items():
    s = import_step(os.path.join(R, "Parts", pn + ".stp")); so = s.solids()
    v = sum(x.volume for x in so); d = abs(v - m["volume"]) / m["volume"] * 100
    out[pn] = dict(solids=len(so), valid=all(x.is_valid for x in so), vol=round(v, 2), diff_pct=round(d, 4), ok=len(so) == 1 and d < 0.1)
a = import_step(os.path.join(R, "CPDM-JIG-100.step"))
out["assembly"] = dict(solids=len(a.solids()))
json.dump(out, open(os.path.join(R, "cnc", "roundtrip.json"), "w"), indent=1); print(json.dumps(out))
EOF
for pn in CPDM-JIG-101 CPDM-JIG-102 CPDM-JIG-103 CPDM-JIG-104 CPDM-JIG-106; do
  $CAD_PY "$CAD_HOME/tools/cnc_check.py" "$R/Parts/$pn.stp" --out "$O/$pn" > /dev/null || true
  grep -E "^(1|2|4)\.|^Result" "$O/$pn.txt" | sed "s/^/$pn: /"
done
$CAD_PY "$CAD_HOME/tools/cnc_check.py" "$R/Parts/CPDM-JIG-105.stp" --process printed --out "$O/CPDM-JIG-105" > /dev/null || true
grep -E "^(4)\.|^Result" "$O/CPDM-JIG-105.txt" | sed "s/^/CPDM-JIG-105: /"
