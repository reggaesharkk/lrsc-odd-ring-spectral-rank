# V3-P2V: offline transport preflight, not final preregistration

This package verifies all eight P2U evidence hashes, exact P2U source/summary/runtime versions, and 26 offline transport tests. It does not access new UCI observations or either reserved historical holdout. The default runner **cannot make network requests**. It also refuses an existing P2V results folder.

Under Windows PowerShell, verify downloaded ZIP SHA256 before extraction; install into `D:\2111\future_work\lrsc_operator_output_v3\transport_p2v` and execute `RUN_P2V.ps1 -Root D:\2111` using the existing venv.

Expected results: `D:\2111\results\lrsc_operator_output_v3\p2v_transport_review` and `PASS: P2V OFFLINE TRANSPORT PREFLIGHT; TESTS 26/26; EVIDENCE 9/9`.

An **optional** explicit metadata-only HTTP HEAD check is in `P2V_METADATA_ONLY_RUNBOOK.md`. Do not run it unless deliberately permitting limited metadata requests; it never downloads measurements and must not be mistaken for approved prospective evaluation. The real acquisition and finalized protocol require a separately reviewed future stage.
