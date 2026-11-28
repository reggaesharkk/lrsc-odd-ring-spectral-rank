# LRSC P10-M0 — Two-anchor inverse mathematical preflight (DRAFT v0.2)

**Scope:** Offline prototype mathematics only, not an encoder, not an independent serialized decoder, not a rate-distortion benchmark and **not** evidence of an LRSC theorem-specific compression win.

Files:
- `LRSC_P10_RAW_SIGNAL_PROTOCOL_DRAFT_v0_2.md`: full proposed wire schema, table, metrics, controls, gates and unresolved review items.
- `p10_m0_math.py`: scalar O(n) prefix reconstruction and independent O(n²) Green oracle; global error quota utility.
- `test_p10_m0.py`: 8 unittest methods and 45 deterministic synthetic fixtures.
- `run_m0.py`: reruns tests, writes synthetic-case CSV, JSON report and SHA256 evidence manifest.
- `RUN_M0_WINDOWS.ps1`, `RUN_M0_UBUNTU.sh`: convenience offline launchers.
- `SHA256SUMS.txt`: source package hashes (not a result checksum for files generated on the target platform).

## Run independently

Windows PowerShell, inside extracted folder:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\RUN_M0_WINDOWS.ps1
```

Ubuntu WSL:

```bash
bash ./RUN_M0_UBUNTU.sh
```

Python 3.9+ standard library only, no network and no dataset fetch. Windows and Ubuntu each create their own `P10_M0_*_EVIDENCE` directory. Compare `P10_M0_CASES.csv` and `P10_M0_SUMMARY.json` hashes. If they differ, do **not** infer the mathematics is wrong or hide the difference; inspect the scalar arithmetic fingerprint, compiler/runtime flags and numerical results.

No historical final holdouts, new prospective acquisition, or changes to frozen previous artifacts. The protocol is explicitly **NOT FROZEN**.
