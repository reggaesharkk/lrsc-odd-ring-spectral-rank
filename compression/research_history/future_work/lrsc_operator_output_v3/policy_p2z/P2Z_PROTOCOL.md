# LRSC V3–P2Z / Offline unified slot policy — **DRAFT v1**

**Status: NOT FINAL PREREGISTRATION, NOT ACQUISITION AUTHORIZATION, NOT PRODUCTION.**

## Scope and invariants

P2Z is a **new versioned policy adapter**, not a change to historical P2R/P2T/P2X/P2Y files. It consumes strictly caller-supplied **in-memory artificial ZIP bytes** and invokes only the **unchanged, SHA-locked P2X** functions `extract_expected_member`, `inflate_nested_gzip` and `parse_fixed_windows`. It does **not** call P2R's legacy CSV/ZIP reader. For every P2X-valid 99-number tuple, the test runner calls the original, SHA-locked P2R `make_target` without changing the spectral-channel transform, floating-point arithmetic, threshold or geometry. The P2M and P2Q encoder/decoder implementations are also imported unchanged for a development-only 665-stream regression comparison against P2Y's archived cases.

- Exactly three source IDs, fixed in P2X order; 32 slots per source, length/stride 99, starts `0, 99, ..., 3069`, no movement or substitution.
- A selected source must have **at least 3,168 CSV data rows**. Shorter sources abort; longer sources must remain CSV-structurally valid, though only the first 3,168 values feed the 32 fixed slots.
- P2X classifies empty, malformed and nonfinite numeric readings as invalid and excludes the fixed slot. In addition, **finite numeric values `-999` and `-99.99`** (including alternate spellings with the same parsed floating-point value) trigger exclusion; no imputation. Other negative numbers are not prohibited by this adapter. Numeric conventions must be independently reviewed against dataset documentation before final freeze.
- P2X discards `values` in already excluded slots. P2Z **does not resurrect or reparse** them; therefore its sentinel count covers otherwise P2X-valid slots only. Pre-existing invalid counts in excluded slots remain as P2X reported.
- The P2Z effective ZIP-body cap is **50,000,000 bytes**; effective expanded CSV cap **100,000,000 bytes**. All additional P2X entry, member, CRC, ZIP naming, decompression ratio, UTF-8/CSV structure, field and row limits still apply, and may be more restrictive. Both are byte limits, not GiB/MiB. This package has no HTTP transport and does not test real requests against them.
- P2X alone performs CSV structural parsing. Under the frozen two-path historical implementation P2R `read_column` treated `-999` and `-99.99` as missing, and P2R `fixed_slots` aborts incomplete sources; P2Z restores the intended strict semantics with a new *documented* wrapper rather than editing old sources.

## Five prior differences resolved within the proposed P2Z adapter

1. `-999` / `-99.99`: P2Z post-P2X value filter, exclude fixed slots.
2. Short dataset: reject source with fewer than 3,168 rows; never pad/slide.
3. ZIP-body bound: apply old stricter 50,000,000-byte effective limit **before** P2X extraction.
4. Expanded CSV bound: apply old stricter 100,000,000-byte effective limit **after** P2X extraction/inflation and **before** P2X parse.
5. CSV behavior: only P2X parser; directly pass its already-validated numerical tuples to P2R `make_target`.

The decisions are **draft policies**, not irrevocably scientifically approved choices. No new real-source data was accessed when selecting them. Independent review must resolve whether both sentinel numbers are scientifically meaningful in each source or should be revised and versioned before observation. Such a revision would need fresh synthetic tests and a new hash lock.

## Windows execution gate

`RUN_P2Z.ps1 -Root D:\2111` first verifies all exact 8 package sources, historical evidence manifests P2X (9), P2R (8), P2T (9), P2Y (12), the key P2X/P2R/P2Y/P2M source SHA-256 and P2Q's ten source hashes. The execution enforces the same Python, NumPy and Zstandard backend versions that P2T used. It then runs 45 offline unit tests against the actual original P2X and P2R modules. Finally it evaluates the same three artificial P2Y ZIP fixtures (95 valid, 1 excluded), encodes every valid target through all 7 original methods and checks **665 SHA-256/size/mode/error values** against P2Y's archived case records. Each stream is also tested by P2Y's single-byte corruption challenge. It will fail if a source or evidence file has changed or if any stream differs.

The runner outputs `P2Z_REPORT.json`, 96-row `p2z_slots.csv`, differential examples, a unit log, source/protocol copies and a 12-record evidence manifest. Output paths must not already exist. Neither the frozen P2Y evidence nor earlier runs are overwritten.

### What is **not** tested and not authorized

- No GET/HEAD, HTTP redirects, real ZIP/GZIP/CSV source downloads, prospective observations or historical holdouts.
- No frozen complete bounded transport, ingestion/evaluator, write-once raw provenance, final scoring protocol, or final preregistration.
- The 665-stream comparison reuses the same frozen P2M/P2Q codecs as P2Y. It is a regression test, **not independent evidence of LRSC-specific compression advantage**.
- P2Y's deterministic zero-vector and periodic fixtures are not scientifically representative. Existing numeric savings have no prospective inferential interpretation.

**Next gate** (separate version): independent review and freeze of the complete acquisition + provenance + evaluation pipeline *before separately authorizing any first GET*. Historical reserved holdouts stay untouched.
