param([string] $OutputDir = "")
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $OutputDir) { $OutputDir = Join-Path $root 'P10_M0_WINDOWS_EVIDENCE' }
$py = Get-Command python -ErrorAction Stop
& $py.Source (Join-Path $root 'run_m0.py') --output $OutputDir
if ($LASTEXITCODE -ne 0) { throw 'P10-M0 Python tests failed' }
Write-Host 'P10-M0 WINDOWS PREFLIGHT PASSED' -ForegroundColor Green
