# LRSC P6-D2 — actual-candidate scientific diagnosis + GitHub portfolio triage

**2026-11-23. Development-only. No network. No prospective GET. No historical holdout.**

This package carries (a) a complete 2,112-record candidate-level analysis of the original P6/P5 implementations on 96 original hash-verified development vectors, (b) a full audit report explaining why the LRSC channel residual format is larger, and (c) a READMEs-level triage of all **18 repositories accessible through the user's connected GitHub account**. GitHub was read-only and no repository was changed.

- [`P6_D2_ANALYSIS_AND_DECISION.md`](P6_D2_ANALYSIS_AND_DECISION.md): results, source SHA-256 pins, error/byte breakdown, current research verdict.
- [`GITHUB_ALL_18_REPO_REVIEW.md`](GITHUB_ALL_18_REPO_REVIEW.md): 18-repository applicability assessment, with links and the scope of deeper source checks.
- `P6_D2_ALL_CANDIDATES.csv`: all full frames, errors, payload breakdown and hashes for 96×(1 split + 3 dictionary families×7 budgets).
- `P6_D2_DIAGNOSTIC_SUMMARY.json`: per-source/codec totals and scope flags.
- `P6_D2_EVIDENCE_SHA256.txt`: payload SHA-256 manifest for original local run.
- `verify_d2_artifacts.py`: stdlib-only independent consistency verifier for output files; does not load the codec.
- `d2_runner.py`: read-only original-source hash-gated rerun. No data model or original research file is modified.

## Local rerun (optional)

P6-D2 has **already been executed twice** in an isolated Linux analysis environment, yielding a byte-identical all-candidates CSV. A local rerun is optional if independent Windows/Ubuntu evidence is desired. Historical `P6_CASES.csv` may have to be present at the expected Windows result path; paths will not be guessed or substituted.

1. Verify the separately provided ZIP SHA-256.
2. Extract to a **new** `D:\2111\future_work\lrsc_operator_output_v3\p2ac_i3_p6_d2` directory.
3. Windows: `powershell -NoProfile -ExecutionPolicy Bypass -File "D:\2111\future_work\lrsc_operator_output_v3\p2ac_i3_p6_d2\RUN_D2_WINDOWS.ps1"`.
4. Ubuntu: `bash /mnt/d/2111/future_work/lrsc_operator_output_v3/p2ac_i3_p6_d2/RUN_D2_UBUNTU.sh /mnt/d/2111`.

Both run scripts refuse to overwrite result directories and verify source file hashes before any analysis. The scripts use the existing NumPy environment. The Windows rerun writes to `D:\2111\results\lrsc_operator_output_v3\p2ac_i3_p6_d2_windows_diagnostic`; Ubuntu writes to `~/lrsc_p2ac_verify/p2ac_i3_p6_d2_linux_diagnostic`.

### Results do not imply novel compression

The original P5-P6 system reconstructs this derived numeric development target under tolerance but loses every complete-stream byte comparison against FP16+zlib. Independent full binary decoder source and shared dictionary distribution cost remain outside current proof; this package does not modify preregistration or source-holdout access.
