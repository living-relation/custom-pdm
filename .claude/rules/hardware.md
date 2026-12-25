# Hardware (KiCad boards, fab outputs)

Enforcer: kicad-cli ERC / DRC, the parity tool, `tools/gen_fab_jlcpcb.py` hole check + JLC-limit DRC, `tools/pcb_board_b.py` keep-out stop; none yet for the rest.

- Boards are generated: fix the generator stage in `tools/` (`build_board_a.ps1`, `build_board_b.ps1`, `build_input_board.ps1`, `sch_*` / `pcb_*` stages), never only the `.kicad_pcb` / `.kicad_sch`. `tools/build_board_a.ps1` rewrites `hardware/board-a/` in the working tree: check `git diff --cached --stat` before every commit and restore board files you did not mean to change (`git checkout HEAD -- hardware/board-a`); rebuilds churn schematic IDs: restore them and check parity.
- Only the `.kicad_pcb` files must stay KiCad 9 format (Fusion's KiCad importer loses every net of a KiCad 10 PCB, PR #3); the `.kicad_sch` files are KiCad 10 format (20260306, as upstream ships them) and Fusion imports them directly, no KiCad 9 save-as copy (PR #138, ADR-2026-11-23-drc-erc-review, 2026-11-23).
- KiCad DRC does not flag overlapping same-net drill holes: run the `gen_fab_jlcpcb.py` hole check. KiCad annotation compares the number in a reference (`#PWR01` and `#PWR001` clash).
- No footprint, pad, net or terminal position changes without a check that proves one is needed; the enclosure depends on them (report any such change first).
- KiCad 9 python: `BOARD.Remove()` corrupts item lists (collect, remove once, save, reload); a python-made `NETINFO_ITEM` needs `thisown = False`; loading a second board makes the first crash on Save.
- Spec parts by design need and project cost, not current stock: handle availability with approved alternates / assembler global sourcing (Dan, 2026-11-14). The assembler (JLCPCB or PCBWay) sources and fits the parts; Dan buys none.
- Never do: leave debug files in a board folder (they are git-ignored now).
- Stitching or GND vias must not pierce a high-current feed path: compare tools/verify_copper.py before / after any via change on a feed (a GND via row on board A's feed side raised the drop from 41.2 to 43.8 mV, 2026-11-20).
- KiCad 9 python: ZONE.SetOutline can crash pcbnew: rebuild zones via a new ZONE instead (d2tvs job, 2026-11-20). When moving a part, clear any silk label it would clip (text only).
- A same-net higher-priority pour whose edge sits a fraction of a mm inside a notched board edge leaves a sliver in the lower-priority pour; only the kicad-cli 10 refill DRC (drc_erc_waivers --check) shows it, not the KiCad 9 fill (presfit-edge, 2026-12-01).
- Saving a board from KiCad 9 python rewrites the .kicad_pro to the older format: restore it (git checkout) before committing (presfit-edge, 2026-12-01).
- KiCad 9 python: set a `PCB_FIELD`'s text BEFORE `fp.AddField` (the footprint keeps a copy, a later `SetText` is lost); library footprints carry paste-only pads with an empty number, so filter copper pads (number + `IsOnLayer(F_Cu)`) before a clearance check; parts added by a late stage must be skipped by earlier "every netlist part placed" checks (`hw_protect.later_refs`) (hwprotect, 2026-11-20).
