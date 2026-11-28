# LRSC Phase II — Prospective Research Protocol v1

Status: DESIGN LOCK — GENERATOR AND CODE NOT YET FROZEN
Research class: Experimental numerical compression
Previous work: LRSC v0–v7, preserved separately
Signal length: 99 finite float64 samples
Error tolerance: relative L2 <= 0.001

## 1. Motivation

Previous adaptive LRSC implementations compressed signals
constructed from their own dictionaries.

On 67 historical observational-data windows, v5, v6 and v7
found no LRSC advantage over the tested alternatives.

Phase II tests whether a specified cyclic redistribution
mechanism yields a distinctive, compressible signal class.

This is a new simulation-based hypothesis, not a consequence
of the archived LRSC rank theorem.

## 2. Prospective hypothesis

A new LRSC-derived encoder may exploit localized, masked
redistribution structure more efficiently than conventional
transforms at the same measured reconstruction tolerance.

No advantage is assumed.

## 3. Signal generation

Ring length M = 99, periodic indexing.

Each simulation begins with:

u_i(0) = 1
       + 0.35 cos(2*pi*k*i/99 + phi)
       + 0.20 exp(-d(i,c)^2 / 32)
       + 0.03 epsilon_i

where:
- k is sampled from {3,7,17,49};
- phi is sampled uniformly from [0,2*pi);
- c is a sampled ring position;
- d(i,c) is shortest circular distance;
- epsilon_i is seeded standard normal noise.

For masked redistribution, define:

m_i = 1[abs(u_i-u_(i+1)) > 0.12]
F_i = m_i * (u_i-u_(i+1))

u_i(t+1) = u_i(t)
          - 0.08 * (F_i-F_(i-1))
          + 0.01 * (
              u_(i-1)-2*u_i+u_(i+1)
            )

Three families:

A. Masked redistribution:
   Use the dynamic threshold mask above.

B. Ungated transport control:
   Use the same initial state, but set m_i = 1.

C. Phase-randomized control:
   Preserve each masked snapshot's Fourier magnitudes
   and DC value, but randomize its non-DC phases.
   This matches the power spectrum, not the full
   amplitude distribution.

Collect snapshots at steps 16, 32, 48, and 64.

The signals must be computed from the dynamics, not
assembled from LRSC dictionary atoms.

## 4. Development and untouched test split

Development seeds: 210000 through 210007.
Final-test seeds: 910000 through 910019.

Each seed produces four windows per family.

Development: 8 * 4 * 3 = 96 windows.
Final test: 20 * 4 * 3 = 240 windows.

The final-test data must not be generated or inspected
until the generator, encoder, decoder, baselines,
source hashes, and evaluation script are frozen.

The generator implementation must be tested and pinned
before the final experiment. This design lock is not
yet an executable code lock.

## 5. Required compression controls

- Raw FP16 and FP32 storage
- zlib-compressed FP16 and FP32
- Sparse Fourier
- DCT
- Haar wavelet
- Zstandard

All file headers, model parameters, indices, coefficients,
means, residuals and checksums count toward encoded bytes.

ZFP and SZ3 are additional scientific-data controls.
If they are unavailable, state that limitation and do
not claim superiority over them.

The encoder cannot obtain an unencoded generator seed,
initial state, target samples, or other hidden side
information from the decoder.

## 6. Reconstruction and verification

A separate decoder implementation must read serialized
bytes without importing the encoder.

For nonzero signals:

error = norm(x - decoded_x) / norm(x)

For an exactly zero signal, require exact zero output.

All candidate outputs must satisfy error <= 0.001.

Record actual encoded bytes, chosen modes,
reconstruction errors, execution environment,
generator version, encoder version and SHA256 hashes.

Reject corrupted and malformed binary files.

## 7. Success criterion

A broad Phase II success claim requires all of:

1. All 240 final windows decode within tolerance.

2. Total encoded size is at least 10% below the
   per-window best required conventional baseline.

3. LRSC-based coding beats the best conventional
   baseline on at least 60% of masked-family windows.

4. Disabling the actual LRSC component eliminates
   a measurable size advantage on at least half of
   masked-family windows.

5. A seed-cluster bootstrap with 10,000 replicates,
   random seed 7070, supports an overall byte
   advantage, with the upper 95% confidence bound
   of the paired log size ratio below zero.

Report failures for every criterion. Passing only
selected criteria is not overall success.

## 8. Scientific boundaries

- The experiments are simulator-generated data.
- The hypotheses are prospective, not established facts.
- Historical v0–v7 datasets cannot become new holdouts.
- Never equate channel count with compressed byte count.
- No claim of universal lossless compression.
- No modification to frozen LRSC theorem releases.
- If source or protocol changes after inspection of
  the final test data, designate a new evaluation set.

## 9. Gates

P0: Protocol design hashed.
P1: Generator implemented, validated and hash-pinned.
P2: Baseline codecs and independent decoder frozen.
P3: Candidate implementation frozen.
P4: Final holdout generated and evaluated once.
P5: Adversarial replay, cross-platform tests, report.

Current status after this document:
P0 may be complete; P1–P5 remain OPEN.
