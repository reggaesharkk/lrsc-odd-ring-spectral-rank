param([Parameter(Mandatory=$true)][string]$Root)
$ErrorActionPreference = 'Stop'
$py = Join-Path $Root 'project\.venv\Scripts\python.exe'
$script = Join-Path $PSScriptRoot 'p2z_stage.py'
if (-not (Test-Path -LiteralPath $py)) { throw "Missing Python environment: $py" }
if (-not (Test-Path -LiteralPath $script)) { throw "Missing P2Z runner: $script" }
& $py -B $script --root $Root
if ($LASTEXITCODE -ne 0) { throw 'P2Z offline semantic gate FAILED; do not modify prior evidence' }
Write-Host 'P2Z OFFLINE POLICY RECONCILIATION COMPLETE; FINAL PREREGISTRATION NOT FROZEN' -ForegroundColor Green
