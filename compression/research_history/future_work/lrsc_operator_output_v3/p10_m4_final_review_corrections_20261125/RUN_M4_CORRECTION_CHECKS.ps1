$ErrorActionPreference = 'Stop'
$Root = 'D:\2111\future_work\lrsc_operator_output_v3\p10_m4_final_review_corrections_20261125'
$Python = 'D:\2111\future_work\lrsc_operator_output_v3\p10_m3b_real_regime\venv\Scripts\python.exe'
$JobRunner = Join-Path $Root 'scripts\run_with_windows_job.py'
$Limits = Get-Content -LiteralPath (Join-Path $Root 'P10_M4_RESOURCE_LIMITS.json') -Raw | ConvertFrom-Json
$RunId = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssZ')
$TempRoot = Join-Path $Root 'temp'
$Transcript = Join-Path $Root ("P10_M4_CORRECTION_CHECKS_{0}.txt" -f $RunId)
$UnitLog = Join-Path $Root ("P10_M4_CORRECTION_UNIT_TESTS_{0}.txt" -f $RunId)
$RuntimeEvidence = Join-Path $Root 'P10_M4_RUNTIME_PIN_CORRECTION_CHECK.json'
$RuntimeJobEvidence = Join-Path $Root ("P10_M4_WINDOWS_JOB_RUNTIME_PINS_{0}.json" -f $RunId)
$NativeJobEvidence = Join-Path $Root ("P10_M4_WINDOWS_JOB_NATIVE_SELECTOR_{0}.json" -f $RunId)
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw "Pinned existing Python not found: $Python" }
New-Item -ItemType Directory -Force -Path $TempRoot | Out-Null
$env:TEMP = $TempRoot
$env:TMP = $TempRoot
$env:TMPDIR = $TempRoot
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONNOUSERSITE = '1'
Set-Location -LiteralPath $Root
Start-Transcript -LiteralPath $Transcript -NoClobber | Out-Null
try {
  & $Python -c "import ast,json,pathlib; p=pathlib.Path('scripts'); [ast.parse(f.read_text(encoding='utf-8'), filename=str(f)) for f in p.glob('*.py')]; json.loads(pathlib.Path('P10_M4_PROTOCOL_SETTINGS.json').read_text(encoding='utf-8')); json.loads(pathlib.Path('P10_M4_RESOURCE_LIMITS.json').read_text(encoding='utf-8')); print('Python syntax and protocol/resource JSON: PASS')"
  if ($LASTEXITCODE -ne 0) { throw 'Syntax and settings validation failed.' }

  & $Python $JobRunner --memory-mib 512 --cwd $Root --evidence (Join-Path $Root ("P10_M4_WINDOWS_JOB_UNIT_TESTS_{0}.json" -f $RunId)) -- $Python (Join-Path $Root 'scripts\test_m4_preflight.py') *> $UnitLog
  $UnitExit = $LASTEXITCODE
  Get-Content -LiteralPath $UnitLog
  if ($UnitExit -ne 0) { throw 'Targeted preflight unit tests failed.' }

  & $Python $JobRunner --memory-mib $Limits.windows_job_memory_max_mib --cwd $Root --evidence $RuntimeJobEvidence -- $Python (Join-Path $Root 'scripts\verify_m4_runtime_pins.py') --evidence $RuntimeEvidence
  if ($LASTEXITCODE -ne 0) { throw 'Fresh runtime-pin verification failed closed; see runtime evidence.' }

  & $Python $JobRunner --memory-mib $Limits.windows_job_memory_max_mib --cwd $Root --evidence $NativeJobEvidence -- $Python (Join-Path $Root 'scripts\test_m4_native_selector_synthetic.py')
  if ($LASTEXITCODE -ne 0) { throw 'Targeted native selector test failed; see run evidence.' }
} finally {
  Stop-Transcript | Out-Null
}
