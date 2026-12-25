"""Recreate the build's two git-ignored input folders ($VENDOR maker CAD, $BOARDS board STEPs) from the filed releases, for a PC that
has the OneDrive models folder but not the downloads (enclosure/v2c/vendor/README.md) or KiCad.

A release holds every bought part as the build filed it: the maker's shape, turned / centred into the part frame. This undoes that move,
so build_v2c.py reads the same shapes. Proof, always run after it: rebuild a RELEASED revision unchanged and compare it with its
release (enclosure/one-board/compare_release.py): every part and every placement must be the same.
One shape is a stand-in: the lock nut the maker ships with the 8183K5 cord grip. The build throws it away, so its shape never matters.

usage: $CAD_PY vendor_from_release.py <one-board rev folder> <3-board rev F folder> <CnLinko .step> <out folder>
  -> <out>/vendor, <out>/boards"""
import hashlib, os, shutil, sys
from build123d import Compound, Location, Plane, export_step, import_step, extrude, RegularPolygon

ONE, THREE, CNL, OUT = sys.argv[1:5]


def checked(rel, name):
    """a filed file whose sha256 is the one in the release's manifest"""
    f = os.path.join(rel, "Parts", name); want = {}
    for ln in open(os.path.join(rel, "MANIFEST.sha256"), encoding="utf-8"):
        if ln.strip() and not ln.startswith("#"): h, p = ln.split(None, 1); want[p.strip().lstrip("*./").replace("\\", "/")] = h
    got = hashlib.sha256(open(f, "rb").read()).hexdigest()
    assert want.get("Parts/" + name) == got, (f, "not the filed file")
    return f


def put(rel, shape=None, src=None):
    f = os.path.join(OUT, rel); os.makedirs(os.path.dirname(f), exist_ok=True)
    if src: shutil.copyfile(src, f)
    else: assert export_step(shape, f)
    print("ok", rel)


for rel, pn in (("HD34-24-21SN/c-hd34-24-21sn-p1-3d.stp", "HD34-24-21SN"), ("HDP24-24-47SE-L017/c-hdp24-24-47se-l017-b-3d.stp", "HDP24-24-47SE-L017"),
                ("HD36-24-21PN/c-hd36-24-21pn-d1-3d.stp", "HD36-24-21PN"), ("HDP26-24-47PE-L015/c-hdp26-24-47pe-l015-c-3d.stp", "HDP26-24-47PE-L015"),
                ("2411-001-2405/c-2411-001-2405-h-3d.stp", "2411-001-2405"), ("2414-001-2486/c-2414-001-2486-99-3d.stp", "2414-001-2486"),
                ("adafruit_5997_5997-CH334F-4-Port-Hub.step", "5997"), ("McMaster_94669A096/94669A096.STEP", "94669A096")):
    put("vendor/" + rel, src=checked(ONE, pn + ".stp"))
put("vendor/Molex_43045-1200/430451200.stp", src=checked(ONE, "43045-1200.stp"))
put("vendor/CnLinko_LP-16-C05SX-02-101/LP-16-C05SX-02-101.step", src=CNL)
S = lambda pn: import_step(checked(ONE, pn + ".stp"))
put("vendor/Sunon_MF30101V1-1000U-A99/Sunon_MF30101V1-1000U-A99_259_Doc-0175505-7-0.stp", S("MF30101V1-1000U-A99").moved(Plane(origin=(0, 0, 0), x_dir=(0, -1, 0), z_dir=(0, 0, 1)).location.inverse()))
put("vendor/Phoenix_3240083/pxc_3240083_00_00_C-RC-6-M4-DIN_3D.stp", S("3240083").moved(Plane(origin=(14.0, -4.0, 0), x_dir=(0, 1, 0), z_dir=(0, 0, 1)).location.inverse()))
put("vendor/McMaster_1722N12/1722N12.STEP", S("1722N12").moved(Location((0, 0, 0), (90, 0, 0)).inverse()))
put("vendor/ruthex_RX-M4x8.1/ruthex_RX-M4x8.1.step", S("RX-M4x8.1").moved(Location((0, 0, 0), (180, 0, 0)).inverse()))
nut = extrude(RegularPolygon(5.0, 6, major_radius=False), 2.5).solid().moved(Location((0, 0, -9.128)))
put("vendor/McMaster_8183K5/8183K5.STEP", Compound(list(S("8183K5").solids()) + [nut]))
# the last two are used by the 3-board enclosure only (its set-screw studs)
for rel, pn in ((THREE, "94868A178"), (THREE, "94868A164"), (THREE, "92015A106"), (THREE, "92015A107")): put(f"vendor/McMaster_{pn}/{pn}_SIMPLIFIED.STEP", src=checked(rel, pn + ".stp"))
for rel, pn, name in ((THREE, "CPDM-PCB-A", "board-A"), (THREE, "CPDM-PCB-B", "board-B"), (ONE, "CPDM-PCB-IN", "input-board"), (ONE, "CPDM-PCB-ONE", "board-ONE")):
    put(f"boards/{name}.step", src=checked(rel, pn + ".stp"))
