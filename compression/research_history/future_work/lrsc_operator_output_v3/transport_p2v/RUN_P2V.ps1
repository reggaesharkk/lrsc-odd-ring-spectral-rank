param([Parameter(Mandatory=$true)][string]$Root)
$ErrorActionPreference = 'Stop'
$py = Join-Path $Root 'project\.venv\Scripts\python.exe'
$stage = Join-Path $PSScriptRoot 'p2v_stage.py'
if (-not (Test-Path -LiteralPath $py)) { throw "Python environment missing: $py" }
if (-not (Test-Path -LiteralPath $stage)) { throw "P2V stage script missing: $stage" }
& $py -B $stage --root $Root
if ($LASTEXITCODE -ne 0) { throw 'P2V offline transport preflight failed. Preserve output.' }
Write-Host 'P2V OFFLINE TRANSPORT REVIEW COMPLETE; PROSPECTIVE DATA NOT ACCESSED' -ForegroundColor Green
