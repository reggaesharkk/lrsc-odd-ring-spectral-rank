# LRSC V3 P2AC-I3-P0 — offline transport candidate + preregistration readiness

**Version: P0. NOT frozen. NOT production. No network or holdouts.**

This is a **new review-only package**, not a patch to frozen R2 or I2-R1. It contains candidate HTTPS and offline custody code plus **33 injection/mocked-DNS security tests** and a scientific preregistration draft. Only package verification and tests are executed. The `acquire_live` method always raises `PermissionError`; no binary archive from UCI is fetched or opened.

## Grounded changes since I2-R1

1. Separates a proposed direct numeric-IP HTTPS+certificate verification transport from an entirely disabled live entrypoint. No proxy/redirect automation is allowed in the design.
2. Adds header framing checks, 50,000,000-byte streaming cap and offline source-pin, DNS, body and failure-receipt tests. It retains incomplete offline attempts for review (not crash-safe storage).
3. Documents the actual inferential limitation: P2M's chosen menu includes dense FP16+zlib, so a zero-loss record against that exact menu member is partly by construction. **An actual no-LRSC ablation is still absent.**
4. Explicitly proposes 96 prospective scheduled windows without inventing eligible/excluded counts; preserves unknown values and scientific exclusions until approved.
5. Independently verifies the **existing on-disk** original R2 13-source manifest and I2-R1 7-source manifest before tests. Historical files remain read-only.

## Installation (new PowerShell, no CWD assumptions)

Save the separate ZIP in Downloads. Verify its SHA256 against the separately supplied `.sha256` file or assistant's stated digest. Extract to the previously unused:

`D:\2111\future_work\lrsc_operator_output_v3\p2ac_i3_p0`

Then execute:

```powershell
& 'D:\2111\future_work\lrsc_operator_output_v3\p2ac_i3_p0\RUN_P2AC_I3_P0_WINDOWS.ps1' -Root 'D:\2111'
```

Results: `D:\2111\results\lrsc_operator_output_v3\p2ac_i3_p0_windows_review` (refuses overwrite).

## Ubuntu execution (optional after Windows)

```bash
bash /mnt/d/2111/future_work/lrsc_operator_output_v3/p2ac_i3_p0/RUN_P2AC_I3_P0_UBUNTU.sh /mnt/d/2111
```

Results: `~/lrsc_p2ac_verify/p2ac_i3_p0_linux_review` (refuses overwrite).

Both workflows verify old source files and new package hashes, execute the 33 offline test suite, and emit `I3_REVIEW_REPORT.json`, `I3_TESTS_CONSOLE.txt` and `I3_RESULT_SHA256.txt`. They do not execute R2 compression experiments again, rerun the L0 lossless CSV test, or touch either historical final holdout.

## Important release decision

Even a PASS means **offline source-and-candidate design gate only**, not production transport readiness. Actual TLS client+server integration, network-failure custody, durable crash-safe publication, numeric-domain signoff, independent decoder, native dependencies, matched LRSC-off ablation, preregistration and separate first-download approval remain explicitly open. Never use this package to perform a prospective GET.

The archive's `SHA256SUMS.txt` lists all nine package files (excluding itself). It contains no personal data, credentials or original UCI measurements.
