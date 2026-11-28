param([Parameter(Mandatory=$true)][string]$Root)
$ErrorActionPreference = 'Stop'
$py = Join-Path $Root 'project\.venv\Scripts\python.exe'
$script = Join-Path $PSScriptRoot 'p2u_stage.py'
if (-not (Test-Path -LiteralPath $py)) { throw "Python venv missing: $py" }
if (-not (Test-Path -LiteralPath $script)) { throw "P2U script missing" }
& $py -B $script --root $Root
if ($LASTEXITCODE -ne 0) { throw "P2U stage failed. Preserve the Python error." }
Write-Host 'P2U OFFLINE ACQUISITION REVIEW COMPLETE, NOT FINAL PREREGISTRATION' -ForegroundColor Green
