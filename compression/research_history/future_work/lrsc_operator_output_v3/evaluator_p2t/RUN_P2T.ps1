param([Parameter(Mandatory=$true)][string]$Root)
$ErrorActionPreference = 'Stop'
$python = Join-Path $Root 'project\.venv\Scripts\python.exe'
$script = Join-Path $PSScriptRoot 'p2t_stage.py'
if (-not (Test-Path -LiteralPath $python)) { throw "Missing Python: $python" }
if (-not (Test-Path -LiteralPath $script)) { throw "Missing source: $script" }
& $python -B $script --root $Root
if ($LASTEXITCODE -ne 0) { throw 'P2T offline dry run failed.' }
Write-Host 'P2T SYNTHETIC EVALUATION ENGINE VERIFIED; NOT FINAL PREREGISTRATION' -ForegroundColor Green
