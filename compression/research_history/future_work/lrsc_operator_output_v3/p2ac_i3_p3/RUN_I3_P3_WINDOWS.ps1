$ErrorActionPreference = 'Stop'
$package = 'D:\2111\future_work\lrsc_operator_output_v3\p2ac_i3_p3'
$out = 'D:\2111\results\lrsc_operator_output_v3\p2ac_i3_p3_windows_review'
$py = 'D:\2111\project\.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $py)) { throw 'Python env not found' }
if (!(Test-Path -LiteralPath "$package\i3_p3_gate.py")) { throw 'Package missing' }
if (Test-Path -LiteralPath $out) { throw 'Existing results; refusing overwrite' }
$env:PYTHONDONTWRITEBYTECODE='1'
& $py -B "$package\i3_p3_gate.py" --package $package --out $out
if ($LASTEXITCODE -ne 0) { throw 'I3-P3 review FAILED' }
Write-Host 'I3-P3 WINDOWS BUFFERED LOCAL INTEGRATION PASSED' -ForegroundColor Green
