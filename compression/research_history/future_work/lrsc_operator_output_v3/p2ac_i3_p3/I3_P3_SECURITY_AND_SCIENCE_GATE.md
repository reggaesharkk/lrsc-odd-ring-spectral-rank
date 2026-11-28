# I3-P3 scope and next gating decision

**Gate result:** Local TLS response and offline create-only custody have been integrated under localhost TLS fault injection; this is a buffered bridge, not a live acquisition path or a continuous stream-to-disk journal.

The P3 proof obligation is limited to:

1. Verify original P0/P1/P2 ZIP SHA-256 and internal member manifests (original sources unchanged).
2. Verify a real local TLS handshake under test-only CA; no public egress intended.
3. Create P2 intent **before** the local HTTPS step; on local TLS/HTTP rejection create P2 failure receipt, never success.
4. On accepted synthetic response, commit the exact transport bytes using P2's unchanged `write_offline_body`; independently rehash via P2 `inspect_attempt`.
5. On interruptions before connect or after buffered response, preserve an ORPHAN; tamper with body/receipt to demonstrate INVALID.
6. Verify P0 public acquisition stub remains disabled.

**Explicit gaps (not certified):** Trusted root ownership and ACL/reparse/TOCTOU on Windows; malicious local writer; cross-device/power-loss durability; persistent attempt record at each DNS/TCP/TLS/HTTP state; streamed body writing (P1 buffers first), real remote TLS/pinning, proxies; archive ZIP validation and real-data source-domain selection; code/data dependency closure, decoder independence and native library fingerprints; matched LRSC-off baseline and scientific inference; frozen protocol, signed exact URLs and authorization. Fixture keys are public and must not be installed into system CAs.

**Scientific interpretation:** P2M choosing a minimum from a menu containing FP16+zlib has partly mechanical nonlosses versus FP16+zlib. The primary LRSC-specific endpoint must compare against a matched generic sparse/no-LRSC implementation and charge complete serialized bytes and mode overhead at fixed numerical accuracy. Separate from L0 lossless CSV proof and the artificial 569-byte P2AC-I1 result.

**Decision:** Keep `NO_GO_FOR_PROSPECTIVE_GET`. Prioritize I3 numeric source-policy and matched LRSC-off scientific control, while production streaming custody remains open.
