# Optional future metadata-only HEAD check (separate action)

The default P2V runner is offline and does NOT make HTTP requests. Do not run an endpoint probe until deciding explicitly to authorize limited metadata access. If authorized after the P2V offline stage passes, run this separately:

```powershell
$root = 'D:\2111'
$py = "$root\project\.venv\Scripts\python.exe"
$work = "$root\future_work\lrsc_operator_output_v3\transport_p2v"
& $py -B "$work\p2v_head_probe.py" --root $root --authorize-metadata-only-head
if ($LASTEXITCODE -ne 0) { throw 'P2V metadata HEAD check blocked; no GET permitted.' }
```

This sends at most 3 HTTP `HEAD` requests to **exact** proposed UCI URLs. It has no GET capability and does not inspect datasets. It blocks HTTP redirects and fails closed if HEAD is not explicitly accepted. HEAD response metadata alone cannot establish that a later GET will succeed or return the same archive. Save the resulting console text if you run it. An endpoint that refuses HEAD must be independently resolved and versioned; do not proceed with a silent GET fallback.

**No acquisition, preregistration freeze, or holdout evaluation is authorized by this HEAD command.**
