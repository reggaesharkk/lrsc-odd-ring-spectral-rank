# LRSC v6: shifted witness atom codec challenge

**Experimental / not certified.** New shifted-atom dictionary, not covered by the original frozen odd-ring rank proof. Does not modify v0–v5 artifacts or any repository.

## Requirements

- Your existing `D:\2111` working tree from v1–v5, including original 3 pinned CSV datasets and `results\v5\real_data_summary.json` / `real_data_cases.csv`.
- Original v1, corrected v2, v3, and independent v5 Python sources unmodified since the v5 evidence (their SHA-256 values are checked).
- Existing Windows Python NumPy environment `D:\2111\project\.venv\Scripts\python.exe`.

## Installation

1. Extract `LRSC_v6_shifted.zip` into a new folder: `D:\2111\future_work\lrsc_shift_hybrid_v6`.
2. Run with PowerShell:

```powershell
$py = 'D:\2111\project\.venv\Scripts\python.exe'
& $py -m unittest discover -s 'D:\2111\future_work\lrsc_shift_hybrid_v6' -p 'test_v6.py' -v
& $py 'D:\2111\future_work\lrsc_shift_hybrid_v6\run_v6.py' --root 'D:\2111' 2>&1 | Tee-Object 'D:\2111\results\v6\v6_console.txt'
if ($LASTEXITCODE -ne 0) { throw 'v6 experiment failed' }
```

The output folder `D:\2111\results\v6` must exist before using `Tee-Object`, which the bundled one-shot PowerShell command creates.

## LSH6 format

- `<4sBBHHddfH>` little-endian header, 32 bytes: magic `LSH6`, version, flags, model `M=99,k=49,A=.5,theta=.08`, a float32 DC mean, uint16 atom count.
- Sorted canonical entries `<He>`: uint16 atom index `0..1088`, FP16 amplitude. Atom ID encodes one of the original *11 witness* channels and a cyclic shift `0..98`. Atoms are unit-normalized **before** encoding.
- Trailing CRC32 (4 bytes). Full size `36 + 4*K` bytes.
- The independent decoder reconstructs the 11 base channels in the spatial domain using `math.cos` and a local-neighbor stencil; it never imports NumPy or the encoder.

## What the experiment tests

- Numerical rank of shifted 11-channel dictionary: expected 98 out of 99 dimensions, with mean (DC) stored separately.
- Greedy OMP up to 48 atoms; coefficients quantized to FP16 and DC float32, verified using the independent decoder.
- All 67 nonoverlapping 99-sample windows of the pinned temperature, sunspot and birth-count datasets.
- The encoded byte size against the **previously measured** v5 winners, with source and dataset hashes checked before accepting the baseline. The v5 candidates are not re-executed.

**Do not describe benchmark results as an unseen held-out dataset or a universal compression breakthrough.** The same real-world data was already seen in v5. This is a development-stage diagnostic only.
