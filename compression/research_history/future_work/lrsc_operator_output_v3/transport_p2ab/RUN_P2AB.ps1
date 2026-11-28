param([Parameter(Mandatory=$true)][string]$Root)
$ErrorActionPreference = "Stop"
$py = Join-Path $Root 'project\.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $py)) { throw "Frozen Python environment missing" }
& $py -B (Join-Path $PSScriptRoot 'p2ab_stage.py') --root $Root
if ($LASTEXITCODE -ne 0) { throw "P2AB validation failed; preserve error and evidence" }
