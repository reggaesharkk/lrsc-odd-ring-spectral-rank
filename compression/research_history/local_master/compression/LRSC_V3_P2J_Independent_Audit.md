# Independent LRSC V3-P2J Research and Engineering Audit

**Prepared:** 21 November 2026  
**Scope:** Public GitHub sources and archived P2H/P2G evidence available for this review. No local D: drive access was used. No repository or historical research artifact was modified. Neither reserved final holdout was evaluated.

## Executive determination

Proceed with P2J as an engineering implementation of the already selected two-candidate policy, with FP32/FP64 safe fallbacks and a separately implemented decoder. Treat it as a generic sparse-operator-output codec experiment. Current evidence establishes neither an LRSC-specific compression advantage nor an extension of the LRSC K11 result.

Resolve one contract item before coding: the P2H two-mode selector calls **P2C:index** (enc_p2c(y, 0)) alongside **P2B:dense_fp16_zlib**. P2B’s separate sparse-preimage mode appears in the exhaustive selector, not the two-mode selector. If P2I’s “sparse-preimage FP16 index encoding” means that P2B mode rather than P2C index mode, P2H did not measure the proposed pair. Freeze the exact source module, function, mode ID, decoder, and hash for candidate one.

A second pre-code issue is a numerical validator weakness in the P2H script: its relative-L2 helper can report zero error for tiny nonzero inputs when both squared norms underflow, and can return NaN for very large finite inputs. Its caller rejects only when error > tolerance, so NaN can pass that condition. The 142 recorded cases do not establish that this occurred in the reported run; add adversarial tests and replace the metric before relying on it for P2J.

## Evidence reviewed

### P2H and P2G records

The P2H archive contains audit_p2h.py (SHA-256 c92534900361d39ccb784944b1a3cbe7de62683fc422fad294dc1b84c3e0d7d8), RUN_P2H.ps1, a README, and a hash manifest. The script reconstructs 142 outputs from previously archived P2F snapshots, invokes frozen P2B/P2C code, validates candidate decodes, and checks the exhaustive winner stream byte-for-byte against the earlier P2F record. It chooses a passing candidate by complete blob length, with a stable label tie-break. P2H says blobs include headers/checksums and mode selection uses only y.

Recorded P2H totals:

| Policy | Bytes | Median per-window encode time | Maximum relative L2 | Selected modes |
| --- | ---: | ---: | ---: | --- |
| Dense FP16+zlib with FP32/FP64 raw fallback | 16,524 | 0.0426 ms | 0.0003669284 | 142 dense |
| Two-mode selector | 12,251 | 0.1184 ms | 0.0004901639 | 117 P2C index; 25 dense FP16+zlib |
| Exhaustive candidate selector | 12,169 | 1.13995 ms | 0.0004901639 | 103 P2C index; 7 P2C runs; 7 P2B sparse-preimage; 19 dense FP16+zlib; 6 dense FP16+zstd |

The two-mode result is **82 bytes (0.67%) larger** than exhaustive on this replay, while its median timing ratio is about **9.63:1** in favor of two-mode. These timings used three repeats per case on one recorded machine/software state; they include candidate generation and validation, exclude I/O and energy, and were not independently benchmarked. P2H labels the run exploratory, says it establishes no LRSC-specific advantage, and records zero final windows evaluated.

P2G reports independent decoding and corruption checks on the same 142 windows, with zero final windows evaluated. These records support replay of the historical streams; they do not test a new standalone P2J encoder.

The P2H script imports P2B/P2C through the prior P2F loader. The exact P2C index payload implementation was not included in the P2H archive, and I did not find it in the public GitHub files inspected. I therefore do not claim to have audited P2C’s byte layout, FP16 conversion, or checksum implementation.

- [P2H selector study archive](https://chatgpt.com/library?file_id=libfile_7ace0085bde88191bfd1ba68b02eb2d2&account_id=personal)
- [P2H execution record](https://chatgpt.com/library?file_id=libfile_c544890ab1dc819194c8f8b19029b433&account_id=personal)
- [P2G independent audit summary](https://chatgpt.com/library?file_id=libfile_8c003f8483208191819a1ae3c4d7ea38&account_id=personal)

### Public GitHub sources

I inspected the default-branch README and finite certificate documentation in [lrsc-odd-ring-spectral-rank](https://github.com/reggaesharkk/lrsc-odd-ring-spectral-rank), and the README, strict receipt tests, and independent cross-platform bundle verifier in [SharkByte](https://github.com/reggaesharkk/SharkByte).

The LRSC README states a structural theorem for the specified single-step operator on odd cyclic lattices: the conjugate-balanced channel-family rank equals the number of active reflection orbits under its stated mask conditions. It explicitly says this does not imply a universal fixed-unit compression number. The separate K0.001 certificate is for the fixed benchmark M=99, k_idx=49, theta=0.08, A=0.5 and a stated residual threshold. That is a finite channel-subset certificate, not a codec size result.

Useful SharkByte engineering patterns are strict canonical receipt validation; rejecting duplicate JSON keys, reordered or duplicated coordinates, and forged wrapper fields; independent replay; source and artifact hash checks; and distinguishing a verified digest from authenticated execution provenance. Those patterns transfer to P2J’s decoder, manifests, and hostile-stream tests. They are not a compression algorithm.

No P2J standalone encoder was found in the public files inspected. The LRSC theorem/certificate repository and SharkByte verification examples do not supply the P2H P2C index codec. This is a bounded statement about inspected public sources, not a claim about private or local files.

## Established methods and comparison

| Method | Established idea | Relation to P2J |
| --- | --- | --- |
| COO/CSR/CSC and compressed sparse storage | Store support plus values; sorted index gaps can be delta-coded and byte-packed. Some formats also exploit repeated values. | Closest structural analogue to an index-coded sparse mode. It makes index overhead and value redundancy explicit; sparsity alone does not guarantee a smaller stream. |
| Graph Fourier / graph-signal coding | Laplacian eigenvectors provide a graph-frequency basis; smooth or bandlimited signals may concentrate energy in fewer coefficients. Sampling and quantization can be jointly designed for a declared reconstruction task. | A possible external comparator only if the target has demonstrable graph-spectral concentration and the graph/basis side information is charged. It differs from encoding sparse support. |
| EZW/SPIHT and JPEG 2000 coding | Hierarchical significance and bit-plane coding exploit clustered significance across transform scales, then entropy-code the stream. JPEG 2000 specifies complete coding/decoding syntax. | Relevant to P2C’s spatial-clustering explanation and possible future run/significance coding, but not a drop-in baseline for a 99-sample vector. Transform and all side information must be charged. |
| zlib/DEFLATE | General LZ77 and Huffman byte coding; not a floating-point or graph-aware model. Small streams may expand, and the standard explicitly disclaims matching specialized methods on specialized data. | A fair simple baseline, not evidence of scientific-data competitiveness. Measure its full output, not an assumed ratio. |
| ZFP and SZ3 | Scientific floating-point compressors use block transforms or prediction, controlled lossy quantization, and an entropy/bitstream stage; they expose rate/error tradeoffs. | Useful later baselines at the same reconstruction requirement. The current two-mode result does not compare against them. |

These approaches show why the current gain is plausible but not unique: support sparsity and clustering are generic coding opportunities. A Laplacian image may have a useful nullspace or spectral structure, but that alone does not prove a shorter bitstream. For an ordinary symmetric graph Laplacian L, L1=0; the preimage is non-unique up to componentwise constants, and near-zero eigenvalues can make inversion ill-conditioned. If P2C reconstructs through a preimage, specify its gauge/canonicalization, operator constants, arithmetic order, and output error. This statement is conditional on that operator model, not a claim about uninspected P2C internals.

A simple break-even check motivates actual-byte selection. At N=99, a **hypothetical** sparse format with one-byte indices and two-byte FP16 values costs about 3K bytes before headers, versus 198 bytes for dense raw FP16; the raw payload break-even is K≤66. Two-byte indices would lower it to K≤49. These are arithmetic examples, **not** measured P2C/P2B payload sizes. Delta coding, run coding, zlib, checksums, and headers change the real threshold.

## Audit findings

1. **Selector policy measured, codec identity not fully frozen in accessible evidence.** P2H’s actual two-mode code is P2C index plus P2B dense FP16+zlib. Its exhaustive menu also contains P2B sparse-preimage and P2C runs. Resolve which exact sparse mode P2I means and pin its source/hash before porting.

2. **Relative-L2 calculation is not robust over the full binary64 range.** P2H computes norm(x-d) / norm(x). For tiny values, squares may underflow so both norms become zero; the helper then treats zero residual norm as exact equality even when x differs from d. For very large finite values, norms can overflow to infinity and produce NaN. Since NaN > 0.001 is false, candidate acceptance can fail open. Use a scaled norm (or a carefully tested hypot accumulation), explicitly reject non-finite errors, and handle an all-zero source by exact zero comparison.

3. **Index-mode break-even is support- and framing-dependent.** The policy should select on complete serialized bytes after constructing valid blobs, as P2H does. A fixed density threshold or payload-only comparison is not enough. The current P2H archive does not expose the exact P2C/P2B inner encodings.

4. **FP16 behavior needs a normative contract.** Specify IEEE binary16 conversion, rounding (including halfway ties), overflow and subnormal behavior, byte order, and handling of NaN/infinity/signed zero. Require finite decoded values for lossy candidates. Make the zero-vector rule explicit. If non-finite input is allowed, use a bit-preserving raw64 path or reject it; do not route it through relative error.

5. **“Minimum” is only among the eligible menu.** The two-mode selector does not include dense raw FP16. Because DEFLATE can expand short inputs, test dense raw FP16 as a comparator. Keep it out of the locked selector unless a design change is prospectively approved and evidence is rerun. P2H’s exhaustive selector is also only the candidate menu it enumerates, not a proof of globally minimal encoding.

6. **Decoder reproducibility and resource limits are not demonstrated by encoder timing.** A standalone decoder must validate magic/version, lengths, index ordering and bounds, decompressed output length, CRC/checksum, and trailing bytes before allocation/use. Set maximum N and maximum decompressed size to avoid malformed or oversized streams. If the sparse decoder applies an operator, define deterministic arithmetic or set cross-platform output tolerances.

7. **Byte accounting and timing claims are easy to overstate.** Include every header, checksum, mode tag, length field, and operator/version reference. If a P2J wrapper is added around existing self-identifying blobs, count the wrapper too. Report full-file bytes and separate encode/decode time; retain P2H timing as a three-repeat exploratory measurement, not a platform-independent speedup claim.

8. **Codec evidence is separate from the K11 theorem.** K11 is the stated finite channel-subset result for its fixed LRSC instance. P2H says its mechanism is generic sparse Laplacian coding; neither theorem nor certificate establishes general-purpose compression, losslessness, or LRSC-specific rate advantage.

## Concrete P2J v1 implementation specification

### Contract lock before implementation

Create a versioned spec record that pins:

- Exact candidate-one identity: P2C index or P2B sparse-preimage, source function/mode ID, source SHA-256, and independent decoder SHA-256.
- Exact operator/preimage reconstruction definition, if candidate one reconstructs through a preimage: dimensions, coefficients, boundary convention, support semantics, canonical gauge, arithmetic order/precision, and required side information.
- Input contract: finite FP64 vector of length 99 for the initial version; tolerance relative_L2 ≤ 1e-3. Generalize N only in a later format version.
- Binary16 conversion and serialization rules; raw32/raw64 byte order and exactness contract.
- Stream schema/version, mode dispatch, lengths, checksums, and maximum accepted sizes.

The locked encoder must be independent of source label, dataset identity, original measurement, and hidden preimage. It may use only the output vector and public, versioned codec constants.

### Encoder behavior

1. Produce candidate A using the exact frozen sparse-index codec and candidate B using dense FP16 followed by zlib. Each candidate must be a complete self-identifying stream.
2. Decode each candidate through the independent reference decoder. Reject any candidate with wrong shape, non-finite output, malformed decode, or stable relative-L2 error above 1e-3.
3. Among passing A and B, choose the smallest complete stream; break equal-size ties by a fixed numeric mode ID. Do not use case labels or data-source metadata.
4. If neither lossy mode passes, try dense raw FP32 and validate it the same way. If it fails, use raw FP64 and verify exact round-trip bit patterns for the declared supported input domain.
5. If any error metric is non-finite or cannot be computed reliably, treat the candidate as invalid. If raw64 cannot serialize the declared input, fail closed with a clear input error.

~~~text
passing = []
for candidate in [sparse_index, dense_fp16_zlib]:
    if candidate exists and independent_decode(candidate) is structurally valid:
        e = stable_relative_L2(y, decoded(candidate))
        if finite(e) and e <= 1e-3:
            passing.append(candidate)
if passing:
    return argmin(passing, (complete_byte_length, numeric_mode_id))
if raw_fp32 passes the same error check:
    return raw_fp32
return exact_raw_fp64(y)
~~~

### Decoder and evidence outputs

The decoder must be standalone and import no encoder code. It must validate stream structure before allocation, reject unknown versions/modes and trailing bytes, enforce output-size bounds, check the complete checksum, and return the reconstructed vector. The lossy error bound is encoder-validated against the source and cannot be independently certified by a decoder that receives only the stream; report it as an encoder-side check.

For every case, write a machine-readable record with input hash, stream hash, selected mode, complete bytes, decode status, stable relative-L2 error, encode time, decode time, and runtime/library versions. Preserve source hashes and raw stdout; do not overwrite earlier P2B/C/P2F/G/H evidence.

## Independent test matrix

| Area | Cases | Required result |
| --- | --- | --- |
| Golden streams | One fixture per mode, including both P2H candidates and raw fallbacks | Independent decoder reproduces expected vector; lengths and checksums match pinned spec. |
| Selector policy | Smaller sparse stream, smaller dense stream, equal-size tie, invalid sparse candidate, both lossy failures | Correct byte-minimal eligible choice, deterministic tie-break, correct fallback. |
| Support structure | Zero, one nonzero, isolated indices, adjacent runs, wraparound cluster, alternating support, clustered/random supports, near-dense support | Correct support reconstruction; mode choice based on complete bytes. |
| Shape/index boundaries | N=1 and 99; any future variable-N version at 255/256/257; K=0, 1, boundary, and N | No truncation, duplicate/out-of-order index, or out-of-range acceptance. |
| Numeric boundaries | FP16 max finite and overflow, halfway rounding, smallest normal/subnormal, underflow to signed zero, large/small FP64, ±0, NaN, ±infinity | Defined behavior; invalid lossy candidates rejected; fallback or input refusal follows spec. |
| Error metric | All-zero target; tiny nonzero target with zero reconstruction; subnormal values; huge finite values; values just below/at/above 1e-3 | Stable finite ratio; exact zero rule; no NaN/underflow false pass; threshold decision matches reference. |
| Stream corruption | Truncation, bit flips, bad CRC, wrong lengths, malformed zlib, duplicate/unsorted/out-of-range indices, unknown mode/version, trailing bytes, inflated-size bomb | Decoder rejects cleanly before unbounded allocation. |
| Cross-platform | Frozen golden streams on Windows and Ubuntu; repeated encode on pinned runtime; separately tested decoder implementation | Same decoded semantics and size contract; byte equality required only where compressor/runtime is pinned. |
| Baselines | Raw FP64, zlib FP64, raw/zlib FP32, raw FP16, dense FP16+zlib, sparse index variants, zstd; later ZFP/SZ3 | Same windows, same error test, full stream overhead, decoder validation, separate encode/decode timings. |
| Scope control | Re-run only already explored P2H development windows and frozen fixtures during P2J engineering | Explicitly confirm zero reserved final-holdout reads/evaluations; do not use this replay as fresh validation. |

## Recommended gates and claim boundary

- **Gate A — exact mode identity:** resolve P2C index versus P2B sparse-preimage, pin sources, and document complete sparse decoder semantics.
- **Gate B — implementation:** standalone encoder and independent decoder pass the matrix, especially stable error metrics and malformed-stream cases.
- **Gate C — exploratory replay:** reproduce the existing 142-window P2H development record under pinned software, report full bytes and timing distribution, and retain the 82-byte historical two-mode/exhaustive difference as context.
- **Gate D — prospective evaluation:** freeze hashes, decoder, tolerance, mode set, and analysis before any separate final-holdout evaluation. This audit did not perform Gate D.

Permitted current claim: “A two-mode candidate selector has been replayed on 142 previously explored derived operator outputs; the recorded selector traded 82 bytes of total size for a roughly 9.63-fold median timing ratio versus that exhaustive menu on one machine, with no final holdout evaluated.”

Do not claim a general compression theorem, a lossless codec, an LRSC-specific compression gain, broad competitiveness, or an extension of K11 from these results.

## Research references

- A. Said and W. A. Pearlman, “A New, Fast, and Efficient Image Codec Based on Set Partitioning in Hierarchical Trees (SPIHT),” IEEE TCSVT, 1996. [IEEE Xplore](https://ieeexplore.ieee.org/abstract/document/499834) · [author-hosted paper](https://sites.ecse.rpi.edu/~pearlman/papers/csvt96_sp.pdf)
- ITU-T T.800 (V4), JPEG 2000 core coding system, 2024. [ITU recommendation record](https://www.itu.int/ITU-T/recommendations/rec.aspx?rec=15939)
- X. Zhu and M. Rabbat, “Approximating Signals Supported on Graphs.” [Paper PDF](https://citeseerx.ist.psu.edu/document?doi=3f191c8d56d3e5d75a5abbe3bcef61ed50f595e3&repid=rep1&type=pdf)
- P. Li et al., “Graph Signal Compression by Joint Quantization and Sampling,” IEEE TSP 70 (2022). [IEEE record](https://ieeexplore.ieee.org/document/9414657/) · [author-hosted manuscript](https://www.weizmann.ac.il/math/yonina/sites/math.yonina/files/Graph_Signal_Compression_by_Joint_Quantization_and_Sampling.pdf)
- S. Ruiter et al., “Value-Compressed Sparse Column (VCSC): Sparse Matrix Storage for Redundant Data,” arXiv:2309.04355. [arXiv](https://arxiv.org/abs/2309.04355)
- P. Deutsch, “DEFLATE Compressed Data Format Specification,” RFC 1951 (1996), and zlib wrapper RFC 1950. [RFC 1951](https://www.rfc-editor.org/rfc/rfc1951.html) · [RFC 1950](https://www.rfc-editor.org/rfc/rfc1950.html)
- P. Lindstrom, “Fixed-Rate Compressed Floating-Point Arrays,” IEEE TVCG 20(12), 2014; current zfp architecture overview. [DOI](https://doi.org/10.1109/TVCG.2014.2346458) · [zfp documentation](https://zfp.readthedocs.io/en/latest/introduction.html)
- X. Liang et al., “SZ3: A Modular Framework for Composing Prediction-Based Error-Bounded Lossy Compressors,” IEEE T-Big Data 9(2), 2023. [DOI](https://doi.org/10.1109/TBDATA.2022.3201176) · [arXiv](https://arxiv.org/abs/2111.02925)

## Inspected project references

- [LRSC theorem and scope README](https://github.com/reggaesharkk/lrsc-odd-ring-spectral-rank/blob/main/README.md)
- [Finite K0.001 certificate](https://github.com/reggaesharkk/lrsc-odd-ring-spectral-rank/blob/main/finite-benchmark/k001-certificate/CERTIFICATE.md)
- [SharkByte README](https://github.com/reggaesharkk/SharkByte/blob/main/README.md)
- [SharkByte strict-receipt adversarial tests](https://github.com/reggaesharkk/SharkByte/blob/main/tests/test_strict_hadamard_receipt.py)
- [SharkByte independent cross-platform bundle verifier](https://github.com/reggaesharkk/SharkByte/blob/main/tools/high_support/verify_gce_cross_platform_audit.py)
- [P2H source and script hashes](https://chatgpt.com/library?file_id=libfile_7ace0085bde88191bfd1ba68b02eb2d2&account_id=personal)

