param([Parameter(Mandatory=$true)][string]$Root)
$ErrorActionPreference = 'Stop'
$script = Join-Path $PSScriptRoot 'p2s_stage.py'
$python = Join-Path $Root 'project\.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw "Missing Python: $python" }
if (-not (Test-Path -LiteralPath $script)) { throw "Missing source: $script" }
& $python -B $script --root $Root
if ($LASTEXITCODE -ne 0) { throw "P2S synthetic integration failed." }
Write-Host 'P2S SYNTHETIC INTEGRATION COMPLETED; NOT FINAL PREREGISTRATION' -ForegroundColor Green
