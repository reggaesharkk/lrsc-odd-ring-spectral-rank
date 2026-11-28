$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$Work = $PSScriptRoot
Set-Location -LiteralPath $Work

$FinalOutputs = @(
    'P10_M3B_CASES.csv',
    'P10_M3B_ABLATION.csv',
    'P10_M3B_SUMMARY.json',
    'P10_M3B_ENVIRONMENT.json',
    'P10_M3B_TECHNICAL_REPORT.md',
    'P10_M3B_EVIDENCE_SHA256.txt'
)
$ExistingFinals = @($FinalOutputs | Where-Object { Test-Path -LiteralPath (Join-Path $Work $_) })
if ($ExistingFinals.Count -gt 0) {
    throw "Refusing to overwrite existing final evidence: $($ExistingFinals -join ', '). Start from a fresh, verified workspace copy."
}

$Python = Join-Path $Work 'venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $Python)) { throw "Missing D: local Python environment: $Python" }
$env:TEMP = Join-Path $Work 'temp'
$env:TMP = Join-Path $Work 'temp'
$env:TMPDIR = Join-Path $Work 'temp'
New-Item -ItemType Directory -Force -Path $env:TEMP | Out-Null

& $Python (Join-Path $Work 'scripts\audit_prepare.py')
if ($LASTEXITCODE -ne 0) { throw 'Input audit failed.' }
& $Python (Join-Path $Work 'scripts\test_m3b_local.py')
if ($LASTEXITCODE -ne 0) { throw 'Local codec/wire tests failed.' }
& $Python (Join-Path $Work 'scripts\regime_diagnostics.py')
if ($LASTEXITCODE -ne 0) { throw 'Pre-outcome regime diagnostics failed.' }

$WslWork = '/mnt/d/2111/future_work/lrsc_operator_output_v3/p10_m3b_real_regime'
$WslPython = "$WslWork/venv_wsl/bin/python"
& wsl.exe --cd $WslWork $WslPython "$WslWork/scripts/run_native_m3b.py" --taus 0.001
if ($LASTEXITCODE -ne 0) { throw 'Native full-series benchmark failed.' }

& $Python (Join-Path $Work 'scripts\run_classical_m3b.py') --taus 0.001
if ($LASTEXITCODE -ne 0) { throw 'Classical/selector benchmark failed.' }
& $Python (Join-Path $Work 'scripts\finalize_m3b.py')
if ($LASTEXITCODE -ne 0) { throw 'Final evidence assembly/verification failed.' }

Write-Host "PASS: P10-M3b completed in $Work"
