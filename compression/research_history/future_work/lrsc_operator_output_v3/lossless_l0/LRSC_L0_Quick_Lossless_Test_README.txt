LRSC-L0 Exploratory Lossless Quick Test - 2026-11-23

WHAT IT IS:
- Byte-exact archival lossless comparison on P2F's previously explored original
  public measurement CSV snapshots (EuStockMarkets, Seattle Weather, Mauna Loa CO2)
- Three baseline/methods: gzip-6, raw zstd-6, and an experimental reversible
  delta/xor/shuffle8 transform plus zstd-6, counting selector header overhead.
- Not the frozen LRSC P2M codec. No claim of new LRSC-specific advantage.
- No network, no prospective observations, no historical holdouts.

P2F original source SHA256 pins are embedded in the script. It checks them
before benchmarking. Only two P2F prior-results locations are scanned.

Windows:
python LRSC_L0_Quick_Lossless_Benchmark.py --root D:\2111

Use D:\2111\project\.venv\Scripts\python.exe as Python.

This creates a new directory only if at least one original archived source was
found and its known SHA matches:
D:\2111\results\lrsc_operator_output_v3\lossless_quick_20261123

If no original P2F source snapshots are present under those two paths,
provide --input "C:\path\to\a\non-holdout-public-measurement.csv".
Do not pass any prospective or reserved-final-holdout paths.

Every test decompresses each codec's stream and checks exact SHA-256 equality,
not merely floating-point error tolerance.

Sample run performed on the previously uploaded P2F research-results CSV,
not original observations: 22987 raw; 9118 gzip; 8183 zstd; 8197 reversible
candidate. All roundtrip hashes matched; candidate 14 bytes larger than zstd.
