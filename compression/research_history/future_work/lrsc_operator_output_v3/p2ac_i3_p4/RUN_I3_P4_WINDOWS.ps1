param([string]$Package=$PSScriptRoot,[string]$Out='D:\2111\results\lrsc_operator_output_v3\p2ac_i3_p4_windows_science',[string]$Python='D:\2111\project\.venv\Scripts\python.exe')
$ErrorActionPreference='Stop'
if (!(Test-Path -LiteralPath $Python)) { throw 'Project Python missing' }
if (Test-Path -LiteralPath $Out) { throw 'Results already exist; refusing overwrite' }
$env:PYTHONDONTWRITEBYTECODE='1'
& $Python -B "$Package\test_i3_p4_science.py"
if ($LASTEXITCODE -ne 0) { throw 'Unit tests failed' }
& $Python -B "$Package\i3_p4_science.py" --package $Package --out $Out
if ($LASTEXITCODE -ne 0) { throw 'Science audit failed' }
Write-Host 'I3-P4 WINDOWS SCIENTIFIC ATTRIBUTION REVIEW PASSED' -ForegroundColor Green
