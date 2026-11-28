# LRSC V3 — P2AC-I3-P2 read-only recovery and injected-only custody review

Status: **OFFLINE PROCESS-INTERRUPTION DESIGN TEST / NO PROSPECTIVE GET**. Date: 2026-11-23.

## Purpose

After P0's simulated HTTP validation and P1's *local* TLS tests, assess whether an evidence writer could distinguish complete, failed and interrupted attempts on restart without silently promoting incomplete captures. This package does **not** integrate with a real download. It does not modify R2, I2, P0, P1 or historical holdouts, and it has no live acquisition function.

## Explicit behavior

- `begin` writes a source-identified canonical `start.json` intent via exclusive create and `fsync` before any injected bytes. It uses a UUID-labelled new per-attempt directory; duplicate attempt IDs fail.
- `write_offline_body` accepts **only caller-injected bytes** under 50,000,000 bytes. It creates `body.bin` exclusively, hashes and fsyncs bytes and creates a `success.json` receipt **after** the body fsync. The success receipt includes a hash of `start.json`, exact byte count and a hash of `body.bin`.
- `fail_offline` records a controlled failure code. `attempt_injected` journals validation or I/O failures after the intent is created.
- Restart scanner uses **read-only** inspection. `COMPLETE` requires a valid success receipt, exact body size, and independently recomputed SHA-256. `FAILED` requires a valid failure receipt. Unfinished `start.json` or body data are `ORPHAN`; invalid or ambiguous records are `INVALID`. Neither is auto-promoted.
- Tests deliberately simulate interruptions after start, during body, after body fsync, and during success receipt, including **actual child-process termination using `os._exit`**. This demonstrates recovery **classification**, not process continuity.
- Tests tamper with bytes, receipt length/hash, root source identity and extra files. A symlink-member test runs where native OS permission supports symlink creation; Windows may legitimately skip it.

## What is NOT certified

1. **Power-loss durability.** `fsync` and directory `fsync` are not evidence of physical storage durability, particularly on Windows, WSL mounted NTFS, caches, network mounts or hardware experiencing sudden power loss. Directory fsync is advisory and not available on Windows through this Python implementation.
2. **Authenticated provenance or write-once storage.** Local SHA-256 catches unexpected changes relative to recorded hashes but does not prevent a malicious local writer who can edit *both* body and receipt, or delete entire attempts. A trusted append-only external journal, separately anchored signatures/receipts and storage ownership controls remain open.
3. **TOCTOU/symlink/reparse resistance.** Ancestor checks are path-based; a concurrent malicious writer can race them. Windows junctions and ACLs are not fully assessed. The script is only for private, temporary test roots under ordinary ownership.
4. **Complete real network-attempt custody.** There are no DNS, TLS or public HTTP events in this package. Pre-intent machine failure or exception is not guaranteed to be journaled. A production attempt journal must bind original source ID, DNS answer set, TLS peer / hostname validation, request path, response headers, failures and retry decisions before the actual live request.
5. **Scientific validity.** No official dataset was downloaded, no historical final holdout touched, and no LRSC-specific compression advantage tested or established. Numeric/units/sentinels policy, independent decoder/native closure, matched LRSC-off control, scientific reporting and final protocol approval remain incomplete.

## Source chain

`SOURCE_PINS.json` ties this package to selected source modules in the earlier P0 and P1 packages. `SHA256SUMS.txt` ties the new package files to an internal checksum manifest, and the outer ZIP hash should be checked **before extraction**. Neither mechanism authenticates the code's original author; it only establishes byte consistency with the reviewed package.

## Decision

Passing I3-P2 grants only an **offline implementation/recovery-classification milestone**. Even after both Windows and Ubuntu pass, **NO_GO_FOR_PROSPECTIVE_GET** remains until the complete transport-to-durable-custody integration, independent security audit, numeric policy, decoder, ablation, preregistration and explicit authorization are finished.
