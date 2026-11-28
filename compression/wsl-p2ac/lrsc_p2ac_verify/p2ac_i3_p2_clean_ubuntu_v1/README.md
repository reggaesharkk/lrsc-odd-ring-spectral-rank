# LRSC V3 P2AC-I3-P2 — Offline evidence custody / process interruption candidate

**Purpose:** Versioned, source-hash-checked code that tests journal integrity and recovery classification on a local, simulated data stream. It does **not** download real measurements or modify any frozen research code.

### Dependencies

- Python 3.12+, standard library only; previously installed P0 and P1 source directories under D:\\2111.
- On Ubuntu: existing `~/lrsc_p2ac_verify/.venv/bin/python` interpreter.
- No admin rights, network credentials, Docker, cloud account or external packages required.

### Install

Check the ZIP SHA-256 from the provided `.sha256` file using PowerShell `Get-FileHash`. Extract the archive into **a new** folder:

`D:\2111\future_work\lrsc_operator_output_v3\p2ac_i3_p2`

Do not overwrite an existing P2 workspace.

### Windows PowerShell (new or existing)

`powershell -NoProfile -ExecutionPolicy Bypass -File "D:\2111\future_work\lrsc_operator_output_v3\p2ac_i3_p2\RUN_I3_P2_WINDOWS.ps1"`

Writes to `D:\2111\results\lrsc_operator_output_v3\p2ac_i3_p2_windows_review`.

### Ubuntu

`bash /mnt/d/2111/future_work/lrsc_operator_output_v3/p2ac_i3_p2/RUN_I3_P2_UBUNTU.sh /mnt/d/2111`

Writes to `~/lrsc_p2ac_verify/p2ac_i3_p2_linux_review`.

Both runs refuse to overwrite prior output directories. Output includes `I3_P2_REVIEW_REPORT.json`, `I3_P2_RESULT_SHA256.txt`, `I3_P2_TESTS_CONSOLE.txt`, and `I3_P2_OFFLINE_DEMO` with one complete mock capture, one mock failed attempt and one intentionally orphaned attempt. Intentional orphan is a **successful safety-classification test**, not an actual data acquisition failure.

### Pass gate

- New source files match internal manifest; selected pinned upstream P0/P1 modules match recorded SHA-256.
- Exactly 33 unit test cases run; a native symlink test may skip on Windows lacking the required privilege. All *executed* cases must pass.
- Offline demo scan returns `COMPLETE=1`, `FAILED=1`, `ORPHAN=1`, `INVALID=0`.
- No live/public network access is present or authorized.

### Limitations

See `I3_P2_CUSTODY_SECURITY_REVIEW.md`. A successful process-interruption simulation is NOT a power-failure/NTFS durability certification. There is no externally anchored append-only provenance, no TOCTOU-hardening against malicious writers, no integrated TLS-to-custody production path, and no science protocol signoff.
