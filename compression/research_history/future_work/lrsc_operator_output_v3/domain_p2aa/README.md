# P2AA offline source-domain review

**This stage does not download data, unfreeze P2M or authorize final evaluation.**

The previous P2Z passed a 665-stream synthetic regression. P2AA adds a proposed source-specific domain filter while leaving all previous artifacts frozen: nonnegative energy use for Appliances and nonnegative integer counts for Bike Sharing and Metro Traffic.

## Windows PowerShell

After verifying the ZIP SHA-256 and expanding to the new folder `D:\2111\future_work\lrsc_operator_output_v3\domain_p2aa`, execute:

```powershell
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File "D:\2111\future_work\lrsc_operator_output_v3\domain_p2aa\RUN_P2AA.ps1" -Root "D:\2111"
```

Requires original P2O, P2R, P2T, P2X, P2Y, P2Z, P2Q sources in their unchanged D: paths and exact P2T venv. Output refuses overwriting pre-existing `D:\2111\results\lrsc_operator_output_v3\p2aa_domain_review`.

Expected line: `PASS: P2AA OFFLINE DOMAIN REVIEW; TESTS 24/24; STREAMS 665/665; EVIDENCE 12/12`.

Domain rules and preregistration remain review-only. Do **not** use P2AA as authorization to GET any prospective measurements or open historical holdouts.
