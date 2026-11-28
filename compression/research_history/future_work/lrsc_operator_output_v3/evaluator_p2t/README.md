# LRSC V3-P2T offline evaluator dry run

This package does NOT fetch datasets and does NOT read either reserved holdout. Its source-code-only evaluation kernel is test-driven and checks the P2S synthetic replay *exactly*, including 672 actual regenerated bitstream SHA-256 digests. It refuses to overwrite an earlier P2T result directory.

**Windows PowerShell:** `& powershell.exe -NoProfile -ExecutionPolicy Bypass -File "D:\2111\future_work\lrsc_operator_output_v3\evaluator_p2t\RUN_P2T.ps1" -Root "D:\2111"`

Expected result: `PASS: P2T OFFLINE EVALUATOR REPLAY 672/672; EVIDENCE 9/9` and results in `D:\2111\results\lrsc_operator_output_v3\p2t_evaluator_dryrun`.

Requirements: prior P2O/P2P/P2Q/P2R/P2S complete and unchanged; same Python/NumPy/python-zstandard version as P2S. P2T package SHA256SUMS.txt verifies all seven packaged source/config files.

The actual prospective UCI archive endpoint validation, immutable acquisition log, freeze and real-data execution are future, separately authorized stages. Do not run real external data with this engineering rehearsal.
