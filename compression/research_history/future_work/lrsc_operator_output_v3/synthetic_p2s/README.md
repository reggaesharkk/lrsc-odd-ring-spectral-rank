# LRSC V3-P2S — Offline synthetic runner integration gate

**Not a preregistration or production release. Do not download prospective data for this stage.**

The package is a **development-only execution bridge** from P2R to a future preregistered prospective runner. It verifies the unchanged P2O (170), P2P (5), P2Q (675), and P2R (8) SHA-256 evidence; verifies the frozen P2M encoder and every P2Q source hash; imports only those frozen modules; and constructs **three synthetic, in-memory UCI-shaped archives** using the P2R parser and transform.

The 96 synthetic 99-row targets (32 per family, including an eligible zero-output window per family) are each encoded with all **seven frozen methods**, checked by independent decoders at relative L2 <= 0.001, corruption-tested, and written as 672 complete, independently verifiable bitstreams. The source filenames/column headers match P2R's *proposed* source contract, but **none of the bytes are genuine UCI observations**.

Local result location: `D:\2111\results\lrsc_operator_output_v3\p2s_synthetic_preflight`. The script refuses to overwrite an existing folder. It will not access reserved historical final holdouts, test observations, or any network URL.

Run using the same Python environment as P2Q (`numpy`, `zstandard` must be present):

```powershell
& 'D:\2111\project\.venv\Scripts\python.exe' -B 'D:\2111\future_work\lrsc_operator_output_v3\synthetic_p2s\p2s_stage.py' --root 'D:\2111'
```

**Required outcome:** 12 unit tests; 96 synthetic slots; 7 comparator methods; 672 valid streams and 672 detected corruptions; 676/676 newly produced evidence hashes; all prior evidence intact. Do not report synthetic byte savings as prospective results.

### Still required before accessing the planned real 96 slots

- Confirm official exact archive endpoints and file membership *without looking at chosen numeric values*. P2R URLs are proposed and their byte hashes are unknown.
- Review the complete real-data runner *before first use*. The P2S script is deliberately not an authorized real-data runner.
- Freeze source-acquisition provenance (raw bytes, final response URL, timestamps, SHA-256, no substitutions), backend version and file selection rules; preserve invalid-window denominators.
- Specify dataset-level paired comparisons and avoid IID significance claims from nearby windows of one time series.
- Preserve all frozen development artifacts and both reserved historical holdouts.

Unit tests in this package only cover deterministic synthetic container construction and interface shape; the 672-stream execution covers the full frozen encoder/decoder integration.
