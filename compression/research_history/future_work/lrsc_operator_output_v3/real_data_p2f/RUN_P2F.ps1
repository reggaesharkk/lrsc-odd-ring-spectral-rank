param([string]$Root = "D:\2111")
$ErrorActionPreference = "Stop"

$work = Join-Path $Root "future_work\lrsc_operator_output_v3\real_data_p2f"
$raw = Join-Path $work "source_snapshots"
$out = Join-Path $Root "results\lrsc_operator_output_v3\p2f_real_data"
$py = Join-Path $Root "project\.venv\Scripts\python.exe"
$p2b = Join-Path $Root "results\lrsc_operator_output_v3\p2_baselines\V3_P2B_EVIDENCE_SHA256_VERIFIED.csv"
$p2c = Join-Path $Root "results\lrsc_operator_output_v3\p2_candidate\V3_P2C_EVIDENCE_SHA256.csv"

function Check-SHA256Manifest([string]$Manifest, [int]$ExpectedCount) {
    if (-not (Test-Path -LiteralPath $Manifest)) { throw "Missing manifest: $Manifest" }
    $entries = @(Import-Csv -LiteralPath $Manifest)
    if ($entries.Count -ne $ExpectedCount) { throw "Unexpected entry count in $Manifest" }
    foreach ($entry in $entries) {
        if (-not (Test-Path -LiteralPath $entry.Path)) { throw "Missing prior file: $($entry.Path)" }
        $actual = (Get-FileHash -LiteralPath $entry.Path -Algorithm SHA256).Hash
        if ($actual -ne $entry.SHA256) { throw "Prior evidence mismatch: $($entry.Path)" }
    }
    Write-Host "Verified previous manifest: $ExpectedCount records" -ForegroundColor Cyan
}

if (-not (Test-Path -LiteralPath $py)) { throw "Project Python not found: $py" }
if (Test-Path -LiteralPath $out) { throw "P2F output already exists; refusing overwrite: $out" }
if (Test-Path -LiteralPath $raw) { throw "P2F raw snapshot folder already exists; refusing overwrite: $raw" }

# Verify the standalone experiment files against the package's internal lock.
$packageLock = Join-Path $work "SHA256SUMS.txt"
$packageEntries = @(Get-Content -LiteralPath $packageLock | Where-Object { $_.Trim() -ne "" })
if ($packageEntries.Count -ne 5) { throw "Package source lock must contain five entries" }
foreach ($line in $packageEntries) {
    if ($line -notmatch '^([a-f0-9]{64})  ([A-Za-z0-9_.-]+)$') { throw "Bad package lock line" }
    $expected = $Matches[1]
    $name = $Matches[2]
    $path = Join-Path $work $name
    if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $expected) {
        throw "Package source hash mismatch: $name"
    }
}

Check-SHA256Manifest $p2b 105
Check-SHA256Manifest $p2c 133

# Frozen P2B requires numpy and zstandard, P2C requires numpy.
& $py -c "import numpy, zstandard; print('Dependencies OK')"
if ($LASTEXITCODE -ne 0) { throw "Missing dependencies: numpy/zstandard" }
& $py -m py_compile (Join-Path $work "run_p2f.py")
if ($LASTEXITCODE -ne 0) { throw "P2F source syntax invalid" }

& $py (Join-Path $work "run_p2f.py") --self-test |
    Tee-Object (Join-Path $work "self_test_console.txt")
if ($LASTEXITCODE -ne 0) { throw "P2F self-tests failed" }
if ((Get-Content (Join-Path $work "self_test_console.txt") -Raw) -notmatch 'PASS: P2F eight deterministic local tests') {
    throw "P2F self-test success marker not found"
}

# Download only the declared CSV files; preserve exact bytes and receipts.
New-Item -ItemType Directory -Path $raw | Out-Null
$spec = Get-Content (Join-Path $work "SOURCE_SPECS.json") -Raw | ConvertFrom-Json
if ($spec.sources.Count -ne 3) { throw "Expected three registered sources" }
$receipts = @()
foreach ($source in $spec.sources) {
    $target = Join-Path $raw $source.filename
    if (Test-Path -LiteralPath $target) { throw "Source file already exists: $target" }
    Write-Host "Downloading $($source.id) from $($source.url)" -ForegroundColor Cyan
    Invoke-WebRequest -Uri $source.url -OutFile $target -TimeoutSec 90 -UseBasicParsing
    $length = (Get-Item -LiteralPath $target).Length
    if ($length -lt 1000) { throw "Source file too short: $target ($length bytes)" }
    $receipts += [pscustomobject]@{
        SourceId = $source.id
        Filename = $source.filename
        URL = $source.url
        DownloadedUTC = [DateTime]::UtcNow.ToString('o')
        Bytes = $length
        SHA256 = (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash
    }
}
$receipts | Export-Csv (Join-Path $raw "source_receipts.csv") -NoTypeInformation -Encoding UTF8

# The Python process reads only archived CSV snapshots. It never fetches data.
& $py (Join-Path $work "run_p2f.py") `
    --root $Root --work $work --out $out --raw $raw |
    Tee-Object (Join-Path $work "run_console.txt")
if ($LASTEXITCODE -ne 0) { throw "P2F real-source experiment failed" }

Copy-Item (Join-Path $work "run_console.txt") (Join-Path $out "p2f_console.txt")
$report = Get-Content (Join-Path $out "p2f_summary.json") -Raw | ConvertFrom-Json
$rows = @(Import-Csv (Join-Path $out "p2f_cases.csv"))
$valid = @($rows | Where-Object { $_.status -eq "encoded" })

if ($report.status -ne "V3_P2F_EXTERNAL_SOURCES_EXPLORATORY_NOT_FINAL" -or
    $report.window_slots -ne $rows.Count -or
    $report.encoded_windows -ne $valid.Count -or
    $report.final_test_windows_evaluated -ne 0 -or
    $report.candidate_frozen -ne $false) {
    throw "P2F experiment scope verification failed"
}
$streams = @(Get-ChildItem (Join-Path $out "winner_streams") -File)
if ($streams.Count -ne $valid.Count) { throw "Encoded stream count mismatch" }
foreach ($r in $valid) {
    $name = "{0:D4}.bin" -f [int]$r.index
    $path = Join-Path (Join-Path $out "winner_streams") $name
    if ((Get-Item -LiteralPath $path).Length -ne [int]$r.best_bytes) {
        throw "Encoded byte count mismatch: $name"
    }
    if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $r.winner_sha256) {
        throw "Encoded stream SHA256 mismatch: $name"
    }
    if ([double]$r.best_rel_l2 -gt 0.001) { throw "Reconstruction tolerance exceeded" }
}

$files = @(
    (Join-Path $work "run_p2f.py"),
    (Join-Path $work "SOURCE_SPECS.json"),
    (Join-Path $work "P2F_PROTOCOL.md"),
    (Join-Path $work "README.md"),
    (Join-Path $work "RUN_P2F.ps1"),
    (Join-Path $work "SHA256SUMS.txt"),
    (Join-Path $work "self_test_console.txt"),
    (Join-Path $raw "source_receipts.csv"),
    (Join-Path $out "p2f_summary.json"),
    (Join-Path $out "p2f_cases.csv"),
    (Join-Path $out "p2f_console.txt")
)
$files += @($spec.sources | ForEach-Object { Join-Path $raw $_.filename })
$files += @($streams | Select-Object -ExpandProperty FullName)
$records = @($files | ForEach-Object {
    [pscustomobject]@{
        Path = $_
        SHA256 = (Get-FileHash -LiteralPath $_ -Algorithm SHA256).Hash
    }
})
$manifest = Join-Path $out "P2F_EVIDENCE_SHA256.csv"
$records | Export-Csv -LiteralPath $manifest -NoTypeInformation -Encoding UTF8
$verified = 0
foreach ($r in Import-Csv -LiteralPath $manifest) {
    if ((Get-FileHash -LiteralPath $r.Path -Algorithm SHA256).Hash -ne $r.SHA256) {
        throw "P2F evidence hash mismatch"
    }
    $verified++
}
if ($verified -ne $records.Count) { throw "Incomplete P2F evidence verification" }

Write-Host "`nV3-P2F EXTERNAL-SOURCE PILOT VERIFIED" -ForegroundColor Green
Write-Host "Window slots: $($rows.Count)"
Write-Host "Encoded and decoded streams: $($valid.Count)"
Write-Host "Excluded/missing windows: $($report.missing_windows)"
Write-Host "Evidence SHA256: $verified/$($records.Count)"
Write-Host "New final holdout: NOT EVALUATED"
Write-Host "Phase II holdout: NOT TOUCHED BY THIS SCRIPT"
Write-Host "Results: $out"
$report.families_and_series.PSObject.Properties | Where-Object { $_.Name -notmatch '/' } |
    ForEach-Object {
        [pscustomobject]@{
            Source = $_.Name
            Slots = $_.Value.window_slots
            Encoded = $_.Value.encoded
            Nonzero = $_.Value.nonzero_outputs
            PreimageSavingBytes = $_.Value.nonzero_only.generic_preimage_saving_vs_direct
            RunSavingVsP2B = $_.Value.nonzero_only.additional_p2c_saving_vs_p2b
        }
    } | Format-Table -AutoSize
