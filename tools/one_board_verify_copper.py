"""High-current copper check on the one-board PCB: tools/verify_copper.py's solver, unchanged, with the one-board
configuration (references offset A1 +1000, A2 +2000, B +3000; output nets prefixed A1_ / A2_ / B_; one +12V net).

+12V is solved once for the whole board: every driver of the three sections draws its rated current and each
section's own M6 +12V terminal (A J1, B J1, on the copper bar) is held at 0 V, as the bar does. Same limits and
ordered copper as verify_copper.py (both boards are ordered 35 / 35 um, tools/copper_order.py).
Compare with `python tools/verify_copper.py A B` for the three-board baseline.
Usage (KiCad 9 python + numpy + scipy): python tools/one_board_verify_copper.py [one-board.kicad_pcb] [--plots DIR] [--json F]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verify_copper as vc  # noqa: E402

DEFAULT = "hardware/one-board/one-board.kicad_pcb"
OFF = {"A1": 1000, "A2": 2000, "B": 3000}


def r(prefix, ref):
    """U8 -> U1008 (letters + number + offset)."""
    i = len(ref.rstrip("0123456789"))
    return "%s%d" % (ref[:i], OFF[prefix] + int(ref[i:]))


def one_cfg(path):
    nets, feed_src, feed_snk = {}, [], []
    for p in ("A1", "A2"):
        for u, (o0, o1) in vc.A_DRV.items():
            nets["%s_%s" % (p, o0)] = dict(I=7.5, src=[vc.ch(r(p, u), [12, 13, 14])], snk=[vc.ch(r(p, "J3"), [vc.A_J3[o0]])])
            nets["%s_%s" % (p, o1)] = dict(I=7.5, src=[vc.ch(r(p, u), [8, 9, 10])], snk=[vc.ch(r(p, "J3"), [vc.A_J3[o1]])])
            feed_src.append(vc.ch(r(p, u), [15]) + (15.0,))
        feed_snk.append(vc.ch(r(p, "J1"), [1]))
    for i, (u, o) in enumerate(vc.B_HI.items()):
        nets["B_" + o] = dict(I=31.0, src=[vc.ch(r("B", u), range(13, 25))], snk=[vc.ch(r("B", "T%d" % (i + 1)), [1])])
        feed_src.append(vc.ch(r("B", u), [25]) + (31.0,))
    for i, (u, o) in enumerate(vc.B_MED.items()):
        nets["B_" + o] = dict(I=15.0, src=[vc.ch(r("B", u), range(8, 15))], snk=[vc.ch(r("B", "T%d" % (i + 5)), [1])])
        feed_src.append(vc.ch(r("B", u), [15]) + (15.0,))
    feed_snk.append(vc.ch(r("B", "J1"), [1]))
    nets["+12V"] = dict(I=sum(s[2] for s in feed_src), feed=True, snk=feed_snk, src=feed_src)
    return dict(path=path, nets=nets)


def main():
    args = sys.argv[1:]
    path = args.pop(0) if args and not args[0].startswith("-") else DEFAULT
    orig_cfg, orig_apply = vc.board_cfg, vc.copper_order.apply
    vc.board_cfg = lambda key: one_cfg(path) if key == "ONE" else orig_cfg(key)
    vc.copper_order.apply = lambda th, key, *a: orig_apply(th, "B" if key == "ONE" else key, *a)
    sys.argv = [sys.argv[0], "ONE"] + args
    return vc.main()


if __name__ == "__main__":
    sys.exit(main())
