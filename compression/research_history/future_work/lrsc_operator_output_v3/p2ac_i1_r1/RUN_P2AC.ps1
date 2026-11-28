param([string]$Root="D:\2111")
$ErrorActionPreference="Stop"
$py=Join-Path $Root 'project\.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $py)) { throw "Frozen Windows venv missing: $py" }
& $py -B "$PSScriptRoot\p2ac_stage.py" --root $Root
if ($LASTEXITCODE -ne 0) { throw "P2AC-I1-R1 offline integration failed. Preserve the traceback." }
Write-Host 'P2AC-I1-R1 WINDOWS OFFLINE INTEGRATION COMPLETE' -ForegroundColor Green
