# LRSC V3-P2H — Selector efficiency (exploratory)

This is a **development-only** profiling experiment. It does not alter frozen codecs or touch reserved final holdouts.

Reconstructs 142 operator outputs from the already archived P2F public-observation CSV files; uses and hash-checks frozen P2B/P2C source; checks each exhaustive winner **byte-for-byte** against the P2F saved stream before reporting. Profiles the cost/bytes of three encoding strategies:

- `conventional`: dense FP16 zlib, FP32 raw fallback, FP64 raw fallback
- `two_mode`: P2C index and dense FP16 zlib, safe fallback to dense FP32/FP64
- `exhaustive`: the original 21 P2B modes plus 2 P2C modes

The selected blob carries its existing format header and checksum. Metrics are repeated per-window wall-clock timings. No source label or original preimage is provided to the encoder. Results are exploratory and *not* an independently timed or LRSC-specific algorithmic victory.

Run `RUN_P2H.ps1 -Root D:\2111` from Windows PowerShell after extracting this package to `D:\2111\future_work\lrsc_operator_output_v3\selector_p2h`.
