param([string] $OutputDir = "")
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $OutputDir) { $OutputDir = Join-Path $root 'P10_M1_WINDOWS_EVIDENCE' }
& python (Join-Path $root 'run_m1.py') --output $OutputDir
if ($LASTEXITCODE -ne 0) { throw 'P10-M1 failed' }
