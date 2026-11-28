# P10-M4 remaining gates

**State: NOT APPROVED / NOT FROZEN. Dataset acquisition and evaluation are not authorized.** P10 remains development-only.

## Resolved in this corrections candidate

- The authorization validator requires exact equality with the two approved UCI archive ZIP endpoints. Synthetic tests reject alternate hosts, HTTP, and swapped source endpoints.
- Fresh runtime verification now runs immediately before the first codec execution in the staged harness. It reads the archived, independently reviewed v3 ZIP and verifies its archive and embedded manifest hashes, pinned Windows and WSL Python environments, package inventories, Blosc2, native executables, resolved dependency paths and hashes, exact M2b2 loader order, and worker-source hashes. A fresh check passed.
- A targeted synthetic test re-decoded archived native ZFP frames and verified that ZFP can pass through both C* and D*, for both proposed error criteria. It checked independently decoded metrics, selection envelopes and byte accounting. Synthetic decoy methods in this test are not algorithm-performance evidence.
- The user supplied a source-independence attestation dated November 25, 2026. Historical M3b provenance records ten development series from three non-UCI sources and says no UCI acquisition or holdout access occurred. Those records are consistent with the attestation, subject to the stated limits of documentary provenance.
- The reviewed v3 archive and historical evidence remain unchanged. No prospective measurement data or reserved holdout was accessed.

## Required before any prospective evaluation

1. Independent review of this exact corrections candidate and independent binding of the final SHA-256 of `P10_M4_FREEZE_CANDIDATE_SHA256.txt`. Any subsequent change requires a new review binding.
2. Separate explicit user authorization for acquisition and evaluation against that reviewed candidate hash. This authorization has not been given.
3. After authorization, verify archive redirects, exact ZIP member names/casing/layout, archive/member sizes and hashes, the complete MetroPT CSV header/order/encoding, and the hydraulic channel-file mapping and matrix properties. None can be established without requesting the two archives; neither archive has been requested.
4. If future interpretation depends on sampling time, resolve UCI 791's conflicting 1 Hz versus 0.1 Hz statements from primary documentation. The current protocol uses file-order coordinates and makes no time-rate claim.

No further implementation blocker remains for offline pre-freeze review. No data acquisition, holdout access, GitHub change, cloud provisioning, algorithm tuning, or full benchmark repetition occurred during this correction pass.
