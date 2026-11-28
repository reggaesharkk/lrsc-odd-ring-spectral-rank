# LRSC V3 — P2AC-I3-P1 native localhost-only TLS test

**Version:** P2AC-I3-P1, 23 November 2026.

This package tests the **existing, unchanged P2AC-I3-P0** `DirectPinnedHTTPSConnection` class using a real locally negotiated TLS connection. Its sockets are intercepted *before connection* and redirected exclusively to a temporary server bound to `127.0.0.1`. No public Internet server is contacted by this harness. **Do not authorize live GETs** on the basis of these results.

The test CA, server certificates and corresponding private keys are intentionally public and **insecure test fixtures only**. The CA is trusted only within the test Python process; it is not installed into Windows, Linux or a browser. This does not test the real UCI server's CA chain.

## Execution

- Place ZIP under `D:\2111\future_work\lrsc_operator_output_v3\p2ac_i3_p1` after verifying the ZIP SHA-256.
- Run Windows: `powershell -NoProfile -File D:\2111\future_work\lrsc_operator_output_v3\p2ac_i3_p1\RUN_I3_P1_WINDOWS.ps1`
- Run Ubuntu: `bash /mnt/d/2111/future_work/lrsc_operator_output_v3/p2ac_i3_p1/RUN_I3_P1_UBUNTU.sh /mnt/d/2111`
- Results are separate: Windows `D:\2111\results\lrsc_operator_output_v3\p2ac_i3_p1_windows_review`; Linux `~/lrsc_p2ac_verify/p2ac_i3_p1_linux_review`.
- The runner refuses to overwrite existing result paths and hashes the evidence outputs.

## Scope

22 actual loopback TLS tests: accepted certificate, expected SNI, body SHA-256, unknown CA, wrong hostname, expired certificate, redirect refusal, even HTTP 200 Location refusal, gzip content-encoding refusal, duplicate/mixed framing rejection, short body, timed-out body, chunked transfer, missing optional headers, body cap, empty body, unexpected MIME, proxy-variable bypass, live entrypoint denial, nonpublic IP target rejection, unknown source rejection, and explicit egress-interception test.

The P1 gate verifies the **9 P0 files against their original manifest SHA-256** and separately checks the original HTTPS candidate code digest. It also verifies 14 P1 packaged files and rejects skipped/failing test cases. P0 original source and its prior results are untouched.

## Open production signoffs

- No actual public DNS/real UCI TLS connection, no fully bounded end-to-end production GET, and no audit of global proxy/TLS policy.
- Test-only TLS certificate credentials must never be trusted in production.
- No persistent full pre-DNS/TCP/TLS failure-attempt journal, crash recovery, or immutable write-once capture.
- No frozen independent numeric/source policy, decoder/native dependency closure or LRSC-off scientific ablation.
- No signed prospective preregistration or authorization. Historic holdouts remain unopened.

**Status:** offline local TLS integration evidence, not production certification.
