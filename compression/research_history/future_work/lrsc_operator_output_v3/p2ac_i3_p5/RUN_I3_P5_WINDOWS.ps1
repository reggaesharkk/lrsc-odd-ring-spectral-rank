param([string]$Root = 'D:\2111')
$ErrorActionPreference = 'Stop'
$Package = Split-Path -Parent $MyInvocation.MyCommand.Path
$Out = Join-Path $Root 'results\lrsc_operator_output_v3\p2ac_i3_p5_windows_development'
$Python = Join-Path $Root 'project\.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $Python)) { throw 'Project Python not found' }
if (Test-Path -LiteralPath $Out) { throw 'Result directory already exists; refusing overwrite' }
$env:PYTHONDONTWRITEBYTECODE='1'
& $Python -B -m unittest discover -s $Package -p 'test_i3_p5_mechanism.py' -v
if ($LASTEXITCODE -ne 0) { throw 'P5 tests failed' }
& $Python -B (Join-Path $Package 'i3_p5_development_runner.py') --root $Root --package $Package --out $Out
if ($LASTEXITCODE -ne 0) { throw 'P5 development run failed' }
Write-Host 'P5 WINDOWS DEVELOPMENT STUDY COMPLETE - NOT PROSPECTIVE' -ForegroundColor Green
Write-Host "Evidence: $Out"
