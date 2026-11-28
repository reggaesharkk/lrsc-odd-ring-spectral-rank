# LRSC V3–P2W — HEAD metadata amendment (DRAFT, OFFLINE ONLY)

**Status:** `P2W_OFFLINE_HEAD_AMENDMENT_DRAFT_NOT_FINAL`. Does not authorize any GET, prospective archive download, evaluation, final-holdout use, or production release. Retains all previous P2U/P2V evidence without editing it.

## Observed issue

The three exact, previously proposed UCI archive URLs returned HTTP/1.1 `200 OK` under metadata-only HEAD but returned neither `Content-Type` nor `Content-Length` in the user-collected diagnostic files. This is a **HEAD indeterminate result**, not proof of ZIP validity. The initial strict P2V HEAD policy remains blocked: it is neither deleted nor retroactively reported as passed.

The diagnostics were saved in `D:\2111\results\lrsc_operator_output_v3\p2v_head_diagnostics`, with a three-row SHA-256 manifest. P2W locally checks the three exact byte transcripts and their saved checksums. It does not inspect, download, substitute, or reparse the prospective measurements.

## Proposed future amendment — NOT YET AUTHORIZED

Eliminate the requirement that **HEAD alone** must declare both MIME type and size. A HEAD `200` without those headers is indeterminate, not accepted or rejected as an archive. A *separately approved and version-locked* GET transport may accept omitted response `Content-Type` or `Content-Length` **only if**: the final URL is exactly one of the three locked HTTPS URLs (no redirects); status is `200`; the HTTP body is read once with a hard 64-MiB streaming cap; declared length, when present, matches exact body length and stays within cap; content encoding is identity; the raw bytes have a recorded SHA-256; the ZIP signature, complete central directory, all CRCs, all entry path/symlink/encryption policies, declared member, compressed/uncompressed size limits and decompression ratios all pass; and the immutable source archive and provenance are sealed before deriving measurement values.

This package includes **only synthetic in-memory simulation** of that response validation. There is no HTTP GET implementation and no archive acquisition command. A ZIP central-directory check and its CRC checks are necessary but not sufficient to validate nested GZIP, CSV, measurement completeness or scientific fidelity. Those downstream parsers, independent source attribution/license review, complete cross-platform codec checks and the full prospective evaluator must be independently audited and frozen separately.

## Fixed research constraints

The three source identities/columns, each set of 32 nonoverlapping 99-row source windows, periodic stress-mask transform, seven encoding modes, 0.001 relative-L2 tolerance, serialized-bitstream accounting, independent decoding and paired primary P2M-vs-dense-FP16+zlib endpoint remain unchanged. Neither historical reserved holdout may be accessed. Original UCI measurements are **not** the compression target; the target remains derived operator output `y`.

## P2W offline stage pass criterion

- Validate 9 previous P2V, 8 previous P2U original evidence hashes, and their source plan/status locks.
- Read exactly three saved HEAD diagnostic transcript files, compare their SHA-256s to the user's saved manifest, and verify `200`/missing metadata.
- Run 26 synthetic transport-contract tests including missing headers, wrong status, malformed HTML, changed URL, corrupt CRC, duplicate/traversal/oversize ZIP, incorrect lengths and malformed headers.
- Produce a new 8-file P2W evidence manifest. Existing `P2V_HEAD_DIAGNOSTIC_SHA256.csv`, historical evidence and reserved holdouts remain unchanged.

**P2W success is a versioned amendment proposal only.** Final preregistration remains open; a future separately authorized GET must not occur before the full acquisition + evaluator implementation is independently reviewed, hashed, frozen, and approved.
