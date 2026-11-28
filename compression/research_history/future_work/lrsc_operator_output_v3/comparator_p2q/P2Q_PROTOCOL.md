# LRSC Operator-Output V3 — P2Q Comparator **Development** Contract

**NOT a finalized P2Q preregistration; NOT new-source testing.**

## Anchors

- Read-only P2O candidate snapshot: 170 SHA-256 entries; frozen P2M portable encoder digest `35d6f038792f2aa0af655c90e5aebd30d48dac1204452d767e602f4861873aff`.
- Read-only P2P design snapshot: five SHA-256 entries. Its three proposed UCI datasets **are not downloaded or opened**.
- Development fixtures: exactly `96 × 99` FP64 values from the previously explored `p2_development/development_outputs.npy`, pinned digest `369f9149e367020fd5b9c8a1022f7fbf7a96586cd9f183b94e2e0bf745587168`.
- No changes to the candidate, no access to the Phase II holdout, no access to the new V3 prospective holdout.

## Codec and comparator stream formats

All streams are self-describing and complete; they include headers, all coefficients/indices, compressed payloads, and 4-byte CRC32. No external dictionary, per-file format tag, side channel or metadata is used. CRC32 is **not authentication**.

- Frozen P2M candidate: exact original `L3C1` P2C:index or `P2B1` dense FP16+zlib, with the specified raw FP32/FP64 fallbacks; **no modifications**.
- `C2Q1`, version 1, N=99: fixed ten-byte header `<4sBBBBH>` and four-byte CRC. Mode 0 FP64 raw; mode 1 FP32 raw; mode 2 FP16+zlib level 9; mode 3 FP16+zstd level 9. FP32 and FP16 only accepted if an independently decoded stream meets relative L2 ≤ 0.001. Both use FP64 raw fallback if needed (FP16 can first fall back to FP32 raw). Full bytes of the *actual selected fallback* count.
- `G2S1`, version 1, N=99: `<4sBBH>` eight-byte header, one-byte K, K one-byte sorted indices and K little-endian FP16 coefficients, four-byte CRC. Total **13 + 3K bytes**, identical header/index/FP16 accounting to P2C:index. Its reconstruction basis is the **identity on output y**, not the inverse-Laplacian sparse-preimage basis. It is a **generic control**, not an otherwise-identical LRSC ablation.
- Generic identity sparse adaptive: deterministic fixed search over K=0..99, highest absolute y entries first (index tie-break), choose the smallest K whose decoded output passes L2. Otherwise FP32/FP64 raw fallback.
- Generic support-matched control: K is the number of sparse-preimage coefficients in the *P2C index candidate*, when one exists, whether or not P2C passes distortion. K is reused by the generic identity sparse baseline; its indices and coefficients are encoded and counted in its own stream. When P2C produces no candidate, the count is absent and a counted FP32/FP64 fallback is used. This control is **conditional/oracle-assisted**, and is not a standalone fair ablation. Do not use differences versus it to claim LRSC-specific gains.

## Scientific accounting

1. The reported target is derived output `y`, **not raw measured x**.
2. Evaluate every method on the same finite 99-vector and check errors against `y` with an overflow/underflow-resistant metric. Never drop a method's failing case or discount fallback bytes.
3. Log all 96 × 7 self-identifying binary streams and hashes, 672 per-method records; record generic direct-candidate failures and K-unavailable cases.
4. Record zstd backend and version. On Windows use Python `zstandard`; Linux may use linked `libzstd` for local development. Identical compressed bytes across library versions/platforms are **not** assumed.
5. This measures only development **file sizes and reconstruction errors**, not throughput, energy, large-scale compression, or prospective independence.
6. Not all theoretical codec comparisons are apples-to-apples. In particular a generic identity coefficient encoder and a periodic-Laplacian preimage encoder synthesize **different dictionaries**. Source specificity is a separate unresolved research question.
7. A separate **P2R finalized runner and immutable data-acquisition lock** would be needed before any P2P/UCI dataset observations are accessed. No implicit holdout authorization is created by running P2Q.

## Outcome

A valid P2Q run reports 30 tests passed, 96 historical development vectors evaluated, 672 full streams produced, all reconstruction errors ≤ 0.001, all evidence rehashed, new dataset downloads = 0, and final holdouts = 0. These counts are **engineering conditions**, not scientific superiority claims.
