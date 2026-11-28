# P7 preliminary scientific decision: close this fixed-mask predictor

**Classification:** exploratory development observation, not preregistration or a blind result.

The fixed LRSC threshold mask `M=99, A=0.5, theta=0.08, k=49` marks **81 positions**, 81.82% of the ring. It captures 454/549 (82.70%) nonzero recovered positions in the generated `lrsc_sparse` family and 443/549 (80.69%) in `generic_sparse`—roughly the 81.82% expected solely from mask size. A seven-position rotation preserves exactly 81 positions, capturing 464/549 (84.52%) and 442/549 (80.51%), respectively. This is a descriptive statistic of two *designed* families with 32 cases each, not a statistical generalization.

Conditional split combinatorial coding charges the in-mask count and both ranks. Generic combinatorial support ranking is fully reversible, independent of LRSC parameters, and is **63 bytes smaller in total** than the fixed LRSC predictor across the 64 sparse inputs. Thus this exact P7 mask-conditioned representation is not worth promoting.

The generic coding result is promising as engineering, but note: it improves the support metadata of the older P2C index format; it does not beat zstd, modern compressors, general whole-file compression, the frozen P2M total, or a blind evaluation. P2C stored FP16 values and a fixed 12-byte framing. P7 faithfully charges its frame, CRC, index rank and coefficient bytes, with P7 decoding independent of its encoder. The fixed shared source dependency is not included as a standalone distribution cost.

**Next research decision:** Preserve P7 as a clear negative LRSC-specific predictor test, keep the generic combinatorial support codec as a separate experimental branch, and compare it against the fully accounted frozen P2M two-mode baseline on previously explored public-data *development* streams. Count all mode IDs and check numerical error; do not touch final holdouts. The current LRSC theorem supplies a finite scoped spectral statement, not a 99-point universal compression guarantee.
