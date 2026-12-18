# Export board-ONE.step (the one-board PCB) for the one-board enclosure copy, the same way enclosure\v2c\src\export_boards.ps1
# exports board A / B (that script is not changed). hardware\ is only READ: the board is copied to a scratch folder with the
# union of the model folders its ${KIPRJMOD}/Models paths need (board A stock + own models, board B models), and exported there.
# Usage (PowerShell 5.1, DansPC):  powershell -ExecutionPolicy Bypass -File enclosure\one-board\export_one_board.ps1 [-Out <folder>]
# Default output: <repo root>\.claude\cache\enclosure\boards\board-ONE.step (git-ignored, beside the v2c board STEPs).
param([string]$Out = "")
$ErrorActionPreference = "Continue"
$src = Split-Path -Parent $MyInvocation.MyCommand.Path
$wt = (Resolve-Path (Join-Path $src "..\..")).Path
$common = (& git -C $wt rev-parse --path-format=absolute --git-common-dir 2>$null)
$root = Split-Path -Parent $common
if (-not $Out) { $Out = Join-Path $root ".claude\cache\enclosure\boards" }
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$kc = "C:\Users\danie\AppData\Local\Programs\KiCad\10.0"
$cli = Join-Path $kc "bin\kicad-cli.exe"
$lib = Join-Path $kc "share\kicad\3dmodels"
$sha = (& git -C $wt rev-parse --short HEAD 2>$null)
$log = Join-Path $Out "export-one.log"
"export_one_board.ps1 $(Get-Date -Format s) commit $sha kicad-cli $(& $cli --version)" | Set-Content $log
$tmp = Join-Path $Out "_src\board-ONE"
Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path (Join-Path $tmp "Models") | Out-Null
Copy-Item (Join-Path $wt "hardware\one-board\one-board.kicad_pcb"), (Join-Path $wt "hardware\one-board\one-board.kicad_pro") $tmp
foreach ($m in (Join-Path $root "reference\dingoPDM\DingoPDM\Models"), (Join-Path $wt "hardware\board-a\Models"), (Join-Path $wt "hardware\board-b-max\Models")) {
  if (Test-Path $m) { Copy-Item (Join-Path $m "*") (Join-Path $tmp "Models") -Recurse -Force } else { "missing model folder $m" | Add-Content $log }
}
$pf = Join-Path $tmp "one-board.kicad_pcb"; $libf = $lib -replace '\\', '/'
$t = [IO.File]::ReadAllText($pf)
$t = [regex]::Replace($t, '\$\{KICAD(6|7|8|9|10)_3DMODEL_DIR\}', $libf)
$t = [regex]::Replace($t, '(\(model "' + [regex]::Escape($libf) + '[^"]*)\.wrl"', '$1.step"')
[IO.File]::WriteAllText($pf, $t)
$o = Join-Path $Out "board-ONE.step"
& $cli pcb export step --force --subst-models -o $o $pf 2>&1 | Out-File -Append -Encoding utf8 $log
"board-ONE.step rc=$LASTEXITCODE sha256=$((Get-FileHash $o -Algorithm SHA256).Hash) from hardware\one-board\one-board.kicad_pcb @ $sha" | Add-Content $log
Remove-Item (Join-Path $Out "_src") -Recurse -Force -ErrorAction SilentlyContinue
Get-Content $log | Select-String -Pattern 'rc=|export_one|rror|not found|Cannot|missing' | ForEach-Object { $_.Line }
