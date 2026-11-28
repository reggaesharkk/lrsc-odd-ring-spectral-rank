param(
  [Parameter(Mandatory=$true)][string]$Receipt,
  [Parameter(Mandatory=$true)][string]$StageRoot,
  [string]$OutputParent = 'D:\2111\future_work\lrsc_operator_output_v3\p10_m4_final_review_corrections_20261125\runs'
)
$ErrorActionPreference = 'Stop'
$Root = 'D:\2111\future_work\lrsc_operator_output_v3\p10_m4_final_review_corrections_20261125'
$Python = 'D:\2111\future_work\lrsc_operator_output_v3\p10_m3b_real_regime\venv\Scripts\python.exe'
$TempRoot = Join-Path $Root 'temp'
$ResourceLimits = Get-Content -LiteralPath (Join-Path $Root 'P10_M4_RESOURCE_LIMITS.json') -Raw | ConvertFrom-Json
foreach ($Path in @($Root, $Receipt, $StageRoot, $OutputParent)) {
  if ([System.IO.Path]::GetPathRoot([System.IO.Path]::GetFullPath($Path)) -ne 'D:\') { throw "All paths must remain on D:: $Path" }
}
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw "Pinned existing Python not found: $Python" }
New-Item -ItemType Directory -Force -Path $TempRoot | Out-Null
$env:TEMP = $TempRoot
$env:TMP = $TempRoot
$env:TMPDIR = $TempRoot
$env:PYTHONDONTWRITEBYTECODE = '1'
$RunId = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssZ')
$Evidence = Join-Path $Root ("P10_M4_WINDOWS_JOB_RUN_{0}.json" -f $RunId)
Set-Location -LiteralPath $Root
& $Python (Join-Path $Root 'scripts\run_with_windows_job.py') --memory-mib $ResourceLimits.windows_job_memory_max_mib --cwd $Root --evidence $Evidence -- $Python (Join-Path $Root 'scripts\run_m4_staged.py') --receipt $Receipt --stage-root $StageRoot --output-parent $OutputParent
if ($LASTEXITCODE -ne 0) { throw "P10-M4 staged harness exited $LASTEXITCODE; see $Evidence and run failure receipt." }
