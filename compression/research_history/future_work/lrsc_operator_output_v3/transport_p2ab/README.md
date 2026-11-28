# LRSC V3/P2AB offline source-domain and transport-custody rehearsal

**Not real acquisition. No GET, HEAD, holdout access or final preregistration.**

P2AB fixes one evidence-backed scientific inconsistency in a new version: UCI 374 labels `Appliances` **Integer (Wh)**, but P2AA allowed fractional readings. All three selected UCI targets now require nonnegative integer values. All historical P2AA/P2Z sources remain unchanged and SHA-locked.

This build also rehearses bounded, metadata-tolerant, write-once capture from **artificial in-memory P2Y ZIP fixtures**, including interruption and tampering tests. It does not implement the real internet downloader.

Run on your unchanged Windows Python environment **after independently checking the package ZIP SHA-256**:

```powershell
& powershell.exe -NoProfile -ExecutionPolicy Bypass `
  -File 'D:\2111\future_work\lrsc_operator_output_v3\transport_p2ab\RUN_P2AB.ps1' `
  -Root 'D:\2111'
```

Expected: `PASS: P2AB OFFLINE TRANSPORT CUSTODY; TESTS 42/42; STREAMS 665/665; EVIDENCE 20/20`.

Evidence output (refuses overwrite): `D:\2111\results\lrsc_operator_output_v3\p2ab_transport_dryrun`.
