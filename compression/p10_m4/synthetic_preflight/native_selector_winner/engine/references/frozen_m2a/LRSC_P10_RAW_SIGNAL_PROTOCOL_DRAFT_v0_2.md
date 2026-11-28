# LRSC V3 — P10 Raw-Signal Compression Protocol (DRAFT v0.2)

**Date:** 2026-11-24  
**Status:** **DEVELOPMENT DRAFT / NOT PREREGISTERED / NOT FROZEN.** No prospective data acquisition authorized. No reserved final holdout may be accessed.  
**Supersedes:** `LRSC_P10_RAW_SIGNAL_PROTOCOL_DRAFT_v0_1.md` (keep v0.1 unchanged).  
**Scope:** End-to-end encoding of original finite binary64 numeric arrays `x`, not historical operator-output vectors `y`, not CSV text, and not a demonstration of LRSC-specific theorem superiority.

> **Research question:** Is *generic* nonperiodic sparse-curvature coding competitive with modern numerical compressors on complete, reconstructed original 1D signals? An honest negative result is an acceptable conclusion.

## 0. Review disposition and changes from v0.1

| Review item | v0.2 disposition | Scientific boundary |
|---|---|---|
| Boundary/affine nullspace | Retain two explicit endpoint anchors; admit `binary32` anchors as a scored option | Quantized anchors MUST participate in decoded-signal error testing. Delta coding is deferred, not silently assumed. |
| Quantization-aware coefficient updates | Require fully quantized/decoded admission; optional deterministic coordinate-polish candidates | The polish is an **efficiency enhancement**, not needed for mathematical decoder correctness. |
| Dense inverse and BLAS drift | Replace reconstruction with the **specified O(n) scalar two-pass recurrence** in §2; independently check using closed-form Green's function | An arithmetic recipe does **not itself prove** cross-platform bitwise parity; test Windows and Ubuntu. |
| Local relative-L2 overrestriction | Use a **global-norm-scaled per-block budget**: `tau * sqrt(n/M) * norm2(x)` | Conjunction of all block tests guarantees total relL2 ≤ tau in exact arithmetic; check whole series after decoding too. |
| Maximum-error spikes | Report relL2-only and relL2+normalized-Linf **co-primary** rate-distortion tables | Never hide outlier errors inside mean-square metrics. |
| Missing spectral competitor | Include paired blockwise **DST-I + quantization + Zstd** and **DCT-II + quantization + Zstd** controls | DST-I diagonalizes our Dirichlet interior operator; controls do not invoke original LRSC theorem. |
| Bit accounting | Specify 24-byte global header, one-byte packed mode descriptor, deterministic support-rank widths, 4-byte frame CRC, no free offsets | Proposed v0.2 wire format is **not frozen** until independently implemented and reviewed. |
| Parameter provenance | Keep `N=256`, sensitivity `N=128`, support ladder `{0,1,2,4,8,16,32}` as development decisions | All selected after development exposure; must freeze *before* any unseen/holdout evaluation. |
| Installed comparator versions | Track documented *candidate* versions, require actual executable hashes/flags and reproducibility checks | No claim that ZFP, SZ3, FPZIP, Blosc2 etc. are installed in user's local environment. |

**Corrections to the review itself:** For `d_i=x_{i-1}-2x_i+x_{i+1}`, the Green kernel `G=-A⁻¹` is **negative**, not positive, on interior indices. Moreover, endpoint quantization and post-quantization coordinate polishing can improve rate/distortion, but the actual correctness obligation is an error gate applied **after decoding every candidate**. The claimed speedup and automatic bit reproducibility of a prefix sum are hypotheses until measured.

## 1. Scope, signals and blocking

- Input: **one** continuous finite IEEE-754 binary64 numeric series `x[0:M]`, stored canonically as little-endian `<f8`; provenance, units and any external timestamps are separately identified. No NaNs/infinities in this initial numeric-only protocol. `M > 0`.
- P10 does **not** reconstruct source CSV, irregular timestamps, missing-value positions or strings. A future whole-file study must include all of those and any input preprocessing bytes.
- Main block length **256**, consecutive, nonoverlapping. Prespecified sensitivity **128**. Number of blocks `W=ceil(M/N)`. Block `j` length `n_j = min(N, M-j*N)` follows from global length; no separate per-block length is stored. Tail length 1 or 2 uses raw64 fallback; for `n≥3`, sparse modes are eligible.
- Primary external baselines consume the **same full original series** in their native 1D modes, without forced P10 block boundaries. The matched-block DST/DCT controls may use P10's blocking for attribution analysis.
- The generic P10 codec is a **new raw-x model**; old P2C/P8 output-only ratios cannot be carried forward as its benchmark numbers.

## 2. O(n) two-anchor inverse — exact algebra and proposed decoder arithmetic

For a block of length `n≥3`, anchors `a=x_0`, `b=x_{n−1}`, and curvature `d_j = x_{j-1}-2*x_j+x_{j+1}` for `j=1..n−2`, define `t_i = a+(b-a)*i/(n−1)` and `r_i=x_i-t_i`. Then `r_0=r_{n−1}=0`, and the Dirichlet tridiagonal `A` has diagonal 2, adjacent diagonals −1:

`A * r_interior = -d`, hence `r = -A⁻¹ d`.

The **closed-form Green's function** for `1≤i,j≤n−2` is

`G_ij = -min(i,j) * (n−1−max(i,j))/(n−1)`.

This gives a *negative* tent for a positive isolated curvature impulse. In particular, its two endpoint values are zero. There is no periodic wrap-around and no missing affine degree of freedom; `a` and `b` are explicitly in the bitstream for every sparse-mode block.

### 2.1 Two-pass recurrence (O(n) operations; no matrix inversion)

Let unsupported `d_j` be `+0.0`. Work in numeric index order `j=1,2,...,n−2`.

First pass (one ordered weighted sum):

```
q = +0.0
for j = 1 .. n-2:
    term = float64(n-1-j) * d[j]
    q = float64(q + term)
slope = -float64(q / float64(n-1))
```

Second pass (prefix integration, always in ascending sample index):

```
out[0] = decoded_anchor_a
r = +0.0
s = slope
end_delta = float64(decoded_anchor_b - decoded_anchor_a)
for i = 1 .. n-2:
    r     = float64(r + s)
    ratio = float64(float64(i) / float64(n-1))
    trend = float64(decoded_anchor_a + float64(end_delta * ratio))
    out[i] = float64(trend + r)
    s     = float64(s + d[i])
out[n-1] = decoded_anchor_b
```

**Derivation:** Let `s_i=r_i-r_(i−1)`. Curvature is `d_i=s_(i+1)−s_i`, so `s_i=s_1+sum_{j<i}d_j`. The right boundary `r_(n−1)=0` forces `s_1=−[sum_{j=1}^{n−2}(n−1−j)d_j]/(n−1)`. The two passes implement that identity.

**Arithmetic/transport contract:** All terms and intermediate results are binary64; round-to-nearest ties-to-even; no FMA contraction, reassociation, fast-math, extended-precision intermediates, vectorized reassociation or unordered reductions. Conversion of binary16/binary32 input coefficients/anchors to binary64 is exact. A platform must demonstrate these preconditions and match fixed binary64 test vectors before claiming bitwise parity. Signed-zero bits in *lossy* reconstructed interior values are **not promised** to match original input; raw64 fallback preserves original bits. If any reconstructed sample or arithmetic intermediate becomes nonfinite, reject that sparse candidate and use raw64.

**Independent numerical oracle:** Use `math.fsum` with the closed-form Green formula, separate from the prefix recurrence, on synthetic tests. They should agree within a documented floating-point error bound, not necessarily bitwise, because their operation orders differ. Tests of the recurrence performed on one platform cannot replace Windows+Ubuntu replay.

## 3. Candidate search, anchors, coefficients and errors

1. Compute `x`-space trend/residual from full-precision original data. Search in **signal space** `r ≈ Gc` using deterministic OMP with support budgets `k ∈ {0,1,2,4,8,16,32}` (only `k≤n−2`). The dictionary is the **nonperiodic tent** dictionary above; do not call the old periodic P2C solver. Fix tie-breaks and numerical regularization/QR policy before M2; no claims of globally optimal sparse recovery.
2. Quantize both anchors. Admissible proposed types: binary64 (16 bytes total) or binary32 (8 bytes total). Even the `k=0` affine/ramp candidate stores and is charged for its anchors. A future inter-block delta mode is **not** present in v0.2.
3. Quantize coefficients to binary16, binary32, or binary16 with a shared power-of-two scale `2^e` and a serialized **signed int8** exponent `e∈[-96,96]`. For scaled binary16, store `float16(c_j / 2^e)` and decode to binary64 using exact `ldexp(float(float16),e)`. Reject nonfinite/overflow and unsupported coefficients. Search policies for choosing exponents, anchor types, candidate cardinalities and OMP tie-breaking must be frozen before M2. Unscaled binary16/binary32 coefficients are stored in ascending support order.
4. Optionally add a **quantization-aware coordinate-polish** candidate: after quantizing a coefficient, evaluate neighboring quantized values (including adjacent binary16 or scaled units) with deterministic coordinate order, retaining only improvements in **fully decoded** original-signal error. Compare `no polish` vs `polish` as an ablation. This is not required for M0 or correctness.
5. Serialize the complete candidate using §5 format, decode using an independently written parser and the §2 recurrence, then compute its **actual** error against `x`, including endpoint rounding, coefficient rounding, low-frequency amplification and framing. No free residual, exact original anchor, hidden k, untransmitted scale, or oracle-supplied trend.
6. Include a complete raw64 lossless fallback for every block. A candidate that does not meet its prescribed error gate must never be selected. Among passing candidate frames, choose minimum serialized bytes, with prespecified ties by mode and quantizer. No data-adaptive human intervention.

## 4. Two co-primary rate-distortion evaluations and edge cases

For each full original input series of `M` points and its fully decoded reconstruction, report:

- `relL2 = ||x̂−x||₂ / ||x||₂` (if original norm zero: `0` only when numeric reconstruction error is exactly zero; `+infinity` otherwise).
- `normalizedLinf = max|x̂−x| / (max(x)−min(x))` (undefined/`NA` when input range is zero).
- `MAE`, RMSE, absolute maximum error, full encoded bytes, bits/original value, encode/decode time, memory, and error/fallback counts.

**Co-primary tables:** (A) relL2-only admissibility and (B) **joint** `relL2≤τ AND normalizedLinf≤τ`; each over five `τ ∈ {1e−1,1e−2,1e−3,1e−4,1e−5}` and lossless. For `max(x)=min(x)` under joint admission, require all reconstructed numeric samples to equal the originals exactly (the normalized metric itself is `NA`). For `||x||₂=0` require exact zero reconstruction under either criterion. Define signed-zero bit equality separately; only raw64 guarantees bit-for-bit original storage.

### 4.1 Global rather than local block quota

For whole-series binary64 norm `S=||x||₂`, block length `n_j`, and total `M`, budget each block by

`||x̂_block−x_block||₂ ≤ τ * sqrt(n_j/M) * S`.

Then summing squared budgets over the partition gives `||x̂−x||₂² ≤ τ² S² * sum_j(n_j/M) = τ² S²`; in exact arithmetic, every passing block implies global relL2≤τ. **Check the full decoded series anyway** to account for rounding, outliers and implementation faults. `S` is computed from `x` by the encoder/evaluator to choose a candidate; it is **not** secretly supplied to the decoder, which does not need it for reconstruction.

For joint admission also require for each block `max_i |x̂_i−x_i| ≤ τ * R`, where `R=max(x)−min(x)` is the original full-series range. `R` likewise is an encoder-side selection threshold, not decoder metadata; the independent evaluator recomputes it from the original input. If a global norm or range calculation overflows despite finite input, record an explicit eligibility/metric failure, not a fabricated codec pass; design a numerically safe norm/range policy before freezing.

**Caution:** The length-weighted allocation is a **conservative** policy. It can still force extra cost for blocks where error could otherwise be concentrated. Report that limitation; optional alternative allocation is a separate, preregistered ablation, not a hidden rate improvement.

### 4.2 Matched achieved-distortion comparison

Plot complete bit rate versus **measured** errors for all codecs. ZFP `-a` is an absolute-error operating mode, not directly equal to relative-L2; SZ3 REL modes have their own definitions. The reviewer proposed BD-rate: calculate an interpolated BD-rate **only over an overlapping, adequately sampled measured-distortion interval**, after monotone-envelope handling and clearly documented interpolation. Never extrapolate or compare unmatched native tolerance labels. For curves with too few valid overlap points, report `NOT COMPARABLE` and matched-point pairs.

## 5. Proposed self-contained binary wire format v0.2 (DESIGN — NOT FROZEN)

All integer fields little-endian and no implicit padding. Exact schema is proposed now so costs can be audited **before** benchmark development; it is frozen only after independent implementation tests.

### 5.1 Global header: exactly 24 bytes, once per complete series

| Byte offset | Length | Type | Meaning |
|---:|---:|---|---|
| 0 | 8 | ASCII bytes | `P10SCURV` magic |
| 8 | 1 | `uint8` | Format version = `2` |
| 9 | 1 | `uint8` | Type = `1` (`IEEE binary64`, little-endian numeric input) |
| 10 | 1 | `uint8` | Block exponent = `7` for `N=128`, `8` for `N=256` |
| 11 | 1 | `uint8` | Flags = `0` (reserved) |
| 12 | 8 | `uint64` | Original sample count `M>0` |
| 20 | 4 | `uint32` | CRC-32/ISO-HDLC over bytes 0..19 |

Block count and tail sizes are derived from `(M,N)`. No timestamp metadata, random-access index, automatic model download or post-file padding is included or promised. Reject unknown versions, nonzero reserved flags, invalid lengths, header CRC failures, and trailing bytes. If optional real-world metadata is later required, amend format and **count** it.

### 5.2 Each block: one descriptor byte + fully determined payload + CRC32

**Descriptor bits:** `0..2` = `k`/raw mode; `3..4` = coefficient quantizer; `5` = anchors type; bits `6..7` = zero/reserved. Single-byte descriptor is counted even for raw64 and k=0.

| Mode bits 0..2 | Mode | Meaning |
|---:|---|---|
| 0 | sparse | `k=0` |
| 1 | sparse | `k=1` |
| 2 | sparse | `k=2` |
| 3 | sparse | `k=4` |
| 4 | sparse | `k=8` |
| 5 | sparse | `k=16` |
| 6 | sparse | `k=32` |
| 7 | raw64 | no sparsity, original `n` binary64 values |

Quantizer bits `3..4`: `0` = IEEE binary16 coefficients (2 bytes each), `1` = scaled binary16 (`int8 e`, then 2 bytes per coefficient), `2` = IEEE binary32 coefficients (4 bytes each), `3` = none (mandatory for k=0 and raw64). Anchor bit `5`: `0` = 2 binary64 endpoints (16 bytes), `1` = 2 binary32 endpoints (8 bytes); for raw64 bit 5 **must be zero** and **no anchors are stored separately**. For k=0 quantizer must be none. For k>0 quantizer must be 0, 1 or 2. All flag combinations not defined here are **invalid**, not alternative interpretations.

Payload of sparse block in order:

1. Anchor pair `(a,b)` in declared format, stored exactly once each.
2. Enumerative support rank in exactly `w(n,k)` bytes (zero bytes for `k=0`), **little-endian**, with no hidden support count (mode gives k).
3. If scaled binary16, signed exponent `int8 e` in `[-96,96]`.
4. `k` quantized coefficients, ascending support index, each binary16 or binary32 little-endian as declared.
5. CRC32 (`uint32`, 4 bytes) over descriptor followed by all payload bytes of this block, excluding the CRC itself.

Payload of raw64 block: `n` original binary64 little-endian bytes, then the same 4-byte frame CRC. Raw mode size `1+8n+4` bytes; raw mode preserves signed-zero bits.

**No per-block byte length is required** in this fixed-mode, fixed-width design: the decoder knows `n` from global length/tail, `k` from descriptor, support width from `(n,k)`, endpoints and coefficient widths from descriptor. Sequential decode only; a future random-access index must be charged independently. A tail with `n<3` is raw64. Reject `k>n−2`, out-of-range support ranks, invalid coefficients, nonfinite decoded sparse values, CRC errors, premature EOF, and trailing data.

### 5.3 Support rank and exact widths

For `m=n−2` valid interior positions, represent sorted, zero-based support `0≤j_1<...<j_k<m` by **colex combinadic rank**

`R = sum_{i=1}^k choose(j_i, i)` with `0 ≤ R < choose(m,k)`.

Use `w(n,k) = ceil(bit_length(choose(n−2,k)−1)/8)` bytes. For `k=0` choose=1, rank=0, and width=0. Decoder must reject `R≥choose(m,k)` and unrank uniquely to valid increasing support positions, then map each position to curvature index `j_i+1`. Mode bits carry k, so no extra k byte is needed.

| `k` | `rank bits`, N=128 | `rank bytes`, N=128 | `rank bits`, N=256 | `rank bytes`, N=256 | N=256 full sparse frame (f64 anchors + f16 coefficients + CRC) |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 | 21 bytes |
| 1 | 7 | 1 | 8 | 1 | 24 bytes |
| 2 | 13 | 2 | 15 | 2 | 27 bytes |
| 4 | 24 | 3 | 28 | 4 | 33 bytes |
| 8 | 41 | 6 | 49 | 7 | 44 bytes |
| 16 | 66 | 9 | 83 | 11 | 64 bytes |
| 32 | 100 | 13 | 136 | 17 | 102 bytes |

The last column includes **one descriptor byte + 16 endpoint bytes + rank bytes + 2k coefficient bytes + four CRC bytes**. With `binary32` endpoints, subtract eight bytes; with scaled binary16 add one exponent byte; with `binary32` coefficients replace `2k` by `4k`. Global 24-byte header is charged **once** per complete series. A raw N=256 block costs `2053` bytes, not 2048. These are serialization costs, **not measured compression gains**.

## 6. Baselines and their fair comparators

**Native external controls:** ZFP 1D fixed-accuracy, SZ3 1D ABS/REL as supported by the specific installed build, Blosc2 byte-/bit-shuffle + Zstd on binary64 and binary32, a lossless binary64 Zstd and Brotli, and a suitable lossless floating-point codec (ALP/Chimp/FPZIP as built and audited). Half-precision/quantized baselines are **lossy**, and each must be judged by decoded numerical errors and full frame cost. Native compressors receive the **full series**; do not force P10 blocks on them in the primary benchmark.

**Mandatory internal matched-block spectral controls:**

- **DST-I:** Two anchored endpoints + orthonormal discrete sine basis of `n−2` interior residual samples. This is the eigenbasis of the exact `A` we use; count endpoints, basis coefficients, coefficient locations or truncation selectors, quantizer scale, bytes and checksum. Do not give the DST coefficient model free support/metadata.
- **DCT-II:** Orthonormal transform of the original block (or an explicitly defined consistent detrended variant), with all DC/trend data, coefficient quantization and support/bitplane information charged. Apply Zstd to the **complete serialized output** of the DCT mode, or report the entropy stage separately, not a raw coefficient payload alone.
- **Ablations:** k=0 affine only, unquantized versus quantized curvature, raw-index versus combinadic supports, optional entropy coding and optional quantization-aware polish. All candidate modes use the same admission/scoring procedure and report matched achieved distortion.

**Version pin status (as of this draft):** The official ZFP v1.0.1 documentation describes `-a` as a fixed **absolute** accuracy setting (see `https://zfp.readthedocs.io/en/release1.0.1/zfpcmd.html`). SZ3 sources/release records describe 3.1.8 and later versions, but no exact user's executable build, commit, compiler flags or `--help` output has been obtained (`https://github.com/szcompressor/SZ3/releases`). The exact comparator pins/CLI flags and binary hashes are therefore **UNRESOLVED**, not invented. The actual installed builds, license and dimensions will be verified before M2 benchmarking.

## 7. Deliberate falsification fixtures and integrity

Use no new network acquisition and no reserved final holdouts. Deterministic **local synthetic** fixtures for M0/M1 may include: constant/all-zero; affine and piecewise affine; smooth sinusoids and chirps; rough stochastic/high-frequency noise; discontinuous steps and impulses; quantized decimal data; high DC offset with tiny deviations; near-zero-crossing blocks; nonperiodic trends; short tails; bad floating scales. Save generator parameters but do not transmit generator labels to the codec. A codec that succeeds only on favorable ramps must be reported as such.

Freeze block sizes, k ladder, tolerances, codec versions, benchmark generators and data origins **before** any new prospective evaluation. In a future approved study, hold out independent source groups, not adjacent windows of the same time series split across train/test. Development data used for design cannot be rebranded as a confirmatory test set.

## 8. Development stages and specific exit criteria

**P10-M0 — mathematical preflight (now testable; not compression):** Implement reference O(n) prefix reconstruction and a separate O(n²) Green oracle. Test at n=3,7,128,256 and arbitrary short tails. Validate nullspace/affine ramps, spikes, steps, sinusoids, rough series, large offsets, finite/invalid inputs and numerical error. Produce reproducible reference hashes to compare on Windows/Ubuntu. **No claim of an independent wire decoder**, no new x-data, no compression rate claims.

**P10-M1 — wire/parser and corruption safety:** Independently implement proposed v0.2 byte schema; test every legal descriptor, support combinadic rank/unrank at N=128, N=256 and tails, all quantization modes, CRC, truncated frames, reserved flags, incorrect support ranks, and raw64 signed-zero bit parity. Verify decoded `x̂` (not curvature output). Freeze wire version after protocol review; changes require a new version ID.

**P10-M2 — offline development pilot:** Fixed OMP, quantized anchors/coefficient choices, optional polish as separate ablation, global per-block error gates and complete-file admission. Add native and matched-block spectral controls; five achieved-distortion levels, full byte ledger. Development-only data; no new GET/holdout access.

**P10-M3 — independent timing and source audit:** Exact compiler/compiler-library/CLI version fingerprinting, full-series file roundtrip, peak memory, repeated valid encode/decode timings on sufficiently large authorized arrays, per-source statistical presentation. Never report tiny 99/256-sample scripts as production MB/s.

**P10-FREEZE — not yet authorized:** Formal sign-off on data provenance/licensing, missing data and timestamp scope, numerically valid global metrics, exact baseline builds, preprocessing, statistical method, wire format, dataset splits, error gates, fallback behavior, protocol digest and custody. Any future prospective GET must have explicit separate approval. The three previously considered UCI sources remain **not authorized for acquisition**.

## 9. Claim boundaries and reproducible deliverables

- P10 reports **raw numeric array** x→x̂; it is not lossless CSV compression.
- Every byte on disk in a portable archive is counted: global 24-byte header, per-block descriptors, anchors, supports, coefficients, exponent bytes, CRCs, raw fallbacks and any chosen outer entropy coding. Report separately the executable decoder's actual distribution bytes for single-use and amortized deployment.
- A source code distribution cost is not intrinsic to every common-compressor stream either. Compare both preinstalled-decoder and one-off distribution scenarios fairly; don't add a binary to only one codec unfairly.
- There is **no LRSC-theorem-specific gain claimed** from generic sparse-curvature, support combinadics, OMP, DST or DCT. Historical P5–P7 negative findings remain unchanged; P8/P9 stream repacking results are not proof of P10 success.
- All interim P10 outcomes are exploratory until protocol freeze and an approved genuinely out-of-sample evaluation. A negative result is not repaired by post-hoc comparator selection, changed distortion metric or privileged dataset selection.

## 10. Open blockers (do not label frozen)

1. Independent audit of wire v0.2 and a separate, fully specified support unranking implementation.
2. Exact rounding/scale **search policy**, OMP QR/tie-breaks and quantization-aware polish policy; if polish is enabled, it must have a matched off ablation.
3. Achieved-error numeric stability specification on extreme input magnitudes and zero-range signals; fixed eligibility and rejection logs.
4. Exact comparator installations, checksum-pinned binaries, native CLI flags/rounding modes and supported dimensions.
5. Original input data origin, lawful usage, any required timestamp/missingness representation and benchmark partition locks.
6. Windows/Ubuntu replay of P10-M0 reference vectors and, later, end-to-end independent decoder frames.
7. Formal preregistration, held-out evaluator custody, analysis plan and explicit authorization before any prospective data acquisition.

---

### Appendix — Immediate P10-M0 test status

A separate stdlib-only `p10_m0_math.py` proposes the scalar two-pass kernel; `test_p10_m0.py` exercises it against an **independently written** closed-form Green oracle on **45 toy instances** across lengths 3, 7, 17, 128 and 256, plus input-validation and global-budget tests. Local results are reported by the accompanying M0 evidence file. That preflight does not test any complete compression frame or strong native baseline. Windows/Ubuntu bitwise replay is **not** yet claimed.
