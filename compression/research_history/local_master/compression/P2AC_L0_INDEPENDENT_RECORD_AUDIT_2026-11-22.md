# LRSC V3 — P2AC-L0 uploaded-record independent audit

Audit date: 2026-11-22.

## Scope and evidence

Five uploaded files: `P2AC_L0_EVIDENCE_SHA256.txt` (manifest); `P2AC_L0_SUMMARY.json`; `p2ac_differences.json`; `p2ac_linux_cases.csv`; and `p2ac_linux_slots.csv`. Files inspected directly without accessing the user's Windows or WSL filesystem.

## Independently verified

- **4/4 recorded SHA-256 hashes match** the supplied manifest; the manifest does not hash itself.
- Parsed **96 unique source-slot records**: 32 each for Appliances, Bike, and Metro; 95 valid, one excluded (Bike slot 1, one invalid measurement).
- Verified all slot offsets equal `99 × slot_index`.
- Parsed **665 unique source-slot-method records**, exactly seven methods for each valid slot, none for the excluded slot. No duplicates.
- Recomputed serialized-byte totals by method: {"dense_fp16_zlib": 3462, "dense_fp16_zstd": 4017, "generic_identity_sparse": 6035, "generic_support_matched": 26246, "p2m_frozen": 2893, "raw_fp32": 38950, "raw_fp64": 76570}. Totals agree with both Windows and Linux counts stored in the uploaded summary.
- Every finite recorded relative-L2 error is ≤ 0.001; maximum observed 0.000391042754.
- Parsed `p2ac_differences.json` as the empty list `[]`. The summary reports Windows–Linux record differences = 0 and 665 corruption rejections, but the original binary streams and complete independent execution trace were not included.
- Recomputed baseline `dense_fp16_zlib` total 3,462 bytes, `p2m_frozen` total 2,893 bytes; 569 saved bytes, or 16.44% relative to that baseline in these synthetic fixtures.
- Of these savings, 416 bytes (73.11%) are associated with 32 zero-target Appliance fixtures. Savings for Bike and Metro: 76 and 77 bytes respectively.

## Evidence claims requiring independent execution / additional artifacts

- The *recorded* stream hashes can be checked for format and uniqueness, but cannot be recomputed without 665 binary streams or reproducing encoding against the unchanged frozen source modules and exact fixtures.
- 665/665 successful independent reconstructions and corruption rejections are assertions in the run summary, not operations independently rerun in this audit.
- The Linux verifier shares algorithm implementations with Windows. It checks portability, **not** implementation independence.
- Both the synthetic fixtures and codec implementation are historical. No unseen prospective-data performance or LRSC-specific superiority is established.
- No network requests or holdout access were reported; this audit cannot independently inspect system network or filesystem activity.

## Gate determination

**PASS**: uploaded P2AC-L0 evidence integrity and CSV/JSON accounting. **REPORTED PASS**: Windows-versus-Linux synthetic codec replay. **NOT APPROVED**: scientific preregistration, acquisition on prospective data, claims of LRSC-specific advantage, and production readiness.

## Next substantive stage

Complete the integrated acquisition-and-evaluation runner with: a source-domain and exact-decimal policy; preregistered fixed-slot and overlap/missingness handling; authenticated bounded streaming acquisition and archive/CSV validation; immutable raw-response provenance; exhaustive seven-method evaluation with encoded byte accounting and codec-selection overhead; independent decoder and corruption testing; frozen analysis/metrics; and a documented independent review. Run entirely offline against mock HTTP responses, and freeze/version all decisions before authorized acquisition of any new source. Do not access historical final holdouts.
