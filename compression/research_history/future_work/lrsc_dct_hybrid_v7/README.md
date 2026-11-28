# LRSC v7 — DCT-only vs shifted-LRSC residual hybrid

**Status:** Exploratory research, not a compression breakthrough or mathematical certificate.

This is a deliberate response to the **v6 verified negative result**: shifted LRSC OMP did not meet relative L2 tolerance 0.001 for any of 67 public time-series windows, even with 48 atoms. v7 asks a narrower and falsifiable question:

> Does an LRSC correction to a small DCT representation save any *actual* bytes compared with either the same DCT representation alone or the best archived v5 baseline?

## Input/evidence scope

- Reads existing source from `D:\2111\future_work\lrsc_channel_codec_v1` and `D:\2111\future_work\lrsc_shift_hybrid_v6`, verified against source hashes recorded in the v5 and v6 JSON reports.
- Reads the **same 67 previously seen** 99-sample observational windows from `D:\2111\results\v5\datasets`. Verifies dataset SHA-256 against the v5 report.
- Reads the archived v5 per-window winning byte sizes without rerunning v5 encoders; matches ordering against archived v6 results.
- Writes only under `D:\2111\results\v7`.
- Original frozen LRSC theorem, GitHub repositories, and the v0–v6 workspaces are **not modified**.

## Candidate encoders

1. **Archived v5 winner:** raw FP16, zlib FP16, sparse Fourier, etc., using already measured complete file sizes from v5.
2. **DCT7:** a conventional *orthonormal DCT-II* transform (DC stored separately), retaining the largest coefficients until reconstructed relative L2 error <= 0.001. Real compact `DCT7` files, no LRSC-specific parameters.
3. **LDH7 hybrid:** the same DCT with a small greedy residual correction from the original 11 LRSC witness channels shifted around the ring (up to 12 residual atoms). We test DCT-prefix lengths `0,4,8,12,16,24,32,40,48` and count all encoded IDs and amplitudes. The v6 zero-mean normalized base-channel construction is compared against an independent spatial derivation.

All candidates are evaluated by full-file decoding in a **separate stdlib-only decoder**, using float32 DC and IEEE-754 FP16 amplitudes. Decoders do **not** simply trust an encoder-provided error. The LDH7 hybrid is only declared a winner if its complete file is smaller than **both** the best v5 file and the conventional DCT7 candidate. DCT7 also competes against the same v5 baseline.

### Real binary format sizes

- DCT7: 11-byte header + 3 bytes per retained DCT coefficient + 4-byte CRC = **15 + 3K bytes**.
- LDH7: 32-byte header including the LRSC model parameters + 3 bytes per DCT coefficient + 4 bytes per shifted LRSC atom + 4-byte CRC = **36 + 3K_DCT + 4K_LRSC bytes**.
- CRC32 detects accidental corruption; it does not authenticate the file.
- The encoder does not write timestamps or original CSV metadata. Neither did the corresponding v5 per-window measurements.

## Windows/PowerShell

1. Download `LRSC_v7_DCT_LRSC_Hybrid_Challenge.zip`.
2. Extract into a **new** folder `D:\2111\future_work\lrsc_dct_hybrid_v7` (do not overwrite existing files).
3. Verify `SHA256SUMS.txt` entries (hashes are for source files in that folder, excluding the manifest itself).
4. From PowerShell run:

```powershell
$py = 'D:\2111\project\.venv\Scripts\python.exe'
$v7 = 'D:\2111\future_work\lrsc_dct_hybrid_v7'
$out = 'D:\2111\results\v7'
New-Item -ItemType Directory -Force -Path $out | Out-Null
& $py "$v7\run_tests_capture.py" | Tee-Object "$out\unit_tests_console.txt"
if ($LASTEXITCODE -ne 0) { throw 'V7 unit tests failed' }
& $py "$v7\run_v7.py" --root 'D:\2111' | Tee-Object "$out\v7_console.txt"
if ($LASTEXITCODE -ne 0) { throw 'V7 benchmark failed' }
```

Results: `D:\2111\results\v7\v7_summary.json` and `v7_real_data.csv`.

## Validity boundaries

- The three public datasets and 67 windows are development data previously seen in v5/v6, **not** independent unseen validation. No user data is uploaded by the script.
- The chosen DCT prefix lengths and 12 LRSC atom cap are **heuristics**, not globally optimal compression or a mathematical certificate.
- We compare reconstruction distortion against the same relative L2 tolerance, not absolute/pointwise compressors' error bounds.
- No results are claimed on Google Colab, Ubuntu or the user's machine until they run the package. The local package tests use synthetic data; separate offline integration testing used generated mock evidence, not the user's 67 measurement windows.
- If there are no hybrid wins, report the negative result without re-labeling DCT's gains as LRSC gains.
