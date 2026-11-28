param(
  [string]$Root = 'D:\2111',
  [string]$Out = ''
)
$ErrorActionPreference = 'Stop'
if ([string]::IsNullOrWhiteSpace($Out)) {
    $Out = Join-Path $Root 'results\lrsc_operator_output_v3\p2ac_i3_p0_windows_review'
}
$python = Join-Path $Root 'project\.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { throw "Pinned Python not found: $python" }
if (Test-Path -LiteralPath $Out) { throw "Existing I3 evidence directory; refusing overwrite: $Out" }
& $python -B (Join-Path $PSScriptRoot 'p2ac_i3_offline_gate.py') `
  --package $PSScriptRoot --root $Root --out $Out
if ($LASTEXITCODE -ne 0) { throw 'I3 source gate or offline tests failed; inspect the error without rewriting history' }
Write-Host 'I3-P0 WINDOWS OFFLINE REVIEW COMPLETE. PROSPECTIVE GET BLOCKED.' -ForegroundColor Green
