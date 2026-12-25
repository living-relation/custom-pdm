"""Build the press-fit hand press CPDM-JIG-100 (build123d): every made part as its own STEP, the release assembly STEP
(handbuilt-cad tools/step_release.py, AP242 external references to Parts/), BOM CSV, meta.json and FEA crops.
Usage (WSL):  RUN_DIR=<run> $CAD_PY build_jig.py
Screw, nuts and washers: number, description and body sizes come from SR Fasteners' own code (sr_row below, as
enclosure/v2c/src/sr_fasteners.py does), never typed. Their bodies go to <RUN>/hardware for the drawing and the fit check; the
release STEP keeps the made and bought parts only until SR Fasteners inserts the real ones in Fusion (handbuilt-cad rule 22).
Rods and dowels are not in SR Fasteners: modelled from their standards (MADE-WITH.md)."""
import os, sys, json, csv, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
HB = os.environ.get("HANDBUILT_CAD", os.path.expanduser("~/projects/handbuilt-cad"))
for d in ("tools", "tools/checks"): sys.path.insert(0, os.path.join(HB, d))
from build123d import Box, Cylinder, Cone, Location, Compound, Align, RegularPolygon, extrude, export_step, import_step
import jig_params as P

RUN = os.environ["RUN_DIR"]; PD = os.path.join(RUN, "Parts"); os.makedirs(PD, exist_ok=True)
REPO = os.environ.get("REPO", os.path.abspath(os.path.join(HERE, "..", "..", "..")))
TERM_STEP = os.path.join(REPO, "hardware", "board-b-max", "Models", "7461084_Download_STP_7461084_rev1.stp")
MIN = (Align.MIN, Align.MIN, Align.MIN); CXY = (Align.CENTER, Align.CENTER, Align.MIN)


def inter(a, b):
    r = a.intersect(b)
    if hasattr(r, "moved"):
        return r
    r = list(r)
    return r[0] if len(r) == 1 else Compound(r)


def box(x0, x1, y0, y1, z0, z1):
    return Box(x1 - x0, y1 - y0, z1 - z0, align=MIN).moved(Location((x0, y0, z0)))


def cyl(x, y, d, z0, z1):
    return Cylinder(d / 2, z1 - z0, align=CXY).moved(Location((x, y, z0)))


# ---------- nest (printed, nest frame) ----------
def nest(load_patch=None):
    p0, p1 = P.NEST_P; q0, q1 = P.NEST_Q
    s = box(p0, p1, q0, q1, 0, P.SLAB)
    s = s + box(p0, -P.EDGE_CL, q0, q1, 0, P.ZS + P.WALL_UP)                 # left edge stop (KiCad x min)
    s = s + box(p0, p1, P.EDGE_CL, q1, 0, P.ZS + P.WALL_UP)                  # top edge stop (KiCad y min)
    for u, v in P.PADS:
        s = s + cyl(u, -v, P.PAD_D, 0, P.ZS)
    for t in P.TERM:
        pt, qt = P.term_pq(t); h = P.BOSS_HALF
        s = s - box(pt - h, pt + h, qt - h, qt + h, -1, P.ZS + P.WALL_UP + 1)     # through pocket for the support block
        for d, (X, Y) in P.DOWEL:
            s = s - cyl(pt + X, qt + Y, d + P.DOWEL_HOLE_CL, -1, P.DOWEL_DEPTH)
    return s


def block():   # aluminium support block (support matrix), local: centre of the pin field, z = 0 on the base
    h = P.BOSS_HALF
    s = box(-h, h, -h, h, 0, P.ZS)
    for du in P.PIN_DU:
        for dv in P.PIN_DV:
            s = s - cyl(du, dv, P.SUPPORT_HOLE, P.ZS - P.HOLE_DEPTH, P.ZS + 1)
    return s


def base():
    (x0, x1), (y0, y1) = P.BASE_X, P.BASE_Y
    s = box(x0, x1, y0, y1, -P.BASE_T, 0)
    for x in P.ROD_X: s = s - cyl(x, 0, P.ROD_TAP, -P.BASE_T - 1, 1)
    for d, (X, Y) in P.DOWEL: s = s - cyl(X, Y, d, -P.DOWEL_BASE_DEPTH, 1)
    return s


def crosshead():
    x0, x1 = P.BASE_X; z0 = P.CROSS_Z0; z1 = z0 + P.CROSS_H; w = P.CROSS_W / 2
    s = box(x0, x1, -w, w, z0, z1)
    for x in P.ROD_X: s = s - cyl(x, 0, P.ROD_CLEAR, z0 - 1, z1 + 1)
    return s - cyl(0, 0, P.SCREW_TAP, z0 - 1, z1 + 1)


def cap():   # local z = 0 at the cap bottom
    s = cyl(0, 0, P.CAP_D, 0, P.CAP_H)
    s = s - cyl(0, 0, P.CAP_POCKET_D, -1, P.CAP_POCKET_H)
    s = s - cyl(0, 0, P.CAP_RELIEF_D, P.CAP_POCKET_H - 0.5, P.CAP_POCKET_H + P.CAP_RELIEF_H)
    r = P.CSK_D / 2
    return s - Cone(0, r + 1, r + 1, align=CXY).moved(Location((0, 0, P.CAP_H - r)))


def gauge():
    return cyl(0, 0, P.GAUGE_D, 0, P.GAUGE_H)


def ball():   # sphere dia 10 revolved from two quarter arcs, so it carries an equator edge (drawing balloon anchor)
    from build123d import BuildPart, BuildSketch, BuildLine, CenterArc, Line, make_face, revolve, Plane, Axis
    r = P.BALL_D / 2
    with BuildPart() as b:
        with BuildSketch(Plane.XZ):
            with BuildLine():
                a1 = CenterArc((0, 0), r, -90, 90)
                a2 = CenterArc((0, 0), r, 0, 90)
                Line(a2 @ 1, a1 @ 0)
            make_face()
        revolve(axis=Axis.Z)
    return b.part.solids()[0]


# placements (jig frame) -------------------------------------------------------------
Z_CAP = P.z_term_top() - P.CAP_POCKET_H
R = P.BALL_D / 2; RC = R * math.sin(math.radians(45)); DROP = P.CSK_D / 2 - RC
Z_BALL = Z_CAP + P.CAP_H - DROP + RC
Z_SCREW_END = Z_BALL + RC - DROP         # screw end face at the stop (90 deg seat dia 9 in the screw end)


def rod():
    return cyl(0, 0, P.ROD_D, 0, P.ROD_L)


def dowel(d):
    return cyl(0, 0, d, 0, P.DOWEL_L)


def dowel_loc(k):
    return Location((*P.DOWEL[k][1], P.DOWEL_UP - P.DOWEL_L))


def nest_loc(t):
    pt, qt = P.term_pq(t); return Location((-pt, -qt, 0))


PARTS = [  # pn, name, material, process, mass density g/cm3, shape fn, placements
    dict(pn="CPDM-JIG-101", name="Base plate", mat="6061-T6 aluminium plate 3/4 in", proc="machined", rho=2.70, fn=base, locs=[Location((0, 0, 0))]),
    dict(pn="CPDM-JIG-102", name="Crosshead (M16 tapped)", mat="1018 steel flat bar 1 x 2 in", proc="machined", rho=7.87, fn=crosshead, locs=[Location((0, 0, 0))]),
    dict(pn="CPDM-JIG-103", name="Press cap (stamp)", mat="6061-T6 aluminium rod 3/4 in", proc="machined (lathe)", rho=2.70, fn=cap, locs=[Location((0, 0, Z_CAP))]),
    dict(pn="CPDM-JIG-104", name="Stop setting gauge 15.3", mat="6061-T6 aluminium rod 3/4 in", proc="machined (lathe)", rho=2.70, fn=gauge, locs=[Location((P.GAUGE_PARK[0], P.GAUGE_PARK[1], 0))]),
    dict(pn="CPDM-JIG-105", name="Nest / support plate A + B", mat="PETG (4 walls, 30 % infill)", proc="3D printed (FDM)", rho=1.27, fn=nest, locs=[nest_loc("J1")]),
    dict(pn="CPDM-JIG-106", name="Support block (support matrix, 8 holes 1.75)", mat="6061-T6 aluminium bar 3/4 in sq.", proc="machined", rho=2.70, fn=block,
         locs=[Location((0, 0, 0)), Location((P.term_pq("J2")[0] - P.term_pq("J1")[0], P.term_pq("J2")[1] - P.term_pq("J1")[1], 0))]),
    dict(pn="DIN976-1-M12x145-A2", name="Threaded rod M12 x 1.75 x 145 (tie rod)", mat="stainless steel A2 (18-8)", proc="bought, cut to length", rho=7.93, fn=rod,
         locs=[Location((x, 0, -P.BASE_T)) for x in P.ROD_X], note="screwed through the base taps; anti-seize on the threads"),
    dict(pn="ISO8734-6x16-A", name="Dowel pin dia 6 m6 x 16", mat="steel, hardened", proc="bought", rho=7.85, fn=lambda: dowel(6.0), locs=[dowel_loc(0)], note="pressed into the base, 5.5 mm proud"),
    dict(pn="ISO8734-8x16-A", name="Dowel pin dia 8 m6 x 16", mat="steel, hardened", proc="bought", rho=7.85, fn=lambda: dowel(8.0), locs=[dowel_loc(1)], note="pressed into the base, 5.5 mm proud"),
    dict(pn="ISO3290-G25-D10", name="Steel ball dia 10, 52100 / 100Cr6, G25", mat="52100 steel, 60 HRC", proc="bought", rho=7.81, fn=ball, locs=[Location((0, 0, Z_BALL))]),
]


# ---------- screw, nuts, washers (SR Fasteners numbers and sizes; 18-8 stainless, Dan 2026-12-23) ----------
def sr_row(fam, size, L=None):
    """SR Fasteners' own BOM fields and catalog sizes (mm) for one fastener, 18-8 stainless."""
    sys.path.insert(0, os.path.join(REPO, "enclosure", "v2c", "src"))
    import sr_fasteners as SR
    f = SR.fc.family(SR.CAT, fam); row = SR.fc.size_row(f, size)
    if L is not None and SR.fc.length_key(row, L) is None: raise ValueError(f"SR Fasteners {fam} {size} has no {L:g} mm length")
    return SR.fc.bom_fields(SR.CAT, f, row, L, "SS"), dict(row["dims"], d=row["d"])


def hexagon(s, h):
    return extrude(RegularPolygon(s / math.sqrt(3), 6), h)


def screw_body(g, L):          # local: z = 0 at the ball end, head on top; 90 deg seat for the ball turned in the end face
    r = P.CSK_D / 2
    return cyl(0, 0, g["d"], 0, L) + hexagon(g["s"], g["k"]).moved(Location((0, 0, L))) - Cone(r + 1, 0, r + 1, align=CXY).moved(Location((0, 0, -1)))


def fasteners():
    """[dict(pn, name, mat, note, shape, locs)]: every screw, nut and washer at the stop position (jig frame)."""
    zt = P.CROSS_Z0 + P.CROSS_H; out = []
    b, g = sr_row("HHB-M", "M16", P.SCREW_L)
    out.append(dict(b=b, shape=screw_body(g, P.SCREW_L), locs=[Location((0, 0, Z_SCREW_END))], note="press screw; lathe: 90 deg seat dia 9 in the end face for the ball; grease"))
    b, g = sr_row("NHX-M", "M16")
    out.append(dict(b=b, shape=hexagon(g["s"], g["m"]) - cyl(0, 0, g["d"], -1, g["m"] + 1), locs=[Location((0, 0, zt + k * g["m"])) for k in (0, 1)], note="stop nut + jam nut on the press screw"))
    bw, w = sr_row("WGP-M", "M12"); bn, n = sr_row("NHX-M", "M12"); t, m = w["t"], n["m"]
    zn = (0.0, P.CROSS_Z0 - t - m, zt + t)
    out.append(dict(b=bn, shape=hexagon(n["s"], m) - cyl(0, 0, n["d"], -1, m + 1), locs=[Location((x, 0, z)) for x in P.ROD_X for z in zn], note="1 jam nut on the base + 2 at the crosshead per rod; anti-seize"))
    out.append(dict(b=bw, shape=cyl(0, 0, w["d2"], 0, t) - cyl(0, 0, w["d1"], -1, t + 1), locs=[Location((x, 0, z)) for x in P.ROD_X for z in (P.CROSS_Z0 - t, zt)], note="both sides of the crosshead"))
    return [dict(pn=o["b"]["part_number"], name=o["b"]["description"], mat=o["b"]["finish"], note=o["note"], shape=o["shape"], locs=o["locs"]) for o in out]


def write_bom(rows_extra):
    path = os.path.join(RUN, "BOM-CPDM-JIG-100.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["item", "part_number", "name", "qty", "material", "process", "mass_g", "note"])
        n = 0
        for p in PARTS:
            n += 1; w.writerow([n, p["pn"], p["name"], len(p["locs"]), p["mat"], p["proc"], p.get("mass_g", ""), p.get("note", "")])
        for f_ in rows_extra:
            n += 1; w.writerow([n, f_["pn"], f_["name"], len(f_["locs"]), f_["mat"], "bought (SR Fasteners)", "", f_["note"]])
    return path


def main():
    from pathlib import Path
    meta = {"assembly": "CPDM-JIG-100", "parts": {}, "z": dict(cap=Z_CAP, ball=Z_BALL, screw_end=Z_SCREW_END, term_top=P.z_term_top())}
    local = []
    for p in PARTS:
        sh = p["fn"]()
        sols = sh.solids(); assert len(sols) == 1, (p["pn"], len(sols))
        assert sh.is_valid, p["pn"]
        p["mass_g"] = round(sh.volume / 1000 * p["rho"], 1)
        bb = sh.bounding_box()
        meta["parts"][p["pn"]] = dict(name=p["name"], mat=p["mat"], proc=p["proc"], mass_g=p["mass_g"], volume=sh.volume,
                                      bbox_local=[list(bb.min), list(bb.max)], locs=[list(l.position) for l in p["locs"]])
        local.append((p["pn"], sh, p["locs"]))
    fast = fasteners(); hd = os.path.join(RUN, "hardware"); os.makedirs(hd, exist_ok=True)
    meta["fasteners"] = {}
    for k, f_ in enumerate(fast):
        assert len(f_["shape"].solids()) == 1 and f_["shape"].is_valid, f_["pn"]
        fn = f"hw{k + 1}.stp"; export_step(f_["shape"], os.path.join(hd, fn))
        meta["fasteners"][f_["pn"]] = dict(file=fn, name=f_["name"], locs=[list(l.position) for l in f_["locs"]])
    bom = write_bom(fast)
    json.dump(meta, open(os.path.join(RUN, "meta.json"), "w"), indent=1)
    asm_path = Path(RUN) / "CPDM-JIG-100.step"
    written = write_release(asm_path, local)
    print("release", asm_path, len(written), "part files")
    # FEA inputs (fea_jig.sh): the support block (load on the top around the pins, base below) and the cap
    blk = block()
    export_step(blk, os.path.join(RUN, "fea_block.step"))
    patch = blk + box(-6.3, 6.3, -6.3, 6.3, P.ZS, P.ZS + 0.5)          # pin-field load patch (worst case)
    for du in P.PIN_DU:
        for dv in P.PIN_DV:
            patch = patch - cyl(du, dv, P.SUPPORT_HOLE, P.ZS - P.HOLE_DEPTH, P.ZS + 1)
    export_step(patch, os.path.join(RUN, "fea_block_pinfield.step"))
    export_step(cap(), os.path.join(RUN, "fea_cap.step"))
    print(json.dumps({k: v["mass_g"] for k, v in meta["parts"].items()}), json.dumps(meta["z"]))
    print("bom", bom)


def write_release(root, parts):
    """handbuilt-cad tools/step_release.py write_assembly, with instances: each part is written ONCE in its own frame
    (Parts/<pn>.stp, AP242) and placed by component locations (qty > 1 = several components of one part)."""
    from step_release import use_ap242, write_shape, StepReleaseError
    from OCP.XCAFApp import XCAFApp_Application
    from OCP.TDocStd import TDocStd_Document
    from OCP.TCollection import TCollection_ExtendedString
    from OCP.XCAFDoc import XCAFDoc_DocumentTool
    from OCP.TDataStd import TDataStd_Name
    from OCP.STEPCAFControl import STEPCAFControl_Writer
    from OCP.STEPControl import STEPControl_AsIs
    from OCP.IFSelect import IFSelect_RetDone
    (root.parent / "Parts").mkdir(parents=True, exist_ok=True); use_ap242()
    app = XCAFApp_Application.GetApplication_s()
    doc = TDocStd_Document(TCollection_ExtendedString("MDTV-XCAF")); doc, = app.NewDocument(TCollection_ExtendedString("MDTV-XCAF"), doc)
    tool = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    assembly = tool.NewShape(); TDataStd_Name.Set_s(assembly, TCollection_ExtendedString(root.stem))
    for stem, shape, locs in parts:
        lab = tool.AddShape(shape.wrapped, False); TDataStd_Name.Set_s(lab, TCollection_ExtendedString(stem))
        for l in locs:
            tool.AddComponent(assembly, lab, l.wrapped)
    tool.UpdateAssemblies()
    w = STEPCAFControl_Writer()
    if not w.Transfer(doc, STEPControl_AsIs, "Parts/"): raise StepReleaseError("assembly transfer failed")
    if w.Write(str(root)) != IFSelect_RetDone: raise StepReleaseError(f"cannot write {root}")
    out = []
    for stem, shape, _ in parts:
        pth = root.parent / "Parts" / f"{stem}.stp"
        if not pth.is_file(): raise StepReleaseError(f"writer did not emit {pth}")
        write_shape(shape, pth); out.append(pth)
    return out


if __name__ == "__main__":
    main()
