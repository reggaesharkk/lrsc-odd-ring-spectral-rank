# LRSC V3 — P2AC-I3 preregistration and analysis plan (NOT FROZEN)

**Status: DESIGN DRAFT ONLY / NO PROSPECTIVE GET / NO HOLDOUТ ACCESS.**
Version: `P2AC-I3-P0`, 2026-11-23. This document is a decision draft, not an independently approved preregistration, implementation of the full evaluator, or evidence of compression superiority. The archived P2AC-I1-R2/P2AC-I2-R1 results remain frozen.

## Research question and estimand

Does a frozen two-mode P2M *operator-output* encoder reduce **complete serialized byte size** compared with a preselected dense FP16+zlib baseline when reconstructing a deterministic 99-element transformed vector `y` to relative L2 error <=0.001, and is any saving **specifically due to LRSC** rather than generic sparsity, clustering, or selector choice?

Original measurements are input **x** and are not themselves compressed by P2M. Each window is transformed by frozen P2R `make_target` to **y**. The 2026-11-23 L0 lossless CSV experiment is a separate exploratory study; it is neither this endpoint nor evidence of LRSC-specific advantage.

### Important selector limitation

P2M's menu *includes* the dense FP16+zlib comparator. Assuming identical permitted reconstructions, it cannot be larger than that option when choosing minimum complete encoded bytes. Thus a `wins/ties/losses` result of zero losses versus its *own menu member* is partly mechanical. The magnitude of savings and a **support-matched generic selector and a credible no-LRSC ablation** are essential for any mechanism-specific claim. A lower bound for selection overhead cannot be zeroed without justification: count mode flags and decoder requirements in the complete stream.

## Proposed fixed population (historical P2F is development data; not reused as prospective)

- Three **proposed**, not yet separately approved, official UCI archive identifiers and exact URLs: `appliance_energy_374` (Appliances), `bike_hourly_275` (cnt), `metro_traffic_492` (traffic_volume). The proposed URLs are the literal constants in P2AC-I1-R2's transport source and I3's review-only source. Source filenames and ZIP nested GZIP member identity from P2R acquisition specification. Exact URLs may not be swapped after measurements are viewed; inability to fetch is a reported source-level failure.
- 32 non-overlapping ordered 99-row windows per source at indices 0,99,...,3069, i.e. **96 scheduled slots**. The true count of eligible slots is unknown; **do not assert 95 valid/1 excluded** from artificial regression fixtures.
- Each source must have at least 3,168 data rows and a complete structurally valid archive. Short sources cause source-level integrity failure, not padding or moving windows. Subsequent rows are checked structurally but not used to choose replacements.
- A reading that is missing/malformed under the **to-be-signed-off numeric policy** excludes its preallocated 99-row window. Preserve all exclusion reasons, source/slot IDs and row indices, even when zero eligible windows. No imputation, reordering, substitution, exploratory scanning or per-source method changes.
- Exact-decimal nonnegative integer domain (<=2^53-1) and sentinel values `-999`, `-99.99` are presently **draft only**, pending independent source-domain approval. Source CSV parser must be single agreed implementation; P2X ZIP/GZIP bounds and CRC checks must be reused. Reject ambiguous spellings rather than rounding to an accepted value.

## Compression and decoder rules

- P2M *frozen* encoder and complete bitstream; labels, modules, runtime dependency locks, operating system, CPU characteristics and side-information requirements must be recorded. The decoder implementation must undergo independent-source review; R2 shared-source replay alone is insufficient.
- Primary comparator: frozen dense FP16+zlib, **the same exact mode/implementation** that appears in the P2M menu. Additional locked comparators: raw FP64, raw FP32 (only if tolerance passes), dense FP16+zstd, generic identity sparse and support-matched generic sparse. Report their complete bytes and error; no oracle-like selection of the best across an expanded set as the declared primary baseline.
- Must develop and lock a **matched no-LRSC ablation** that has the same codec menu, header accounting, quantization and numerical accuracy but omits the LRSC-specific component. Until implemented, the proposed `generic_support_matched` stream is **not automatically equivalent** to this ablation.
- All modes must satisfy finite scaled relative L2 <=0.001 against y, fail closed on nonfinite error and invalid zero-target reconstruction. For exact zero target, declare zero error only on exact zero reconstructed output; otherwise fail. Measure measured decoder error independent of encoder's self-claim. Every positive candidate includes complete serialized header, checksum, mode tag, seed/dictionary ID, method-selection and external side information. Any shared global dictionary costs are amortized by a prespecified accounting schedule or fully charged; no uncharged preimage/sparsity support information.
- Any method that fails decode, correctness or claimed error must have a recorded failure and cannot silently vanish from the denominator. Pre-register fallback behavior *before acquisition*; no posthoc eligible-window selection.

## Primary and secondary endpoints

1. **Primary descriptive endpoint:** paired aggregate total fully serialized P2M bytes minus total dense FP16+zlib bytes over **all eligible fixed slots** for which both codecs satisfy the frozen error criterion. Also publish each method's decode/accuracy failure count and total missed slots, so paired-case exclusions cannot create a misleading result. **Do not regard the non-increase property as scientific novelty.**
2. Required matched-control endpoint for a mechanism claim: aggregate bytes for P2M against the locked generic support-matched / no-LRSC selector, including all overhead. **No LRSC-specific claim if this mechanism ablation is absent or the advantage disappears.**
3. Report by-source counts and paired differences, per-window wins/ties/losses, zero-target and nonzero-target strata, distributions of error, raw bytes and raw dataset size as distinct quantities, plus encoding time, decoding time and peak memory measured separately after preregistered methodology is set.
4. Inference: with only three source families and correlated nearby time-series windows, nominal independence of 96 windows is untenable. **Report descriptive family-level effects and do not claim a population p-value/CI until the sampling/cluster unit and valid uncertainty design are independently approved.** If the scientific team wants confidence statements, freeze the seed, independent unit definition and resampling procedure before the first data GET; bootstrapping windows as IID is prohibited.
5. General scientific-compression leadership statements require fair error-equivalent comparisons with reviewed ZFP/SZ3/MGARD or other relevant external codecs, accounting for all settings and side information. These are not yet implemented in this runner.

## Evidence integrity and data custody

- Explicit source-domain approval and exact URL allowlist before any acquisition. HEAD is not required; missing Content-Length and Content-Type can be accepted only with bounded binary download, checksum, strict archive validation, and complete retained failure evidence.
- One authorized first GET per source unless a separately preapproved failure-retry policy is frozen. No silent retries, redirects, proxy auto-discovery, insecure TLS or substitutions. Raw body hash and member/CSV hashes are captured at acquisition and stored in unique attempts with failed attempts recorded, alongside time/host/client/software metadata. Hashes protect audit consistency but do not prove remote authenticity or immutable media.
- A separately reviewed durable write-once evidence store, crash recovery, independent validation of ZIP/GZIP/CSV and trust-boundary controls are required. The I3 review-only custody example is **not** this store.
- Freeze hashes for candidate encoder and decoder, all baselines, P2X archive parser, P2R transformation, scientific policy code, runner, native dependencies (including wheel/ABI/build), this protocol and entire source-selection manifest; sign and timestamp the frozen release outside the ChatGPT session.
- Record consent/approval of the first prospective acquisition as a separate artifact with date, operators and precise permitted source set; **this I3 package contains no such authorization**. Both historical reserved final holdouts are untouched.

## Explicit unresolved signoffs

1. Exact scientific numeric policy and sentinel interpretation, including source-specific variable ranges and units.
2. True complete HTTPS implementation, public DNS/private address handling, TLS/proxy/redirect/downgrade/timeout/bandwidth rules, and tests against a local TLS server with certificate verification.
3. Trusted-root, safe ancestor validation, exclusive custody locks, failed-attempt journal, atomic publish and tested power-loss/crash recovery on Windows and Linux filesystems. Consider the threat model of a local adversary; use a dedicated secure store when appropriate.
4. Decoder independence, complete source+native dependency closure and error handling.
5. Exact no-LRSC ablation, post-selection overhead, fair external comparators and final acceptable scientific success criterion.
6. Prespecified uncertainty/inference design (or signed descriptive-only scope), final protocol signatures and explicit first GET authorization.

**Decision = NO_GO_FOR_PROSPECTIVE_GET.** This draft makes NO assertion that LRSC beats ZFP/SZ3, compresses original measurements, or produces a lossless advantage.
