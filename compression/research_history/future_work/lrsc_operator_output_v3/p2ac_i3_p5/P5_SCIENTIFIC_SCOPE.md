# I3-P5: Development-only LRSC mask-dependent channel codec

**Status:** Experimental candidate; no claims of superiority, novelty, independent scientific validation or prospective authorization.

## Origin and exact mechanism

The new dictionary for mode 1 is taken from the *specified* 99-point odd-ring LRSC theorem (v1.2) maintained by the user: https://github.com/reggaesharkk/lrsc-odd-ring-spectral-rank/tree/main/odd-ring-rank-theorem/v1.2 . For i = 0..98, k = 49, A=0.5, theta=0.08:

- `X[i] = 1 + A*cos(2*pi*k*i/99)`
- `C[i] = ((X[i]-X[i-1])**2 + (X[i]-X[i+1])**2)/2`
- `mask[i] = C[i] > theta` (41 active reflection orbits)
- `j[i] = X[i] - min(X[i-1], X[i], X[i+1])`
- `h[r] = real(FFT(j))[r]/99`
- `w_0 = mask*h[0]`, `w_r = 2*h[r]*mask*cos(2*pi*r*i/99)` for 1..40
- `S(w) = (roll(w,+1)+roll(w,-1))/2 - w`
- Normalized channel columns are `S(w_r) / ||S(w_r)||_2`.

The *first 41* normalized channels are a fixed dictionary on this ring; their existence and rank are tied to the published construction. **The K_0.001=11 certificate concerned a specific target and is not used to claim that 11 coefficients suffice for arbitrary input.**

An encoder applies orthogonal matching pursuit with at most 20 channel coefficients, quantizes each to IEEE binary16, and only accepts a serialized frame after an independently implemented decoder reconstructs a 99-vector within relative L2 tolerance 0.001. Every frame has mode, length, channel list, quantized values and CRC32. Raw binary64 fallback is byte-exact for finite float64 values; dense FP16+zlib is used only if it passes the same numerical tolerance. These are experimental frame formats, **not** compatible with P2C/P2M.

## Controls and fairness limits

- **Mode 1 (LRSC mask):** precisely the theorem's amplitude-dependent mask, channel weights and stencil.
- **Mode 2 (orbit-shift mask):** preserves the number of masked active reflection orbits (41), channel count (41), stencil, channel frequencies, float16 coefficient coding and header. Rotates orbit activity by seven indices. This tests *mask alignment*, not full absence of every possible LRSC-specific mechanism.
- **Mode 3 (unmasked Fourier):** 41 unmasked stencil-Fourier channels (nonzero frequencies 1..41) with identical framing and OMP budget. This is a useful but less tightly support-matched comparator.
- Each policy compares exactly one of these channels models against the **same** fully serialized dense FP16+zlib and raw64 fallback candidates. It uses actual frame bytes including header, IDs, count, CRC. The mode identifier lives inside that frame; no hidden external selector bits are omitted.
- A candidate is tested only against *its own* newly implemented controls; no equivalence to earlier P2H/P2M code is asserted. The encoder is source-blind to family, generator seed or original preimage. Model dictionary is a fixed public algorithm; no per-file free metadata is used.

## Data boundary

Reads only: `<root>/results/lrsc_operator_output_v3/p2_development/development_outputs.npy` and its companion `development_index.json`. Requires original `.npy` SHA-256 equality to `dataset_sha256`, 96 x 99 finite floating matrix, and 96 ordered development metadata records. No fallback if file missing; never searches historical holdout paths, downloads measurements or requests network. If source is not present or corrupt, **fail closed**. Output only to a new destination.

This reopens previously explored *development data*. It can reveal overfitting and mechanism plausibility, but it cannot establish a novel breakthrough, estimate out-of-sample superiority, validate security of a prospective downloader, or finalize preregistration. A fair final claim requires the same reconstruction error tolerance, all codec side information and timings, competing scientific codecs, a truly LRSC-off matched comparator, cluster-aware inference, and one frozen blinded final test. Current P4 findings continue to apply.

## Decision rule

Report each policy's complete serialized byte total, selected modes, paired result by family, and whether zero vectors explain savings. **Do not optimize parameters on the historical holdouts.** Negative results are valid science. No ranked scientific/commercial claim is authorized regardless of the result.
