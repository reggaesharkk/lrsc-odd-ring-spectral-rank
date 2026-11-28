# P10-M4 official UCI metadata review and parser contract

Reviewed from the two official UCI dataset pages on 2026-11-25. No dataset ZIP, CSV, TSV, measurement data, or supplementary dataset file was downloaded or opened. This review is metadata and schema planning only.

## Dataset 791: MetroPT-3

- Official page and download entry point: <https://archive.ics.uci.edu/dataset/791/metropt%203%20dataset>
- Exact official Download-link target for later, separately authorized acquisition: <https://archive.ics.uci.edu/static/public/791/metropt+3+dataset.zip>
- The href was read from the official metadata page HTML (`HTTP 200`) without following or requesting the archive link. The page lists `MetroPT3(AirCompressor).csv` (208.2 MB) plus `Data Description_Metro.pdf` (79.3 KB). Any redirect after requesting the ZIP and its member paths remain unverified pending separate authorization.
- UCI reports 1,516,948 records and 15 signal features. Its variable table documents `index`, `timestamp`, and sensor fields including `TP2`, `TP3`, `H1`, `DV_pressure`, `Reservoirs`, `Oil_temperature`, `Motor_current`, and `COMP`. The overview says the source was logged at 1 Hz, while “Additional Variable Information” says 0.1 Hz. The two statements conflict; the benchmark makes no sample-rate inference and addresses the specified file-order row coordinates only.
- UCI metadata says no missing values and lists preprocessing as data segmentation, normalization, and feature extraction. Do not assume these claims describe the selected CSV bytes until the archive is acquired and audited.
- License: Creative Commons Attribution 4.0 International (CC BY 4.0).
- Citation: Davari, N., Veloso, B., Ribeiro, R., & Gama, J. (2021). *MetroPT-3 Dataset* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5VW3R.

## Dataset 447: Condition monitoring of hydraulic systems

- Official page and download entry point: <https://archive.ics.uci.edu/dataset/447/condition%20monitoring%20of%20hydraulic%20systems>
- Exact official Download-link target for later, separately authorized acquisition: <https://archive.ics.uci.edu/static/public/447/condition+monitoring+of+hydraulic+systems.zip>
- The href was read from the official metadata page HTML (`HTTP 200`) without following or requesting the archive link. The page lists a paginated file list (20 files total); the first visible filenames include `PS1.txt`, `EPS1.txt`, `PS2.txt`, `PS6.txt`, and `PS5.txt`. Any redirect after requesting the ZIP, complete archive member list, names/casing, and exact channel-to-member map remain unverified pending separate authorization.
- UCI reports 2,205 cycles, 43,680 signal samples per cycle across all sensors, and a 60-second repeated cycle. It documents raw sensor matrices as tab-delimited, rows as cycles, columns as sample points; `profile.txt` contains cycle-wise condition labels. Rates imply 6,000 samples for 100 Hz channels, 600 for 10 Hz channels, and 60 for 1 Hz channels. The proposed coordinates select `PS1` (6,000), `EPS1` (6,000), `FS1` (600), and `TS1` (60), one complete cycle per object. UCI reports no missing values.
- License: Creative Commons Attribution 4.0 International (CC BY 4.0).
- Citation: Helwig, N., Pignanelli, E., & Schtze, A. (2015). *Condition monitoring of hydraulic systems* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CW21.

## Parser contract: documented expectations vs archive-dependent facts

### Already documented and implemented

1. The coordinate CSV is the only coordinate authority. MetroPT rows are zero-based, half-open file-order intervals; hydraulic coordinates are one-based-by-description cycle rows represented internally as zero-based row numbers, with exactly one complete row per selected object.
2. MetroPT is parsed as a CSV. The parser requires a nonempty exact full header supplied in the subsequently approved parser contract, rejects duplicate headers and row-width changes, requires the seven proposed numeric channel names, checks exactly 1,516,948 data rows, converts only selected row/channel cells, and rejects blank, nonnumeric, or nonfinite selected values. Unselected numeric cells are not converted.
3. Hydraulic channel files are parsed as tab-delimited matrices without a header row. The parser checks 2,205 cycle rows and an exact documented row width for the requested channel, converts only the selected cycle, and rejects malformed or nonfinite selected tokens. It does not parse `profile.txt`.
4. Archive extraction rejects traversal, links, duplicate paths, undeclared members, excess member counts, and size/hash mismatch. The acquisition receipt must pin every actual archive member, its bytes/hash, and the exact channel file map before parsing.
5. The fixed binary64 input representation is little-endian. The harness verifies the exact proposed selected coordinate object set, lengths, finite values, and hashes before invoking any codec.

### Must remain pending until separately authorized acquisition

- Resolve the exact UCI Download-link redirects and ZIP member names, case, paths, and member set.
- Confirm the actual MetroPT CSV full header/order, BOM/encoding, delimiter behavior, row widths, row count, selected-value syntax, and source file hash. UCI documentation does not publish an exact raw CSV header line.
- Confirm the actual hydraulic member mapping for the four selected channels, each matrix's row/column counts, separators, encoding, and file hashes.
- Reconcile the MetroPT 1 Hz versus 0.1 Hz metadata conflict from primary source documentation; the offline coordinate parser must not silently infer a rate.
- Confirm that the acquired archive bytes and file contents agree with the reviewed source receipt. No test on synthetic fixtures can establish these archive properties.

## Official metadata references

- UCI #791 metadata: <https://archive.ics.uci.edu/dataset/791/metropt%203%20dataset>
- UCI #447 metadata: <https://archive.ics.uci.edu/dataset/447/condition%20monitoring%20of%20hydraulic%20systems>
- Download-link href inspection evidence: `P10_M4_UCI_DOWNLOAD_LINKS.json`; reproducible metadata-only inspector: `scripts/inspect_uci_download_links.ps1`.
- UCI #447 official metadata API (returned `data_url: null`, consistent with the file-based archive): <https://archive.ics.uci.edu/api/dataset?id=447>
