# LRSC V3-P2O — Candidate SOURCE freeze (not production)

This bundle creates an immutable-by-policy, hash-verified **new copy** of the exact P2M portable source, tests, and 142 already-explored reference streams after confirming successful P2N. It does not encode anything, access data sources or open holdouts. Historical folders stay unchanged.

## Run on Windows PowerShell

From the extracted P2O bundle:

```powershell
& "D:\2111\project\.venv\Scripts\python.exe" -B "D:\2111\future_work\lrsc_operator_output_v3\candidate_p2o\p2o_freeze.py" --root "D:\2111"
if ($LASTEXITCODE -ne 0) { throw "P2O failed" }
```

New output location: `D:\2111\results\lrsc_operator_output_v3\p2o_candidate_snapshot`

Refuses to overwrite an existing P2O output. Validates all 160 original package entries, both P2N file hashes, expected P2N status, unchanged source hashes, and existing Windows–Ubuntu case-level agreement before copying.

The output contains a source lock, draft prospective protocol, copy of the frozen P2M package and reference fixtures, P2N reviews and both platform summaries, and a new SHA-256 manifest. The historical 142 results are not new data. **Prospective data-source manifest is not yet frozen; production not approved; no final holdout is evaluated.**
