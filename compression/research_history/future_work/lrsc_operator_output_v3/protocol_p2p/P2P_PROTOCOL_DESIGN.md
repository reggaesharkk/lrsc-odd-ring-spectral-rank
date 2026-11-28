# LRSC operator-output V3 — P2P prospective evaluation design (NOT FINAL)

**Status: DESIGN ONLY / NO PROSPECTIVE DATA ACCESSED.** This is a proposal staged after the P2O research-source freeze. P2O's `P2O_PROSPECTIVE_PROTOCOL_DRAFT.md` remains unchanged. Nothing in P2P authorizes touching either reserved final holdout. No production approval or LRSC-specific compression superiority is claimed.

## Anchored candidate

* Source: exact frozen portable P2M package recorded in `P2O_CANDIDATE_SOURCE_LOCK.json`, protected by `P2O_SNAPSHOT_SHA256.txt`.
* Input: precisely 99 finite IEEE-754 binary64 samples of the **derived operator output y**. No knowledge of source x, seed, true preimage, column name or data-source identity is available to encoder.
* Precision/error: stable fail-closed relative L2 <= 0.001; check zero, tiny and large finite vectors separately.
* Fixed modes: `P2C:index` (`L3C1` version 1 mode 0), P2B dense FP16+zlib (`P2B1` version 1), with the P2M FP32/FP64 fallbacks. Choose smallest valid *complete* serialized stream; dense wins ties.
* No candidate tuning, parameter selection, source-dependent policies or changes after prospective data are viewed. Keep previous P2F 142 cases as development evidence only.

## Proposed *new* source families (metadata checked only)

Refer to `P2P_SOURCE_CANDIDATES.json`. Proposed sources are: UCI 374 appliance energy, UCI 275 hourly bicycle rentals, UCI 492 Metro Interstate Traffic Volume. These were **not** among the three P2F public data files. Their exact data-file download URLs, immutable-byte provenance, and ingestion runner have NOT yet been frozen.

Each family contributes exactly 32 **preassigned slots**. Take the first 32 complete disjoint blocks `[99*i : 99*(i+1)]` in the declared numeric column, for `i=0,...,31`, preserving original CSV row order. A malformed, missing, sentinel-marked, or nonfinite reading invalidates the full slot, which remains an explicitly counted failure/exclusion; never slide, fill, substitute, or drop rows to improve performance. A zero-variance full block remains eligible and maps to an all-zero normalized source. Do not exclude outputs based on savings or support sparsity.

**Target derivation, fixed to the P2F procedure:** for each 99-point valid source block, population-normalize each window, then multiply by 0.7. For constant blocks set x=0. Use periodic neighbors, `j_i = x_i - min(x_{i-1}, x_i, x_{i+1})` and `stress_i = ((x_i-x_{i-1})^2+(x_i-x_{i+1})^2)/2`. Set `z_i = j_i` only if `stress_i > 0.08`, otherwise zero. Define `y_i = (z_{i-1}+z_{i+1})/2-z_i`. Use float64 calculations, no metadata passed to encoder, no alternative transforms based on results. Retain source x and transform implementation solely in the evaluation harness for independent reference checking.

This is **compression of derived signals**, not compression of original observations or naturally measured LRSC operator outputs. Report zero outputs separately.

## Comparator design gate — still open

Before final preregistration, implement and test independent decoders and fully counted binary payloads for:

1. Raw FP64 with a documented framing convention.
2. Raw FP32, only where stable relative L2 <= 0.001.
3. Dense FP16+zlib and dense FP16+zstd, each with clear framing, versions and fallbacks.
4. At least one **generic support-matched sparse-index control**. It must operate on the identical y and use equivalent support and coefficient precision where mathematically meaningful. Document any inability to match support exactly; never compare unequal information budgets as if they establish a unique LRSC advantage.

Every method must use the same y, tolerance, byte accounting and independently verified decoding. Count complete headers, mode flags, CRC, indices, coefficient bytes and per-window dispatch/selection overhead if transmitted. Do not present an oracle minimum across unrelated codecs as practical encoder throughput without measurement.

## Outcomes to preregister before data acquisition

* Primary: aggregate complete serialized bytes for all eligible targets at tolerance, with method-specific failure counts. Predeclare how failed cases are handled; a method that cannot meet tolerance needs a valid counted fallback, not an invisible exclusion.
* Report paired per-window comparisons and per-source totals, including negative and zero-benefit windows. Primary comparative statement is an **engineering** result relative to each named baseline; keep LRSC-specific interpretation separate.
* Secondary: decoder agreement, worst-case relative L2, throughput (warm-up/repeats/pinned CPU), memory, and cross-platform exact byte and FP64-decoded fingerprints.
* Sensitivity: label zero vectors, invalid rows, source-level dependencies, large amplitude and normalizations. No assumption that 96 windows are independent draws.
* A result that disappears against an appropriately matched generic sparse-control is **not** evidence for an LRSC-specific mechanism, even if the software compresses effectively.

## Preconditions for P2Q final source and runner lock

1. Independently validate source metadata/license and exact downloaded-data URLs without viewing observations; predeclare acquisition timestamp or pin immutable archive digests when available.
2. Finish all generic comparator implementations and tests using historic development fixtures only; store code, versions, package lock and public format contracts.
3. Freeze exact ingestion and transform runner, row counts and exclusion policy, expected slots and fairness rules, with SHA-256 manifest **before** reading new source observations.
4. Write a signed-off, versioned P2Q protocol and manifest. P2P is not that final protocol and must not be described as a completed blind study.
5. The two reserved historical final holdouts remain unused; prospective UCI samples constitute a different future dataset under separate controls.

## Scientific limits

Candidate source freeze is not production approval, nor proof of a novel LRSC K11 compression result. CRC32 detects accidental corruption but does not authenticate untrusted streams. Codec memory/security fuzzing, dependency bounds and license review remain release blockers.
