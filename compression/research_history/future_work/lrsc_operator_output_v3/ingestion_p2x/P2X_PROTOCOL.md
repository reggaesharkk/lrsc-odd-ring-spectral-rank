# LRSC V3-P2X — OFFLINE bounded ZIP / GZIP / CSV ingestion rehearsal

**Status:** experimental implementation test, not an authorized acquisition, final preregistration, production decoder, or scientific result.

## Parent decisions preserved

P2V HEAD metadata check remains blocked. P2W proposed a conditional response-body validation amendment; its status remains `INDETERMINATE_NOT_CERTIFIED` and authorizes no GET. P2X retains the 9 P2V, 8 P2U and 8 P2W file hashes unchanged and never accesses any original or reserved final data.

## Fixed prospective source interpretation

Use exact names, source IDs and columns from the P2U proposal and P2R spec: UCI Appliances Energy #374 / `energydata_complete.csv` / `Appliances`, Bike Sharing #275 / `hour.csv` / `cnt`, Metro Traffic #492 / `Metro_Interstate_Traffic_Volume.csv.gz` / `traffic_volume`. Metro's CSV is nested in ZIP as GZIP. Accept only the exact expected member, no substitute and no automatic archive recovery. The returned **measurements x are not compressed**; P2R must derive the 99-value output y before any codec is assessed.

Exactly 32 fixed slots per series, starts at source rows 0,99,...,3069 with 99 original rows per slot. Do not sort, shuffle, interpolate, replace, slide or optimize the input series. Blank/nonfinite/invalid values exclude precisely their fixed slot (and are counted), while missing headers, duplicate headers, structurally malformed CSV, invalid UTF-8, unsafe ZIP structures, corrupted CRCs or exceeded limits abort ingestion entirely. Short archives do not move earlier start indices; insufficient trailing rows are reported as exclusions without replacement.

Only supplied mock archive **bytes** enter `p2x_ingest.py`; it contains no networking or filesystem acquisition interface. It checks ZIP magic, size, central-directory declared contents, canonical member names, symlinks, duplicate/encrypted entries, ZIP expansion and compression ratios, and reads all ZIP members with bounded CRC-checked extraction. Nested GZIP is decompressed under a strict expanded-size cap; truncation, trailing data and concatenated members are rejected. CSV uses strict UTF-8(-BOM) and strict syntax; it validates the required numeric column and row structure.

## Offline gate (P2X)

P2X verifies the 8-file P2W, 9-file P2V and 8-file P2U manifests and exact P2W/P2V/P2U critical source and status hashes. It runs 40 local synthetic ingestion tests and three additional mock family replays; writes new evidence with an independent SHA-256 manifest (9 entries); refuses overwrite; never sends HTTP requests or reads actual prospective archives. The package does not implement transport, real acquisition, the P2R transform or any codec evaluation. Passed mock tests cannot establish whether the actual UCI file formats/archives meet the locks.

## Gates remaining **before any GET**

- Independently review all source identities and licensing, full transport, raw archive write-once acquisition/provenance, ZIP/GZIP/CSV parser, P2R transformation, seven codecs, independent decoding, deterministic error metric and report generation **as one integrated implementation**.
- Pin exact Python, NumPy, compression libraries, source URL behavior, run environment, byte accounting, selections, invalid-value policy and source manifest versions. Complete separately versioned independent tests covering end-to-end mock archives.
- Approve and hash the complete prospectively specified runner and analysis protocol before first access to original UCI measurements. Archive response size and SHA-256 can first be observed during explicitly authorized **one-time** acquisition, then sealed before analyzing measurements; no posthoc source switching.
- Do not touch historical reserved final holdouts. No LRSC-specific superiority claim follows from the historical synthetic or operator-derived comparisons.
