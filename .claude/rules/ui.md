# UI (dingoConfig copy)

Enforcer: `dotnet test ui\tests\CustomPdm.Tests` (unit + live sim), mutation runs in each job; none yet for the rest.

- The UI treats A1, A2 and B as ONE PDM: settings are made on `/pdm`; per-board editing only on the Advanced screen, through the conflict engine ("X is already assigned to Y. Overwrite?") (Dan, 2026-11-16).
- Critical settings (base IDs, CAN bit rate, critical temperature, fan exempt mask) change only through the unlock + type-the-value + confirm dialog.
- Stock dingoConfig files: change as little as possible, mark each change `// custom-pdm:`; new code in new files under `domain/CustomPdm` and `web/Components/CustomPdm`.
- Live sim test classes need `[Collection("sim")]` (else `SlcanBridgeTests` fails in parallel). Run live tests against a sim `.so` built from the same firmware as the branch.
- Never stop Dan's play app (main checkout, port 5000) or its bridge (port 3333); start your own app with `-- --urls http://localhost:<port>` and your own bridge port and `.so` copy.
- Never write one board's sensor temperature limits onto another board: PdmThermal converts the one hot-spot set per board; a board without a thermal model keeps its own factory limits (ADR-2026-11-21-temp-onepdm-ui).
- A /pdm panel picks its board through `PdmView.RoleOr` (never a hard-coded board name): other open tabs can see a half-built PDM (Never do: the Values panel defaulted to board B and crashed every other tab on New PDM, 2026-11-21). Panel tests use bUnit.
- /pdm asks one question for the whole PDM and never a per-board one outside Advanced; anything the simulator-only panel does stays hidden unless the bridge answers `!HELLO`; never pace CAN frames with `Thread.Sleep` of a few ms on Windows (it lasts 15.6 ms) (ADR-2026-11-21-ui-onepdm-polish).
- After every UI merge the coordinator restarts Dan's play app on the new main itself (`Start-PdmUi.ps1 -Stop`, then start) and gives him the link http://localhost:5000/pdm; never leave him on an old build; this restart is the only exception to "never stop Dan's play app" (Dan, 2026-11-21 13:13).
- A stock class that builds its Params in the constructor must rebuild them when the JSON loader sets a sub-object (Never do: AnalogInput after File > Open wrote threshold 0 / step 0 and Write All failed, 2026-11-21); check a project file by writing it to fresh sim boards, not only by loading it; a second app copy started with launch flags never saves user preferences (uiwalk, 2026-11-21).
- Check phone layouts at a real phone width in an emulated page: a headless browser window is never narrower than 500 px and crops the picture (Never do: a 390 px screenshot that only looked cut, 2026-11-21).
