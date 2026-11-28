# LRSC V3–P2U — OFFLINE read-once acquisition-contract and preregistration-readiness review

**Status: PRE-ACQUISITION ENGINEERING. Not a completed preregistration, not an acquired archive, not a final holdout evaluation.**

## What P2T established
P2T reports byte-exact reproduction of 672 previously seen synthetic streams, 10 local tests, and 9 evidence hashes. P2U verifies its result and all prior P2O–P2S manifests. These synthetic data are unrelated to prospective evidence.

## Precommitted prospective scope
Exactly three UCI series: UCI 374 `energydata_complete.csv`/`Appliances`, UCI 275 `hour.csv`/`cnt`, and UCI 492 `Metro_Interstate_Traffic_Volume.csv.gz`/`traffic_volume`. Exactly 32 disjoint 99-row blocks per source at starts 0,99,...,3069, in original row order. Missing/malformed/invalid values invalidate a fixed slot; do not fill, slide, replace or cherry-pick. A 99-element float64 vector y is produced from each valid window using frozen P2R normalization and periodic stress-mask operator. The target is **derived y**, never original source x.

Seven source-locked methods are evaluated independently on each valid y: frozen P2M, raw FP64, raw FP32, dense FP16+zlib, dense FP16+zstd, generic identity-sparse, generic support-matched. Every stream must be independently decoded and meet fail-closed relative L2<=0.001. All bytes, framing and fallback are charged. No oracle method selection is allowed when claiming the P2M primary result.

**Primary analysis:** paired P2M and dense FP16+zlib complete bitstream byte totals, with per-source totals, per-slot signed differences, wins/ties/losses, and all fixed-slot exclusions. Report all seven total byte counts. Avoid naive iid tests across dependent adjacent blocks; do not conflate a support-matched identity-basis control with a same-dictionary ablation or infer LRSC uniqueness.

## Archive acquisition rule — SPECIFIED, NOT EXECUTED
The proposed URL strings and exact member names are in `P2U_SOURCE_PLAN.json`. UCI landing pages identify these data fields and downloadable file names, but neither the actual archive response URLs nor the raw archive SHA256 are verified yet. No invented expected raw hash is permitted. A separately reviewed and authorized **read-once** acquisition stage must: validate an HTTPS response URL without unexpected redirect, record the UTC acquisition timestamp, headers/status, number of bytes and SHA256 **before any reading of rows**; retain the original archive bytes permanently and reject replacement. Security checks reject ZIP traversal, duplicate/encrypted entries, missing exact members and oversized archives/expansion. For the Metro member, preserve the nested GZIP intact in the raw archive and decompress with bounded parser only after the immutable original archive has been sealed.

If a proposed URL fails, **stop** and version an independent protocol amendment *before* looking at measurements. Do not silently switch URLs or source series. The SHA256 becomes immutable from the first authorized retrieval; this is not a previously known, content-addressed source.

## P2U scope, exact gates
P2U runs without any network code or prospective-data access. It verifies P2O=170, P2P=5, P2Q=675, P2R=8, P2S=676, P2T=9 evidence hashes; source-locked P2M/P2Q/P2R/P2T implementations; P2T 672 historical case rows and its consistent byte accounting; 14+ local, offline, injected-response acquisition safety tests; versions of Python, NumPy and zstandard against the P2T record. It writes an immutable-review **proposal** with a new manifest. No automatic final freeze.

## Unresolved before true prospective study
1. Independent HTTP/redirect/official-archive verification by an explicitly authorized *metadata-only* check, or controlled initial full read-once acquisition with no preview.
2. A completely pinned, independently reviewed transport, bounded ZIP/GZIP/CSV ingestion, full evaluation entrypoint and dependency lock; separately freeze the source and run protocol **before** viewing measurements.
3. Independent confirmation of original-data license/attribution, invalid-value policies and no repeated acquisition due to statistical results.
4. Preserve *both* reserved historical final holdouts and avoid production or LRSC-specific superiority claims.
