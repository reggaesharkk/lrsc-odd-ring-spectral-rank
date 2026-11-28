# LRSC V3 P8 — Archived real-derived stream rewrapper (development only)

This is a **new generic codec representation** applied to an archived *already encoded* stream collection. It replaces the `P2C:index` support-index list with the `P7:generic_enumerative` combinadic rank of the *same sorted support positions*. It preserves every binary16 coefficient exactly, repackages the 117 sparse frames, and copies the remaining 25 original dense FP16+zlib frames unchanged.

- Original archived 142 compressed streams: **12,251 bytes**.
- Repacked 142 streams: **11,125 bytes**, 1,126 B = **9.1911%** fewer bytes.
- Sparse rewrapped streams: **117**, exact decoded *binary64 bits* including signed-zero bits verified against the old independent P2C decoder.
- Dense frames copied byte-for-byte: **25**.
- Repacked streams with fewer bytes: **79**; equal: **63**; larger: **0**.
- Original 142-window dense-only comparator: **16,524 bytes** (already explored archive).

**Important boundaries**: This does NOT compress the original measurement CSVs; only 99-point operator-output vectors that were previously explored. It does NOT re-encode any underlying original `y` vectors; the new representation preserves the previously lossy decoded outputs and therefore inherits (rather than independently recomputes) the historical original-target error records. It is NOT lossless source-data compression, NOT uniquely LRSC-specific, NOT proof of a new general compression theorem, NOT a blind test, and NOT a comparison against modern zstd/brotli/file compressors. New decoder implementation dependencies are not charged as per-stream bytes. The comparison only updates prior winner streams; it does not revisit potential new winners among the 25 frozen dense-mode cases. No new or reserved holdout is accessed.

## Provenance and safety

The package embeds exact SHA256-pinned copies of `P2L_SOURCE_AND_VECTOR_SNAPSHOT.zip` and `LRSC_V3_P7_Generic_vs_LRSC_Support_Development.zip`. Runtime verifies the outer ZIP pins and **every archived inner member hash** before decoding. It then reads the old P2C decoder and P7 generic encoder/independent decoder from their original archives in a temporary local directory, never modifying historical code or the user's frozen streams.

Execution is offline, no downloader or network import. It writes **only a new output folder** with new 142 stream `.bin` files, `P8_CASES.csv`, `P8_SUMMARY.json` and a SHA256 manifest. Abort rather than overwrite an existing output.

## Windows

After verifying download ZIP SHA256, extract once under `D:\2111\future_work\lrsc_operator_output_v3\p8_archived_repacker` then run `powershell -NoProfile -ExecutionPolicy Bypass -File ...\RUN_P8_WINDOWS.ps1`.

## Ubuntu

After Windows extracts, run `bash /mnt/d/2111/future_work/lrsc_operator_output_v3/p8_archived_repacker/RUN_P8_UBUNTU.sh /mnt/d/2111`. Results live under `~/lrsc_p2ac_verify/p8_linux_archive_repack` separate from Windows evidence.

Requires Python 3.12+ and NumPy. No untrusted network or original measurements. If code or archive SHA256 changes, fail closed. Windows and Ubuntu result CSVs, deterministic JSON and all repacked streams should hash identically if source compatibility holds.
