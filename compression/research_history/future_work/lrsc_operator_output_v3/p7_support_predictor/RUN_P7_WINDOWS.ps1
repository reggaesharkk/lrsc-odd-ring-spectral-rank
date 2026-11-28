param([string]$Root='D:\2111')
$ErrorActionPreference='Stop'
$P=Split-Path -Parent $MyInvocation.MyCommand.Path
$Python=Join-Path $Root 'project\.venv\Scripts\python.exe'
$Out=Join-Path $Root 'results\lrsc_operator_output_v3\p7_development_support_predictor_windows'
if (!(Test-Path -LiteralPath $Python)){throw 'Original project Python not found'}
if (Test-Path -LiteralPath $Out){throw 'Output exists; refusing overwrite'}
$env:PYTHONDONTWRITEBYTECODE='1'
& $Python -B -m unittest discover -s $P -p 'test_p7_codec.py' -v
if ($LASTEXITCODE -ne 0){throw 'P7 unit tests failed'}
& $Python -B (Join-Path $P 'p7_runner.py') --root $Root --package $P --out $Out
if ($LASTEXITCODE -ne 0){throw 'P7 study failed'}
Write-Host 'P7 WINDOWS DEVELOPMENT SUPPORT STUDY PASSED' -ForegroundColor Green
Write-Host "Evidence: $Out"
