# LRSC V3–P2X offline ingestion preflight

This package implements and tests **offline** input parsing for future real-data acquisition. No HEAD, GET, network request, real data or historical final holdout is accessed. It runs on *synthetic injected ZIP/GZIP/CSV bytes only*.

Run after verifying the downloaded ZIP SHA-256 and extracting to a new folder:

`powershell.exe -NoProfile -ExecutionPolicy Bypass -File "D:\2111\future_work\lrsc_operator_output_v3\ingestion_p2x\RUN_P2X.ps1" -Root "D:\2111"`

Required prior stages: P2U, P2V, P2W completed and unchanged. Output `D:\2111\results\lrsc_operator_output_v3\p2x_ingestion_preflight` (cannot overwrite). Expected `PASS: P2X OFFLINE INGESTION PREFLIGHT; TESTS 40/40; EVIDENCE 9/9`.

This implementation is **not frozen or authorized** for actual source ingestion or evaluation. Follow P2X with integrated acquisition/evaluator validation, preregistration review and explicit separate authorization before any GET request.
