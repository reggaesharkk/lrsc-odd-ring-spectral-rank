param(
    [string]$Root = "D:\2111"
)
$ErrorActionPreference = "Stop"
$package = $PSScriptRoot
$py = Join-Path $Root "project\.venv\Scripts\python.exe"
$out = Join-Path $Root "results\lrsc_operator_output_v3\p2m_portable"

if (-not (Test-Path -LiteralPath $py)) {
    throw "Python venv missing: $py"
}
if (Test-Path -LiteralPath $out) {
    throw "P2M output already exists. Refusing overwrite: $out"
}

# Portability hash and archived-reference gate, no D: source imports.
& $py -B (Join-Path $package "verify_package.py")
if ($LASTEXITCODE -ne 0) { throw "P2M package hash verification failed" }

# Unit tests write their log to stdout, not PowerShell's error stream.
$testLines = @(& $py -B (Join-Path $package "run_tests.py"))
$testExit = $LASTEXITCODE
$testLines | ForEach-Object { Write-Host $_ }
if ($testExit -ne 0 -or
    -not (($testLines -join "`n") -match 'P2M TEST GATE: 24/24; failures=0; errors=0')) {
    throw "P2M portable tests failed. No benchmark result is valid."
}

# Rebuild the previously explored P2F inputs from locally archived source CSVs.
# The replay harness checks each input FP64 SHA against P2J before encoding.
& $py -B (Join-Path $package "replay_development.py") `
    --root $Root `
    --out $out
if ($LASTEXITCODE -ne 0) {
    throw "P2M exact 142-input replay failed. Preserve error and investigate."
}

$testLines | Set-Content -LiteralPath (Join-Path $out "p2m_tests_console.txt") -Encoding UTF8

$summary = Get-Content (Join-Path $out "p2m_summary.json") -Raw | ConvertFrom-Json
$rows = @(Import-Csv (Join-Path $out "p2m_cases.csv"))
if ($summary.cases -ne 142 -or
    $summary.encoded_bytes -ne 12251 -or
    $summary.exact_encoded_byte_matches -ne 142 -or
    $summary.decoded_fp64_fingerprint_matches -ne 142 -or
    $summary.corruption_rejections -ne 142 -or
    $summary.final_holdouts_evaluated -ne 0 -or
    $summary.candidate_frozen -ne $false -or
    $rows.Count -ne 142) {
    throw "P2M verification summary did not meet contract."
}

# Verify newly written winner files before sealing evidence.
foreach ($row in $rows) {
    $stream = Join-Path $out ("winner_streams\{0:D4}.bin" -f [int]$row.index)
    if ((Get-Item -LiteralPath $stream).Length -ne [int]$row.encoded_bytes) {
        throw "P2M encoded size mismatch: $stream"
    }
    if ((Get-FileHash -LiteralPath $stream -Algorithm SHA256).Hash -ne $row.stream_sha256) {
        throw "P2M encoded hash mismatch: $stream"
    }
    if ([double]$row.relative_l2 -gt 0.001 -or [double]$row.relative_l2 -lt 0) {
        throw "P2M reconstruction tolerance mismatch: $stream"
    }
}

# New immutable evidence manifest: sources, verified tests, results, streams.
$files = @(
    "$package\lrsc_p2m\encoder.py",
    "$package\lrsc_p2m\decoder.py",
    "$package\lrsc_p2m\metric.py",
    "$package\replay_development.py",
    "$package\run_tests.py",
    "$package\verify_package.py",
    "$package\SHA256SUMS.txt",
    "$out\p2m_summary.json",
    "$out\p2m_cases.csv",
    "$out\p2m_replay_console.txt",
    "$out\p2m_tests_console.txt"
)
$files += @(Get-ChildItem (Join-Path $out "winner_streams") -File |
    Sort-Object Name | Select-Object -ExpandProperty FullName)

$manifest = Join-Path $out "P2M_EVIDENCE_SHA256.csv"
$records = @(foreach ($file in $files) {
    [pscustomobject]@{
        Path = $file
        SHA256 = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash
    }
})
$records | Export-Csv -LiteralPath $manifest -NoTypeInformation -Encoding UTF8
$verified=0
foreach ($record in Import-Csv -LiteralPath $manifest) {
    if ((Get-FileHash -LiteralPath $record.Path -Algorithm SHA256).Hash -ne $record.SHA256) {
        throw "P2M evidence mismatch: $($record.Path)"
    }
    $verified++
}
if ($verified -ne 153) {
    throw "Unexpected P2M manifest record count: $verified"
}
Write-Host "`nP2M PORTABLE WINDOWS REPLAY VERIFIED" -ForegroundColor Green
Write-Host "Unit tests: 24/24"
Write-Host "Bit-exact replay: 142/142"
Write-Host "Serialized bytes: 12251"
Write-Host "Evidence hashes: $verified/153"
Write-Host "Final holdouts: NOT EVALUATED"
Write-Host "Production status: NOT FROZEN"
Write-Host "Results: $out"
