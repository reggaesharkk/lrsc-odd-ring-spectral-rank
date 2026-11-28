param([string]$Root='D:\2111')
$ErrorActionPreference='Stop'
$Package=Split-Path -Parent $MyInvocation.MyCommand.Path
$Out=Join-Path $Root 'results\lrsc_operator_output_v3\p2ac_i3_p6_d2_windows_diagnostic'
$Py=Join-Path $Root 'project\.venv\Scripts\python.exe'
$P5=Join-Path $Root 'future_work\lrsc_operator_output_v3\p2ac_i3_p5\lrsc_p5_model.py'
$P6=Join-Path $Root 'future_work\lrsc_operator_output_v3\p2ac_i3_p6\p6_codec.py'
$Data=Join-Path $Root 'results\lrsc_operator_output_v3\p2_development\development_outputs.npy'
$Index=Join-Path $Root 'results\lrsc_operator_output_v3\p2_development\development_index.json'
$Cases=Join-Path $Root 'results\lrsc_operator_output_v3\p2ac_i3_p6_windows_development\P6_CASES.csv'
if (!(Test-Path -LiteralPath $Py)) {throw 'Python environment missing'}
if (Test-Path -LiteralPath $Out) {throw 'D2 output exists; refusing overwrite'}
$env:PYTHONDONTWRITEBYTECODE='1'
$env:OPENBLAS_NUM_THREADS='1'
& $Py -B "$Package\d2_runner.py" --development $Data --index $Index --p6-cases $Cases --p5-source $P5 --p6-source $P6 --out $Out
if ($LASTEXITCODE -ne 0) {throw 'P6-D2 diagnostic failed'}
& $Py -B "$Package\verify_d2_artifacts.py" --directory $Out
if ($LASTEXITCODE -ne 0) {throw 'P6-D2 output verification failed'}
Write-Host 'P6-D2 WINDOWS DEVELOPMENT DIAGNOSTIC VERIFIED' -ForegroundColor Green
