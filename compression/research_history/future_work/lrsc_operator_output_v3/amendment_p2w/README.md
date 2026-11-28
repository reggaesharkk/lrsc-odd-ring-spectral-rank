# LRSC V3 P2W — Offline HEAD amendment review (no network)

The stored three HEAD responses returned 200 but omitted Content-Type and Content-Length. This package verifies the original saved evidence and tests a **possible** future streaming GET validator using synthetic bytes only. P2W does not run HEAD or GET and does not authorize real-data acquisition.

Required existing files: `D:\2111\results\lrsc_operator_output_v3\p2v_head_diagnostics\P2V_HEAD_DIAGNOSTIC_SHA256.csv`, `appliance_energy_374.head.txt`, `bike_hourly_275.head.txt`, `metro_traffic_492.head.txt`, P2V and P2U stage results. It fails closed if any change.

Run: `powershell.exe -NoProfile -ExecutionPolicy Bypass -File "D:\2111\future_work\lrsc_operator_output_v3\amendment_p2w\RUN_P2W.ps1" -Root "D:\2111"`

Expected: `PASS: P2W OFFLINE HEAD AMENDMENT; TESTS 26/26; EVIDENCE 8/8` and result directory `D:\2111\results\lrsc_operator_output_v3\p2w_head_amendment`.

**P2W is not a final preregistration or production-ready data acquisition implementation.**
