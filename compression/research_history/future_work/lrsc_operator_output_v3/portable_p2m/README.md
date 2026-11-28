# LRSC Operator-Output V3 — P2M Portable Encoder (development)

**Status: portable engineering candidate, NOT a production release or LRSC K11 implementation.**

This package implements the P2J two-mode policy without importing the frozen
P2B/P2C source modules or reading any experiment summaries at normal encode time.
It is a **generic 99-sample periodic Laplacian operator-output lossy codec**,
not a compressor for arbitrary files or the original stock/weather/CO₂ readings.

## Normal usage — no D: drive needed

Python 3.12+ and NumPy are needed for the encoder; decoding requires only the
Python standard library. Zstandard is **not** a normal runtime dependency.

From this folder:

```bash
python -m lrsc_p2m encode input_99_float64.npy encoded.bin
python -m lrsc_p2m decode encoded.bin reconstructed.npy
python -B run_tests.py
```

The input must be one NumPy `.npy` vector of exactly 99 finite FP64 samples.
The encoded output is a complete CRC-protected `L3C1` or `P2B1` stream. Existing
files are never overwritten. The decoder does not need NumPy when invoked from
Python as `from lrsc_p2m.decoder import decode` (the CLI uses NumPy for `.npy`).

```python
import numpy as np
from lrsc_p2m import Encoder, decode, relative_l2
x=np.zeros(99,dtype=np.float64)
choice=Encoder().encode(x)
assert relative_l2(x,decode(choice.blob)) <= 0.001
```

### Locked policy (exact P2J compatibility)

1. P2C `index` (mode 0) via the original Fourier inversion / median gauge /
   sparsification cutoff and FP16 coefficients, `L3C1` version 1.
2. Dense FP16 + zlib level 9, `P2B1` version 1, dense mode 0.
3. For candidates satisfying **stable fail-closed** relative L2 ≤0.001, select
   the shortest **complete serialized stream**. On a tie select P2B dense.
4. Only if neither lossy candidate passes, try P2B dense raw FP32 and then
   exact FP64; do **not** treat a small signal as an exact zero by underflow.
5. No extra outer format tag; existing magic bytes dispatch decoder.

A self-contained independent decoder verifies versions, bounds, CRC,
compressed stream completeness, finite values and exact field sizes.
The selected stream still requires the original input *at encode time* to
certify distortion; a decoder alone cannot prove source fidelity.

## Development-only exact replay on your existing Windows D: drive

`RUN_P2M.ps1` verifies all package files, runs 24 tests (including all 142
archived P2J streams and their P2K fingerprint records), and regenerates the
142 **previously explored** P2F inputs from the locally archived CSV snapshots.
The **audit harness** (only) checks the original P2F source/spec SHA-256 and
P2L archive ZIP SHA-256, checks input FP64 SHA-256 for each window, then
requires the new encoder to reproduce each historical P2J bitstream *byte for
byte*. New evidence is placed under:

`D:\2111\results\lrsc_operator_output_v3\p2m_portable`

No original file is modified. An existing results directory is not overwritten.
Neither the Phase II holdout nor the newer V3 reserved holdout is read.

Run after extracting this ZIP to:

`D:\2111\future_work\lrsc_operator_output_v3\portable_p2m`

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "D:\2111\future_work\lrsc_operator_output_v3\portable_p2m\RUN_P2M.ps1" -Root "D:\2111"
```

Optional Ubuntu run, *after* the Windows replay succeeds:

```bash
bash /mnt/d/2111/future_work/lrsc_operator_output_v3/portable_p2m/RUN_P2M_WSL.sh /mnt/d/2111
```

If exact reproduction fails, preserve the error and stop; NumPy/FFT/platform
reproducibility requires investigation, not silent tolerance relaxation.

## Evidence limits

- Archived real-source windows are already explored; not a fresh blind test.
- The codec processes P2F-derived outputs, NOT the original measured inputs.
- Clustering benefits are generic and **not uniquely attributable to LRSC**.
- 142 existing test vectors and the source hashes are included for reproducibility.
- No new compression ratio, speedup or holdout result is claimed by this package.
- Production packaging, version support, long-term API guarantees and
  competitive prospective evaluations are not yet complete.
