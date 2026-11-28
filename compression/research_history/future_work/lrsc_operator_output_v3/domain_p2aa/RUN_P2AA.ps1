param([Parameter(Mandatory=$true)][string]$Root)
$ErrorActionPreference = 'Stop'
$py = Join-Path $Root 'project\.venv\Scripts\python.exe'
$script = Join-Path $PSScriptRoot 'p2aa_stage.py'
if (-not (Test-Path -LiteralPath $py)) { throw "Missing Python environment: $py" }
if (-not (Test-Path -LiteralPath $script)) { throw "Missing P2AA runner: $script" }
& $py -B $script --root $Root
if ($LASTEXITCODE -ne 0) { throw 'P2AA domain gate FAILED; retain previous artifacts' }
Write-Host 'P2AA DOMAIN POLICY REVIEW COMPLETE; NOT FINAL PREREGISTRATION' -ForegroundColor Green
