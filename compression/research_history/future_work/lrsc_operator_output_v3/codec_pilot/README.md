# LRSC Operator Output — V3-P1 historical actual-bitstream pilot

This is an *exploratory* codec comparison on the same 96 Phase II v2 historical development windows, of which only 12 had nonzero LRSC operator outputs. It is **not** a new prospective evaluation, proof of LRSC-specific compression superiority, or eligible final-test result.

## Methods

Each encoded stream uses a 9-byte header and 4-byte CRC32, and includes its mode, precision and element count. A separate `v3p1_decoder.py` reconstructs the output and does not import the encoder. The benchmark tests: a zero-value format; indexed sparse operator-output samples; indexed sparse, source-blind inverse-Laplacian preimage samples; raw FP16/FP32; Zstandard FP16/FP32; and zlib FP16/FP32. Only decodings with relative L2 error <= 0.001 qualify. Each selected winner is saved as a binary `.lro` file, and individually checked by checksum, decoder and SHA-256.

The baseline excludes the sparse-preimage mode but includes all other modes, so only additional savings from that mode are attributed to the preimage representation. The 12 nonzero operator outputs are reported separately from the 84 zero outputs. This representation is based on a standard ring Laplacian; it is not exclusive to LRSC.

Requires Python 3.12+, NumPy and `zstandard`, already installed in the user's `D:\2111\project\.venv` in earlier experiments. No GitHub, network, final-test data or generator seeds are required by the encoder.

Run:

```powershell
& "D:\2111\project\.venv\Scripts\python.exe" `
    "D:\2111\future_work\lrsc_operator_output_v3\codec_pilot\run_v3p1.py" `
    --root "D:\2111" `
    --out "D:\2111\results\lrsc_operator_output_v3\p1"
```

The script refuses to overwrite an existing output directory. Run the verification/install command from the accompanying ChatGPT message first.
