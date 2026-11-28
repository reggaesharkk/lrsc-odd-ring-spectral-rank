# P10-M3b method and decision predeclaration

This file is fixed before any M3b benchmark compression case. The allowed historical prefixes have been verified and extracted, but no M3b case has yet been run. The work is historical-coordinate development only, not independent evaluation, a freeze, or a preregistration.

## Scope and primary gates

- Inputs are only the exact source-column prefixes formed from the 99-sample windows listed in P2F_ALLOWED_WINDOWS.csv: 1,782 stock values, 1,386 weather values, and 693 CO2 values per listed column. Concatenate contiguous windows only within the same source and column.
- Original parsed finite binary64 readings in native units are the compression targets. No operator transform, centering, scaling, interpolation, filtering, reordering, or missing-value repair is applied.
- Primary block length is 256 for M2a/M2b1/constant/piecewise methods; final partial blocks remain naturally short. Each block receives the M2a length-weighted L2 budget tau * sqrt(block_length / series_length) * ||series||_2. Joint cases also require block max error <= tau * series_range; the complete independently decoded series is then checked against both global gates.
- Primary cases are tau=0.001 joint relative-L2 plus range-normalized maximum error, followed by tau=0.001 relative-L2-only. Sensitivities at 0.01 and 0.0001 are run only after both primary criteria complete.
- Native ZFP, SZ3 ABS/REL, and FPZIP encode each full series in one codec call; no 256-sample blocking is applied. Their native payloads are measured from independently decoded streams. The common M2b2 44-byte frame is charged separately.
- Every per-method stream is decoded and measured before admission. Raw fallback is retained as a passing baseline. Search and codec timing are reported separately and are not interpreted as throughput claims.

## Constant/near-constant baseline

For each 256-sample block, encode its arithmetic mean as one little-endian binary16, binary32, or binary64 scalar. Select the shortest scalar candidate meeting the block L2 budget and, for joint cases, the global range-scaled maximum-error limit. If none passes, store the exact binary64 block. Each block charges a descriptor, sample count, width code, payload, and CRC; the series charges its fixed header and CRC. A separate decoder reconstructs each scalar block and verifies the CRC and complete-series gates.

## Independent piecewise-linear baseline

This is a deterministic top-down, error-bounded segmentation, independently implemented and decoded:

1. Process each primary block separately. For each anchor width (binary16, binary32, binary64), start with the two block endpoints, quantize stored anchor values at that width, and linearly interpolate between consecutive anchors.
2. Compute reconstruction residuals against the original block. If the block meets its length-weighted L2 budget and (for joint cases) its global maximum-error budget, stop. Otherwise split at the non-anchor sample with greatest absolute residual; exact ties use the lowest local index. Re-quantize all anchors and rebuild the piecewise-linear reconstruction after every split.
3. Allow at most block_length - 2 splits. Include exact binary64 raw fallback as a passing candidate for every block; choose the minimum serialized block bytes across all anchor widths and raw, then narrower anchor precision, then lexicographic encoded bytes. Thus a fully split representation cannot displace a smaller raw block.
4. Store each block's mode, length, width, knot count, uint8 local knot indices, quantized knot values, and CRC. Charge a fixed versioned series header and CRC. The independent decoder validates dimensions, knot ordering, CRCs, finiteness, and exact reconstruction length.

This uses no source labels, optimizer, learned model, or tuning on outcomes. The split budget and wire representation are fixed here before the benchmark.

## Selector envelope and nested sets

Selectors are exhaustive per-series oracles over actual passing candidate streams, not practical learned selectors. All four use the same 13-byte M3b envelope: fixed 8-byte magic/version, one global mode ID, payload, and a CRC32 over magic, ID, and payload. IDs are shared across series and selectors:

| ID | Candidate mode |
|---:|---|
| 1 / 2 | DST / DST with outer Blosc2 Zstandard |
| 3 / 4 | affine / affine with outer Blosc2 Zstandard |
| 5 / 6 | constant / constant with outer Blosc2 Zstandard |
| 7 / 8 | sparse curvature / sparse curvature with outer Blosc2 Zstandard |
| 9 / 10 | DCT / DCT with outer Blosc2 Zstandard |
| 11 / 12 | piecewise linear / piecewise linear with outer Blosc2 Zstandard |
| 13 / 14 | dense byte-shuffled Zstandard / same payload with an outer Zstandard pass |
| 15 / 16 | lossless Zstandard / same payload with an outer Zstandard pass |

The outer pass uses the same Blosc2 4.3.3 Zstandard level-9, no-shuffle configuration for every candidate. The dense shuffled baseline uses the frozen M2b1 byte-shuffle/Zstandard encoding. The selector picks the fewest framed bytes, then lowest global mode ID, then lexicographically lowest payload SHA-256.

- A: DST, affine, constant (base and paired outer-compressed variants).
- B: A plus sparse curvature (base and paired outer-compressed variants).
- C: DST, DCT, affine, constant, piecewise linear, dense shuffled-Zstandard, and lossless-Zstandard (all base and paired outer-compressed variants).
- D: C plus sparse curvature (base and paired outer-compressed variants).

Native scientific codecs are reported separately as per-series baselines and are not selector candidates.

## Prospective go/no-go rule for a later experiment

Only recommend a later narrow block-adaptive or variable-segmentation experiment if, at primary joint tau=0.001, selector D (with curvature) saves at least 5% aggregate serialized bytes relative to C (without curvature), wins strictly on at least 3 of the 10 series, and has strict wins in at least two of the three source groups. Otherwise stop hybrid construction. This is a proposal for a future experiment; no future dataset or holdout is authorized here.
