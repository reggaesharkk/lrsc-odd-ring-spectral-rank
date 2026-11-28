param([string]$Root='D:\2111')
$ErrorActionPreference='Stop'
$package = Split-Path -Parent $MyInvocation.MyCommand.Path
$out = Join-Path $Root 'results\lrsc_operator_output_v3\p8_windows_archive_repack'
$py = Join-Path $Root 'project\.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $py)) { throw 'Python project environment missing' }
if (Test-Path -LiteralPath $out) { throw 'P8 Windows result already exists: refusing overwrite' }
$env:PYTHONDONTWRITEBYTECODE='1'
& $py -B -m unittest discover -s $package -p 'test_p8_archive_repack.py' -v
if ($LASTEXITCODE -ne 0) { throw 'P8 test suite failed' }
& $py -B "$package\p8_archive_repack.py" --package $package --out $out
if ($LASTEXITCODE -ne 0) { throw 'P8 repacking experiment failed' }
Write-Host 'P8 WINDOWS ARCHIVED STREAM REPACKING VERIFIED - NOT PROSPECTIVE' -ForegroundColor Green
Write-Host "Evidence: $out"
