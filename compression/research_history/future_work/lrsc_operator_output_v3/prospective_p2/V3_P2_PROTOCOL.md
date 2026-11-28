# LRSC Operator-Output V3-P2 — Prospective Protocol

Status: DEVELOPMENT DESIGN
Historical V3-P0/P1: preserved unchanged

## Object to compress

The 99-sample operator output y, not original input x.

z_i = m_i * j_i
j_i = x_i - min(x_(i-1), x_i, x_(i+1))
m_i = 1[stress_i > 0.08]
stress_i = ((x_i-x_(i-1))^2 +
            (x_i-x_(i+1))^2)/2

y_i = (z_(i-1)+z_(i+1))/2-z_i

Periodic indexing, float64 generator.

## Development families

1. lrsc_sparse: localized source excitations producing
   sparse masked preimages.

2. generic_sparse: matched non-LRSC sparse preimages,
   with identical support count and coefficients but
   independently randomized spatial locations.

3. lrsc_rough: rough stochastic source inputs that
   exercise a substantially denser stress mask.

Every case is retained. No output-based filtering.

## Sampling

Development seeds: 330000 through 330007.
Four independent replicates per seed.
Three signal families.
Total development outputs: 96.

Reserved final seeds: 930000 through 930019.
Reserved final outputs: 240.
Final data must not be generated before codec freeze.

The original Phase II v2 holdout also remains unopened.

## Encoder information boundary

Only the 99 output samples y may enter the encoder.

The encoder and decoder cannot receive:
source x, original z, generator seed, replicate index,
family label, support count from metadata, or source
parameters as privileged side information.

All required reconstruction information must be
contained in the encoded file or be part of a fixed,
public, identical codec specification.

## Future benchmarks

Compare actual independently decoded bitstreams:

- Direct sparse-output coding
- Generic sparse-Laplacian preimage coding
- Raw FP16 and FP32
- zlib FP16 and FP32
- Zstandard FP16 and FP32
- Suitable transform coding alternatives

All headers, masks, indices, coefficients and checksums
count toward byte totals.

Relative L2 tolerance: 0.001.

Report each family separately, per-window wins, totals,
reconstruction errors, and seed-cluster uncertainty.

A sparse-preimage advantage observed equally on LRSC
and generic controls is not LRSC-specific superiority.

## Gates

P2-A: Protocol and development generator locked.
P2-B: Conventional and generic sparse baselines frozen.
P2-C: Candidate and ablation frozen.
P2-D: One reserved final evaluation.
P2-E: Independent cross-platform reproduction.

No final data or compression result is generated
by the P2-A setup.
