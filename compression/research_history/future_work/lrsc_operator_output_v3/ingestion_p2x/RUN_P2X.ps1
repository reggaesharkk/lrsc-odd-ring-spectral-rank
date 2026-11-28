param([Parameter(Mandatory=$true)][string]$Root)
$ErrorActionPreference = 'Stop'
$py = Join-Path $Root 'project\.venv\Scripts\python.exe'
$script = Join-Path $PSScriptRoot 'p2x_stage.py'
if (-not (Test-Path -LiteralPath $py)) { throw "Missing Python environment: $py" }
if (-not (Test-Path -LiteralPath $script)) { throw "Missing P2X script: $script" }
& $py -B $script --root $Root
if ($LASTEXITCODE -ne 0) { throw 'P2X offline ingestion preflight failed. Preserve the output.' }
Write-Host 'P2X OFFLINE INGESTION PREFLIGHT COMPLETE; NOT FINAL PREREGISTRATION' -ForegroundColor Green
