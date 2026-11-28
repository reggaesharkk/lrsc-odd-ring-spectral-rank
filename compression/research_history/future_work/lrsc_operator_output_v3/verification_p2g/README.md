# LRSC V3-P2G — independent WSL decoding audit

This is **a read-only verification of the 142 P2F winner bitstreams**, not a new codec and not a final evaluation. Run on Ubuntu/WSL (aarch64) with NumPy and the Python `zstandard` package. Uses the *exact* three P2F archived source snapshots, existing P2B and P2C standalone decoders and complete prior SHA-256 manifest. It does not call the P2F generator script or the P2B/P2C encoders.

What it verifies:

- 156 original evidence hashes against local files.
- The frozen P2B and P2C decoder hashes.
- 142 input-window locations, original CSV contents, and per-source receipts.
- Independent recomputation of the original 99-sample LRSC output (with the exact P2F normalization and threshold).
- Format dispatch from the included magic bytes (no extra tag required for each standalone stream).
- Independent decoding of each saved stream in Linux with Python version/architecture different from Windows.
- Each SHA-256, byte length, reconstruction tolerance, recorded error and corrupted-CRC rejection.
- The three source-family and aggregate byte totals.

Outputs a new `p2g_summary.json` and `p2g_cases.csv`; the launch command captures the console transcript, then writes a *separate* SHA-256 manifest. Earlier evidence is preserved.

**Limitations:** Encoder mode selection still uses the optimistic per-window minimum. A self-identifying binary format avoids the extra byte for an independent file but does not establish that a deployed selector is cheap or fast. These are LRSC transforms of measurements, not original measurement compression. No holdout is accessed.
