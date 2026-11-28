# P2AC-I2-R1 — Cross-platform custody comparison amendment

The initial I2 audit returned `Cross-platform custody metadata difference`.
The Windows and Linux P2AC-I1-R2 integrations each generated ZIP fixtures
separately using Python's ZIP/GZIP compressor. A difference in archive bytes
or lengths does not automatically imply a difference in extracted CSV content,
but neither can it be declared harmless without inspecting the source data.

R1 checks all 26 evidence hashes on **each** platform, each local archive
SHA-256 and size against its receipt, and all prior frozen source hashes.
It independently extracts and hashes each artificial CSV from the local ZIP, then requires equal per-source `csv_sha256`, source IDs and URLs,
slot counts, mock-only flags, and non-length transport header semantics.

Raw ZIP hashes, compressed member hashes and size/declared-length differences
are reported *by source* and not treated as an equivalence claim. The revised
scope is **extracted artificial CSV equivalence**, not byte-exact custody of
independently generated archives. Unexpected policy or CSV identity differences
fail the audit. The full 665-stream cross-platform regression remains an
independent existing result, not something R1 reruns.

No live acquisition, no historical holdout reads and no protocol freeze.
