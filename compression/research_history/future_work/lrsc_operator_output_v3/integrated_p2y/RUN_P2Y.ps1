param([Parameter(Mandatory=$true)][string]$Root)
$ErrorActionPreference = 'Stop'
$py = Join-Path $Root 'project\.venv\Scripts\python.exe'
$script = Join-Path $PSScriptRoot 'p2y_stage.py'
if (-not (Test-Path -LiteralPath $py)) { throw "Missing Python venv: $py" }
if (-not (Test-Path -LiteralPath $script)) { throw "Missing P2Y script: $script" }
& $py -B $script --root $Root
if ($LASTEXITCODE -ne 0) { throw 'P2Y offline integration FAILED; do not change frozen sources.' }
Write-Host 'P2Y OFFLINE INTEGRATION COMPLETE; FINAL PREREGISTRATION STILL OPEN' -ForegroundColor Green
