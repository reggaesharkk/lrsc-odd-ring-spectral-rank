# P10-M4 pre-freeze final review report

**Review-copy status: unfrozen development candidate.** This report covers offline preparation only. It is not a freeze decision, preregistration, acquisition approval, or evaluation of real telemetry.

## UCI metadata review

Dataset 791 is MetroPT-3, UCI DOI `10.24432/C5VW3R`, licensed CC BY 4.0. UCI lists 1,516,948 rows, 15 signal features, `MetroPT3(AirCompressor).csv` (208.2 MB), and `Data Description_Metro.pdf` (79.3 KB). Its page documents the selected sensor names and a downloadable archive. Citation: Davari, N., Veloso, B., Ribeiro, R., & Gama (2021), *MetroPT-3 Dataset* [Dataset], UCI Machine Learning Repository. [Official UCI record](https://archive.ics.uci.edu/dataset/791/metropt%203%20dataset).

Dataset 447 is Condition monitoring of hydraulic systems, UCI DOI `10.24432/C5CW21`, licensed CC BY 4.0. UCI lists 2,205 cycles, raw tab-delimited sensor matrices with cycles in rows and within-cycle samples in columns, and `profile.txt` for labels. The proposed PS1/EPS1/FS1/TS1 widths (6,000/6,000/600/60) follow UCI's 100/10/1 Hz rates over 60-second cycles. Citation: Helwig, N., Pignanelli, & Schtze (2015), *Condition monitoring of hydraulic systems* [Dataset], UCI Machine Learning Repository. [Official UCI record](https://archive.ics.uci.edu/dataset/447/condition%20monitoring%20of%20hydraulic%20systems).

UCI presents CC BY 4.0 on both records and provides the cited DOI metadata. The exact Download-link hrefs were read from the official page HTML and are listed in `UCI_METADATA_AND_PARSER_CONTRACT.md`; the reproducible metadata-only link inspection and its output are included. Neither archive URL was requested, so subsequent redirects and archive internals were not fetched or examined. The MetroPT page's 1 Hz versus 0.1 Hz statements conflict; the candidate remains strictly file-order/numerical and does not infer elapsed time.

## Parser contract status

The parser's documented expectations are fixed in the code and preflight tests: exact reviewed MetroPT full-header match; seven required numeric channel names; 1,516,948 records; CSV row-width consistency; selected-only finite numeric conversion; 2,205 hydraulic cycles; tab-delimited channel matrices; channel-specific sample widths; and only the coordinate-approved row/cycle values converted. Archive extraction requires exact member allowlists, hashes, sizes, and channel mappings from the later approved source receipt.

Synthetic fixtures confirm parser behavior and fail-closed checks. They cannot prove actual archive paths, casing, redirects, encoding, MetroPT header order, channel mapping, or measurement-token syntax. Those facts remain explicitly pending until separately authorized acquisition.

## OS-enforced resource bounds

- Windows research/controller tree: 2 GiB Job Object job-wide commit ceiling and 2 GiB per-process commit ceiling, with kill-on-job-close. Target processes start suspended and join the Job before resuming. The harness verifies the named job, flags, and exact limits before reading the stage receipt.
- WSL native codecs and the M3b Blosc2 worker: transient cgroup-v2 scopes with `MemoryMax=1,073,741,824`, `MemorySwapMax=0`, and `TasksMax=64`. The WSL cgroup self-test read back a 128 MiB `memory.max` and the kernel stopped a synthetic 256 MiB allocation. The candidate does not modify persistent WSL or Windows memory configuration.
- Windows host inspection: 15.61 GiB total physical memory, 3.70 GiB available at inspection, 8 logical processors. WSL inspection reported 7.55 GiB total and 7.00 GiB available. Limits are per execution domain and do not claim a combined Windows/WSL global ceiling.

## Synthetic end-to-end execution

The actual M4 staging path ran two generated binary64 series (256 and 60 samples) through the frozen M3b classical runner, the pinned native ZFP/SZ3/FPZIP binaries, M4 evidence composition, both selectors, saved stream verification, and corruption failure checks. It produced:

- 80 direct candidate rows: all 20 methods for each of two criteria and two fixtures.
- 8 selector rows: C* and D* for each criterion and fixture.
- 88 total rows, all `PASS`; each method stream had independently measured reconstruction metrics. All 16 direct native outputs were independently decoded through the native decoder helper. The harness independently decoded each selector stream during selection and decoded all 8 saved selector streams again after serialization.
- Corrupt candidate and selector copies were rejected by M4 stream SHA checks. Historical and original synthetic stream files were not mutated.

These fixtures only validate harness mechanics. On them, joint-criterion selectors chose DST and relative-L2-only selectors chose conventional piecewise-linear coding; these are not scientific results and say nothing about the prospective source signals. Three early incomplete attempts exposed missing result-directory creation, a missing metrics import, and a Windows-invalid `*` filename. A later rerun was stopped before any cases when the tool sandbox denied WSL; the same smoke then passed using the approved elevated path. Failure logs and diagnostic records remain preserved.

## Runtime path

The final-review wrapper preserves the six historical M2b2 `LD_LIBRARY_PATH` directories in their prior priority order and removes inherited path suffixes, `LD_PRELOAD`, `LD_AUDIT`, Python path overrides, and profile loading. It also launches the Blosc2 RPC worker in the bounded WSL scope. A targeted `ldd` and SHA verification passed for all four native baseline launch configurations (26 resolved file records), matching all historical M2b2 inventory entries. The system ELF interpreter was recorded separately because it was not part of that historical codec-file inventory. No codec ran during this targeted loader check; native codec execution occurred only on the synthetic smoke fixtures.

## Unfinished and gated items

Source-independence attestation, independent review and final manifest-hash binding, and separate explicit acquisition/evaluation authorization remain outstanding. Exact archive redirects, member lists, actual MetroPT header/order, and raw member properties can only be verified after authorization. No prospective data, historical holdout, GitHub repository, or cloud resource was accessed or changed. P10-M4 remains development-only and unfrozen.
