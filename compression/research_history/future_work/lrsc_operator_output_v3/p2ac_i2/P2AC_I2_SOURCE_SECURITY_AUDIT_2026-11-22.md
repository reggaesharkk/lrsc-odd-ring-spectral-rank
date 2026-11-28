# LRSC V3 — P2AC-I2 source, custody, and scientific-contract audit

**Date:** 2026-11-22  
**Reviewed artifact:** `LRSC_V3_P2AC_I1_R2_Windows_Symlink_Test_Correction.zip`, SHA-256 `7fb98b5b3ba9c66c24df64552daceab6a10208c637ff10aebffc693c03bf29bb`.  
**Source integrity:** Extracted R2 manifest `SHA256SUMS.txt` matches SHA-256 `554509ff34d76f96fcfab95aed80c9c1d5da867c426b04c500805c04bc9a4e70`; its 13 referenced file digests independently match.  
**Local checks:** Replayed the original R2 **71/71** unit tests on the audit host (Python 3.13.5, with the original P2X source), plus **13/13** independent I2 read-only auditor tests. This is **not** the user's Windows/Ubuntu locked-runtime replay; those results were shown in screenshots. The I2 script will recheck their actual evidence when run on the user's WSL environment.

## Decision

- **OFFLINE engineering:** The user's reported Windows and Ubuntu R2 runs passed 71 tests and 665 artificial stream comparisons; their three CSVs matched byte-for-byte and JSON metrics matched semantically, as shown in the current conversation. The current I2 auditor will verify both result directories directly; this report does **not** claim to have separately opened either directory here.
- **Production HTTPS acquisition:** **NO-GO.** R2 `p2ac_transport.py:144-146` deliberately raises `PermissionError` in `acquire_live()`. Therefore actual network behavior, transport error custody and archive acquisition cannot be production-certified from R2 tests.
- **Scientific preregistration:** **NOT FROZEN.** P2AC-I2 adds **no** authorization to fetch prospective data, inspect historical holdouts, or claim LRSC-specific compression superiority.

## Source-level findings (ordered by blocking relevance)

| ID | Severity | Grounded evidence | Required resolution |
|---|---|---|---|
| I2-01 | BLOCKER | `p2ac_transport.py:126-146` provides a descriptive HTTPS plan but no authorized live implementation. | Build and independently inspect a versioned transport implementation with exact URL/authority verification, TLS hostname verification, no redirects, explicit proxy/DNS policy, timeouts, bounded streaming, precise status/header validation, bounded parse, and request-failure disposition. Test against an **offline local mock server** before any real GET; the server must never connect to public UCI during preflight. |
| I2-02 | BLOCKER | `p2ac_stage.py:173-218` explicitly loads `fixture_archives()` and requires **95 valid + 1 excluded**, 665 streams and exact historical P2Y hashes. | A separate prospective runner must enforce **96 scheduled slots** but must **not** hard-code synthetic fixture outcomes or compare new observations to old P2Y streams. Preserve R2 unchanged as an offline regression reference. |
| I2-03 | HIGH | `PINNED_COMPONENT_SHA256.json` and `p2ac_stage.py:101-113` directly pin the P2M **encoder** but not the imported P2M **decoder** (`p2ac_stage.py:168`). P2O's earlier snapshot records decoder SHA-256 `0fd946ed...e39616`. | Audit the decoder's exact bytes separately (I2 verifier adds this check), lock the complete decoder and native dependency chain for the future runner, and plan independent decoder-source review. |
| I2-04 | BLOCKER | `p2ac_transport.py:69-123` uses temporary write + file `fsync` + directory rename, with a `.lock-` directory; it explicitly disclaims malicious filesystem races and crash proof. Receipt `metadata.json` (`:104-114`) marks injected test origin, not live network. | Specify trusted directory ownership, strict no-symlink ancestors, exclusive creation, verified `fsync`/directory durability on supported platforms, crash recovery, failure-attempt log, verification of source/content before publication, and failure isolation. Hashes demonstrate integrity against later changes but not absolute immutability. |
| I2-05 | BLOCKER | `p2ac_policy.py:20-47` implements an exact-decimal **draft** integer eligibility policy with unapproved sentinel conventions; `P2AC_CONTRACT_DRAFT.json` states domains require signoff. | Independently approve variable units, integer format/range, sentinel semantics, row/slot inclusion, malformed source and missing-data policy, with explicit refusal behavior before acquisition. |
| I2-06 | HIGH | `p2ac_stage.py:166-171` imports the **same frozen shared** decoder and compressor modules; `P2AC_CONTRACT_DRAFT.json` explicitly says independent decoder implementation is not certified. `p2ac_stage.py:118-123` checks package version strings, not binary wheel/native library hashes. | Pin native library builds, perform an implementation-level independent decoder review/cross-implementation audit, and establish exactly which conclusions shared-source cross-platform agreement supports. |
| I2-07 | BLOCKER | `p2ac_scoring.py:56-65` reports descriptive paired byte sums but explicitly leaves selection overhead and independent decoder uncertified; `P2AC_PROTOCOL_DRAFT.md` leaves clustering and inference unfrozen. | Freeze before any real GET: primary P2M vs dense FP16+zlib contrast, source-specific counts and exclusions, zero-output strata, dependence assumptions, uncertainty rule (or explicitly descriptive-only), secondary comparisons, tolerance, fallbacks and all stream headers/selection overhead. |
| I2-08 | MEDIUM | `p2ac_transport.py:27-54` validates optional `Content-Type` and `Content-Length` after receiving a response-like object; it does not itself control HTTP connection construction or any hidden proxy/redirect behavior. | Test the **actual network client's** response parsing and TLS/proxy/redirect behavior. Do not mistake injected object tests for live transport tests. |
| I2-09 | MEDIUM | `tests/test_p2ac.py:test_47_symlink_root` substitutes a mocked predicate on Windows only if native symlink creation is denied (WinError 1314). | Verify native filesystem behavior on Windows with an appropriate security test environment; preserve the existing simulated test as separate evidence. |

## Candidate target and scientific limitations

- The task is compression of **99-point derived periodic operator outputs** `y`, not the underlying UCI measurements. The frozen P2R transformation is reused; encoder gets only `y`.
- Exactly three proposed datasets, 32 disjoint 99-row slots each, no replacement of excluded slots. The read-only I2 auditor verifies this allocation for archived **artificial** R2 fixtures, not prospective data.
- The P2M candidate beats dense FP16+zlib by 569 serialized bytes on archived artificial fixtures (2,893 vs 3,462). Prior analysis recorded 416 of those bytes from constant appliance fixtures. These are engineering observations, **not** new independent real-data evidence and not proof that an LRSC-specific dictionary is superior.
- The generic sparse comparisons are not a matched non-LRSC operator-dictionary ablation. No mechanism-specific compression claim is authorized.

## What the I2 independent verifier adds

The bundled `p2ac_i2_readonly_audit.py` reads the **existing** Windows and Ubuntu R2 results without codec execution and without touching prospective data. It verifies:

1. The version-anchored 13-entry R2 manifest; P2X/P2R/P2T/P2Y/P2AB prior manifests (9/8/9/12/20); 9 frozen component hashes; 10 P2Q source hashes; and the separately pinned P2M decoder.
2. Both 26-entry R2 evidence manifests, every local SHA-256, safe relative paths and no symlinked evidence components.
3. Every one of 96 fixed slots, 665 distinct seven-method records, 96 target digest entries, positive byte counts, finite errors ≤0.001 and the recorded run scope.
4. Recomputed seven-method byte totals and per-source P2M-vs-FP16+zlib paired wins/losses/savings.
5. Three captured artificial archive body hashes, lengths and read-back metadata in each platform ledger.
6. Windows↔Linux **byte-exact** case/slot/target CSVs and **semantically identical** metrics and custody JSON (formatting differences permitted, value/type differences rejected).

The audit is intentionally **fail-closed** on a missing, modified or unrecognized artifact. It writes only an entirely new evidence folder under the user's Ubuntu home; it will not overwrite archived runs. If the local historical files have drifted or an output path differs, the audit exits with an error and requires investigation, not a silent substitution.

## Authorization gates required before first prospective data GET

1. Independent signoff on source identities and exact immutable acquisition contract; source bytes initially unknown must be captured **once**, hash-pinned upon first approved fetch, and not swapped after observing values.
2. End-to-end live HTTPS downloader and archival custody independently reviewed with offline network-failure injection. Document how HEAD responses lacking metadata are treated; do not replace official source URLs after inspecting data.
3. Independently audited encoder/decoder interfaces, versioned dependency inventory and output metadata, strict failure and corruption behavior.
4. Fully written and signed scientific preregistration with exact metrics, source-level denominators, missingness/exclusions, zero-target strata, dependence/uncertainty plan, version/seed locks and non-LRSC matched ablation if an LRSC-specific claim is sought.
5. Separate explicit approval to perform the first prospective GET. Both historical reserved holdouts remain untouched.

**P2AC-I2 is a source-and-evidence review gate, not a production transport certification.** Do not run any public-data acquisition as a consequence of passing its offline checks.
