# LRSC Codec Lab v0 — **experimental**, not a compression theorem

This additive experiment does **not** edit or supersede the frozen LRSC rank theorem, its finite subset certificates, or archived DOI releases. Its first purpose is to establish a minimal **real encoder/decoder, byte-accounted bitstream, and independent numerical comparison** before investigating a new LRSC-specific codec.

## What is implemented

- Exactly **99 finite float64 samples** per signal, with validated `LRCL` v1 binary format.
- **Lossless fallback**: verbatim float64 or zlib-compressed float64, whichever occupies fewer bytes. The implementation checks that lossless decoding reproduces the exact input float64 bits, including signed zero.
- **Fair lossy controls**: direct float32 (396 bytes) and zlib-compressed float32, both subject to the same observed reconstruction-error budget.
- **Lossy conventional real DFT**: DC and a selected number of conjugate-frequency pairs; encode quantizes coefficients to float32, chooses pairs by energy and validates the round-trip *numerically* against the caller's requested relative L2 budget. If it cannot satisfy the budget, it uses lossless fallback.
- A strict decoder (bad magic/version/length, duplicate indices, non-finite coefficients, truncated and trailing payloads are rejected) and a reference inverse-DFT check written independently using complex exponentials.
- Independent numerical reconstruction of the **original LRSC channel dictionary**, witnesses at theta=0.07/0.08/0.09, and the rank-one 0.08-to-0.07 mask transition. These are regression checks, not new exhaustive certificates.
- A seeded comparison to raw float64, raw float32, zlib(float64), and zlib(float32) that includes the actual **complete bitstream byte count**. These are size baselines, not performance or codec-accuracy equivalents.

## Run

From the repository root with Python 3.10+; **no additional dependencies**:

```sh
python -m unittest discover -s experiments/lrsc_codec -p 'test_*.py' -v
python -m experiments.lrsc_codec.benchmark
```

To encode and decode actual files (each input contains **exactly 99 little-endian float64 values**, 792 bytes):

```sh
python -m experiments.lrsc_codec.cli encode source.f64 sample.lrcl --tolerance 0.001
python -m experiments.lrsc_codec.cli inspect sample.lrcl
python -m experiments.lrsc_codec.cli decode sample.lrcl restored.f64
```

The benchmark includes a standard LRSC-inspired real-space target constructed independently from the **fixed** `M=99`, `k_idx=49`, `A=0.5`, `theta=0.08` carrier, shedding field, mask and stencil, plus control signals. Its Fourier encoding uses a **different** dictionary from the conjugate-balanced channels `V_r` in the original LRSC certificate. Accordingly, **an encoded stream with K spectral pairs has no established connection to the original minimum `K_0.001=11`.**

## On-disk format — `LRCL` version 1

All fields are little-endian. Header: `magic:4s, version:u8, mode:u8, length:u16, requested_tolerance:f64` (16 bytes). Modes:

| Mode | Payload | Reconstruction |
| --- | --- | --- |
| 0 | 99 x float64 (792 bytes) | Exact bits |
| 1 | zlib-compressed 792-byte float64 sequence | Exact bits |
| 2 | DC float32; pair count u8; for each selected pair sorted by frequency: `frequency:u8, real:f32, imag:f32` | Inverse real DFT; approximate |
| 3 | 99 x float32 (396 bytes) | Approximate |
| 4 | zlib-compressed 396-byte float32 sequence | Approximate |

`length` must equal 99. Frequency must be in 1..49 and strictly increasing. At most 49 pairs. Full mode-2 size is `16 + 5 + 9*K` bytes. Header and indices are included in every ratio. The 99-point DFT uses `X_k = (1/99) sum_t x_t exp(-2πikt/99)` and inverse `x_t = X_0 + 2 Re(sum_{k=1}^{49} X_k exp(2πikt/99))`. The encoder tries the highest-energy `K` pairs, increasing `K` until a candidate passes its own round-trip numerical error check, and selects this representation only when it is smaller than its lossless and float32 controls. This strategy is **not claimed globally bit-optimal**.

## Scientific limitations

- This is standard real-Fourier transform coding, not an LRSC algorithmic novelty claim or Pied Piper-style lossless compression.
- Float32 quantization and Python `math` introduce rounding; encode-time L2 checks are numerical observations under the current runtime, **not a certified bound for other decoders/hardware**, nor a proof from the historical interval certificates.
- The decoder cannot independently verify a distortion claim without the original source signal; a header tolerance is informational, not authenticated.
- Data is limited to one fixed length and finite real samples. This is not yet an arbitrary-file codec, an AI context compressor, or a production format.
- Low-entropy synthetic signals (including the parametric fixed LRSC target) must not be interpreted as evidence of new compression capability. Comparisons with entropy coding and parametric generators, plus held-out scientific signals, are needed before any performance claim.
- Inputs with very large finite float64 values may fall back to the exact raw representation if Fourier/float32 arithmetic is unsuitable.
- No claim of external independent certification or completed cloud runs is made.

## Next scientific gates

1. Establish an explicit **LRSC dictionary encoder**, not just a Fourier baseline: specify decoder side information, coefficient representation and a matching optimization objective.
2. Separate the original fixed 11-channel witness (unit-weight subset sum for the *one* frozen target) from arbitrary-data coefficient-fitting and coordinate-sampling problems.
3. Expand data types, sizes and held-out scientific signals, compare against ZFP, SZ3 and Zstd/Brotli in their relevant operating modes, and publish rate–distortion–time–memory results with pinned environments.
4. Add independent numerical error analysis and formal/interval-enclosed claims only where justified; keep SharkByte and IntentSeal reuse opt-in and provenance-scoped.
