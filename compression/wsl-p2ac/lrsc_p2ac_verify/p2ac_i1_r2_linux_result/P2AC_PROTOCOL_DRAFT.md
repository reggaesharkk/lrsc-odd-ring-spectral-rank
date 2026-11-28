# LRSC V3 P2AC-I1-R2 — integrated acquisition/evaluator *offline* source review

**DRAFT / NOT FROZEN / NO LIVE DATA GET / NO HISTORICAL RESERVED HOLDOUT ACCESS.**

## Scope

P2AC-I1-R2 is one integrated engineering run rather than another isolated codec pilot. It uses *only the previously known, deliberately artificial P2Y ZIP fixtures* and the **unchanged hash-pinned** source functions. A single runner performs: write-once mock HTTP response capture, ZIP/CSV validation, newly versioned exact-decimal numeric eligibility, immutable P2R `make_target`, all seven P2Q compression methods, portable decoding, stable relative-L2 checks, corruption rejection, and paired full-stream byte accounting. The program verifies the prior evidence manifests and hashes before importing their Python sources.

## Critical policy separation

1. **Source authentication and archive transport:** P2W showed UCI's HEAD replies omit `Content-Type`/`Content-Length`. P2AC does *not* use HEAD to approve files. The offline mock response accepts missing headers *only after* complete bounded ZIP CRC, member name, CSV, size, and exact-source checks. The HTTPS plan is specified in source for review but **`acquire_live()` always raises `PermissionError`** without sending GET/HEAD. A future authorized transport revision must implement SSL verification, prevent redirects, block unapproved proxies/retries, bound download even when `Content-Length` is missing, record acquisition attempts, verify source provenance, and undergo independent review.
2. **Parsing:** P2X's unchanged ZIP and nested GZIP extraction is reused. Its float-first CSV parser is **not** used. P2AC has a new named exact-decimal single-pass CSV parser with P2X's structural constraints. Accepted readings are finite nonnegative mathematically integral ASCII decimal values representable exactly as IEEE float64 up to 2^53-1. `2.0000000000000001`, `9007199254740993`, `1e-999` are excluded, rather than rounded. The `-999` and `-99.99` sentinel decisions **remain draft**. Source has ≥3,168 rows and all rows are checked for structural validity, including those beyond the first 3,168. Fixed slots never move.
3. **Scientific transform:** P2R unchanged 99-number `make_target`: normalized 0.7, threshold 0.08, periodic wrap. All encoder modes see only `y`; source ID and original readings are used for audit, never codec choice.
4. **Comparators:** P2M candidate and six reference modes are *all* encoded. The P2M policy does not oracle-select between all seven methods. Fully serialized stream bytes and relative-L2 reconstruction ≤0.001 are measured. A one-byte corruption challenge is applied to every method output. Fail-closed checks require exact 665 P2Y stream hashes, labels, errors, and byte counts. This is a **regression, not a novel scientific gain**.
5. **Statistics:** Primary descriptive measure is paired sum of dense FP16+zlib bytes minus P2M bytes, with all 96 scheduled slots in denominator accounting. Separate per-source wins/ties/losses and zero-output strata are output. Scientific uncertainty, clustering/overlap assumptions, selection overhead, independent decoder implementation, and exclusion-rate inference remain **unfrozen**.

## Local gates

- Windows: run `RUN_P2AC.ps1 -Root D:\2111` under the pinned `D:\2111\project\.venv` Python 3.12.10, NumPy 2.5.5 and zstandard 0.25.0.
- Ubuntu/WSL: run `bash RUN_P2AC_UBUNTU.sh /mnt/d/2111` using the pinned isolated venv under `$HOME/lrsc_p2ac_verify/.venv`. Ubuntu writes new results under `$HOME`, not historical files on D:.
- Source stage verifies local 13-file package manifest, P2X=9, P2R=8, P2T=9, P2Y=12, P2AB=20 prior evidence hashes; nine source/vector reference locks; and ten P2Q dependencies. Historical source files are read-only.
- Tests: 71 synthetic security, parser and scoring unit tests; 3 injected ZIP captures; 96 fixed slots (95 eligible / 1 excluded); all 665 codec streams must reproduce the previous Windows archive; 665 decoder-corruption rejections; output manifest recursively protects the captures, reports, code and logs.
- Separate Linux verification repeats the same program using pinned source implementations. This is cross-platform reproduction, **not an independent algorithm reimplementation**.

## Remaining gates before any acquisition

Independent source-domain/sentinel review; completion and review of separately authorized exact HTTPS GET transport and immutable response provenance; independent decoder source audit; complete preregistration with archive acquisition and failure disposition, inference and source strata, timing/selection overhead, all version and seed locks; explicit written approval. No live data or either reserved historical holdout is read by P2AC-I1-R2.

## Versioned correction from P2AC-I1
The previous I1 runner incorrectly rejected nested P2Q source-lock keys, such as `p2q/decoder.py`. I1-R1 accepts only safe slash-separated paths beneath the pinned P2Q directory and still verifies the exact SHA-256 of all ten files. Added seven negative/positive regression tests. The previous package remains unmodified.

## Version R2 Windows test portability fix
Prior R1 failed in `test_47_symlink_root` before reaching security code because Windows denied symlink creation (WinError 1314). R2 retains native link testing where permitted and uses a narrowly scoped mocked `is_symlink` predicate only when this exact operating-system error occurs. Reported 71/71 therefore means all behavioral tests passed; on privilege-restricted Windows it does **not** independently test the native filesystem symlink primitive. There is no live acquisition authorization.
