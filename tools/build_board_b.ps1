# Rebuild board B (dingoPDM-Max based) from the unmodified baseline, then check it.
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools\build_board_b.ps1 [-SchOnly] [-NoRoute]
# Steps: restore baseline files -> tools\sch_board_b.py -> tools\sch_board_fix.py B -> tools\sch_board_power.py B -> tools\sch_digikey.py B -> tools\sch_bom_fields.py B
#        -> netlist checks (tools\check_board_b.py) -> ERC summary
#        -> tools\pcb_board_b.py (parts, outline, zones) -> tools\route_board_b.py (if present) -> tools\tidy_board_b.py
#        -> tools\wirepads.py pcb J6 (a2b: wire pads in the J6 holes) -> tools\pcb_board_power.py -> tools\pcb_digikey.py -> tools\pcb_bom_fields.py -> tools\pcb_hole_keepout.py -> tools\pcb_feed_board_b.py -> tools\d2_tvs.py pcb (D2 + clamp copper) -> DRC summary + renders.
#        (schematic side: tools\d2_tvs.py lib / sch after sch_bom_fields.py: DO-218 D2 footprint; then tools\hw_protect.py sch B)
#        -> tools\hw_protect.py pcb (NRST / VDDA caps, USB ESD diodes; ADR-2026-11-20-presim-findings)
#        -> ... tools\pcb_dfm_spark.py -> tools\pcb_presfit_edge.py (outline: Wurth 3 mm from the press-fit holes to the edge)
#        -> tools\pf_pulldown.py sch / pcb (pull-downs on PF_IN6 / PF_IN7) -> tools\h1_ring.py (4.6 mm ring at H1); boardproof 2026-12-25, Dan U1 a
param([switch]$SchOnly, [switch]$NoRoute)
$ErrorActionPreference = "Stop"
$Repo = Split-Path $PSScriptRoot -Parent
$B = Join-Path $Repo "hardware\board-b-max"
$Baseline = "fe19c28"                       # "Board B: unmodified dingoPDM-Max baseline"
$BaselineA = "542b3b9"                      # board A baseline: source of the BTS700x-1EPP channel layout (dingoPDM v7.5, MIT)
$Cli = "$env:LOCALAPPDATA\Programs\KiCad\10.0\bin\kicad-cli.exe"
$Py9 = "$env:LOCALAPPDATA\Programs\KiCad\9.0\bin\python.exe"
$Out = if ($env:BOARD_B_OUT) { $env:BOARD_B_OUT } else { Join-Path $env:TEMP "board-b-build" }
New-Item -ItemType Directory -Force $Out | Out-Null
$Pcb = Join-Path $B "dingoPDM-Max.kicad_pcb"

function Run-Py9 {
    # KiCad's python prints wx noise on stderr: keep stdout, fail on exit code only
    $old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    $log = Join-Path $Out "py9.log"
    cmd /c "`"$Py9`" -u -X faulthandler $($args -join ' ') > `"$log`" 2>&1"
    $code = $LASTEXITCODE; $ErrorActionPreference = $old
    Get-Content $log | Where-Object { $_ -notmatch "image handler" -and $_.Trim() } | ForEach-Object { Write-Host $_ }
    if ($code) { throw "$($args[0]) failed" }
}

Push-Location $Repo
try {
    git checkout $Baseline -- hardware/board-b-max
    git reset -q -- hardware/board-b-max
    foreach ($f in "BTS7004_1EPP.kicad_sch", "HighCurrentDrivers2.kicad_sch", "board-b-refs.json") {
        $p = Join-Path $B $f
        if (Test-Path $p) { Remove-Item $p }
    }
    Push-Location $B
    try {
        python (Join-Path $Repo "tools\wirepads.py") lib                # a2b 2026-11-12: J6 -> wire pads in the same holes
        if ($LASTEXITCODE) { throw "wirepads.py lib failed" }
        python (Join-Path $Repo "tools\sch_board_b.py")
        if ($LASTEXITCODE) { throw "sch_board_b.py failed" }
        python (Join-Path $Repo "tools\sch_board_fix.py") B         # board fix 2026-11-11 (DECISIONS.md)
        if ($LASTEXITCODE) { throw "sch_board_fix.py failed" }
        python (Join-Path $Repo "tools\sch_board_power.py") B       # r2a / s4a / s6a 2026-11-14: RET7, TLV1117LV, power LED DNP; t1a / ADR-2026-11-20-is-buffer TLV9004IPWR op-amps
        if ($LASTEXITCODE) { throw "sch_board_power.py failed" }
        python (Join-Path $Repo "tools\sch_digikey.py") B           # 2026-11-14: Digi-Key numbers for TBD fields
        if ($LASTEXITCODE) { throw "sch_digikey.py failed" }
        python (Join-Path $Repo "tools\sch_bom_fields.py") B        # 2026-11-16: order fields on every fitted part
        if ($LASTEXITCODE) { throw "sch_bom_fields.py failed" }
        python (Join-Path $Repo "tools\d2_tvs.py") lib               # ADR-2026-11-20-d2-move: DO-218 load-dump TVS footprint
        if ($LASTEXITCODE) { throw "d2_tvs.py lib failed" }
        python (Join-Path $Repo "tools\d2_tvs.py") sch Power.kicad_sch
        if ($LASTEXITCODE) { throw "d2_tvs.py sch failed" }
        python (Join-Path $Repo "tools\hw_protect.py") sch B          # hwprotect: NRST / VDDA caps, USB ESD, 125 C parts, freewheel diodes DNP
        if ($LASTEXITCODE) { throw "hw_protect.py sch failed" }
        python (Join-Path $Repo "tools\hw_5v_module.py") lib          # hw5v: 125 C 5 V module (TI SIL0010A land pattern)
        if ($LASTEXITCODE) { throw "hw_5v_module.py lib failed" }
        python (Join-Path $Repo "tools\hw_5v_module.py") sch B        # hw5v: LMZM23601V5 + caps in place of the TSR U13
        if ($LASTEXITCODE) { throw "hw_5v_module.py sch failed" }
    } finally { Pop-Location }

    & $Cli sch export netlist (Join-Path $B "dingoPDM-Max.kicad_sch") -o "$Out\board-b.net" | Out-Null
    python (Join-Path $Repo "tools\check_board_b.py") "$Out\board-b.net"
    if ($LASTEXITCODE) { throw "netlist check failed" }
    & $Cli sch erc (Join-Path $B "dingoPDM-Max.kicad_sch") --format json -o "$Out\erc.json" | Out-Null
    python -c "import json,collections;d=json.load(open(r'$Out\erc.json'));c=collections.Counter((v['severity'],v['type']) for s in d['sheets'] for v in s['violations']);print('ERC', sum(c.values()));[print(' ',k,n) for k,n in sorted(c.items())]"
    if ($SchOnly) { return }

    cmd /c "git show ${BaselineA}:hardware/board-a/DingoPDM.kicad_pcb > `"$Out\board-a-baseline.kicad_pcb`""
    Run-Py9 (Join-Path $Repo "tools\pcb_board_b.py") $Pcb "$Out\board-b.net" "$Out\board-a-baseline.kicad_pcb" (Join-Path $B "board-b-refs.json")
    $route = Join-Path $Repo "tools\route_board_b.py"
    if ((Test-Path $route) -and -not $NoRoute) { Run-Py9 $route $Pcb "$Out\board-b.net" }

    $tidy = Join-Path $Repo "tools\tidy_board_b.py"
    # reference/ is git-ignored: a worktree has none, so fall back to the main checkout's (git common dir), read only
    $Ref = Join-Path $Repo "reference"
    if (-not (Test-Path $Ref)) { $Ref = Join-Path (Split-Path (git -C $Repo rev-parse --path-format=absolute --git-common-dir 2>$null) -Parent) "reference" }
    if ((Test-Path $tidy) -and -not $NoRoute) { Run-Py9 $tidy $Pcb "$Out\board-b.net" (Join-Path $Ref "dingoPDM-Max\dingoPDM-Max\dingoPDM-Max.kicad_pcb") }
    Run-Py9 (Join-Path $Repo "tools\wirepads.py") pcb $Pcb J6         # a2b: Micro-Fit J6 -> wire pads, same 4 holes
    Run-Py9 (Join-Path $Repo "tools\pcb_board_power.py") $Pcb "$Out\board-b.net" B   # r2a / s4a / s6a / t1a: part fields, LED DNP
    Run-Py9 (Join-Path $Repo "tools\pcb_digikey.py") $Pcb "$Out\board-b.net"   # 2026-11-14: Digi-Key fields
    Run-Py9 (Join-Path $Repo "tools\pcb_bom_fields.py") $Pcb "$Out\board-b.net"   # 2026-11-16: order fields
    Run-Py9 (Join-Path $Repo "tools\pcb_hole_keepout.py") $Pcb                    # 2026-11-20 pcbverify: no pour under the sink posts
    Run-Py9 (Join-Path $Repo "tools\pcb_feed_board_b.py") $Pcb                   # ADR-2026-11-20-boardb-feed: In1 / In2 +12V, wider B.Cu, stitching
    Run-Py9 (Join-Path $Repo "tools\d2_tvs.py") pcb $Pcb B                       # ADR-2026-11-20-d2-move: D2 to its new spot + clamp copper
    Run-Py9 (Join-Path $Repo "tools\hw_protect.py") pcb $Pcb "$Out\board-b.net" B   # hwprotect: new parts placed + connected
    Run-Py9 (Join-Path $Repo "tools\hw_5v_module.py") pcb $Pcb "$Out\board-b.net" B   # hw5v: TSR out, 125 C module in its outline (last stage)

    Run-Py9 (Join-Path $Repo "tools\pcb_dfm_spark.py") $Pcb                    # dfm-spark 2026-11-30: small-part vias out of pads, refdes on silk (Wesley; Dan A1 a)
    Run-Py9 (Join-Path $Repo "tools\pcb_presfit_edge.py") $Pcb                 # presfit-edge 2026-12-01: outline grows so the 7461084 press-fit holes keep Wurth's 3 mm to the edge (Dan H2)
    Run-Py9 (Join-Path $Repo "tools\pcb_models_board_b.py") $Pcb               # orderprep 2026-11-22: U8-U11 3D body = Models/PG-TSDSO-24_bestguess.step (tools/tsdso24_model.py)
    Run-Py9 (Join-Path $Repo "tools\pcb_stackup.py") $Pcb B                    # orderprep 2026-11-22: stackup copper = the ordered copper (Dan c1 = a: 1 oz inner)
    # boardproof 2026-12-25 (Dan U1 a, ADR-2026-12-25-board-change-u1): last parts of the board, schematic stage after every other stage
    Push-Location $B
    try {
        python (Join-Path $Repo "tools\pf_pulldown.py") sch B                   # outputs 6 and 7 stay off while the MCU resets or is loaded
        if ($LASTEXITCODE) { throw "pf_pulldown.py sch failed" }
    } finally { Pop-Location }
    & $Cli sch export netlist (Join-Path $B "dingoPDM-Max.kicad_sch") -o "$Out\board-b-pf.net" | Out-Null
    Run-Py9 (Join-Path $Repo "tools\pf_pulldown.py") pcb $Pcb "$Out\board-b-pf.net" B
    Run-Py9 (Join-Path $Repo "tools\h1_ring.py") $Pcb                         # 4.6 mm ring at H1: 1.13 mm to the +12 V terminal
    # crack-safe caps 2027-01-02 (Dan U2 a, ADR-2027-01-01-board-change-u2): soft-termination capacitors on +12 V, order fields only, last
    Push-Location $B
    try {
        python (Join-Path $Repo "tools\cap_safe.py") sch B
        if ($LASTEXITCODE) { throw "cap_safe.py sch failed" }
    } finally { Pop-Location }
    & $Cli sch export netlist (Join-Path $B "dingoPDM-Max.kicad_sch") -o "$Out\board-b-caps.net" | Out-Null
    Run-Py9 (Join-Path $Repo "tools\cap_safe.py") pcb $Pcb "$Out\board-b-caps.net" B
    python (Join-Path $Repo "tools\drc_erc_waivers.py") B                      # drcclean 2026-11-23: DRC / ERC review stage (last; docs/drc-erc-review.md)
    if ($LASTEXITCODE) { throw "drc_erc_waivers.py B failed" }

    & $Cli pcb drc --schematic-parity --severity-all --format json -o "$Out\drc.json" $Pcb | Out-Null
    python -c "import json,collections;d=json.load(open(r'$Out\drc.json'));c=collections.Counter((v['severity'],v['type']) for v in d.get('violations',[]));print('DRC', sum(c.values()), '| unconnected', len(d.get('unconnected_items',[])), '| parity', len(d.get('schematic_parity',[])));[print(' ',k,n) for k,n in sorted(c.items())]"
    & $Cli pcb render $Pcb -o "$Out\top.png" --side top --width 1400 --height 1300 --quality basic | Out-Null
    & $Cli pcb render $Pcb -o "$Out\bottom.png" --side bottom --width 1400 --height 1300 --quality basic | Out-Null
} finally { Pop-Location }
