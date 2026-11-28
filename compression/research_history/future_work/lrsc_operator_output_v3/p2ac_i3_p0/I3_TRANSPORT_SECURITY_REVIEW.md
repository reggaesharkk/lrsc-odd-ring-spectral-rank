# P2AC-I3-P0 — security review of a candidate (NOT production certification)

This version adds inspectable bounded transport and failed-attempt custody source to move beyond the R2 `acquire_live()` design-only stub. It is isolated from a network-capable entrypoint: **`acquire_live()` always raises**; the bundled runner performs only local tests and source hash checks. No DNS resolution or HTTPS connection is attempted during the test run; DNS outputs are mocked.

## Implemented candidate policy (offline-reviewed source)

- Exact source ID -> exact HTTPS URL, single `archive.ics.uci.edu` authority; no arbitrary host, userinfo, port, query or fragment.
- Proposed direct TLS connection function uses stdlib OS trust, SNI and hostname verification; no environment proxies or automatic redirect following. Numeric resolved IP is pinned for a single socket connect, with all returned DNS addresses required to be globally routable; only a single address selected and no retries.
- Response validation allows HTTP 200 only; rejects redirects, Location/Refresh/Content-Range, unsupported transfer or content encodings, duplicate header keys, bad MIME when present, oversized Content-Length, contradictory framing and large headers; accepts absent Content-Length and MIME with explicit body cap.
- 50 MB cap streamed in 64 KiB pieces with hash updates; no implicit `gzip` decompression. Nested source ZIP/GZIP and CSV interpretation remain delegated to the frozen P2X/P2AC validator and are **not** reimplemented here.
- `capture_injected_only()` refuses a symlink root or root symlink ancestors, uses a preexisting root, writes an exclusive unique staging directory, hashes and fsyncs the body and receipt, and **retains incomplete/failed attempts for audit**, including status or parser failures. Unix directory fsync attempts are only advisory. Test-injected evidence cannot be confused with live captures (`phase` and `network_requests=0`).

## Security limitations / explicit NO-GO items

1. **No live integration**. There is no reviewed or signed public acquisition entrypoint and no network-backed response tested. The separate `DirectPinnedHTTPSConnection` is a design candidate, not exercised in any live TLS handshake; no claim it is production safe. A complete response-to-custody integration and local TLS fault server are outstanding.
2. **Disk and power-failure safety**. Local TOCTOU races, malicious ancestors, directory ownership, filesystem durability and crash recovery are not fully solved. Checking root ancestor symlinks by `Path.is_symlink` is insufficient to protect against a malicious concurrent writer. `fsync` may differ by OS/filesystem. Offline receipt provides provenance but not authenticated remote source or write-once storage.
3. **Incomplete failed-attempt custody**. Failures before creating a staging attempt (e.g. DNS/TLS) are not recorded by `capture_injected_only`; there is no trustworthy network-attempt journal or durable local lock across processes yet. This is a production blocker.
4. **Network threat model**. DNS A/AAAA records can change between attempts; public IP checks are a defense layer, not complete supply-chain security. Native address selection, CA policy, retry behavior, Content-Length mismatch, chunked parsing, proxy bypass, connection teardown and timeouts need adversarial local TLS integration. Socket setup before TLS may still be subject to OS policy and TLS interception.
5. **No content provenance from real UCI bytes**. Archive validator injection tests do not prove official server contents, copyrights, or the scientific variable semantics. No approved source hash exists until separately authorized acquisition.
6. **Input parsing and numeric policies**. Source exact-decimal eligibility and sentinel rules remain draft; no real observations or historical final holdouts accessed. R2's old `capture_injected` is untouched; I3 is a separate candidate.

## Reviewer acceptance tests still required

- Platform-specific local TLS server with a test CA and verified hostname; certificate failure, wrong hostname, expired/missing cert, DNS/private IP rejection, redirect and proxy poisoning.
- Network failures at DNS, TCP connect, TLS handshake, during headers and body, timeout, partial chunk, overlong chunk and missing Content-Length; each attempt must leave unambiguous bounded persistent evidence.
- Restart/crash and power-failure injection immediately before/after body fsync, metadata fsync and atomic publish. No overwrite of complete captures or silent adoption of `.pending` dirs.
- Independently audited production reader that scans only signed complete capture receipts and quarantines partial records; recorded failures preserved and hash-pinned.
- Re-extraction with frozen P2X/P2AC exact source policy after complete bounded network acquisition; no last-minute tuning of data rules.

**Result: OFFLINE COMPONENT DESIGN TESTS may pass; PROSPECTIVE GET remains explicitly forbidden.**
