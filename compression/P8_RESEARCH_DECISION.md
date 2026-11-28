# P8 decision: keep the generic-combinadic branch; no LRSC-specific claim

**Population:** Archived 142 previously explored public-measurement-derived `y` operator-output windows; 117 selected P2C index streams and 25 selected conventional dense FP16+zlib streams.

## What was tested

The P2M winner mode selection was not rerun or optimized, and original `y` observations were not accessed. Previously encoded P2C-index streams are interpreted as a sequence of 99-vector sparse preimage support indices and exactly stored FP16 coefficients. P8 builds a new self-contained P7 generic combinatorial support frame with the same coefficients. The original P2C decoder and the independently written P7 decoder produce **bitwise-identical binary64 words** in all 117 streams, including signed zero bits. The original P2B frames are copied completely unchanged.

This is an exact compressed *representation* migration of the historical lossy reconstructions—not raw lossless measurement compression. The pre-existing P2J relative-L2 results against the original target y are inherited without further measurement access.

## Descriptive result

- Frozen P2M, 142 windows: **12,251 bytes**.
- New P8, 142 windows: **11,125 bytes**.
- Saved: **1,126 bytes, 9.1911%** of the frozen P2M stream size.
- Frozen dense-only comparison: **16,524 bytes** (P2H report). Relative to this older comparator P8 totals **32.67% fewer bytes**.
- 79 cases smaller, 63 equal, zero bigger. Only 117 P2C winners were eligible for conversion; the dense winners stay unchanged.

All per-frame headers, CRC, mode flags, coefficient values and support ranks are counted. Decoder source/package distribution is not charged; thus this is not a full-file standalone product cost comparison. Data were already explored, and the experiment has no new measurements or prospective design validity.

**Status:** Exploratory engineering improvement in generic support coding. It does NOT establish any uniquely LRSC-specific compression advantage, commercial novelty, or superiority to Brotli, zstd, modern numerical codecs or general lossless compression. Freeze this result as P8 evidence for future development, but do not optimize on protected final holdouts or download prospective sources.
