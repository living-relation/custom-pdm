# custom-pdm

Personal 12 V power distribution module (PDM) for car accessories: 24 outputs (16 x 7.5 A, 4 x 15 A, 4 x about 31 A on copper offset risers through the lid; one 7.5 A output, A2 OUT2, powers the internal fans, so 23 are for the car) and 24 on/off + 3 analog inputs over three boards, controlled over CAN by a Link G4X ECU.

Based on [corygrant/dingoPDM](https://github.com/corygrant/dingoPDM) (MIT; board A) and corygrant/dingoPDM-Max (board B; no licence file, gh API 2026-11-25). Personal project, not for sale.

Firmware: which file goes on which board, how to flash it over USB-C, how to check the version and when to update: [docs/firmware-flashing.md](docs/firmware-flashing.md).

Progress and open items: live state lives in this repo ([STATE.md](STATE.md), [BACKLOG.md](BACKLOG.md), `archives/`; see the role table in [AGENTS.md](AGENTS.md)).