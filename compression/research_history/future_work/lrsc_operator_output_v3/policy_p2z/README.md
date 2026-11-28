# LRSC V3–P2Z | Offline semantic-reconciliation rehearsal

**Engineering-only draft. No data acquisition, production release, final preregistration, or LRSC performance claim.**

P2Z provides a **new policy adapter** for five previously demonstrated P2X/P2R parsing disagreements. It never modifies the hash-frozen P2X/P2R/P2T/P2Y or P2M/P2Q sources. It generates and checks synthetic ZIP archives entirely in memory, using P2X as the sole CSV interpreter and P2R only for `make_target`.

After verifying the ZIP SHA-256, use Windows PowerShell:

```powershell
& powershell.exe -NoProfile -ExecutionPolicy Bypass `
  -File "D:\2111\future_work\lrsc_operator_output_v3\policy_p2z\RUN_P2Z.ps1" `
  -Root "D:\2111"
```

Required: the earlier P2X, P2R, P2T, P2Y, P2O and P2Q files at their existing `D:\2111` paths; the same Python / NumPy / python-zstandard runtime as P2T. Current candidate and original evidence files **must remain unchanged**.

Expected: 45/45 offline tests; 96 slots, 95 valid / 1 excluded; P2Y/P2Z 665/665 actual codec streams SHA/byte-count matching; 665 corruption rejections; 12/12 new evidence hashes.

Outputs (new directory, refuses overwrite): `D:\2111\results\lrsc_operator_output_v3\p2z_policy_reconciliation`.

**Prospective source observations, final holdouts, GET, production code and preregistration remain untouched/unapproved.** Please do not add any API credentials; none are needed.
