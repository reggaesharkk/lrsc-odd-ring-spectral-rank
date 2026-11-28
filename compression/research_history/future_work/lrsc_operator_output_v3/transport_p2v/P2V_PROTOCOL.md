# LRSC V3–P2V — OFFLINE transport and preregistration preflight

**Status:** `P2V_OFFLINE_TRANSPORT_PREFLIGHT_NOT_FINAL` — this is not a preregistration, prospective data result, or authorization to acquire data. The default command contains no network action. The separate, opt-in metadata-only HEAD probe (not invoked automatically) is described below.

## Already frozen historical input

- P2O frozen P2M encoder: `35d6f038792f2aa0af655c90e5aebd30d48dac1204452d767e602f4861873aff`.
- P2R ingestion/periodic-stress transform: `352dd34b0a51a1dc52f0a3aa53136e47947a4b1a643656ea0e6c739c41ebd62e`.
- P2T synthetic evaluator core: `189f779e2eac4bce8330b11c307729667a8412accc90a7599cbffa9563ba2e48`.
- P2U proposed source plan: `86a10465e6c5964faa43053f1395afcd8eaec79e1b0a70fd765b70a2ff767425`.
- P2U 8-entry evidence manifest must be fully verified, and P2U summary must explicitly deny archive verification, data acquisition, finalized transport or preregistration.

## Fixed prospective protocol proposal (unchanged, not final)

- **Sources, ordered**: UCI 374 (`energydata_complete.csv`, column `Appliances`), UCI 275 (`hour.csv`, column `cnt`), UCI 492 (`Metro_Interstate_Traffic_Volume.csv.gz`, column `traffic_volume`). The exact archive URLs are in P2U and unverified; no substitute may be silently chosen.
- **Slots**: 32 per source; 99 source rows each; fixed offsets `0,99,...,3069`, no overlap, in archive CSV row order; invalid/missing/nonfinite readings invalidate the assigned slot with no replacement. Constant complete windows remain eligible and map to zero normalized input. Total planned slots 96; counted exclusions preserved.
- **Target**: a *derived* 99-float64 periodic stress-mask operator output `y`, from frozen P2R normalization and operator, not the original measurements.
- **Primary comparison**: paired complete encoded P2M bytes against dense FP16+zlib bytes for every valid slot; fixed P2M policy, not post-hoc best of seven. Per-source totals, all signed per-slot differences, wins/ties/losses, exclusion count, and zero target count. Candidate fallback streams are charged fully. Every valid stream must be independently decoded and satisfy stable fail-closed relative L2 ≤0.001; a codec with no tolerable representation must use its fixed valid counted fallback or fail the experiment, never disappear from denominator.
- **Secondary comparisons**: all seven fixed P2Q modes, independently serialized and decoded on identical `y` vectors; report totals/failure counts. Not a same-dictionary mechanism-specific ablation. Timing/energy not part of primary endpoint; no iid confidence claims on adjacent windows.
- **Failure rule**: If an upstream HTTP endpoint, member name, selected column, source-integrity, decoder, or dependency check fails, stop; preserve the raw evidence and make any protocol amendment *before* inspecting values; no retries or source substitutions chosen based on outcomes.

## Transport gate — separation of responsibilities

`p2v_transport.py` only models read-once HTTP response metadata, bounded content iterables, raw-archive ZIP metadata checks, atomic write-once sealing, and a mock HEAD-capable client interface. Its tests never contact the network. No automated GET/download command is included in P2V.

An *optional* subsequent **metadata-only HEAD** probe (`p2v_head_probe.py --authorize-metadata-only-head`) may contact the three exact proposed UCI URLs without reading response bodies. It disables redirects, requires HTTPS/200 and sensible declared lengths, and produces only a metadata report. HEAD is not proof that a later GET will return identical bytes, nor a validation of raw-archive SHA-256. Any 3xx/4xx/405, unexpected domain, or ambiguous response is an explicit review blocker. Do not automatically attempt GET or substitute a URL.

Before any later first GET, a separate independently reviewed full acquisition + bounded ZIP/GZIP/CSV parser must be frozen with exact SHA-256 and environment lock. Upon later authorized acquisition, record original server response URL, UTC timestamp, ETag/Last-Modified if present, HTTP length and returned body SHA-256 before decoding observations, and refuse overwrites. UCI public metadata does not provide an immutable raw archive hash in this package; never fabricate one. Record license and attribution from official dataset metadata in the final scientific release.

## P2V pass criteria

- Verify P2U manifest **8/8** and immutable P2U summary, proposed source plan, runtime lock and offline status.
- Offline P2V transport tests pass; pin all new source/evidence hashes.
- No network request, new prospective reading, final holdout, modification of historical results, or automatic final freeze.
- P2V output is an **engineering gate only**; its pass does *not* assert archive availability, independent prospective validation, scientific superiority or production-readiness.
