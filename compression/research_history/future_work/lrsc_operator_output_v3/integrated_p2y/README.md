# LRSC V3–P2Y: Offline integrated mock evaluation

Strictly synthetic, offline preflight: the actual P2X parser, P2R transform, P2O/P2M frozen encoder, P2Q comparators and P2T reference are imported *without modification* from previously verified D:\2111 results. The package contains no downloader and does not read original measurements or final holdouts.

Run in Windows PowerShell after verifying the ZIP hash:

```powershell
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File "D:\2111\future_work\lrsc_operator_output_v3\integrated_p2y\RUN_P2Y.ps1" -Root "D:\2111"
```

Expected: `PASS: P2Y OFFLINE INTEGRATED MOCK EVALUATION; 665/665 STREAMS; EVIDENCE 12/12`. Results: `D:\2111\results\lrsc_operator_output_v3\p2y_integrated_mock`. Output exists -> refuses overwrite; verification error -> stops. Requires exact prior P2R/P2T/P2X sources and P2T Python/NumPy/Zstandard environment.

The report explicitly lists five unresolved parser/slot semantic differences. Passing P2Y does not fix them, validate actual UCI archives, freeze final preregistration or authorize prospective GET. No LRSC-specific compression-superiority claim is established.
