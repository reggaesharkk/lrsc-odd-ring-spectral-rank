param([string] $OutputDir = "")
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $OutputDir) { $OutputDir = Join-Path $root 'P10_M2A_WINDOWS_EVIDENCE' }
& python -c "import numpy; print('NumPy',numpy.__version__)"
if ($LASTEXITCODE -ne 0) { throw 'NumPy required in your existing Python environment; no installation performed' }
& python (Join-Path $root 'run_m2a.py') --output $OutputDir
if ($LASTEXITCODE -ne 0) { throw 'P10-M2a failed' }
