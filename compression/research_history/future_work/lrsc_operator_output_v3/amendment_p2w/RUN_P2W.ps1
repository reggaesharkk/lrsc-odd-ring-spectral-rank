param([Parameter(Mandatory=$true)][string]$Root)
$ErrorActionPreference = 'Stop'
$py = Join-Path $Root 'project\.venv\Scripts\python.exe'
$script = Join-Path $PSScriptRoot 'p2w_stage.py'
if (-not (Test-Path -LiteralPath $py)) { throw "Missing Python virtual environment: $py" }
if (-not (Test-Path -LiteralPath $script)) { throw "P2W stage missing" }
& $py -B $script --root $Root
if ($LASTEXITCODE -ne 0) { throw 'P2W stage failed; preserve the log' }
Write-Host 'P2W OFFLINE REVIEW COMPLETE — GET NOT AUTHORIZED' -ForegroundColor Green
