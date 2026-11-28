# LRSC V3/P2AA — source-domain validation, **DRAFT**

**NOT a production codec or prospective preregistration. No GET/HEAD, no holdout access.**

## Scientific purpose

P2Z reconciled five P2X/P2R technical parsing differences and reproduced 665 artificial-stream outputs. A remaining scientific ambiguity is *which source values are valid*. P2Z accepts `-2` and fractional bicycle/vehicle counts. That behavior follows its generic numerical parser but is not defensible as a source-specific domain policy for the three selected UCI columns.

P2AA appends a new, versioned source-domain filter after the unchanged P2Z wrapper and before the unchanged P2R `make_target`. It changes no original P2X/P2R/P2T/P2Y/P2Z/P2M/P2Q files, bytes, or historical manifests.

## Proposed domain policy

- **UCI 374 `Appliances`:** allow finite nonnegative real numbers; exclude a slot for negative values.
- **UCI 275 `cnt`:** allow only finite nonnegative integer counts; exclude a slot for negative or fractional values.
- **UCI 492 `traffic_volume`:** same finite nonnegative integer count rule.
- P2Z's existing `-999` and `-99.99` sentinel exclusions remain in force, are *not reinterpreted*, and require separate scientific signoff.
- The exclusion applies to the original fixed 99-reading slot; never interpolate, move or substitute. Already-excluded P2X/P2Z slots remain excluded. All three sources must still have 3,168 data rows and obey the bounded CSV/ZIP policies.
- `-0.0` is treated as zero; `2.0` is an integer-valued count; `2.5` is not.

## Windows offline gate

The preflight verifies exact existing manifests P2R=8, P2T=9, P2X=9, P2Y=12, P2Z=12, pins the P2Z frozen P2X/P2R/P2Y/P2M source hashes and ten P2Q dependencies, and checks the original P2T Python, NumPy and zstandard backend versions. It then runs 24 offline mock-input unit tests, replays the unchanged P2Y mock archives through all seven existing codecs, and requires all 665 stream SHA256s and byte/error/label fields to match P2Y. The 665 single-byte corruption rejections also remain required.

Expected **engineering-only** result: 24/24 tests, 96 slots, 95 valid / 1 excluded, 665/665 identical streams, 12/12 new evidence digests, zero GETs, zero holdout access, preregistration unfrozen.

## Non-approval and remaining gates

The domain rules are a draft, not an assertion that all original datasets actually contain these values. Complete endpoint/HTTP acquisition implementation, immutable raw-byte provenance, complete evaluator policy, statistical interpretation, independent decoder and source-domain review, and a version-locked final preregistration must all be resolved *before* first prospective source acquisition.

Do not conflate artificial fixture savings (569 bytes) with demonstrated LRSC-specific real-world advantage. The P2Y fixture is deliberately nonrepresentative.
