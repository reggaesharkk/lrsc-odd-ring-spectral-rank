# LRSC V3-P2T — Offline prospective-evaluator implementation rehearsal

**STATUS:** DEVELOPMENT REHEARSAL, not final preregistration or scientific result.

## Preserved boundaries

P2O P2M encoder/decoder source remains immutable. P2Q all-seven-method source remains immutable. P2R deterministic ingestion remains immutable. P2S synthetic fixture generator is SHA-locked. Both historical final holdouts and all new UCI observations must remain unopened.

## Research target and allocation

The intended target is the **99-element, float64 periodic stress-mask operator output `y` derived from each measurement window**, NOT the original UCI measurement series. The P2R transform is reused byte-for-byte, and each encoder sees only `y` (not the source measurement `x`, dataset name, normalization constants, or preimage).

Three prospectively proposed datasets: UCI #374 Appliances (`energydata_complete.csv`, `Appliances`), UCI #275 Bike Sharing (`hour.csv`, `cnt`), UCI #492 Metro traffic (`Metro_Interstate_Traffic_Volume.csv.gz`, `traffic_volume`). The source archives are not yet opened or checked for exact HTTP identity. Intended slots are 32 disjoint 99-row windows per source, starting at 0,99,..,3069, in original recorded row order; no sliding to find favorable data. Failed parsing or insufficient row count aborts the family; missing or nonfinite selected measurements exclude the fixed slot, counted as exclusions without replacement.

## Analysis after a separately authorized acquisition lock

Evaluate all seven frozen methods for every valid source slot. Compute a full self-describing decoder-reconstructable stream for each; count headers, fallback streams and all metadata. Use independent decode and fail-closed relative L2 <=0.001. Save a CRC-corruption negative test for every stream. Primary **engineering** contrast: paired total encoded bytes frozen P2M vs dense FP16+zlib on all eligible slots; report by-source and overall wins/ties/losses, byte totals, exclusions and zero outputs. Other five comparisons are secondary. Report full per-window measurements. Never posthoc choose the best method as the primary scientific claim or silently discard failed target slots.

Matched support **K** is not a matched synthesis dictionary; the generic identity-sparse baseline does not isolate an LRSC-specific mechanism. No general-purpose or LRSC-unique superiority claim follows from the comparison. Windows within a series are dependent; do not assign naive iid significance or extrapolate to unrelated data.

## P2T execution gate

Offline synthetic rehearsal imports frozen P2M, P2Q, P2R, P2S source. It validates prior 170,5,675,8,676 evidence entries, locks their known source hashes, confirms matching Python, NumPy and Zstandard versions against P2S, reruns 10 no-network synthetic tests, and regenerates exactly 672 P2S comparison bitstreams in memory. Every new stream SHA-256 and every CSV record must equal P2S. P2T writes 9 self-contained evidence files, deliberately not copying 672 duplicate streams.

## Still open after P2T

1. Independently validate exact UCI archive endpoints, TLS/redirect/acquisition rules, content size and member filenames **without examining measurements to pick alternatives**.
2. Prepare a read-once immutable archive acquisition lock and new-runner entrypoint, pin complete source and software/dependency digests, and independently review it before test acquisition.
3. Fix excluded-slot denominators, per-source paired comparisons and any statistical uncertainty reporting *before* the real-data run.
4. Do not touch either historical reserved final holdout. Do not claim final preregistration, LRSC-specific compression superiority or production approval.
