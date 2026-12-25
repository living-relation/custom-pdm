"""Fusion side of the v2c release (Dan 2026-11-16: one Fusion design per part, inserted into the assembly as external (linked)
components; every component carries its part number + description). Dan 2026-11-20: ONE source of truth: one parts folder
("Parts"), one heat-sink subassembly design (in Parts), one top assembly design; a new release updates them as new VERSIONS of
the same designs (no per-rev folders, copies or rev letters in names) and every reference points at the newest version.
Fasteners (Dan 2026-11-20): screws / set screws that SR Fasteners offers are NOT part designs: they are placed with Dan's SR
Fasteners code (SRFastener/fastener_place.place_stack) inside the subassembly / top assembly as local bodies, on hole edges
found in code from the build's screw list (meta.json "screws": head-seat point + axis) and the set-screw placements. The STEP
and BOM already carry the SR Fasteners part numbers (sr_fasteners.py); meta.json "sr_fasteners" gives each one's family, size,
length and finish, so Fusion places exactly the part the BOM names.
Fasteners SR lacks (M6 stud S6X20FSS, standoffs, inserts) stay linked part designs.
Run INSIDE Fusion (Fusion MCP execute_python, or as a Fusion script); no other agent may drive Fusion at the same time.
Each step is resumable and kept short (MCP calls time out at about 80 s):
    REL = r"<staged release>"; IDS = r"<checkout>/enclosure/v2c/src/fusion_designs.json"; exec(open(r"<this file>").read()); st = load()
    (first run only: CREATE = True before load(), which then makes the missing Fusion folders)
    sync_parts(st)          # repeat until 0 left: new PN = new design; changed STEP = same design, new version; check each
    set_props(st)           # repeat until 0 left: PN + description on every part design
    build_harness(st)       # repeat until 0 left: revE harness design CPDM-HAR-200, native round wires from check/harness_paths.json
    build_subassembly(st)   # repeat until 0 left: heat-sink subassembly design (linked sink, gap pads, fans, tie mounts)
    sr_place(st, sub=True)  # repeat until 0 left: SR fan screws, tie-mount screws, set-screw studs in the subassembly
    build_assembly(st)      # repeat until 0 left: top assembly = subassembly + every other linked part
    sr_place(st, sub=False) # repeat until 0 left: every other SR screw in the top assembly
    check_refs(st); compare_tree(st)   # [] = newest versions only; Fusion tree == STEP tree (SR local bodies allowed)
Where (2026-12-24, work PC): hub SparkleBots, project Dan, Personal / Custom PDM Enclosure. The 3-board and the one-board enclosure
share every part except the main boards (same STEP content), so there is ONE parts folder ("Parts (live, shared)") and one folder with
the top assembly for each enclosure (ASMS below; which one: meta.json "assembly" name). A part is one design for both assemblies.
The older loose parts in Custom PDM Enclosure / Parts are not used and never written. fusion_designs.json (IDS, in git) keeps the
folder and design ids and the STEP content hash each design holds: a later run finds the same designs and versions only what changed.
Swap a changed part (example: heat sink CPDM-ENC-101-F1): the SAME new STEP into Parts and its part_geom.json entry into the REL folders
of BOTH enclosures first (they feed one design: a stale copy in the other REL would save the old part as the newest version), close the assemblies,
sync_parts, build_subassembly, sr_clear + sr_place sub, then per top assembly build_assembly, sr_clear + sr_place top (the screws'
joints hold edges of the old version), sr_verify, compare_tree, check_refs, export_step.
Reads REL: Parts/<PN>.stp, BOM-v2c-F1.csv, check/meta.json (placements 4x4 row-major mm; subassemblies; screws),
check/part_geom.json, check/bomcheck.json (STEP tree), check/harness_paths.json (revE wire path table), REVLOG.md.
Harness (revE, Dan 2026-11-21: real round wires as in his ST185 fuse box models; his "make wires" add-in is not installed on this
PC, so the wires are made with the Fusion API the way st185-link-ecu-config cad/fusebox/src/build_fusion.py does): the design
CPDM-HAR-200 in Parts holds one component per wire ID (named and numbered by the wire ID) with one body each: TemporaryBRep
cylinders for the straight runs + torus pieces for the bends at 3 x OD, joined, tinted with the wire-list colour. The STEP copy
(Parts/CPDM-HAR-200.stp) has the same tree: CPDM-HAR-200 > one product per wire ID; compare_tree checks both."""
import adsk.core, adsk.fusion, os, sys, json, csv, time, re
REL = globals().get("REL") or r"C:\Users\danie\.personal OneDrive\OneDrive\Desktop\models\custom-pdm-enclosure"   # the staged release folder
VAR = "F1"; HUB = "SparkleBots"; PROJECT = "Dan"; HOME = ("Personal", "Custom PDM Enclosure"); PARTS = "Parts (live, shared)"
HOME_ID = "urn:adsk.wipprod:fs.folder:co.zloEmg8iT7C86iIBiwUyOA"         # Custom PDM Enclosure; load() stops when the path finds another folder
ASMS = {f"CPDM-ENC-200-{VAR}": ("One-board enclosure", f"custom-pdm-enclosure-one-board-{VAR}"),     # assembly number -> its folder, design name
        f"CPDM-ENC-100-{VAR}": ("3-board enclosure", f"custom-pdm-enclosure-v2c-{VAR}")}
APN = FOLDER = ASM = None                                        # set by load() from meta.json "assembly"
IDS = globals().get("IDS") or os.path.join(REL, "fusion_designs.json")
SR_HOME = globals().get("SR_HOME") or r"C:\Users\Administrator\Projects\active\sr-tools"   # sr-tools checkout (set SR_HOME before exec on another PC)
SR_PN = {}                                                       # SR part number -> family / size / L / finish (meta.json "sr_fasteners", filled by load())
SR_FAM = {"4762": "SSH-M", "7380": "SBH-M"}
MATERIAL = {"24294": "Stainless Steel", "005.13.908": "Stainless Steel", "SNSS-M3-8-SD": "Stainless Steel", "HSTTK25-48-Q": "Plastic, Transparent"}
# Fusion Material Library entry a NEW part design gets (CAD-RULES 27: nearest one, the library has no 1.4305, SUSXM7 or PVDF); the real
# material is the BOM's: in the description and in the root component's attribute custompdm / material
HARNESS = "CPDM-HAR-200"                                         # built natively (build_harness), not uploaded from its STEP
app = adsk.core.Application.get()
def _folder(parent, name):
    f = parent.dataFolders.itemByName(name)
    if f is None:
        if not globals().get("CREATE"): raise RuntimeError(f"no Fusion folder {name} in {parent.name} (CREATE = True makes it)")
        f = parent.dataFolders.add(name)
    return f
def _ids_save(ids):
    tmp = IDS + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f: json.dump(ids, f, indent=1, sort_keys=True); f.write("\n")
    os.replace(tmp, IDS)
_IDS = {}                                                        # the open fusion_designs.json (load())
def _find(folder, stem):
    """the data file of that name in the folder: by its saved id; without one, by listing the folder ONCE per script run (a
    listing is a slow hub query: 23 s for a 38-file scan when re-read per item)."""
    did = _IDS["designs"].get(stem, {}).get("id")
    if did:
        df = app.data.findFileById(did)
        if df is None or df.parentFolder.id != folder.id: raise RuntimeError(f"{stem}: saved design id not found in {folder.name}")
        return df
    if folder.id not in _LISTED:
        dfs = folder.dataFiles; _LISTED[folder.id] = {}
        for i in range(dfs.count):
            d = dfs.item(i)
            if d.name in _LISTED[folder.id]: raise RuntimeError(f"two designs named {d.name} in {folder.name}")
            _LISTED[folder.id][d.name] = d
    return _LISTED[folder.id].get(stem)
_LISTED = {}
def _save_new(doc, name, folder, note, timeout_s=300):
    """first save of a new design: stops if the folder already has that name; keeps the id"""
    if _find(folder, name) is not None: raise RuntimeError(f"{name} already in {folder.name}")
    if not doc.saveAs(name, folder, note, ""): raise RuntimeError(f"{name}: saveAs failed")
    t1 = time.time()
    while time.time() - t1 < timeout_s:                              # the id is final once the upload is done
        adsk.doEvents()
        if doc.dataFile and doc.dataFile.id and doc.dataFile.isComplete: break
        time.sleep(0.2)
    else: raise RuntimeError(f"{name}: upload not finished; look in {folder.name} before running again")
    _IDS["designs"].setdefault(name, {}).update(id=doc.dataFile.id); _ids_save(_IDS)
    return doc.dataFile
def step_key(pn):
    """STEP PN -> the SR key the Fusion body carries (None if not an SR fastener)"""
    s = SR_PN.get(pn)
    return f"SR:{s['family']}:{s['size']}x{s['L']:g}" if s else None
def load():
    global APN, FOLDER, ASM
    if app.data.activeHub.name != HUB: raise RuntimeError(f"active hub is {app.data.activeHub.name}, not {HUB}")
    _IDS.clear(); _IDS.update(json.load(open(IDS, encoding="utf-8")) if os.path.exists(IDS) else {"folders": {}, "designs": {}}); _LISTED.clear()
    APN = json.load(open(os.path.join(REL, "check", "meta.json")))["assembly"]["name"]; FOLDER, ASM = ASMS[APN]
    fo = _IDS["folders"]; proj = next(p for p in app.data.dataProjects if p.name == PROJECT)
    if PARTS not in fo or FOLDER not in fo:
        home = proj.rootFolder
        for n in HOME: home = home.dataFolders.itemByName(n)         # existing folders: never made here
        if home is None or home.id != HOME_ID: raise RuntimeError(f"{'/'.join(HOME)} is not the expected folder")
        for n in (PARTS, FOLDER): fo[n] = _folder(home, n).id
        _ids_save(_IDS)
    parts, top = (app.data.findFolderById(fo[n]) for n in (PARTS, FOLDER))
    for f, n in ((parts, PARTS), (top, FOLDER)):
        if f is None or f.name != n or f.parentFolder.id != HOME_ID: raise RuntimeError(f"saved folder id of {n} is wrong")
    meta = json.load(open(os.path.join(REL, "check", "meta.json"))); SR_PN.clear(); SR_PN.update(meta["sr_fasteners"])
    bom = {r["part_number"]: r for r in csv.DictReader(open(os.path.join(REL, f"BOM-v2c-{VAR}.csv"), encoding="utf-8"))}
    gp = os.path.join(REL, "check", "part_geom.json")
    geom = json.load(open(gp)) if os.path.exists(gp) else {}
    rl = os.path.join(REL, "REVLOG.md")
    rows = [l.split("|")[1].strip() for l in open(rl, encoding="utf-8").read().splitlines() if re.match(r"^\| *[A-Z]{1,2}(\.\d+)? *\|", l)] if os.path.exists(rl) else []
    rev = rows[-1] if rows else "draft, not released"
    subs = set(meta["subassemblies"]) | {APN}
    ext = [pn for pn in bom if pn not in SR_PN and pn not in subs and pn != HARNESS]   # part designs in Parts (SR screws are bodies, not designs)
    return dict(proj=proj, top=top, parts=parts, meta=meta, bom=bom, ext=ext, geom=geom, rev=rev, log=[],
                step_sha={k: v["step_sha"] for k, v in _IDS["designs"].items() if "step_sha" in v})
def _open(df, visible=False):
    doc = next((d for d in app.documents if d.dataFile and d.dataFile.id == df.id), None)
    return (doc, False) if doc else (app.documents.open(df, visible), True)
def _des(doc): return adsk.fusion.Design.cast(doc.products.itemByProductType("DesignProductType"))
def design_geom(doc):
    """bodies / bbox (mm) / volume (mm3) of an open Fusion design, over every component"""
    des = _des(doc)
    bodies = [b for c in des.allComponents for b in c.bRepBodies]
    bb = des.rootComponent.boundingBox
    return dict(solids=len(bodies), volume=round(sum(b.volume for b in bodies) * 1000, 3),
                bbox=[round(v * 10, 3) for v in (bb.minPoint.x, bb.minPoint.y, bb.minPoint.z, bb.maxPoint.x, bb.maxPoint.y, bb.maxPoint.z)])
def geom_problems(want, got, tol_mm=1.0, tol_vol=0.002):
    """[] when the design matches its STEP fingerprint. Body count and volume are exact tests; Fusion's boundingBox is not tight on
    spline / thread faces (TE nut 2411-001-2405: +0.45 mm), so the box gets 1 mm"""
    p = []
    if want["solids"] != got["solids"]: p.append(f"bodies {got['solids']} != STEP solids {want['solids']}")
    if max(abs(a - b) for a, b in zip(want["bbox"], got["bbox"])) > tol_mm: p.append(f"bbox {got['bbox']} != STEP {want['bbox']}")
    if abs(got["volume"] - want["volume"]) > tol_vol * max(want["volume"], 1.0): p.append(f"volume {got['volume']} != STEP {want['volume']}")
    return p
def _replace_geometry(doc, step, want_solids=None):
    """new geometry for the same design (the caller saves it as a new VERSION): remove its bodies / occurrences, import the
    STEP into its root component, then move every imported body up into the root component and drop the import's
    occurrence(s), so the design stays flat like a design made by uploading the STEP (bodies in the root, no sub-components).
    The document must be open visibly and active (an import into a hidden document yields no bodies). Returns the root body
    count; the caller must not save when it differs from the STEP's solid count."""
    doc.activate(); des = _des(doc); rc = des.rootComponent
    if des.designType == adsk.fusion.DesignTypes.ParametricDesignType: des.designType = adsk.fusion.DesignTypes.DirectDesignType
    for i in range(rc.occurrences.count - 1, -1, -1): rc.occurrences.item(i).deleteMe()
    for i in range(rc.bRepBodies.count - 1, -1, -1): rc.bRepBodies.item(i).deleteMe()
    im = app.importManager
    if not im.importToTarget(im.createSTEPImportOptions(step), rc): return -1
    occs = [o for o in rc.allOccurrences]
    for o in occs:
        for b in [o.bRepBodies.item(i) for i in range(o.bRepBodies.count)]: b.moveToComponent(rc)
    for i in range(rc.occurrences.count - 1, -1, -1): rc.occurrences.item(i).deleteMe()
    return rc.bRepBodies.count
def step_sha(path):
    """sha256 of a STEP file's DATA section (the HEADER carries the write time, so two builds of the same shape differ there); line ends
    count as LF. A Windows build still differs from a WSL one in the last digits of some numbers: there, name the parts whose SHAPE
    changed (compare_release.py) in sync_parts(only=[...])"""
    import hashlib
    t = open(path, "rb").read().replace(b"\r\n", b"\n"); i = t.find(b"\nDATA;")
    return hashlib.sha256(t[i if i >= 0 else 0:]).hexdigest()
def _set_pn(rc, pn, desc):
    """part number first, then the description: Fusion shares ONE description per part number over the hub (memory note
    fusion-step-import-shared-part-number), so a number that already brings another text belongs to somebody else: stop"""
    if rc.partNumber != pn:
        rc.partNumber = pn; adsk.doEvents()
        if rc.description not in ("", desc) and pn not in _IDS["designs"]: raise RuntimeError(f"{pn}: number already in use with description {rc.description[:80]!r}")
    if rc.description != desc: rc.description = desc
def _set_material(doc, st, pn):
    """a new part design's Fusion material on the root component and every body, the real one as an attribute"""
    rc = _des(doc).rootComponent
    if pn in MATERIAL:
        m = app.materialLibraries.itemByName("Fusion Material Library").materials.itemByName(MATERIAL[pn])
        if m is None: raise RuntimeError(f"no Fusion material {MATERIAL[pn]}")
        rc.material = m
        for b in rc.bRepBodies: b.material = m
    rc.attributes.add("custompdm", "material", st["bom"][pn]["material"])
def sync_parts(st, budget_s=25.0, only=None):
    """every part-design PN: missing -> new design made from its STEP (number + description set before the first save); present but
    its STEP content changed since the design's newest version was made (fusion_designs.json step_sha, the DATA-section hash of the
    STEP that version holds) -> same design, new version. The geometry is checked BEFORE every save; a mismatch is never saved. A
    changed STEP is detected by its content hash, not by the geometry fingerprint (a 5 mm hole moves the sink's volume by 0.03 %,
    inside the fingerprint's tolerance). st['synced'] holds the checked PNs. Close the subassembly / top assembly first: a part
    design open only as a reference of an open assembly is not a top-level document, and Fusion does not save it (doc.save() then
    makes no version). Returns the PNs left."""
    asm = {a for _, a in ASMS.values()} | set(st["meta"]["subassemblies"])
    open_asm = [d.name for d in app.documents if d.dataFile and d.dataFile.name in asm]
    if open_asm: raise RuntimeError(f"close the assemblies before sync_parts: {open_asm}")
    st.setdefault("synced", {}); sha = st["step_sha"]; t0 = time.time()
    for pn in (only or st["ext"]):
        if pn in st["synced"] or time.time() - t0 > budget_s: continue
        step = os.path.join(REL, "Parts", pn + ".stp"); h = step_sha(step)
        if sha.get(pn) == h: st["synced"][pn] = "unchanged"; continue
        df = _find(st["parts"], pn)
        doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType) if df is None else _open(df, visible=True)[0]
        n = _replace_geometry(doc, step)
        bad = geom_problems(st["geom"][pn], design_geom(doc)) if pn in st["geom"] else ["no STEP fingerprint"]
        if bad: st["synced"][pn] = f"MISMATCH, not saved ({n} root bodies): {bad}"; doc.close(False); continue
        _set_pn(_des(doc).rootComponent, pn, _desc(st, pn))
        if df is None: _set_material(doc, st, pn); _save_new(doc, pn, st["parts"], f"geometry from Parts/{pn}.stp"); tag = "new design"
        else:
            v0 = df.latestVersionNumber
            if not doc.save(f"{st['rev']}: geometry from Parts/{pn}.stp"): st["synced"][pn] = "SAVE FAILED"; doc.close(False); continue
            tag = f"new version (was v{v0})"
        sha[pn] = h; _IDS["designs"].setdefault(pn, {})["step_sha"] = h; _ids_save(_IDS)
        st["synced"][pn] = tag; doc.close(False)
    return [pn for pn in (only or st["ext"]) if pn not in st["synced"]]
def _desc(st, pn):
    r = st["bom"][pn]
    return f"{r['name']} | {r['description']} | material: {r['material']} | maker: {r['maker']}"[:1000]
def set_props(st, budget_s=25.0):
    """PN + description on the root component of every part design (saves a version only when they change)"""
    st.setdefault("props", {}); t0 = time.time()
    for pn in st["ext"]:
        if pn in st["props"] or time.time() - t0 > budget_s: continue
        doc, opened = _open(_find(st["parts"], pn))
        rc = _des(doc).rootComponent
        if rc.partNumber != pn or rc.description != _desc(st, pn):
            _set_pn(rc, pn, _desc(st, pn)); doc.save("part number + description")
        st["props"][pn] = True
        if opened: doc.close(False)
    return len(st["ext"]) - len(st["props"])
def _mx(m):
    """meta.json 4x4 row-major (mm, rotation rounded to 9 digits) -> Fusion Matrix3D (cm). The rotation is re-orthonormalised:
    Fusion rejects the rounded one ("invalid argument transform")."""
    import math
    x = [m[0], m[4], m[8]]; y = [m[1], m[5], m[9]]
    nx = math.sqrt(sum(v * v for v in x)); x = [v / nx for v in x]
    d = sum(a * b for a, b in zip(x, y)); y = [b - d * a for a, b in zip(x, y)]
    ny = math.sqrt(sum(v * v for v in y)); y = [v / ny for v in y]
    z = [x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0]]
    mx = adsk.core.Matrix3D.create()
    mx.setWithArray([x[0], y[0], z[0], m[3] / 10.0, x[1], y[1], z[1], m[7] / 10.0, x[2], y[2], z[2], m[11] / 10.0, 0, 0, 0, 1])
    return mx
def _design(st, name, pn, desc, folder=None):
    """open THE design of that name in its folder (top folder, or Parts for a subassembly; create it once), root PN / description set"""
    folder = folder or st["top"]; df = _find(folder, name)
    if df: doc, _ = _open(df)
    else:
        doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
        adsk.fusion.Design.cast(app.activeProduct).designType = adsk.fusion.DesignTypes.ParametricDesignType
        rc = _des(doc).rootComponent; _set_pn(rc, pn, desc); _save_new(doc, name, folder, "created")
    doc.activate()
    rc = _des(doc).rootComponent
    if rc.partNumber != pn or rc.description != desc: _set_pn(rc, pn, desc)
    return doc, rc
def _linked(rc): return sum(1 for i in range(rc.occurrences.count) if rc.occurrences.item(i).isReferencedComponent)
def _places(st, items):
    """linked-part placements [(pn, m)]; SR-standing PNs (screws, set-screw studs) are SR bodies (sr_place), not linked parts.
    Picked by PN, not by name: the DIN 976 rod placement is named screws_M6_stud_20_* but is a linked part design."""
    return [(st["meta"]["placements"][nm]["pn"], m) for nm in items if st["meta"]["placements"][nm]["pn"] not in SR_PN
            for m in st["meta"]["placements"][nm]["m"]]
def _occ_pn(o):
    return o.component.partNumber or (o.component.parentDesign.parentDocument.dataFile.name if o.isReferencedComponent else o.component.name)
def _fill(st, rc, places, budget_s, keep=()):
    """make the linked occurrences of rc equal the placements [(pn, m)]: each placement is matched to a linked occurrence of the
    same PN within 0.01 mm of its origin; unmatched placements are inserted, unmatched linked occurrences (PN not in `keep`) are
    deleted (a part that left the build). Idempotent and resumable. Returns the number of placements still missing."""
    t0 = time.time(); have = {}
    for i in range(rc.occurrences.count):
        o = rc.occurrences.item(i)
        if o.isReferencedComponent: have.setdefault(_occ_pn(o), []).append(o)
    missing = []
    for pn, m in places:
        P = (m[3] / 10.0, m[7] / 10.0, m[11] / 10.0); hit = None
        for o in have.get(pn, []):
            t = o.transform2.translation
            if max(abs(t.x - P[0]), abs(t.y - P[1]), abs(t.z - P[2])) < 0.001: hit = o; break
        if hit: have[pn].remove(hit)
        else: missing.append((pn, m))
    for pn, os_ in have.items():
        if pn in keep: continue
        for o in os_: o.deleteMe()
    cache = {}
    while missing and time.time() - t0 < budget_s:
        pn, m = missing.pop(0); cache[pn] = cache.get(pn) or _find(st["parts"], pn)
        rc.occurrences.addByInsert(cache[pn], _mx(m), True)
    return len(missing)
# ---------------- harness (revE): native round wires from the path table ----------------
def _wire_body(d):
    """one wire of the path table as a TemporaryBRep body (mm -> cm): cylinder per straight run, torus piece per bend (the torus
    is made at the origin and moved: createTorus ignores its centre for a z axis, fuse box build 2026-10-14; it is cut to the
    bend by two half-space boxes at the bend's ends), all joined. A 'chain' cable (bend tighter than the cable) = cylinders + spheres."""
    tb = adsk.fusion.TemporaryBRepManager.get(); r = d["od"] / 20.0; U = adsk.fusion.BooleanTypes.UnionBooleanType; I = adsk.fusion.BooleanTypes.IntersectionBooleanType
    P = lambda q: adsk.core.Point3D.create(q[0] / 10.0, q[1] / 10.0, q[2] / 10.0)
    V = lambda q: adsk.core.Vector3D.create(q[0], q[1], q[2])
    body = [None]
    def add(b):
        if body[0] is None: body[0] = b
        else: tb.booleanOperation(body[0], b, U)
    if d.get("chain"):
        add(tb.createSphere(P(d["pts"][0]), r))
        for a, b in zip(d["pts"][:-1], d["pts"][1:]): add(tb.createCylinderOrCone(P(a), r, P(b), r)); add(tb.createSphere(P(b), r))
        return body[0]
    for s in d["segs"]:
        if s[0] == "L": add(tb.createCylinderOrCone(P(s[1]), r, P(s[2]), r)); continue
        _, p1, p2, mid, c, R = s
        r1 = V([p1[i] - c[i] for i in range(3)]); r2 = V([p2[i] - c[i] for i in range(3)]); r1.normalize(); r2.normalize()
        n = r1.crossProduct(r2); n.normalize(); t1 = n.crossProduct(r1); t2 = n.crossProduct(r2)
        tor = tb.createTorus(adsk.core.Point3D.create(0, 0, 0), n, R / 10.0, r)
        m = adsk.core.Matrix3D.create(); m.translation = adsk.core.Vector3D.create(c[0] / 10.0, c[1] / 10.0, c[2] / 10.0); tb.transform(tor, m)
        S = (4 * (R + d["od"]) + 1.0) / 10.0
        for q, tv, rv, sg in ((p1, t1, r1, 1.0), (p2, t2, r2, -1.0)):   # keep the side after the bend's start and before its end
            cen = adsk.core.Point3D.create(q[0] / 10.0 + sg * tv.x * S / 2, q[1] / 10.0 + sg * tv.y * S / 2, q[2] / 10.0 + sg * tv.z * S / 2)
            tb.booleanOperation(tor, tb.createBox(adsk.core.OrientedBoundingBox3D.create(cen, tv, rv, S, S, S)), I)
        add(tor)
    for p in d.get("plugs", []):                                     # revF: a USB cable's plug bodies (boxes x0 x1 y0 y1 z0 z1, cylinders p0 p1 d), joined to the cable
        if p[0] == "box":
            x0, x1, y0, y1, z0, z1 = p[1:]; cen = adsk.core.Point3D.create((x0 + x1) / 20.0, (y0 + y1) / 20.0, (z0 + z1) / 20.0)
            add(tb.createBox(adsk.core.OrientedBoundingBox3D.create(cen, adsk.core.Vector3D.create(1, 0, 0), adsk.core.Vector3D.create(0, 1, 0), (x1 - x0) / 10.0, (y1 - y0) / 10.0, (z1 - z0) / 10.0)))
        else: add(tb.createCylinderOrCone(P(p[1]), p[3] / 20.0, P(p[2]), p[3] / 20.0))
    return body[0]
def _tint(des, name, rgb):
    a = des.appearances.itemByName(name)
    if a is None:
        lib = app.materialLibraries.itemByName("Fusion Appearance Library")
        a = des.appearances.addByCopy(lib.appearances.itemByName("Plastic - Glossy (Red)"), name)
        for i in range(a.appearanceProperties.count):
            pr = a.appearanceProperties.item(i)
            if isinstance(pr, adsk.core.ColorProperty) and pr.name in ("Color", "Colour"):
                pr.value = adsk.core.Color.create(int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255), 255); break
    return a
def harness_table():
    f = os.path.join(REL, "check", "harness_paths.json"); raw = open(f, "rb").read()
    import hashlib
    return json.loads(raw), hashlib.sha256(raw).hexdigest()
def _wire_numbers(rc, tab, until):
    """every wire's part number (= its wire ID) and description, then read back: set right after addNewComponent the number does not
    stick (2026-12-25: 98 wires kept Fusion's automatic number), and setting it can empty the description. One write can take over 30 s
    (98 numbers hung a script call for 30 minutes), so it stops at the time `until`: call build_harness again. Returns the misses."""
    cs = [rc.occurrences.item(i).component for i in range(rc.occurrences.count)]
    for c in cs:
        if c.partNumber != c.name and time.time() < until: c.partNumber = c.name
    adsk.doEvents()
    for c in cs:
        if c.partNumber == c.name and c.description != tab[c.name]["desc"][:1000] and time.time() < until: c.description = tab[c.name]["desc"][:1000]
    adsk.doEvents()
    return [f"{c.name}: number {c.partNumber}, description {c.description[:40]!r}" for c in cs
            if c.partNumber != c.name or c.description != tab[c.name]["desc"][:1000]]
def build_harness(st, clear=False, budget_s=40.0):
    """the harness design (Parts/CPDM-HAR-200): one component per wire ID of the path table, one body each. Resumable; a changed
    path table (hash kept on the root component) clears the design first. Saved as a new version when complete and when the
    body count and the total volume match the STEP fingerprint (check/part_geom.json). Returns the number of wires left."""
    tab, sha = harness_table(); t0 = time.time()
    doc, rc = _design(st, HARNESS, HARNESS, _desc(st, HARNESS), folder=st["parts"]); des = _des(doc)
    if des.designType == adsk.fusion.DesignTypes.ParametricDesignType: des.designType = adsk.fusion.DesignTypes.DirectDesignType
    at = rc.attributes.itemByName("custompdm", "paths_sha")
    if clear or (at is not None and at.value != sha) or (at is None and rc.occurrences.count):
        for i in range(rc.occurrences.count - 1, -1, -1): rc.occurrences.item(i).deleteMe()
    rc.attributes.add("custompdm", "paths_sha", sha)
    have = {rc.occurrences.item(i).component.name for i in range(rc.occurrences.count)}
    for w in sorted(tab):
        if w in have: continue
        if time.time() - t0 > budget_s: break
        d = tab[w]; occ = rc.occurrences.addNewComponent(adsk.core.Matrix3D.create()); c = occ.component
        c.name = w
        b = c.bRepBodies.add(_wire_body(d)); b.name = w
        b.appearance = _tint(des, "Wire " + (d["color"] if d["kind"] == "wire" else "cable jacket"), d["rgb"]); have.add(w)
    left = len(tab) - len(have)
    if not left:
        # checked against the STEP fingerprint (body count, total volume within 1 %) and wire by wire against the path table
        # (volume = section x path length, 2 %). The bounding box is not compared: Fusion's box of a cut torus face is the whole
        # torus's (5.9 mm too far south for the harness, measured 2026-11-21).
        import math
        want = st["geom"].get(HARNESS); got = design_geom(doc); bad = [] if want else ["no STEP fingerprint"]
        if want and want["solids"] != got["solids"]: bad.append(f"bodies {got['solids']} != STEP solids {want['solids']}")
        if want and abs(got["volume"] - want["volume"]) > 0.01 * want["volume"]: bad.append(f"volume {got['volume']} != STEP {want['volume']}")
        for i in range(rc.occurrences.count):
            c = rc.occurrences.item(i).component; d = tab[c.name]
            if d.get("chain") or d.get("plugs"): continue
            v = c.bRepBodies.item(0).volume * 1000.0; w_ = math.pi * d["od"] ** 2 / 4 * d["length"]
            if abs(v - w_) > 0.02 * w_ + 0.5: bad.append(f"{c.name}: volume {v:.1f} vs path {w_:.1f}")
        if not bad:
            n = _wire_numbers(rc, tab, t0 + budget_s)
            if n: st["harness_built"] = f"wire numbers not done, call again: {n[:5]}"; return len(n)
        st["harness_built"] = "native build ok" if not bad else f"MISMATCH: {bad}"
        if not bad and doc.isModified: doc.save(f"release {st['rev']}: {len(tab)} round wires from the path table {sha[:12]}")
    return left
def _latest_refs(doc):
    """newest version of every linked design. Updating one reference reorders documentReferences (2026-12-24: 2 of 4 were skipped),
    so look for the first out-of-date one again after each update"""
    n = 0
    while True:
        old = [doc.documentReferences.item(i) for i in range(doc.documentReferences.count)]
        r = next((x for x in old if x.isOutOfDate), None)
        if r is None: return n
        if n > len(old) + 5: raise RuntimeError(f"{doc.name}: {r.dataFile.name} stays out of date")
        r.getLatestVersion(); n += 1; adsk.doEvents()
def _sub(st):
    (spn, sa), = st["meta"]["subassemblies"].items(); return spn, sa
def build_subassembly(st, clear=False, budget_s=30.0):
    spn, sa = _sub(st)
    doc, rc = _design(st, spn, spn, f"{sa['name']} | {sa['desc']}", folder=st["parts"])
    if clear:
        for i in range(rc.occurrences.count - 1, -1, -1): rc.occurrences.item(i).deleteMe()
    _latest_refs(doc)                                                # newest version of every linked part first
    left = _fill(st, rc, _places(st, sa["items"]), budget_s)
    if not left and doc.isModified: doc.save(f"release {st['rev']}: {_linked(rc)} linked parts, newest versions")
    return left
def build_assembly(st, clear=False, budget_s=30.0):
    spn, sa = _sub(st)
    doc, rc = _design(st, ASM, APN, f"custom-pdm {FOLDER.lower()} {VAR} top assembly (heat-sink subassembly {spn} + linked parts + SR Fasteners screws)")
    if clear:
        for i in range(rc.occurrences.count - 1, -1, -1): rc.occurrences.item(i).deleteMe()
    _latest_refs(doc)
    places = [(spn, [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1])]   # the heat-sink subassembly, world frame
    places += _places(st, [nm for nm in st["meta"]["placements"] if nm not in sa["items"]])
    left = _fill(st, rc, places, budget_s)
    if not left and doc.isModified: doc.save(f"release {st['rev']}: heat-sink subassembly + {len(places) - 1} linked parts, newest versions")
    return left
# ---------------- SR Fasteners ----------------
def _sr():
    if SR_HOME not in sys.path: sys.path.insert(0, SR_HOME)
    from SRFastener import fastener_place as fp, fastener_core as fc
    return fp, fc, fc.load_catalog()
def sr_jobs(st, sub):
    """[(key, family, size, L, at_mm, axis, off_mm)]: sub=True -> fan + tie screws and the set-screw studs (heat-sink
    subassembly), sub=False -> every other screw (top assembly). Set screws: SR origin = top face, so off = top above the boss face."""
    m = st["meta"]; jobs = []
    for i, s in enumerate(m["screws"]):
        if (s.get("grp") in ("fan", "tie")) != sub: continue
        jobs.append((f"screw{i}", SR_FAM[s.get("fam", "4762")], s["size"], float(s["L"]), s["at"], s["axis"], 0.0))
    if sub:
        for nm, pl in m["placements"].items():
            if not nm.startswith("standoff-studs-"): continue
            s_ = SR_PN[pl["pn"]]; size, L = s_["size"], s_["L"]; zmin = st["geom"][pl["pn"]]["bbox"][2]
            for j, mm in enumerate(pl["m"]):
                top = mm[11] + zmin + L                                      # set-screw top face (world z, mm)
                jobs.append((f"{nm}#{j}", "SSC-M", size, L, [mm[3], mm[7], m["Z_BOT"]], [0.0, 0.0, 1.0], round(top - m["Z_BOT"], 4)))
    return jobs
def _hole_edge(des, at_mm, axis, d_mm, L_mm, tol_cm=0.01):
    """the bolt-hole edge for a screw whose head seats at at_mm: a circular edge on the screw axis (within 0.1 mm), normal
    along it, radius 0.4..0.85 d (the bolt / tap hole, not a counterbore wall), at the seat or up to L below it; the nearest
    to the seat wins, then smallest |r - 0.55 d|. Returns (score, edge, owner, r, depth_mm) or None; depth_mm > 0 when the
    head seats on a part without a circular hole edge (maker ring lug, KiCad pad / mask layer, a counterbore floor), and
    the caller lifts the screw by it. Bodies of SR components are skipped."""
    P = adsk.core.Point3D.create(*[v / 10.0 for v in at_mm]); A = adsk.core.Vector3D.create(*axis); A.normalize()
    best = None; g = L_mm / 10.0 + 0.05
    for occ in des.rootComponent.allOccurrences:
        if occ.component.attributes.itemByName("srfastener", "part_number"): continue
        for b in occ.bRepBodies:
            bb = b.boundingBox
            if not (bb.minPoint.x - g <= P.x <= bb.maxPoint.x + g and bb.minPoint.y - g <= P.y <= bb.maxPoint.y + g
                    and bb.minPoint.z - g <= P.z <= bb.maxPoint.z + g): continue
            for e in b.edges:
                c = adsk.core.Circle3D.cast(e.geometry) or adsk.core.Arc3D.cast(e.geometry)
                if c is None or abs(c.normal.dotProduct(A)) < 0.999: continue
                v = c.center.vectorTo(P); depth = v.dotProduct(A)
                if max(v.dotProduct(v) - depth * depth, 0.0) ** 0.5 > tol_cm or not -0.001 <= depth <= L_mm / 10.0: continue
                r = c.radius * 10.0
                if not 0.4 * d_mm <= r <= 0.85 * d_mm: continue
                sc = (round(max(depth, 0.0) * 10.0, 3), abs(r - 0.55 * d_mm))
                if best is None or sc < best[0]: best = (sc, e, occ.fullPathName, round(r, 3), round(max(depth, 0.0) * 10.0, 4))
    return best
def sr_place(st, sub, budget_s=40.0):
    """place the SR Fasteners screws of the subassembly (sub=True) or the top assembly on hole edges found in code; resumable
    (done keys kept as an attribute on the root component). Returns the number left; problems go to st['sr_log']."""
    fp, fc, cat = _sr()
    spn, sa = _sub(st)
    df = _find(st["parts"], spn) if sub else _find(st["top"], ASM)
    doc, _ = _open(df); doc.activate(); des = _des(doc); des.activateRootComponent(); rc = des.rootComponent
    a = rc.attributes.itemByName("cadfetch", "sr_done"); done = json.loads(a.value) if a else []
    done = [k for k in done if k not in globals().get("RETRY", ())]   # keys logged as misses by an older run: try again
    jobs = sr_jobs(st, sub); t0 = time.time(); log = st.setdefault("sr_log", []); missed = []
    for key, code, size, L, at, ax, off in jobs:
        if key in done or time.time() - t0 > budget_s: continue
        d = float(size[1:]); hit = _hole_edge(des, at, ax, d, L)
        if hit is None: log.append(f"{key} {code} {size}x{L:g}: no hole edge at {at}"); missed.append(key); continue
        _, edge, owner, r, depth = hit
        if depth > 0.0: log.append(f"{key}: hole edge {depth} mm below the seat ({owner} r{r}); screw lifted by it")
        A = adsk.core.Vector3D.create(*ax)
        hole = fp.read_hole(edge)
        if hole.into.dotProduct(A) > 0: hole = fp.read_hole(edge, flip=True)   # 'into' must point away from the head
        fam = fc.family(cat, code); row = fc.size_row(fam, size)
        fin = next(s["finish"] for s in SR_PN.values() if (s["family"], s["size"], s["L"]) == (code, size, L))   # the finish the BOM names
        it = fc.item(cat, code, size, fin, L); notes = []
        # offset from the point the tool reads to the seat we want, along the head direction: since 2026-12-24 sr-tools reads the whole hole
        # and gives its mouth, not the picked edge (a foot's counterbored hole: 32.5 mm away)
        c = hole.centre; lift = sum((at[i] / 10.0 + ax[i] * off / 10.0 - (c.x, c.y, c.z)[i]) * ax[i] for i in range(3))
        occ = fp._place_one(app, des, cat, it, hole, lift, True, notes)
        o = occ.transform2.translation; want = [at[i] / 10.0 + ax[i] * off / 10.0 for i in range(3)]
        err = max(abs(o.x - want[0]), abs(o.y - want[1]), abs(o.z - want[2])) * 10.0
        z = occ.transform2.getAsCoordinateSystem()[3]
        if err > 0.02 or z.dotProduct(A) < 0.999: log.append(f"{key}: placed {err:.3f} mm off / axis {z.dotProduct(A):.4f} ({owner} r{r})")
        if notes: log.append(f"{key}: {notes}")
        done.append(key)
    rc.attributes.add("cadfetch", "sr_done", json.dumps(done))
    left = len([j for j in jobs if j[0] not in done])                 # a miss stays left (and is tried again next call)
    if missed and left == len(missed): log.append(f"{len(missed)} screws without a hole edge: {missed}"); return left
    if not left: doc.save(f"release {st['rev']}: SR Fasteners screws ({len(jobs)}) on hole edges from meta.json")
    return left
def _sr_doc(st, sub):
    spn, _ = _sub(st); df = _find(st["parts"], spn) if sub else _find(st["top"], ASM)
    doc, _ = _open(df); doc.activate(); des = _des(doc); des.activateRootComponent(); return doc, des, des.rootComponent
def _is_sr(o): return o is not None and o.component.attributes.itemByName("srfastener", "family") is not None
def sr_clear(st, sub):
    """delete every SR Fasteners occurrence (and its joints) of the subassembly / top assembly and forget the done keys: run
    after a linked part got new geometry (the screws' joints hold edges of the old version), then sr_place again. The first body of
    each size only gets a "RemoveInstance" step in the history and keeps its name, so the next one would be called "<PN> (1)"
    (2026-12-24, one-board v5 / v6): roll the history back to those steps and delete it there"""
    doc, des, rc = _sr_doc(st, sub)
    for j in [rc.joints.item(i) for i in range(rc.joints.count)]:
        if _is_sr(j.occurrenceOne) or _is_sr(j.occurrenceTwo): j.deleteMe()
    occ = [rc.occurrences.item(i) for i in range(rc.occurrences.count) if _is_sr(rc.occurrences.item(i))]
    for o in occ: o.deleteMe()
    tl = des.timeline
    gone = [k for k in range(tl.count) if tl.item(k).name.startswith("RemoveInstance-")]
    if gone:
        tl.markerPosition = gone[0]
        for o in reversed([rc.occurrences.item(i) for i in range(rc.occurrences.count) if _is_sr(rc.occurrences.item(i))]): o.deleteMe()
        tl.moveToEnd()
    a = rc.attributes.itemByName("cadfetch", "sr_done")
    if a: a.deleteMe()
    return len(occ)
def sr_verify(st, sub):
    """[] when every SR job has exactly one SR occurrence of its family / size / length at its origin (0.02 mm) with its axis,
    every SR component is named exactly as its part number (the STEP export writes the name), every joint is healthy and no SR occurrence is left over"""
    doc, des, rc = _sr_doc(st, sub); probs = []
    occ = [rc.occurrences.item(i) for i in range(rc.occurrences.count) if _is_sr(rc.occurrences.item(i))]
    free = list(occ)
    for key, code, size, L, at, ax, off in sr_jobs(st, sub):
        want = [at[i] / 10.0 + ax[i] * off / 10.0 for i in range(3)]; k = f"SR:{code}:{size}x{L:g}"; hit = None
        for o in free:
            t = o.transform2.translation; z = o.transform2.getAsCoordinateSystem()[3]
            if _sr_key(o.component) == k and max(abs(t.x - want[0]), abs(t.y - want[1]), abs(t.z - want[2])) < 0.002 \
                    and z.x * ax[0] + z.y * ax[1] + z.z * ax[2] > 0.999: hit = o; break
        if hit: free.remove(hit)
        else: probs.append(f"{key} {k}: no SR body at {[round(v * 10, 3) for v in want]}")
    probs += [f"left-over SR body {o.name}" for o in free]
    probs += [f"SR component {n}: part number is {p}" for n, p in sorted({(o.component.name, o.component.partNumber) for o in occ}) if n != p]
    for i in range(rc.joints.count):
        j = rc.joints.item(i); h = getattr(j, "healthState", adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState)
        if h != adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState: probs.append(f"joint {j.name}: health {h}")
    return probs
# ---------------- checks ----------------
def _sr_key(comp):
    g = lambda k: (comp.attributes.itemByName("srfastener", k).value if comp.attributes.itemByName("srfastener", k) else None)
    if g("family") is None: return None
    return f"SR:{g('family')}:{g('size')}x{float(g('length')):g}"
def compare_tree(st):
    """Fusion tree vs STEP tree (bomcheck.json 'tree': depth, PN, file, count; SR-standing STEP PNs mapped to their SR key).
    Fails on a PN / count / depth difference, a local (non-linked) component that is not an SR Fasteners body, or a linked part
    design whose body count differs from its STEP (a merged / fused design)."""
    tree = json.load(open(os.path.join(REL, "check", "bomcheck.json")))["tree"]
    want = {}
    for d, n, f, c in tree:
        k = (d, step_key(n) or n); want[k] = want.get(k, 0) + c
    got = {}; probs = []
    def walk(occs, d, wires=False):
        for i in range(occs.count):
            o = occs.item(i); srk = _sr_key(o.component); pn = srk or o.component.partNumber or o.component.name
            got[(d, pn)] = got.get((d, pn), 0) + 1
            if srk:
                if o.component.bRepBodies.count != 1: probs.append(f"{pn}: SR component with {o.component.bRepBodies.count} bodies")
                continue
            if wires:                                                # revE: inside the harness design, one local component per wire ID, one body
                if o.component.bRepBodies.count != 1 or o.component.occurrences.count: probs.append(f"{pn}: wire component with {o.component.bRepBodies.count} bodies")
                continue
            if not o.isReferencedComponent: probs.append(f"{pn}: local component (not a linked design, not SR Fasteners)"); continue
            if pn == HARNESS: walk(o.component.occurrences, d + 1, True); continue
            if o.component.occurrences.count: walk(o.component.occurrences, d + 1)
            elif pn in st["geom"] and o.component.bRepBodies.count != st["geom"][pn]["solids"]:
                probs.append(f"{pn}: {o.component.bRepBodies.count} bodies vs STEP {st['geom'][pn]['solids']}")
    df = _find(st["top"], ASM)
    if df is None: return [f"{ASM}: design missing"]
    doc, opened = _open(df)
    walk(_des(doc).rootComponent.occurrences, 1)
    if opened: doc.close(False)
    for k in sorted(set(want) | set(got), key=str):
        if want.get(k, 0) != got.get(k, 0): probs.append(f"depth {k[0]} {k[1]}: STEP x{want.get(k, 0)} vs Fusion x{got.get(k, 0)}")
    st["tree_counts"] = dict(step=sum(want.values()), fusion=sum(got.values()))
    return probs
def check_refs(st):
    """[] when the top assembly and the subassembly reference only the NEWEST version of designs in the parts folder (or the
    subassembly design); else the problems. The build check for Dan's one-source-of-truth rule (2026-11-20)."""
    probs = []; dfs = st["parts"].dataFiles; ok_ids = {dfs.item(i).id for i in range(dfs.count)}
    spn, _ = _sub(st); sub = _find(st["parts"], spn)
    if sub: ok_ids.add(sub.id)
    for name, fo in ((spn, st["parts"]), (ASM, st["top"])):
        df = _find(fo, name)
        if df is None: probs.append(f"{name}: design missing"); continue
        doc, opened = _open(df)
        for i in range(doc.documentReferences.count):
            r = doc.documentReferences.item(i)
            if r.dataFile.id not in ok_ids: probs.append(f"{name}: references {r.dataFile.name} outside {PARTS}")
            if r.isOutOfDate: probs.append(f"{name}: {r.dataFile.name} v{r.version} is not the newest (v{r.dataFile.latestVersionNumber})")
        if opened: doc.close(False)
    return probs
def export_step(st, out):
    """the top assembly as one STEP file (Fusion's own export; the schema is read back from the file header)"""
    df = _find(st["top"], ASM); doc, _ = _open(df, True); doc.activate(); des = _des(doc); em = des.exportManager
    if not em.execute(em.createSTEPExportOptions(out, des.rootComponent)): raise RuntimeError("STEP export failed")
    head = open(out, "rb").read(3000).decode("latin-1"); return re.search(r"FILE_SCHEMA\s*\(\((.*?)\)\)", head, re.S).group(1)
def tree_lines(st):
    """the top assembly's browser tree as text lines (for the review PNG): depth, name, linked / SR / local"""
    out = []
    def walk(occs, d, wires=False):
        for i in range(occs.count):
            o = occs.item(i); srk = _sr_key(o.component)
            kind = "SR body" if srk else ("linked" if o.isReferencedComponent else "wire body" if wires else "LOCAL")
            out.append(f"{'    ' * d}{o.name}   [{kind}]  PN {o.component.partNumber}")
            if o.isReferencedComponent and o.component.occurrences.count: walk(o.component.occurrences, d + 1, o.component.partNumber == HARNESS)
    df = _find(st["top"], ASM); doc, opened = _open(df)
    walk(_des(doc).rootComponent.occurrences, 0)
    if opened: doc.close(False)
    return out
