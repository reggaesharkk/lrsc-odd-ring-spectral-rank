# LRSC V3 — P2AB: versioned source-domain correction + write-once custody rehearsal

**STATUS: OFFLINE MOCK / NOT FINAL PREREGISTRATION / NO REAL GET OR HEAD / NOT PRODUCTION.**

## Purpose

P2AA's Windows 24/24 tests and 665/665 regression were successful as recorded. Independent metadata review subsequently found that UCI 374 `Appliances` is an **Integer Wh target**, not the continuous-value domain described in the P2AA draft. P2AB introduces a **new** and separately SHA-locked adapter on top of unchanged P2AA/P2Z/P2X; for all three UCI targets, valid values are finite nonnegative integers. A fractional Appliances reading invalidates its original 99-reading slot without rounding, moving, imputation, repair or replacement. The preexisting 95-valid/1-excluded P2Y fixture population remains the same.

The prior P2Z `-999` and `-99.99` exclusion mechanics remain as before, but **are not supported as a real UCI missingness convention** without independent source documentation. Do not rewrite P2Z/P2AA historical labels. This needs a separate science signoff.

## New engineering capability: injected-byte custody rehearsal

`p2ab_capture.py` contains **no HTTP or networking functionality**. The test runner generates three known artificial ZIPs using the original P2Y fixture factory and passes them as chunk iterators into a simulated response gate. The gate enforces:

- exact source identity and URL allowlist; HTTP status 200; no redirect or content encoding; acceptable MIME when present
- missing Content-Type/Content-Length tolerated **only as a rehearsal**, after complete bounded body and full P2X ZIP/GZIP/CSV validation; malformed declared values rejected
- a strict 50,000,000-byte total body cap, complete Content-Length match if declared, nonempty byte chunks only, and fail-closed invalid/truncated/corrupt archives
- source-specific P2AB domain rules on top of original P2X/P2Z/P2AA; 32 canonical 99-row slots per source
- staging of a synthetic raw archive and its metadata with SHA-256 and byte length, read-back verification, and one same-filesystem directory rename to publish their **mock write-once** source bundle
- reject pre-existing source directories; refuse overwrite; clean incomplete staging attempts; reject tampering on independent readback

This is not an HTTP client. Its local atomic publish is an **offline demonstration**, not proof of durable transactional logging, adversarial multi-process concurrency, TLS security, server authenticity, disk fault tolerance, or real archive provenance. The eventual real acquisition implementation must be independently reviewed and tested in a new version.

## Windows verification gate

The Windows runner verifies the original manifests: P2R=8, P2T=9, P2X=9, P2Y=12, P2Z=12, P2AA=12, the SHA-256 for 11 pinned reference sources, all ten original P2Q hashes, and the exact Python/NumPy/zstandard backend from P2T. It then runs 42 synthetic tests; captures and rereads three **artificial** ZIPs; applies the corrected per-source domain filter; checks 96 fixed slots and all 665 actual original P2M/P2Q codec streams byte-for-byte against P2Y; and requires 665 corruption rejections.

**Expected:** 42/42 tests, 3/3 synthetic archive records, 96/96 slots (95 valid, one excluded), 665/665 streams, 665/665 corruption rejections, 20/20 new SHA-256 evidence records. The P2Y original artificial paired byte difference is unchanged (569 bytes). No claim of external science is permitted.

The source and output destinations are separate, and an existing output folder is never overwritten.

## Still NOT authorized

- Any first real UCI GET, including a bounded one; HEAD/GET network work is not implemented here
- Access to either historical reserved final holdout
- Promotion to a frozen scientific candidate, production codec or final preregistration
- Independent codec or scientific superiority claims from shared-code mock regression

**Next stage:** Independent code audit of a *complete real* TLS/HTTP acquisition client, publish-once provenance and exact evaluation/uncertainty policy, plus documented source-domain signoff. Finish and freeze all those components before a separately approved first prospective GET.
