# LRSC V3 P2AC-I2 — Read-only source and cross-platform evidence audit

**This package does not run codecs, download data or certify production acquisition.**
It independently inspects the *existing* P2AC-I1-R2 Windows/Ubuntu evidence, source hashes, paired byte metrics and artificial archive custody, then emits a new audit report. The separate source-level security review identifies why **live acquisition remains blocked**.

## Contents

- `P2AC_I2_SOURCE_SECURITY_AUDIT_2026-11-22.md`: reviewed source findings, severity and remaining gates
- `P2AC_I2_PREREGISTRATION_GATES_DRAFT.json`: draft preregistration contract, explicitly not frozen
- `p2ac_i2_readonly_audit.py`: independent, stdlib-only, fail-closed verifier
- `tests/test_i2_audit.py`: 13 tests using freshly generated artificial fixtures; no network and no historical data
- `RUN_P2AC_I2_UBUNTU.sh`: standalone script to run tests and verify existing evidence on WSL
- `SHA256SUMS.txt`: integrity manifest for package files (no self-hash)

## Install package on Windows without overwrite

Verify the ZIP SHA-256 supplied with the download. Extract to a **new** directory:
`D:\2111\future_work\lrsc_operator_output_v3\p2ac_i2`.

## Run using Ubuntu/WSL

With the previously established Python 3.12.10 venv:

```bash
bash /mnt/d/2111/future_work/lrsc_operator_output_v3/p2ac_i2/RUN_P2AC_I2_UBUNTU.sh /mnt/d/2111
```

The shell script is run as a separate Bash process, not sourced. A failure exits **the script**, not the user's interactive terminal. It checks without modifying:

- the R2 source workspace and historical reference sources/manifests under `D:\2111`;
- Windows R2 output: `D:\2111\results\lrsc_operator_output_v3\p2ac_i1_r2_integrated_offline`;
- Ubuntu R2 output: `~/lrsc_p2ac_verify/p2ac_i1_r2_linux_result`.

**New output only:** `~/lrsc_p2ac_verify/p2ac_i2_audit_result/`. The runner refuses to overwrite this location. It writes the read-only audit JSON, 13-test console log, and a result SHA-256 manifest. A `PASS` means archived offline source/evidence verification, **not** approved prospective acquisition. If any path differs, do not edit a hash or source to force a pass; preserve the error and identify the actual file location.

## Safety and scientific scope

`acquire_live()` in R2 remains disabled and is **not invoked here**. No network clients are instantiated; no historical holdouts or new UCI observations are opened. The old P2AC-I1-R2 package, all frozen sources and prior evidence remain unchanged. Shared-algorithm verification across operating systems is not independent decoder implementation or proof of LRSC-specific superiority.
