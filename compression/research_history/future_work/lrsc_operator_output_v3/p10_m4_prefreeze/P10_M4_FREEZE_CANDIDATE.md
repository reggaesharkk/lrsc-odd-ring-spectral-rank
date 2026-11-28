# P10-M4 freeze candidate — PRE-FREEZE ONLY

**Status: NOT APPROVED / NOT FROZEN. No preregistration claim. No acquisition or prospective evaluation is authorized by this candidate.** This document and its checksums are for independent review. The archive’s embedded task specification was executed only to the extent of local provenance checks, offline harness implementation, and synthetic-only preflight.

## Purpose and boundary

P10-M4 proposes one bounded follow-up to the P10-M3b result: test whether the existing sparse-curvature implementation adds incremental savings on two proposed industrial telemetry sources when compared with strong matched controls. It reuses the pinned M3b implementations and the native ZFP, SZ3, FPZIP, and Blosc2 environment. It changes no historical codec algorithm. The matched selectors C* and D* differ only by the two sparse-curvature methods present in D*.

This is a codec-development hypothesis test. The original LRSC odd-ring rank theorem is not used by this codec. Nothing here claims LRSC-specific novelty, general superiority, or production performance. The proposed sources, endpoints, license statements, and decision thresholds remain subject to review.

The M3b negative evidence remains controlling historical context: at joint τ=0.001, existing selector C and D both used 15,883 bytes in aggregate; under relative-L2-only they used 14,429 and 14,379 bytes, respectively, with the 50-byte difference attributable to adjusted CO2. M3b found no surviving curvature saving under its primary joint gate. M4 does not alter or rerun that evidence.

## Proposed sources and unresolved metadata

Only these two candidates are proposed, based on metadata descriptions reproduced in the supplied protocol draft:

| Source | Metadata identity in supplied draft | Proposed metadata URL | Known from draft | Still pending |
|---|---|---|---|---|
| MetroPT-3 | UCI 791; Davari, Veloso, Ribeiro & Gama (2021); DOI `10.24432/C5VW3R` | `https://archive.ics.uci.edu/dataset/791/metropt+3+dataset` | Nominal 1,516,948 rows; 7 named analog channels; CC BY 4.0 is claimed in the draft | Independent license/citation review; verbatim data archive URL; archive filename/layout/member; archive hash/size; exact full CSV header; sampling/preprocessing interpretation |
| Condition monitoring of hydraulic systems | UCI 447; Helwig, Pignanelli & Schütze (2015); DOI `10.24432/C5CW21` | `https://archive.ics.uci.edu/dataset/447/condition+monitoring+of+hydraulic+systems` | Nominal 2,205 cycles of 60 s; PS1/EPS1/FS1/TS1 lengths 6000/6000/600/60; CC BY 4.0 is claimed in the draft | Independent license/citation review; verbatim data archive URL; archive filename/layout/member; archive hash/size; exact member-to-channel mapping; header/delimiter and cycle-layout confirmation |

No metadata URL was visited or resolved for this pre-freeze work. No dataset URL is inferred from a catalog page. The `exact_archive_url` fields in the protocol settings remain pending. The source-independence status is **UNRESOLVED**: the supplied records say these sources were proposed and not authorized, but do not establish that they were never viewed or used in another project. Before any freeze, the user must attest whether either candidate was previously viewed, downloaded, modeled, optimized against, or used to choose the protocol, and the provenance review must confirm independence. Earlier proposed UCI IDs 374, 275, and 492 remain unauthorized and were not accessed.

## Exact proposed sample plan

The coordinate file is hash-pinned in the candidate manifest. Its 176 objects select 661,312 values (5,290,496 raw little-endian binary64 bytes):

- **MetroPT-3:** for `j=0..15`, start at `floor((2*j+1)*1516948/32)-2048`; select 4,096 consecutive data rows for each exact case-sensitive channel `TP2`, `TP3`, `H1`, `DV_pressure`, `Reservoirs`, `Oil_temperature`, and `Motor_current`. This is 112 objects and 458,752 values.
- **Hydraulic:** for `j=0..15`, select cycle `floor((2*j+1)*2205/32)` for each channel and retain its full native cycle length. This is 64 objects and 202,560 values.

Coordinates refer to source row/cycle indices; hydraulic sample length is channel-specific and is not the same as the one-cycle source-row interval. The harness checks that distinction explicitly. Objects are dependent numerical sequences, not independent experiments. No cross-channel or adjacent-cycle concatenation is allowed.

## Frozen-if-approved parser and custody rules

The offline parser accepts only staged files on D: after a later separate approval receipt and matching source-custody receipt have been verified. MetroPT will require the exact reviewed full header and UTF-8-SIG CSV; hydraulic inputs will require the exact reviewed channel-file mapping and tabular layout. Those source details are not yet frozen. Only selected numeric tokens are converted. Excluded rows may be streamed past for indexing and structural width checks, but their measurement values are not converted or summarized.

Each selected token is stripped and parsed as finite Python binary64; invalid, blank, NaN, infinity, overflow, missing selected data, or wrong length fails closed. Samples are serialized explicitly as little-endian IEEE-754 binary64, preserving signed zero. No normalization, filtering, sorting, interpolation, imputation, resampling, rounding, or replacement object is allowed.

Future acquisition custody requires exact reviewed HTTPS data endpoints, at most three same-host HTTPS redirects, an exact archive/member allowlist, a 2 GiB compressed and uncompressed cap, no more than 32 archive members, safe extraction into a new D: directory, and exact archive/member size and SHA-256 records. Path traversal, absolute/drive paths, symlinks, unexpected members, or hash mismatch blocks the run. No downloader exists in the harness. No partial result directory is promoted.

## Methods, thresholds, and accounting

The primary operating threshold is **τ=0.001**. Both criteria are retained:

1. `joint_relL2_and_range_normalized_Linf`: relative L2 and range-normalized maximum error must each be ≤τ.
2. `relL2_only`: relative L2 must be ≤τ.

Errors must be computed from independently decoded saved streams. The harness uses the pinned M3b metric/zero-denominator conventions. It records complete serialized bytes, bits per original value, relative L2, normalized maximum error, maximum absolute error in source units, MAE, encode/decode/search times, candidate counts, hashes, and failures. Timing comparisons across Windows and WSL subprocess boundaries are not claimed as comparable codec CPU throughput.

The 16 M3b classical methods retain their exact block-size-256 behavior, natural tails, existing global error budget, candidate searches, and method IDs. Existing A/B/C/D M3b selector definitions are copied verbatim from the frozen source and their outputs are retained inside the future staged engine record. Native methods operate on each complete selected object, not artificial 256-value blocks. Each ZFP fixed-accuracy, SZ3 ABS, SZ3 REL, and FPZIP lossless native M2b2 stream is wrapped as a complete 44-byte M2b2 frame before it enters a selector.

Existing selector IDs 1–16 remain unchanged; reserved IDs 17–20 are ZFP, SZ3 ABS, SZ3 REL, and FPZIP. C* contains the 14 existing non-curvature classical methods plus the four native methods (18 choices). D* contains those same 18 choices plus `sparse_curvature` and `sparse_curvature_outer_zstd` (20 choices). The outer selector is the pinned 13-byte M3b envelope (8-byte magic/version, 1-byte mode ID, payload, 4-byte little-endian CRC32). Both selectors charge the complete inner stream, including all 44 native-frame bytes. The exact selection order is shortest complete envelope, then smallest global mode ID, then lexicographically smallest inner-payload SHA-256. Every mandatory candidate must independently decode and pass the requested gate; a missing or failed candidate makes the selector/run incomplete.

This exhaustive selector is an oracle-like opportunity over the fixed measured candidate set, not a trained, efficient, or deployment-ready selector. The proposed decision rule is new and remains unapproved: on the primary joint criterion, every required method/object must pass; D* must save at least 5% aggregate complete bytes versus C* on **each** source; and sparse curvature must strictly win on at least 25% of objects in **each** source (28 MetroPT objects and 16 hydraulic objects). Failure on either source closes this branch without source substitution, tuning, or secondary-only rescue. This is a practical proposed threshold, not a significance test.

## Candidate implementation and environment pinning

`P10_M4_PINNED_IMPLEMENTATION.json` records the M3b reference source hashes, mode IDs and memberships, M2b2 source commits/build flags, native executable hashes, available D: library hashes, runtime package versions/tree hashes, coordinate/config hashes, and the adapter described below. M3b reference files copied into this workspace are byte-identical selected subsets of the original workspace; synthetic fixture archives and historical result streams were intentionally not copied as runtime inputs.

The native source provenance is ZFP 1.0.1 commit `f40868a6a1c190c802e7d8b5987064f044bf7812`, SZ3 v3.3.2 commit `0ebe6fa26b0aa2e274d13b78df81a81e2db1b268`, and FPZIP 1.3.0 commit `4a539c06d98b1c029b08324a086d4b75689a2b72`. Recorded build uses GCC/G++ 15.2.0, CMake 4.2.3, Release, `-O3 -DNDEBUG`, no fast-math, no OpenMP, one build job and one codec thread. The existing M3b Windows environment records Python 3.12.10, NumPy 2.5.3 and SciPy 1.18.1; its WSL worker records Python 3.14.4, NumPy 2.3.5 and Blosc2 4.3.3. No software was installed for M4.

The unchanged M3b native runner hardcodes its temporary directory to the historical M3b workspace. To keep all future M4 temporary files inside the new D: run directory, the candidate includes `run_native_m3b_m4.py`, a byte-for-byte copy except for that single `TMPDIR` assignment, which now requires `LRSC_M4_TMPDIR`. The staged runner sets that variable explicitly via the WSL `env` command. Codec/search logic is unchanged; the original M3b runner remains preserved and hash-pinned. This is a path-only operational adapter and is included for review.

The existing native executables were freshly hashed from Windows and match M2b2 build records. `libzstd.so` was freshly hashed from D:. Windows could not access the D: `libzfp.so.1` and `libfpzip.so.1` files (WinError 1920); their hashes are inherited from the M2b2 environment record and need re-verification when WSL access is restored. WSL system-library hashes are also inherited. This does not block synthetic preflight, but native evaluation must revalidate the runtime before any run. No codec was invoked during M4 preflight.

## Future output contract and resource bounds

The proposed `P10_M4_CASES.csv` contains 7,744 rows: 176 objects × 2 criteria × (20 direct candidate methods + C* + D*). Existing M3b A/B/C/D selector rows remain in the retained nested engine results, not the 7,744-row primary table. `P10_M4_SUMMARY.json` is to contain per-source and per-channel totals, C*/D* S0 and S1, exact savings, object wins/ties/losses, completeness, and the predeclared decision. Selected C*/D* streams and independent decode evidence are retained. No unweighted average compression ratio or independent-statistical-inference claim is allowed.

The future runner is serial, sets codec/BLAS thread limits to one, enforces a 12-hour overall deadline and a 512 MiB persistent-result cap (excluding extracted source inputs), and fixes the proposed object maximum at the predeclared 6,000-sample channel maximum. These limits were inspected and syntax-tested only; no prospective evaluation measured them. The memory cap is not enforced by preflight; a Windows Job Object or equivalent must be configured and verified before later evaluation. No cloud is allowed or planned.

## Preflight result and exact current boundary

The archive checksum and all five internal SHA256SUMS entries match. The 892-entry M3b local evidence manifest was checked against the local files; the eight report-level files match the supplied M3b re-audit. The source-code/reference copies and existing native executable hashes are recorded in the precheck. Ten synthetic-only tests pass, covering coordinate formulas/counts, selected-only parsing, invalid selected values, zero-denominator/gate behavior, C*/D* membership/ties/wrapper/decode and saved-evidence revalidation/timing, ZIP allowlisting/traversal rejection, no-acquisition scan, missing-receipt fail-closed behavior, and the temporary-path-only native runner adapter.

No prospective source bytes were read or downloaded. No dataset URL request, historical final holdout access, M3b rerun, codec execution, GitHub change, cloud operation, freeze approval, or freeze receipt occurred. The WSL runtime was not invoked for this preflight; a WSL access-denied condition was recorded during prior local setup. These are deliberate pre-freeze boundaries, not missing benchmark outcomes.

## Approval state

**NOT APPROVED / NOT FROZEN.** The exact candidate checksum manifest is `P10_M4_FREEZE_CANDIDATE_SHA256.txt`. A separate review must bind the final SHA-256 of that manifest file and explicitly approve acquisition and evaluation. Before then, source-independence attestation, official metadata/license review, exact archive URLs/layouts/headers, WSL/runtime revalidation, and an enforced memory cap remain open. No final preregistration statement or approval receipt has been issued.
