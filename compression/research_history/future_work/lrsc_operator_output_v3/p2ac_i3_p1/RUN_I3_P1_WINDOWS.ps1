param([string]$Root='D:\2111')
$ErrorActionPreference='Stop'
$Here=Split-Path -Parent $MyInvocation.MyCommand.Path
$Py=Join-Path $Root 'project\.venv\Scripts\python.exe'
$Out=Join-Path $Root 'results\lrsc_operator_output_v3\p2ac_i3_p1_windows_review'
if (-not (Test-Path -LiteralPath $Py)) { throw "Python missing: $Py" }
if (Test-Path -LiteralPath $Out) { throw "Output exists, refusing overwrite: $Out" }
& $Py -B (Join-Path $Here 'i3_p1_gate.py') --root $Root --package $Here --out $Out
if ($LASTEXITCODE -ne 0) { throw 'I3-P1 local TLS suite failed; preserve error.' }
Write-Host "I3-P1 WINDOWS LOCAL TLS COMPLETE — NO PUBLIC ACQUISITION" -ForegroundColor Green
