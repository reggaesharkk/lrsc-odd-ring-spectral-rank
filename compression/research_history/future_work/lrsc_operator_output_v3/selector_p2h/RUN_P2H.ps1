param([string]$Root = "D:\2111")
$ErrorActionPreference = "Stop"
$work = Join-Path $Root "future_work\lrsc_operator_output_v3\selector_p2h"
$out = Join-Path $Root "results\lrsc_operator_output_v3\p2h_selector_profile"
$py = Join-Path $Root "project\.venv\Scripts\python.exe"

function Check-CsvManifest([string]$Path,[int]$Count) {
    $entries = @(Import-Csv -LiteralPath $Path)
    if ($entries.Count -ne $Count) { throw "Manifest record count mismatch: $Path" }
    foreach ($r in $entries) {
        if (-not (Test-Path -LiteralPath $r.Path)) { throw "Missing: $($r.Path)" }
        if ((Get-FileHash -LiteralPath $r.Path -Algorithm SHA256).Hash -ne $r.SHA256) {
            throw "SHA256 mismatch: $($r.Path)"
        }
    }
}

if (-not (Test-Path -LiteralPath $py)) { throw "Missing Python $py" }
if (Test-Path -LiteralPath $out) { throw "Output exists; refusing overwrite: $out" }
Check-CsvManifest (Join-Path $Root "results\lrsc_operator_output_v3\p2f_real_data\P2F_EVIDENCE_SHA256.csv") 156
# WSL evidence manifest has Linux paths. Map /mnt/d/2111/... to D:\2111\...
$linuxManifest = Join-Path $Root "results\lrsc_operator_output_v3\p2g_linux_audit\P2G_EVIDENCE_SHA256.txt"
$lines = @(Get-Content -LiteralPath $linuxManifest | Where-Object { $_.Trim() })
if ($lines.Count -ne 4) { throw "Expected four Linux evidence hashes" }
foreach ($line in $lines) {
    if ($line -notmatch '^([a-fA-F0-9]{64})  /mnt/d/2111/(.+)$') { throw "Invalid Linux manifest entry" }
    $expected = $Matches[1]
    $path = Join-Path $Root ($Matches[2] -replace '/', '\')
    if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $expected) {
        throw "Linux audit evidence mismatch: $path"
    }
}
# Verify the new package source as extracted.
$src = Join-Path $work "audit_p2h.py"
$sourceLine = (Get-Content (Join-Path $work "SHA256SUMS.txt") | Where-Object { $_ -match 'audit_p2h.py$' })
if (@($sourceLine).Count -ne 1 -or $sourceLine -notmatch '^([a-f0-9]{64})  audit_p2h.py$') {
    throw "Source package lock malformed"
}
if ((Get-FileHash -LiteralPath $src -Algorithm SHA256).Hash -ne $Matches[1]) {
    throw "P2H source SHA256 mismatch"
}
& $py -m py_compile $src
if ($LASTEXITCODE -ne 0) { throw "P2H syntax invalid" }
& $py $src --root $Root --out $out --repeats 3 | Tee-Object (Join-Path $work 'p2h_console.txt')
if ($LASTEXITCODE -ne 0) { throw "P2H profiling failed" }
Copy-Item (Join-Path $work 'p2h_console.txt') (Join-Path $out 'p2h_console.txt')
$summary = Get-Content (Join-Path $out 'p2h_summary.json') -Raw | ConvertFrom-Json
$cases = @(Import-Csv (Join-Path $out 'p2h_cases.csv'))
if ($summary.status -ne 'P2H_EXPLORATORY_SELECTOR_TIMING_NOT_FINAL' -or
    $summary.cases -ne 142 -or $cases.Count -ne 142 -or
    $summary.prior_winner_files_byte_for_byte_replayed -ne 142 -or
    $summary.totals.exhaustive.encoded_bytes -ne 12169 -or
    $summary.final_windows_evaluated -ne 0) {
    throw "P2H audit scope mismatch"
}
$files = @($src,(Join-Path $out 'p2h_summary.json'),(Join-Path $out 'p2h_cases.csv'),(Join-Path $out 'p2h_console.txt'))
$manifest = Join-Path $out 'P2H_EVIDENCE_SHA256.csv'
$records = @($files | ForEach-Object {
    [pscustomobject]@{ Path = $_; SHA256 = (Get-FileHash -LiteralPath $_ -Algorithm SHA256).Hash }
})
$records | Export-Csv -LiteralPath $manifest -NoTypeInformation -Encoding UTF8
$checked=0
foreach ($r in Import-Csv -LiteralPath $manifest) {
    if ((Get-FileHash -LiteralPath $r.Path -Algorithm SHA256).Hash -ne $r.SHA256) {
        throw "P2H evidence verification failure"
    }
    $checked++
}
Write-Host "`nP2H SELECTOR PROFILE VERIFIED" -ForegroundColor Green
Write-Host "Original evidence P2F: 156/156 verified"
Write-Host "Original evidence P2G: 4/4 verified"
Write-Host "Replayed winner files: 142/142"
Write-Host "New evidence SHA256: $checked/4"
Write-Host "Reserved final holdouts: NOT EVALUATED"
Write-Host "Results: $out"
$summary.totals.PSObject.Properties | ForEach-Object {
    [pscustomobject]@{
        Policy=$_.Name
        Bytes=$_.Value.encoded_bytes
        MedianMsPerWindow=$_.Value.median_case_encoding_ms
        SumOfMedianMs=$_.Value.sum_per_case_median_ms
        MaxL2=$_.Value.max_relative_l2
    }
} | Format-Table -AutoSize
