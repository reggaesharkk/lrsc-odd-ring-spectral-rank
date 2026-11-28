# LRSC Operator-Output V3 — P2I Selector Design

Status: SELECTOR DESIGN LOCK — NOT FINAL CODEC

## Input

99 finite samples of the operator output y.

No source x, true preimage, family name, seed,
or measurement metadata supplied to the encoder.

## Fixed candidate set

1. P2C sparse-preimage index encoding.
2. P2B dense FP16 + zlib encoding.
3. Previously defined FP32 raw fallback.
4. Previously defined FP64 raw fallback.

For each input, evaluate the permitted candidates
against the relative L2 tolerance of 0.001.
Choose the smallest valid serialized bitstream.

A future wrapper must define deterministic tie
handling, use the hashed implementations, and
reproduce the development results before release.

The standalone bitstreams already identify their
format using their stored magic bytes.

## P2H development evidence

Windows: 142
Two-mode encoded bytes: 12251
Exhaustive encoded bytes: 12169
Additional two-mode bytes: 82
Equal-sized windows: 122 / 142
Two-mode tolerance passes: 142 / 142

Median two-mode encode time: 0.1184 ms
Median exhaustive encode time: 1.13995 ms

Timings are exploratory and machine-dependent.

## Research boundary

This is generic sparse-Laplacian compression
of derived operator outputs.

It does not establish LRSC-specific superiority
or compression of the original measurements.

## Next development requirements

Implement a standalone fixed-policy encoder.
Retain independent existing P2B/P2C decoding.
Test corruption, versioning and deterministic ties.
Reproduce P2H on development data.

Only then consider a newly specified,
prospective independent dataset.

## Prohibitions

Do not modify earlier experiment artifacts.
Do not claim final candidate certification.
Do not evaluate the reserved final holdouts
during this design-lock step.
