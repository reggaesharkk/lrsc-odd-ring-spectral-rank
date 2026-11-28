# LRSC V3/P2AA — Independent evidence audit

Date: 2026-11-22 (Asia/Kolkata)

## Verification performed

Independently recalculated SHA-256 of all 12 uploaded P2AA evidence files (`README(7).md` is the uploaded filename of the `README.md` evidence entry). **12/12 matched** `P2AA_EVIDENCE_SHA256.txt`. This proves byte-level agreement with the submitted manifest, not independent authorship or independent scientific validity.

Parsed the uploaded `p2aa_slots.csv` in full. **96 unique canonical source/slot identifiers**, 32 for each of three sources, and start positions exactly `99*slot`. **95 valid** slots and **one excluded** (Bike Sharing slot 1, `invalid_values=1`, `domain_invalid_values=0`, `missing_rows=0`). Six example scenarios match their expected statuses. Read `P2AA_REPORT.json` and `P2AA_TESTS_CONSOLE.txt`: they report 24/24 tests, 665 byte-exact stream replay cases and 665 corruption rejections. The 665 underlying binary streams were not submitted separately; source-level reexecution was not performed as part of this independent file audit.

P2AA reports `GET_attempts=0`, `prospective_data_downloaded=false`, `historical_holdouts_accessed=false`, `candidate_frozen=false`, and `final_preregistration_frozen=false`. These are **run-record assertions**, not an independent network/filesystem trace.

## New source-metadata discrepancy

P2AA's draft policy permits a fractional value for the UCI 374 selected target `Appliances`; official UCI metadata classify `Appliances` as an **Integer** target measured in **Wh**, with no missing values declared. Bike `cnt` denotes total rental counts, and Metro `traffic_volume` is also an Integer hourly count.

Source documentation:
- https://archive.ics.uci.edu/dataset/374/appliances+energy+prediction
- https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset
- https://archive.ics.uci.edu/dataset/492/metro+interstate+traffic+volume

The historical P2AA evidence is valid **as a record of its specified tests**, but the policy should not be approved unchanged. In P2AB, add a *versioned* post-P2AA domain filter that rejects fractional Appliances readings without moving/imputing any slots. Existing synthetic fixtures remain valid because their values are integer-valued.

The same UCI documentation does **not** substantiate `-999` or `-99.99` as original missing-value markers for these datasets. P2Z/P2AA's mechanical sentinel exclusions should be preserved in historical artifacts, but their source attribution remains unresolved until independently approved. All three new target domains reject those negative values regardless of their prior sentinel label.

## Go/no-go decision

**P2AA offline engineering audit: PASS (file integrity and expected recorded outcomes).**

**Scientific source-domain policy: NOT YET APPROVED.** Source-domain amendment, approved missingness handling, acquisition-provenance implementation review, evaluator/metric freeze, and independent final preregistration must precede any real prospective GET. The 569-byte synthetic paired saving is not a scientific finding about external compression performance or LRSC specificity. Neither historical holdout should be accessed.
