# LRSC I3-P4 — Historical Scientific Attribution Review

**2026-11-23 · Descriptive evidence reanalysis; no prospective measurements.**

## Provenance

- `p2h_cases.csv`, `p2h_summary.json`, `p2j_cases.csv`, `p2j_summary.json`, and `p2c_benchmark.py` were copied verbatim from `P2L_SOURCE_AND_VECTOR_SNAPSHOT.zip`, with the **P2L embedded SHA-256 manifest verified** before copying.
- `p2y_cases.csv`, `p2y_slots.csv`, `P2Y_REPORT.json` were copied verbatim from the previously supplied P2Y synthetic integration evidence, with original P2Y evidence hashes checked.
- `PINNED_INPUT_SHA256.json` pins the eight included sources; the audit rejects input drift. Neither P3 or the original LRSC code is rewritten.
- Historical 142 cases use **previously explored operator outputs** obtained from source measurement archives. The raw measurement files were not compressed; the final reserved holdouts were not touched.
- Synthetic P2Y fixtures are fully artificial and not prospective source data.

## Verified descriptive historical results

| Source | Windows | Dense bytes | Two-mode bytes | Saved | Percent of dense |
|---|---:|---:|---:|---:|---:|
| European stock indices | 72 | 5,800 | 3,246 | 2,554 | 44.03% |
| Seattle weather | 56 | 9,837 | 8,475 | 1,362 | 13.85% |
| Mauna Loa CO2 | 14 | 887 | 530 | 357 | 40.25% |
| **Total** | **142** | **16,524** | **12,251** | **4,273** | **25.86%** |

117/142 cases selected the P2C index representation; 25 chose dense FP16+zlib. The two-mode policy includes the dense method, therefore 0 losses against that same dense method is largely built into the selector. These are **already explored data** and not valid estimates of a blinded effect.

The source-reported median per-case encoding times were 0.0426 ms (dense) and 0.1184 ms (two-mode), from historical non-independent timing repeats; these are not production throughput benchmarks. The recorded maximum relative-L2 error was about 0.0004902. No claim is made that reconstructed values are bit-exact.

## Synthetic fixture result and limitation

P2M 2,893 versus dense FP16+zlib 3,462, saving 569 bytes (16.44%) over 95 artificial windows. **416/569 bytes (73.11%)** come from zero/constant artificial windows. The P2Y generic controls are not a validated **matched LRSC-off ablation**: their encoding domain, metadata costs, and model families are not proven equivalent.

## Source-level scientific finding

The historical P2C encoder's `recover(y)` computes the DFT of an output and divides its nonzero-frequency Fourier coefficients by `cos(2*pi*j/99)-1`, an inverse periodic second-difference (Laplacian-like) operator, then thresholds a recovered preimage and indexes its nonzero entries using FP16 values. The original LRSC spectral-channel rank theorem, K_0.001 certificate, and 11-channel witness are **not invoked** by this encoder. Its byte gains may therefore come from generic sparse-preimage structure, not a novel LRSC rank mechanism.

This source inspection is a narrow statement about the frozen P2C encoder, not a claim that the LRSC mathematical research is incorrect or has no future compression applications.

## Before scientifically credible attribution

A next, separately versioned **LRSC-off matched control** is needed on previously explored development data, with identical serialized framing, precision/decoder thresholds, number of mode choices, and selection costs. Disable only the actual LRSC-specific mechanism, not the ordinary sparse-coding machinery. Compare results by source and masked family, including zero/constant strata, and report both encoded bytes and timing. If no distinctly LRSC-dependent part is yet implemented, an ablation is **not meaningful**; implement a genuinely LRSC-channel-based candidate first, then ablate it.

To prepare for any prospective data acquisition, separately finish numeric units/sentinel eligibility, independent decoder/native library closure, streaming+failed-attempt custody, source URL approval and a frozen protocol with cluster-aware inference. The next event must not touch the reserved final holdouts. Public acquisition remains disabled.
