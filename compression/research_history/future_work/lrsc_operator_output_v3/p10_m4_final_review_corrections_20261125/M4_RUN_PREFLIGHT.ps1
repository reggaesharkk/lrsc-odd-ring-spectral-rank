$ErrorActionPreference = 'Stop'
$Root = 'D:\2111\future_work\lrsc_operator_output_v3\p10_m4_final_review_corrections_20261125'
$Python = 'D:\2111\future_work\lrsc_operator_output_v3\p10_m3b_real_regime\venv\Scripts\python.exe'
$TempRoot = Join-Path $Root 'temp'
$JobRunner = Join-Path $Root 'scripts\run_with_windows_job.py'
$ResourceLimits = Get-Content -LiteralPath (Join-Path $Root 'P10_M4_RESOURCE_LIMITS.json') -Raw | ConvertFrom-Json
$RunId = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssZ')
$RunLog = Join-Path $Root ("P10_M4_FINAL_REVIEW_PREFLIGHT_{0}.txt" -f $RunId)
$UnitTestLog = Join-Path $Root ("P10_M4_FINAL_REVIEW_UNIT_TESTS_{0}.txt" -f $RunId)
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw "Pinned existing Python not found: $Python" }
New-Item -ItemType Directory -Force -Path $TempRoot | Out-Null
$env:TEMP = $TempRoot
$env:TMP = $TempRoot
$env:TMPDIR = $TempRoot
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONNOUSERSITE = '1'
Set-Location -LiteralPath $Root
Start-Transcript -LiteralPath $RunLog -NoClobber | Out-Null
try {

& $Python -c "import ast,json,pathlib; p=pathlib.Path('scripts'); [ast.parse(f.read_text(encoding='utf-8'), filename=str(f)) for f in p.glob('*.py')]; json.loads(pathlib.Path('P10_M4_PROTOCOL_SETTINGS.json').read_text(encoding='utf-8')); json.loads(pathlib.Path('P10_M4_RESOURCE_LIMITS.json').read_text(encoding='utf-8')); print('Python syntax and protocol/resource JSON: PASS')"
if ($LASTEXITCODE -ne 0) { throw 'M4 source or settings syntax check failed.' }

& $Python $JobRunner --memory-mib 128 --cwd $Root --evidence (Join-Path $Root ("P10_M4_WINDOWS_JOB_SELFTEST_{0}.json" -f $RunId)) --self-test
if ($LASTEXITCODE -ne 0) { throw 'Windows Job Object memory self-test failed.' }

$WslEvidence = "/mnt/d/2111/future_work/lrsc_operator_output_v3/p10_m4_final_review_corrections_20261125/P10_M4_WSL_CGROUP_SELFTEST_$RunId.txt"
$WslScript = '/mnt/d/2111/future_work/lrsc_operator_output_v3/p10_m4_final_review_corrections_20261125/scripts/test_wsl_cgroup_limit.sh'
wsl.exe --exec bash $WslScript $WslEvidence
if ($LASTEXITCODE -ne 0) { throw 'WSL cgroup memory self-test failed.' }

& $Python $JobRunner --memory-mib 512 --cwd $Root -- $Python (Join-Path $Root 'scripts\test_m4_preflight.py') *> $UnitTestLog
$UnitTestExitCode = $LASTEXITCODE
Get-Content -LiteralPath $UnitTestLog
if ($UnitTestExitCode -ne 0) { throw 'Synthetic-only M4 preflight tests failed.' }

$SmokeRoot = Join-Path $Root 'synthetic_smoke'
New-Item -ItemType Directory -Force -Path $SmokeRoot | Out-Null
& $Python $JobRunner --memory-mib $ResourceLimits.windows_job_memory_max_mib --cwd $Root --evidence (Join-Path $Root ("P10_M4_WINDOWS_JOB_SMOKE_{0}.json" -f $RunId)) -- $Python (Join-Path $Root 'scripts\run_m4_synthetic_smoke.py') --output-parent $SmokeRoot
if ($LASTEXITCODE -ne 0) { throw 'End-to-end synthetic M4 benchmark smoke test failed.' }
} finally {
  Stop-Transcript | Out-Null
}
