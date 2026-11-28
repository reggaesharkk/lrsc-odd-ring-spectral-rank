$ErrorActionPreference = 'Stop'
$Root = 'D:\2111\future_work\lrsc_operator_output_v3\p10_m4_prefreeze_runtime_revision_20261125'
$Python = 'D:\2111\future_work\lrsc_operator_output_v3\p10_m3b_real_regime\venv\Scripts\python.exe'
$TempRoot = Join-Path $Root 'temp'
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw "Pinned existing Python not found: $Python" }
New-Item -ItemType Directory -Force -Path $TempRoot | Out-Null
$env:TEMP = $TempRoot
$env:TMP = $TempRoot
$env:TMPDIR = $TempRoot
$env:PYTHONDONTWRITEBYTECODE = '1'
Set-Location -LiteralPath $Root
& $Python -c "import ast,json,pathlib; p=pathlib.Path('scripts'); [ast.parse(f.read_text(encoding='utf-8'), filename=str(f)) for f in p.glob('*.py')]; json.loads(pathlib.Path('P10_M4_PROTOCOL_SETTINGS.json').read_text(encoding='utf-8')); print('Python syntax and protocol JSON: PASS')"
if ($LASTEXITCODE -ne 0) { throw 'M4 source or protocol syntax check failed.' }
& $Python scripts\test_m4_preflight.py
if ($LASTEXITCODE -ne 0) { throw 'Synthetic-only M4 preflight tests failed.' }
