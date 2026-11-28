param([string]$Root="D:\2111")
$ErrorActionPreference = 'Stop'
$Work = $PSScriptRoot
$Py = Join-Path $Root 'project\.venv\Scripts\python.exe'
$Out = Join-Path $Root 'results\lrsc_operator_output_v3\p2ac_i3_p6_windows_development'
if (-not (Test-Path -LiteralPath $Py)) { throw 'Original project Python environment missing' }
if (Test-Path -LiteralPath $Out) { throw 'P6 output already exists; refusing overwrite' }
$env:PYTHONDONTWRITEBYTECODE='1'
& $Py -B -m unittest discover -s $Work -p 'test_p6_codec.py' -v
if ($LASTEXITCODE -ne 0) { throw 'P6 selftests failed' }
& $Py -B (Join-Path $Work 'p6_stage.py') --root $Root --package $Work --out $Out
if ($LASTEXITCODE -ne 0) { throw 'P6 Windows development evaluation FAILED' }
Write-Host 'P6 WINDOWS DEVELOPMENT COMPLETE (NOT PREREGISTERED)' -ForegroundColor Green
Write-Host "Evidence: $Out"
