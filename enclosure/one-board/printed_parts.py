"""One-page printed parts list of the one-board enclosure (handbuilt-cad DRAWING-RULES 41): every 3D-printed part with a thumbnail,
part number, name, quantity and material, read from the run's own BOM and part STEPs. A supporting list, not an engineering drawing.

usage (WSL, after run_one.sh, same environment): $CAD_PY printed_parts.py <run>/F1   -> <run>/F1/drawings/CPDM-ENC-200-F1-printed-parts.pdf
"""
import csv
import glob
import json
import os
import sys

sys.path.insert(0, os.path.join(os.environ["HANDBUILT_CAD"], "tools", "render"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import smooth_render

RUN = sys.argv[1]
APN = json.load(open(os.path.join(RUN, "meta.json")))["assembly"]["name"]
rows = [r for r in csv.DictReader(open(glob.glob(os.path.join(RUN, "BOM-*.csv"))[0], encoding="utf-8"))
        if r["kind"] == "made" and "MJF" in r["material"]]
assert rows, "no printed part in the BOM"
OUT = os.path.join(RUN, "drawings", f"{APN}-printed-parts")
fig = plt.figure(figsize=(17, 11))
fig.text(0.04, 0.945, f"PRINTED PARTS LIST - {APN}", fontsize=22, weight="bold")
fig.text(0.04, 0.915, f"{len(rows)} printed parts. Sizes in mm. The STEP files govern.", fontsize=12)
h = 0.84 / len(rows)
for i, r in enumerate(rows):
    y = 0.88 - (i + 1) * h
    png = f"{OUT}-{r['part_number']}.png"
    smooth_render.render(os.path.join(RUN, "xref", "Parts", r["part_number"] + ".stp"), png, edges=True)
    ax = fig.add_axes([0.04, y + 0.01, 0.42, h - 0.02])
    ax.imshow(plt.imread(png))
    ax.axis("off")
    os.remove(png)
    for k, (a, b) in enumerate((("PART NUMBER", r["part_number"]), ("NAME", r["name"]), ("QTY", r["qty"]), ("MATERIAL", r["material"]))):
        fig.text(0.52, y + h * 0.72 - k * 0.055, a, fontsize=11, color="0.35")
        fig.text(0.64, y + h * 0.72 - k * 0.055, b, fontsize=17)
    fig.add_artist(plt.Line2D([0.04, 0.96], [y, y], color="0.6", lw=0.8))
fig.savefig(OUT + ".pdf")
fig.savefig(OUT + ".png", dpi=100)
print("printed parts:", [(r["part_number"], r["name"], r["qty"], r["material"]) for r in rows])
