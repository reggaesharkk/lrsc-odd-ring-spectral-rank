# LRSC Phase II v2 — Prospective Research Protocol

Status: DESIGN LOCK ONLY
Parent experiment: Phase II v1, preserved unchanged
Origin: Exploratory threshold pilot using v1 development seeds

## Research purpose

Test whether nonlinear threshold-gated cyclic redistribution
produces signal structure exploitable by an LRSC-derived codec.

This is a simulation study, not validation on physical measurements.
No compression advantage is assumed.

## Model

Ring length: M = 99
Initial-state distribution: identical to Phase II v1

u_i(0) = 1
       + 0.35*cos(2*pi*k*i/99 + phi)
       + 0.20*exp(-d(i,c)^2/32)
       + 0.03*epsilon_i

k in {3,7,17,49}, with sampled phase, center, and noise.

At each evolution step:

m_i = 1[abs(u_i-u_(i+1)) > 0.06]

F_i = m_i*(u_i-u_(i+1))

u_i(t+1) = u_i(t)
         - 0.08*(F_i-F_(i-1))
         + 0.01*(u_(i-1)-2*u_i+u_(i+1))

Periodic indexing. All arrays float64.

Collect snapshots AFTER steps 2, 4, 8 and 16.

## Controls

1. Masked redistribution: threshold 0.06.

2. Ungated transport: identical initial state and update,
   with m_i=1.

3. Phase-randomized control: generated from each masked
   snapshot by preserving its Fourier magnitudes and DC
   and randomizing non-DC Fourier phases.

No input signal is assembled from LRSC codec dictionary atoms.

## Experimental design

The previous pilot seeds 210000-210007 were used to select
this protocol. They are NOT independent validation data.

Fresh v2 development seeds: 220000-220007.
Reserved v2 final seeds: 920000-920019.

Three families and four snapshots per seed.

Development: 96 windows.
Final evaluation: 240 windows.

Do not generate final data until both baseline and candidate
implementations have been frozen.

The old Phase II v1 final seeds remain ungenerated.

## Conventional baseline requirements

Raw FP16, raw FP32, zlib FP16, zlib FP32,
sparse Fourier, DCT, Haar wavelet,
Zstandard FP16 and Zstandard FP32.

All methods must be re-evaluated on v2 data.
The Phase II v1 P2 results are historical evidence,
not v2 validation.

Include actual serialized sizes, metadata, CRCs and all
information required for reconstruction.

A standalone decoder must reproduce the encoder output
without importing encoder implementation code.

ZFP and SZ3 remain additional external scientific-data
comparisons before broad competitiveness claims.

## Candidate

Develop on development windows only.

Test an LRSC-derived candidate and a matched ablation
with its LRSC component disabled.

The candidate must not receive generator seeds, hidden
initial states or other side information unavailable
to ordinary codecs.

## Final evaluation criteria

All 240 final windows must meet relative L2 error <= 0.001.

Success requires:

1. At least 10 percent fewer total bytes than the
   per-window best valid conventional baseline.

2. Strict file-size wins on at least 60 percent of
   final masked-family windows.

3. Disabling LRSC eliminates a measurable size
   advantage on at least half of masked-family windows.

4. Seed-cluster bootstrap: 10,000 replicates,
   seed 7070, paired log-size-ratio upper 95 percent
   confidence bound below zero.

5. Independent decoding and source-hash verification.

No cherry-picking across multiple final evaluations.

## Source interpretation

The threshold 0.06 and snapshot times were selected
using the earlier development pilot. Activity is not
proof of LRSC compressibility.

Maintain separate claims for the archived LRSC theorem,
the simulator dynamics and the new codec experiment.

## Gates

V2-P0: Protocol design lock.
V2-P1: New generator and development-data validation.
V2-P2: Conventional baselines validated and frozen.
V2-P3: LRSC candidate and ablation frozen.
V2-P4: Single reserved final evaluation.
V2-P5: Cross-platform reproducibility and report.

Only V2-P0 can be completed by this setup command.
