# LRSC V3–P2Y — Offline integrated mock ingestion and seven-codec evaluation

**Status: MOCK ENGINEERING INTEGRATION ONLY. NOT a finalized preregistration, authorized data acquisition, production release, independent scientific study, or claim of LRSC superiority.**

## Locked source boundaries

The already-frozen P2X bounded ZIP/GZIP/CSV parser, P2R 99-value stress-mask transform, P2T seven-codec evaluator, P2O/P2M portable encoder/decoder, and P2Q generic comparators remain unchanged. P2Y verifies source and evidence checksums before importing them; P2Q's ten source files are compared against P2R's original source lock. P2Y includes no network transport and does not invoke GET or HEAD. It constructs three deterministic, artificial ZIP archives in memory, not from UCI.

P2Y deliberately uses P2X to validate ZIPs, decompress nested GZIP, parse original row-order CSVs, and preserve 32 fixed 99-row slots per proposed UCI source identity (start rows 0,99,...,3069). The synthetic Bike fixture has exactly one blank measurement in the second block; its slot is excluded rather than moved or imputed. The Appliance fixture is deliberately all-constant to exercise the exact zero-target path. For each of the 95 remaining slots, the untouched P2R `make_target` converts x into the 99-value derived operator output y. **Only y** enters the frozen P2M/P2Q selection interface. The original UCI measurements are not compressed or read.

Each of the seven encoding methods is evaluated, independently decoded, checked for finite shape and relative L2 <= 0.001, and CRC/error-path tested by a one-bit modification. Every stream's full bytes, SHA256, mode, fallback status, error and encoded length are accounted for. The same synthetic archive bytes are separately evaluated via frozen P2T to compare 665/665 actual bitstreams **byte-for-byte**. This is a software regression test, not an independent physical benchmark or information-theoretic compression guarantee. The primary engineering comparison remains complete P2M vs dense FP16+zlib bytes, paired per valid fixed slot. No per-slot method winner is substituted for this primary contrast.

## Known semantic integration mismatches — must be resolved before any final freeze

1. P2X treats finite numeric sentinel `-999` (and `-99.99`) as a number, whereas the older P2R CSV reader explicitly maps these tokens to missing values. The final runner must settle and freeze a unified invalid-value rule before inspecting new data.
2. P2X excludes trailing fixed windows that lack full 99 rows; old P2R `fixed_slots` aborts when fewer than 3168 rows are present. The actual final runner must follow one frozen exclusion/abort policy without posthoc choice.
3. P2X accepts up to 64 MiB original ZIP bytes but the P2R legacy extractor caps them at 50,000,000 bytes. The *bounded final* path should use only P2X ZIP parsing and P2R `make_target`, avoiding contradictory parsing.
4. P2X permits up to 128 MiB expanded CSV while the old P2R extractor caps at 100,000,000 bytes. The final staging code must retain one reviewed size policy.
5. P2X parses strict row-structural CSV, while older P2R parsing uses different validation and missing handling. The final runner should consume the validated P2X slots directly instead of reparsing the same real-data bytes through two partially divergent readers.

These are **engineering and pre-registration blockers**. They do not invalidate prior P2T/P2X synthetic successes. P2Y checks that the two paths agree on their intentionally simple, eligible synthetic fixtures; that does not resolve their known differences on other possible inputs.

## P2Y gate

- Independently verify all nine prior P2X evidence files, nine prior P2T files and eight P2R files; ensure exact current P2X parser and P2T evaluator hashes and P2Q's ten frozen source hashes.
- Confirm the run's Python, NumPy and python-zstandard versions match the P2T frozen successful environment.
- Run 25 package tests using mock codec streams and the **actual** frozen P2X archive parser; then evaluate the same synthetic archives using P2X/P2R/P2M/P2Q and separately using the frozen P2T evaluator.
- Require 96 fixed slots, one synthetic exclusion, 95 valid targets, seven codec streams per valid slot (665), 665 corruption rejections and byte-for-byte agreement of all 665 streams in both independent evaluation paths.
- Write complete case, slot and SHA-256 evidence in a new, non-overwriting results directory. Preserve all prior outputs, both historical reserved holdouts and all prospective source measurements unopened.

**Next gate:** resolve all parser/slot semantic contradictions, implement audited immutable raw source provenance + full bounded acquisition and evaluator, independently review/hash/freeze the *complete* protocol before any separately authorized first prospective GET. P2Y is not permission to acquire data.
