# P10-M4 correction report

**Date:** November 25, 2026  
**Candidate state:** unfrozen; no acquisition or prospective evaluation authorization is recorded.

This is a separate correction candidate. The reviewed v3 ZIP is embedded unchanged for audit and runtime-pin comparison. Its SHA-256 remains `8f7e6673591307e504f06ff079183c12cb9d3067debbed3b83f319ee6fbb8b68`; its embedded candidate manifest remains `b0c526f47b58209f6bc29f7c2df2e91646652faa6fec2495a051f7a608b72373`.

## Corrections and results

1. **Exact endpoints.** The authorization validator now requires exact dictionary equality with the two approved archive ZIP URLs. It rejects different hosts, HTTP, and source-ID/URL swaps. The endpoint-specific test passed within the 13-test synthetic preflight suite.
2. **Fresh runtime pins.** The staged harness verifies runtime pins immediately before starting its first prospective codec runner. The check validates the reviewed v3 archive and embedded manifest; Windows Python, NumPy, and SciPy; WSL Python, NumPy, and Blosc2; native executables; exact `ldd` dependency sets and SHA-256 values; six-entry `LD_LIBRARY_PATH` order; removed loader/Python injection variables; and eight worker/codec-runner source hashes against the archived reviewed inventory. Result: `PASS_FRESH_RUNTIME_PINS`. No installation or rebuild occurred.
3. **Native selector coverage.** The targeted test reused actual native ZFP streams and 256-sample synthetic input from the already archived M4 smoke. It tested C* and D* under both criteria, re-decoded the candidate and each saved selector envelope with the existing native decoder, remeasured errors, verified envelope integrity and counted complete bytes. All four paths selected `zfp_fixed_accuracy`; ten independent native decoder invocations completed.

| Criterion | Selector | Winner | Complete bytes | Relative L2 | Range-normalized max | MAE |
|---|---:|---|---:|---:|---:|---:|
| Joint relative-L2 + normalized maximum, τ=0.001 | C* | ZFP fixed accuracy | 433 | 0.0002390136510623 | 0.0006535056106277 | 0.0008867178662472 |
| Joint relative-L2 + normalized maximum, τ=0.001 | D* | ZFP fixed accuracy | 433 | 0.0002390136510623 | 0.0006535056106277 | 0.0008867178662472 |
| Relative-L2 only, τ=0.001 | C* | ZFP fixed accuracy | 385 | 0.0008274992244333 | 0.0025420364213728 | 0.0030280872056054 |
| Relative-L2 only, τ=0.001 | D* | ZFP fixed accuracy | 385 | 0.0008274992244333 | 0.0025420364213728 | 0.0030280872056054 |

The byte totals include the native payload, 44-byte M2b2 native frame, and 13-byte M4 selector envelope. The relative-L2-only rows are judged only by relative L2; their normalized maximum value is reported but is not a gate for that criterion. For deterministic selector routing, every non-ZFP member in this targeted test is an explicitly oversized synthetic decoy carrying the verified ZFP reconstruction. Those entries are test fixtures, not encoded competitor results; this test makes no claim about which codec would win a complete scientific comparison.

## Source-independence record

The user's attestation dated November 25, 2026 is included in `P10_M4_SOURCE_INDEPENDENCE_ATTESTATION.md`. The available P10-M3b input manifest, technical report, and environment record say its ten development series came from European stock indices, Seattle weather, and Mauna Loa CO₂ and record no UCI acquisition or final-holdout access. Their hashes and manifest membership are checked in `P10_M4_SOURCE_INDEPENDENCE_PROVENANCE_REVIEW.json`. This corroborates the preserved development record; it cannot independently prove conduct outside that record. No numerical values from either proposed UCI dataset were opened for this check.

## Scope and remaining gates

The 88-row v3 smoke, M3b results, algorithms, protocol settings, coordinates, selector membership, thresholds, and continuation criteria were not changed or rerun. The protocol and coordinate files are byte-identical to the reviewed v3 archive. The 13th preflight test also checks that fresh runtime verification occurs before the first codec runner. The only native decoding performed in this correction pass used archived synthetic ZFP frames. No prospective dataset was downloaded or inspected, no historical holdout was accessed, no repository was changed, and no cloud resources were provisioned.

No further implementation blocker remains for offline review. Independent review and binding the final manifest hash remain necessary before a separate explicit acquisition/evaluation authorization. Archive redirects, exact ZIP members, source-file properties, and actual source-schema conformity can only be checked after that authorization; neither archive has been requested.

Execution records are indexed in `P10_M4_CORRECTION_EVIDENCE.json`. The exact final candidate manifest and review ZIP are generated after sealing; their SHA-256 values are reported separately in the ZIP checksum file.
