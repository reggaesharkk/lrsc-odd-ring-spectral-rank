# P10-M3b real development-series benchmark

## Scope and execution

Executed the primary τ=0.001 experiment on ten exact historical development prefixes (14,058 binary64 values, 112,464 raw bytes) using the archived P2F coordinates. This is coordinate reuse on dependent development data, not an independent evaluation. No holdout, new dataset, UCI source, or GitHub repository was accessed or modified. M3a was not rerun.

The run contains 400 classical, spectral, affine, piecewise, dense-shuffle, lossless, selector and 80 native full-series codec cases. All 480 case rows passed the requested quality gates and serialized-byte accounting, with 480 serialized streams independently SHA-256 checked against their saved files. Native streams were decoded from saved frames; wrapper CRC and payload integrity were verified in the native run record.

Classical comparisons used frozen M2a/M2b1 encoders and decoders, Windows SciPy 1.18.1 transforms and Blosc2 4.3.3 through a D:-local WSL worker. Native ZFP, SZ3 and FPZIP full-series binaries were reused from the pinned M2b2 build. The piecewise-linear representation and selector membership were written in the predeclaration before outcome interpretation. Methods share threshold gates but are not matched at exact equal distortion; this is not a BD-rate claim.

## Aggregate winners at the tested threshold

- Joint relative-L2 plus range-normalized maximum-error gate: among direct methods and native codecs, **sz3_rel** had the smallest aggregate serialized size (16,757 bytes over ten series). Among the four per-series selector streams, **selector_C, selector_D** was smallest (15,883 bytes).
- Relative-L2-only gate: direct-method aggregate winner **dense_shuffle_zstd** (15,457 bytes); selector aggregate winner **selector_D** (14,379 bytes).
- The complete method rankings and per-series bytes are in `P10_M3B_SUMMARY.json`; every metric and stream path is in `P10_M3B_CASES.csv`.

## Sparse-curvature matched ablation

At the joint gate, selector A→B (affine/constant/DST controls versus the same set plus sparse curvature) saved a net **0 bytes**, with 0 wins, 10 ties and 0 losses across ten series. Selector C→D (adding piecewise-linear, DCT, shuffled and lossless controls before adding curvature) saved **0 bytes**, with 0 wins, 10 ties and 0 losses.
At the relative-L2-only gate, A→B saved 170 bytes (1 win / 9 ties / 0 losses); C→D saved 50 bytes (1 win / 9 ties / 0 losses). Both savings occurred on the single adjusted-CO2 series.

The added sparse-curvature candidates show zero marginal savings under the primary joint criterion. Under the secondary relative-L2-only criterion, the adjusted CO2 series is the sole non-tie: adding curvature saves 170 bytes against A and 50 bytes against C. The C→D reduction is 50 of C's 14,429 bytes (0.35%) across all ten series, with one win and nine ties. Thus selector D is slightly smaller than C only for this secondary criterion; the measured gain is narrow and small. This development-only result does not establish a general negative result, but it does not support a useful general niche or continued hybrid development on these inputs.

## Native full-series baselines

ZFP fixed-accuracy, SZ3 ABS, SZ3 REL and FPZIP lossless were run on each complete series without 256-value blocking. Every saved native frame was independently decoded and checked. The 44-byte common frame is included in `bytes`; native payload and frame sizes are separate columns. Per-series best native codec and errors are listed in the summary and cases CSV.

## Regimes, runtime, and limitations

The 58 pre-outcome blocks retain natural short tails and report sample-weighted exact/near-zero, scalar, affine and sparse-curvature eligibility by source and column. Eligibility is descriptive and does not imply a compressible signal family. Classical Windows timing includes Windows-to-WSL RPC for Blosc2; in-codec time is recorded separately. Small test sequences do not support throughput claims. Dependency/build provenance and decoder distribution caveats are in `P10_M3B_ENVIRONMENT.json`.

The optional τ=0.01 and τ=0.0001 sensitivities were not run: the primary joint-criterion ablation had zero savings, and the secondary-criterion improvement was limited to one series and 50 bytes against the broad selector. This was judged too small to justify extending the hybrid search. No M2a/M2b1/M2b2 synthetic experiments or M3a replay were repeated.

## Decision and next experiment

Stop building the current sparse-curvature hybrid from this evidence. The best aggregate baselines and selector totals are recorded above; the narrow 50-byte secondary-criterion gain is too small and localized to justify a hybrid follow-up, and does not support an LRSC-specific novelty, world-class performance, or generalization claim. Preserve the negative joint-criterion result and the small secondary win. The next research experiment should be a separate, explicitly authorized and protocol-frozen evaluation on an independently sourced dataset whose license and holdout status are verified before acquisition. No dataset should be fetched automatically. If that independent study is not authorized, no codec-development follow-up is warranted from this result.

## Evidence and reproducibility

Run scripts are included in this workspace. `RUN_M3B.ps1` refuses to overwrite an existing final deliverable set; individual phase commands and their original inputs/results are retained. The SHA-256 evidence manifest covers persistent files, streams, source snapshots, scripts and reports while excluding virtual environments, pip caches, temporary directories, and Python bytecode caches. The manifest excludes itself because a file cannot contain its own final hash.
