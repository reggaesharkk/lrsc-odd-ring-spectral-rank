# LRSC Codec Lab v0 — local prototype report

**Date:** 21 November 2026  
**Status:** Experimental, not merged/published to GitHub; no cloud run performed  
**Source context:** `reggaesharkk/lrsc-odd-ring-spectral-rank` main `39db6e6bebcd364462605048f71933da4f8681a5`; `reggaesharkk/The-Reggae-Shark-Protocol` main `9ae4784233e1cb148426232af7dee667a4393b4d`; `reggaesharkk/SharkByte` main `2c11ac4c86006314507091e78a5943ef065f883f`.

## Implemented

- Fixed-length 99-sample binary encoder/decoder with validated header and byte accounting.
- Lossless float64 bit-preserving fallback (`raw64` or `zlib64`).
- Numerically error-bounded (at encode time, not formally certified) conventional real DFT with float32 selected coefficients and true decoder; `float32` and `zlib32` baseline modes to prevent obvious misleading Fourier wins.
- CLI to compress/decompress 792-byte little-endian float64 sample files.
- Standalone reproduction of *original* LRSC 50 channels at the three documented thresholds and their 11/12/14-channel witnesses, plus 0.08-to-0.07 rank-one update regression.
- 10 passing local `unittest` tests; no external or cloud execution.

## Recorded size/distortion comparison

This is synthetic pilot data at relative L2 tolerance 0.001. All encoded sizes below include the LRCL format header and metadata. The denominator is the original 99 x binary64 = 792 bytes.

| Signal | LRCL mode | Encoded bytes | Raw64/LRCL ratio | Observed relative L2 |
| --- | --- | ---: | ---: | ---: |
| all zero | spectral32 | 21 | 37.71 | 0 |
| constant 3.25 | spectral32 | 21 | 37.71 | 0 |
| 1 Fourier tone | spectral32 | 30 | 26.40 | 1.23e-16 |
| near-Nyquist Fourier tone | spectral32 | 30 | 26.40 | 2.05e-16 |
| 2 Fourier tones | spectral32 | 39 | 20.31 | 3.94e-9 |
| 1 impulse | zlib32 | 34 | 23.29 | 0 |
| seeded random | float32 | 412 | 1.92 | 2.23e-8 |
| alternating signs | zlib32 | 37 | 21.41 | 0 |
| fixed LRSC real-space target | **zlib32** | **294** | **2.69** | **2.18e-8** |

**Negative finding:** On the *fixed LRSC target*, this v0 Fourier representation was **not** the smallest representation: the float32 + zlib baseline won. This is not a demonstrated new LRSC compression algorithm. An apparent large ratio for deterministic analytic waves can simply reflect their low parameter count.

The `benchmark_results.json` file stores numeric results and runtime identification. The benchmark does not claim identical size outcomes across all Python/zlib versions, and has not been validated on independent machines.

## Honest claims and remaining gates

- The original fixed LRSC `rank(V)=p` theorem and the finite `K_0.001` certificates are distinct from the new real-DFT codec. The v0 results do not extend or certify them.
- Quantized float32 lossiness is checked against the source during encoding in the same runtime. The decoder cannot independently verify a specified error tolerance without the source; this is not interval-certified or portable bitwise-exact Fourier reconstruction.
- Baselines in the pilot include raw32, zlib32, raw64, and zlib64; external ZFP/SZ3/Zstd comparisons and held-out scientific datasets remain **OPEN**.
- No general compression ratio, information-theoretic novelty, financial benefit, or general lossless guarantee is claimed for the lossy mode.

## Reproduce

```sh
python -m unittest discover -s experiments/lrsc_codec -p 'test_*.py' -v
python -m experiments.lrsc_codec.benchmark
python -m experiments.lrsc_codec.cli --help
```

Next gate: an independent LRSC-channel-dictionary encoder with explicit coefficient coding, decoder side information, and fair rate-distortion comparisons. Do not modify the frozen material.
