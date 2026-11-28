# LRSC Operator-Output V3 — P2J Engineering Replay

**Not a certified compressor, not an LRSC K11 theorem implementation, and not final-holdout evidence.**

P2J applies the **exact P2H two-mode policy** to existing 142 archived P2F-derived operator outputs:

1. Frozen `p2c_benchmark.encode(y, 0)` — `P2C:index` (`L3C1`, v1, mode 0).
2. Frozen P2B dense FP16+zlib — `P2B:dense_fp16_zlib` (`P2B1`, v1, dense precision2 compression1).
3. If neither validated lossy candidate passes `stable_relative_l2 <= 0.001`, use dense FP32 raw (P2B1 mode0 precision4 compression0), otherwise exact dense FP64 raw (P2B1 mode0 precision8 compression0).

Every candidate is decoded through `p2j_decoder.py`, which imports no historical encoder/decoder code. Full binary lengths decide the winner, and ties choose P2B dense ahead of P2C index (the original P2H alphabetical tie behavior). There is no extra wrapper byte; the format magic identifies the decoder. All four permitted representations use complete stored headers and CRC32.

Input = exactly 99 finite FP64 samples of **operator output y**. The encoder receives no family label, original measurements, original source x, known preimage or seed. P2J applies to derived operator outputs, not original measured data. No claim of LRSC-specific gain.

## Safety and reproducibility

- `p2j_metric.py` computes scaled Euclidean relative L2, preventing false zero error from underflow and rejecting non-finite results (fail closed).
- `p2j_decoder.py` enforces byte-size bounds, magic/version, exact payload length, checksum, ordered bounded indices, zlib completion, absence of trailing zlib data and finite decoded values.
- All original source files from P2B and P2C are SHA-256 checked against their **original result summaries** before they can be imported. P2F/P2H and P2I files are verified before new results are written.
- 142 previously-explored output windows must match P2H's two-mode selection label and *full serialized size* for each case. Both original and standalone decoders must agree on the result.
- No final holdout data is created or read. The P2H dataset is **already explored**; this is a replay, not prospective evaluation. Prior logs are never overwritten.

## Windows deployment

Download/extract the `LRSC_V3_P2J_Engineering.zip` archive into:

`D:\2111\future_work\lrsc_operator_output_v3\standalone_p2j`

Then run using the existing Python venv (numpy and zstandard installed):

`powershell.exe -NoProfile -ExecutionPolicy Bypass -File D:\2111\future_work\lrsc_operator_output_v3\standalone_p2j\RUN_P2J.ps1 -Root D:\2111`

New output folder (must not already exist):

`D:\2111\results\lrsc_operator_output_v3\p2j_engineering`

If tests fail, or source hashes or historical results differ, STOP. Do not edit frozen P2B/P2C sources to make this pass. The P2J decoder is a newly independent implementation; on your machine its exact compatibility with your frozen P2C original remains to be verified.
