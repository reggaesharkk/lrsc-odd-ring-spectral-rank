# LRSC V3–P2AB — Independent Full Evidence Audit

**Audit date:** 2026-11-22  
**Scope:** Uploaded `P2AB_FULL_EVIDENCE_AUDIT.zip`, not the local Windows D: drive.  
**Verdict:** PASS for the uploaded offline custody-and-domain mock evidence; **NOT FINAL** for acquisition, scientific preregistration, production, or LRSC-specific compression.

## Artifact identification

- ZIP SHA-256: `a93a89f51848566304a063df0f221b0d75c12629f5e3988dccd799a22a1dc468`
- ZIP entries: 22 (20 evidence files, one manifest, one directory entry)
- Manifest: `P2AB_EVIDENCE_SHA256.txt`; all 20 manifest-listed paths exist exactly once, and all 20 recalculated SHA-256 hashes agree.

## Independent verification

| Check | Finding |
|---|---|
| Manifest entries | 20/20 matched |
| Offline unit tests | 42/42 independently re-executed using matching P2X, P2Z, P2AA, P2R and P2Y source hashes |
| Original captured synthetic archives | 3/3 SHA256 matched ledger and matching metadata.json |
| Specified ZIP member and CSV SHA-256 | 3/3 matched, including nested Metro GZIP |
| Fixed slots | 96 distinct source-slot pairs at start index 99 × slot |
| Valid / excluded | 95 / 1 |
| Byte-exact 665 codec replay | Reported by Windows run; not independently replayed with frozen codec runtime for this audit |
| Real network transactions | No network implementation in p2ab_capture.py; report records 0 |
| Final preregistration | False / not frozen |

## Archive custody ledger reconciliation

| Source | ZIP bytes | Valid | Excluded | Raw SHA-256 prefix | Member |
|---|---:|---:|---:|---|---|
| appliance_energy_374 | 7,728 | 32 | 0 | `e96c71a8414030f3…` | `energydata_complete.csv` |
| bike_hourly_275 | 9,909 | 31 | 1 | `88ecf4b010189e74…` | `hour.csv` |
| metro_traffic_492 | 6,960 | 32 | 0 | `1151896b64b1d0ae…` | `Metro_Interstate_Traffic_Volume.csv.gz` |

Every full raw/archive member/CSV digest in the uploaded ledger was recomputed from the actual bytes and matched the per-source metadata. All 96 slot records were regenerated using the matching frozen parser modules and compared field by field. These are synthetic fixture archives, not UCI data.

## Reproduced additional integrity counterexamples — open finding

P2X parses CSV numeric cells using `float(cell)` before P2AA/P2AB check `float(v).is_integer()`. This loses distinctions in adversarial-but-syntactically-valid decimal strings. Direct independent synthetic substitutions in Appliances row 140 produced:

| CSV token | Resulting Python float | Slot decision |
|---|---|---|
| `2.0000000000000001` | `2.0` | VALID |
| `9007199254740993` | `9007199254740992.0` | VALID |
| `1e-999` | `0.0` | VALID |
| `1.1` | `1.1` | EXCLUDED |

**Implication:** if exact integer-valued raw observations are a scientific requirement, final source eligibility must validate raw CSV lexemes with a documented decimal policy before binary floating conversion. Consider explicit accepted notation, magnitude bounds, and overflow/underflow handling. No evidence establishes that the actual UCI datasets contain any such strings.

## Explicit scope limitations

- The 665 codec replay and corruption checks are supported by the local Windows run report, but were **not independently repeated** in this audit against 665 raw codec outputs and the exact original environment. Manifest integrity alone does not validate the semantic output of a program.
- `capture_mock` has no TLS or HTTP client and cannot verify a server, real redirect chain, timestamps, HTTP provenance or raw UCI identity.
- Same-filesystem directory rename is an offline write-once demonstration, not crash-consistent, externally immutable or adversarial concurrency-safe provenance. The code itself documents this limitation.
- The two sentinel conventions lack documented source-level missingness attribution; signoff remains open. Dataset-domain validation and scientific selection, missingness, uncertainty, overlap and runtime rules are not finally frozen.
- Historical reserved final holdouts and new prospective measurements were not used in this audit. No LRSC-specific coding superiority is established by these mock results.

## Recommended P2AC acceptance criteria

1. Record a **final exact raw-decimal value-domain policy** and scientific justification for each of the three selected columns before any acquisition.
2. Implement independently reviewed, disabled-by-default HTTPS acquisition with bounded incremental body read, fixed source allowlist, explicit redirect/headers policy, archive entry validation, bounded nested decompression and no retry or substitute based on data content.
3. Record write-once raw archive bytes, UTC transport metadata and SHA-256, then perform a readback verification and publish independently verifiable immutable provenance.
4. Freeze exact transforms, 7 serialized method choices, fail-closed reconstruction/selection, byte definitions, exclusion rules, groupwise uncertainty and paired primary analysis before first GET.
5. Re-run complete synthetic production-runner integration and independently audit source locks, failure modes and all reported stream reconstructions. Require separate explicit approval before any prospective data acquisition.

## Complete SHA-256 manifest recheck

| File | Result |
|---|---|
| `p2ab_capture.py` | MATCH |
| `P2AB_CAPTURE_LEDGER.json` | MATCH |
| `p2ab_domain.py` | MATCH |
| `P2AB_DOMAIN_POLICY_DRAFT_v1.json` | MATCH |
| `P2AB_METADATA_REVIEW.md` | MATCH |
| `P2AB_PROTOCOL.md` | MATCH |
| `P2AB_REPORT.json` | MATCH |
| `p2ab_slots.csv` | MATCH |
| `P2AB_SOURCE_LOCK.json` | MATCH |
| `p2ab_stage.py` | MATCH |
| `P2AB_TESTS_CONSOLE.txt` | MATCH |
| `raw_captures/appliance_energy_374/archive.zip` | MATCH |
| `raw_captures/appliance_energy_374/metadata.json` | MATCH |
| `raw_captures/bike_hourly_275/archive.zip` | MATCH |
| `raw_captures/bike_hourly_275/metadata.json` | MATCH |
| `raw_captures/metro_traffic_492/archive.zip` | MATCH |
| `raw_captures/metro_traffic_492/metadata.json` | MATCH |
| `README.md` | MATCH |
| `RUN_P2AB.ps1` | MATCH |
| `test_p2ab.py` | MATCH |
