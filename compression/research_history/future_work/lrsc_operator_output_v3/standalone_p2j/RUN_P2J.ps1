param([string]$Root = "D:\2111", [string]$PackageDir)
$ErrorActionPreference = 'Stop'
if (-not $PackageDir) { $PackageDir = $PSScriptRoot }
$py = Join-Path $Root 'project\.venv\Scripts\python.exe'
$out = Join-Path $Root 'results\lrsc_operator_output_v3\p2j_engineering'
if (-not (Test-Path -LiteralPath $py)) { throw "Missing Python: $py" }
if (Test-Path -LiteralPath $out) { throw "P2J output exists: $out" }

# Verify every source included in the ZIP, before executing it.
$manifest = Join-Path $PackageDir 'SHA256SUMS.txt'
$lines = @(Get-Content -LiteralPath $manifest)
if ($lines.Count -ne 9) { throw 'P2J source manifest incomplete' }
foreach ($line in $lines) {
    if ($line -notmatch '^([0-9a-f]{64})  ([A-Za-z0-9_.-]+)$') { throw "Invalid source manifest entry: $line" }
    $expected = $Matches[1]
    $file = Join-Path $PackageDir $Matches[2]
    if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $expected) {
        throw "P2J source SHA256 mismatch: $file"
    }
}
& $py -c "import numpy,zstandard; print('Required dependencies present')"
if ($LASTEXITCODE -ne 0) { throw 'Install numpy and zstandard in existing project venv' }

$sourceFiles = @('p2j_metric.py','p2j_decoder.py','p2j_encoder.py','run_p2j.py','test_p2j.py','run_tests.py')
foreach ($file in $sourceFiles) {
    & $py -m py_compile (Join-Path $PackageDir $file)
    if ($LASTEXITCODE -ne 0) { throw "Syntax invalid: $file" }
}

# Test log created only after actual subprocess reports successful unittest.
$unitText = & $py (Join-Path $PackageDir 'run_tests.py')
$testExit = $LASTEXITCODE
$unitText | ForEach-Object { Write-Host $_ }
if ($testExit -ne 0 -or (($unitText -join "`n") -notmatch 'Ran 20 tests') -or
    (($unitText -join "`n") -notmatch '(?m)^OK\s*$')) {
    throw 'P2J source tests failed'
}

# P2J runner creates its own result directory after verifying all history.
$runner = Join-Path $PackageDir 'run_p2j.py'
$runText = & $py $runner --root $Root --out $out
$runExit = $LASTEXITCODE
$runText | ForEach-Object { Write-Host $_ }
if ($runExit -ne 0) { throw 'P2J 142-case replay failed (see stdout above)' }

$unitText | Set-Content -LiteralPath (Join-Path $out 'unit_tests_console.txt') -Encoding UTF8
$runText | Set-Content -LiteralPath (Join-Path $out 'p2j_console.txt') -Encoding UTF8
$report = Get-Content (Join-Path $out 'p2j_summary.json') -Raw | ConvertFrom-Json
$rows = @(Import-Csv (Join-Path $out 'p2j_cases.csv'))
if ($report.status -ne 'P2J_ENGINEERING_REPLAY_NOT_FINAL' -or
    $report.cases -ne 142 -or $report.final_holdout_cases_evaluated -ne 0 -or
    $report.replayed_bytes -ne 12251 -or $rows.Count -ne 142 -or
    $report.decoder_agreement -ne 142 -or $report.corruption_rejection -ne 142) {
    throw 'P2J result gate failed'
}

# Hash all package source, three report files, and 142 binary streams.
$files = @($sourceFiles | ForEach-Object { Join-Path $PackageDir $_ })
$files += @(Join-Path $PackageDir 'RUN_P2J.ps1')
$files += @(Join-Path $PackageDir 'README.md')
$files += @(Join-Path $PackageDir 'CONTRACT.json')
$files += @(
    (Join-Path $out 'p2j_cases.csv'),
    (Join-Path $out 'p2j_summary.json'),
    (Join-Path $out 'p2j_console.txt'),
    (Join-Path $out 'unit_tests_console.txt')
)
$files += @(Get-ChildItem (Join-Path $out 'winner_streams') -File | Select-Object -ExpandProperty FullName)
if ($files.Count -ne 155) { throw "Unexpected evidence count: $($files.Count)" }
$records = @($files | ForEach-Object {
    [pscustomobject]@{ Path=$_; SHA256=(Get-FileHash -LiteralPath $_ -Algorithm SHA256).Hash }
})
$evidence = Join-Path $out 'P2J_EVIDENCE_SHA256.csv'
$records | Export-Csv -LiteralPath $evidence -NoTypeInformation -Encoding UTF8
$checked = 0
foreach ($entry in Import-Csv -LiteralPath $evidence) {
    if ((Get-FileHash -LiteralPath $entry.Path -Algorithm SHA256).Hash -ne $entry.SHA256) {
        throw "Evidence digest mismatch: $($entry.Path)"
    }
    $checked++
}
Write-Host "`nP2J ENGINEERING REPLAY VERIFIED" -ForegroundColor Green
Write-Host 'Tests: 20/20'
Write-Host "Streams: $($rows.Count)/142"
Write-Host "Evidence SHA256: $checked/155"
Write-Host 'P2H reference bytes: 12251'
Write-Host 'Independent decoder agrees: 142/142'
Write-Host 'Final holdouts: NOT EVALUATED'
Write-Host 'Candidate: NOT FROZEN'
Write-Host "Evidence: $out"
