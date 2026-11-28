# LRSC V3-P2Q — Comparator Development Package

This package adds independently decodable, fully serialized, development-only compression comparators. It **does not** modify the frozen P2M candidate, stage prospective UCI data, or open either reserved holdout.

## Prerequisites

Windows virtual environment at `D:\2111\project\.venv\Scripts\python.exe`, with `numpy` and `zstandard` installed. If `zstandard` is absent, install it in that venv before running:

```powershell
& 'D:\2111\project\.venv\Scripts\python.exe' -m pip install zstandard
```

The Linux development runner can use installed libzstd if Python `zstandard` is unavailable; **exact zstd output compatibility across environments is not asserted**.

Prior results must be present at:
- `D:\2111\results\lrsc_operator_output_v3\p2o_candidate_snapshot`
- `D:\2111\results\lrsc_operator_output_v3\p2p_protocol_design`
- `D:\2111\results\lrsc_operator_output_v3\p2_development\development_outputs.npy`

## Run

From PowerShell, in the extracted **new** P2Q folder:

```powershell
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File 'D:\2111\future_work\lrsc_operator_output_v3\comparator_p2q\RUN_P2Q.ps1' -Root 'D:\2111'
```

The runner verifies 170 P2O hashes, five P2P hashes, and the exact SHA-256 of the 96 development vectors before running the 30 local tests. It then saves the 672 complete bitstreams, one CSV, one summary, one unit-test log, and a manifest to the **new** folder `D:\2111\results\lrsc_operator_output_v3\p2q_comparator_development`. It refuses to overwrite any existing result folder.

No network calls, downloads, or accesses to the 96 proposed UCI slots occur. This is a comparator-engineering gate only; it is **not final preregistration** and not production approval.
