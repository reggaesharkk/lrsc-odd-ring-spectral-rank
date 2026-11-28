param([string]$Root = "D:\2111")
$ErrorActionPreference = "Stop"
$work = Join-Path $Root "future_work\lrsc_operator_output_v3\p2ac_i3_p2"
$out = Join-Path $Root "results\lrsc_operator_output_v3\p2ac_i3_p2_windows_review"
$py = Join-Path $Root "project\.venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $py)) { throw "Python venv not found" }
& $py -B "$work\i3_p2_gate.py" --root $Root --package $work --out $out
if ($LASTEXITCODE -ne 0) { throw "I3-P2 offline review failed" }
Write-Host "I3-P2 WINDOWS LOCAL OFFLINE CUSTODY REVIEW COMPLETE; PROSPECTIVE GET BLOCKED" -ForegroundColor Green
