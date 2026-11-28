param([string]$Root = 'D:\2111')
$ErrorActionPreference = 'Stop'
$py = Join-Path $Root 'project\.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $py)) { throw "Missing Python virtualenv: $py" }
Push-Location $PSScriptRoot
try {
    # Python's runner launches and captures unittest stdout and stderr separately.
    # No logging changes to historical output, no network or new-source access.
    & $py -B -m p2q.run_p2q --root $Root
    if ($LASTEXITCODE -ne 0) { throw "P2Q development comparator run failed (exit $LASTEXITCODE)" }
    Write-Host "`nP2Q COMPARATOR DEVELOPMENT VERIFIED" -ForegroundColor Green
    Write-Host 'P2Q is NOT a final preregistration or a new prospective study.'
}
finally { Pop-Location }
