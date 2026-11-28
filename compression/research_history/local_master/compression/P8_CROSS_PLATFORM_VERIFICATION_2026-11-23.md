# P8 — independent cross-platform verification of uploaded evidence

**Date:** 23 November 2026. **Status:** PASS for report/manifest consistency, not independent payload decoding.

Windows and Ubuntu uploaded **identical 142-row case CSVs and semantically identical JSON summaries (different line endings)**. Both 144-entry SHA256 inventories match their own case CSV and summary bytes. The inventories differ only at the summary JSON hash, while the summaries match semantically but differ in raw bytes because Windows uses CRLF and Ubuntu uses LF; this implies their saved manifest summary hashes differ, and each matches its own submitted summary. All 142 case-row converted-stream hash claims match the named SHA256 manifest entries.

| Measure | Frozen P2M | P8 generic repack |
|---|---:|---:|
| Total compressed stream bytes | 12,251 | 11,125 |
| Improvement | | 1,126 bytes / 9.19109% |

**Per-case:** 79 smaller, 63 unchanged, zero larger; 117 sparse frames repacked, 25 dense frames unchanged. Source saves: stock indices 384 B, Seattle weather 681 B, Mauna Loa CO₂ 61 B. Reported decoded FP64 equality: 117/117 changed sparse frames including signed zero.

**Evidence boundary:** The six uploaded documents do **not** contain the 142 `converted_streams/*.bin` payloads; therefore this analysis independently checks hashes *listed* in reports and row-by-row byte accounting, but cannot independently rehash or decode each actual payload. Previous source package replay reports that it performed those checks. This is repacking of already explored compressed operator-output streams, not lossless compression of original measurements, nor evidence of an LRSC-specific advantage. Running times of 0.063 s and 0.101 s are useful observations, but not comparable performance benchmarks without controlled repeats and scope definitions.

**Recommended next step:** preserve this frozen P8 result and prioritize (i) fair conventional/generic support coding comparator with independent external codec and source-size overhead, and (ii) scientific preregistration and genuine unopened datasets before stronger claims. Do not touch reserved holdouts.
