# LRSC Codec Lab — instructions for Antigravity / Gemini coding agents

## Non-negotiable provenance and scope

- This is **experimental codec research**. Do not edit, replace, or silently supersede the frozen LRSC v1.2 theorem, the v1.2.x supplements, or the finite certificates. Only edit the new additive `experiments/lrsc_codec/` tree unless a reviewer explicitly approves broader changes.
- Reference GitHub: `reggaesharkk/lrsc-odd-ring-spectral-rank`, audited `main` commit `39db6e6bebcd364462605048f71933da4f8681a5` (2026-11-21 context pass).
- The `K_0.001=11` result is a minimum *unit-weight subset cardinality* for one specified `M=99, theta=0.08, A=0.5` operator/target. It is not bits, file size, an arbitrary-signal codec theorem, or the `11/99` representation in The-Reggae-Shark-Protocol.
- This v0 codec implements a conventional real-valued DFT with float32 coefficients. Do **not** label it an original LRSC compressor, lossless Fourier codec, or certified 11/99 compression.

## Workflow

1. Record the exact source commit, input signal construction, requested tolerance, actual reconstructed error, full byte length, and baseline methods.
2. Run `python -m unittest discover -s experiments/lrsc_codec -p 'test_*.py' -v` from the extracted project root.
3. Run `python -m experiments.lrsc_codec.benchmark` with new seeded, held-out data before reporting performance. Report outcomes where simple float32/zlib wins as prominently as outcomes where Fourier wins.
4. When introducing an LRSC-specific dictionary codec, write down its new encoder/decoder contract (including dictionary, coefficients, selection indices, mask, quantization, side information, and precise bitstream size) first. Test the independent decoder and any proof assumptions separately.
5. Do not inherit formal certification or security claims from SharkByte or IntentSeal without a separate mathematical and implementation argument.
6. Do not execute billable Google Compute Engine jobs or send private scientific material to external AI providers without approval. Keep credentials, local paths, and unsanitized reports out of public commits.

## Immediate engineering priorities

- Compare conventional Fourier + float32 fallback against a genuinely LRSC-derived dictionary on *held-out* structured numerical signals.
- Separate data that can be regenerated from a few carrier parameters from data that genuinely requires compression.
- Add independent decoder and numerical reproducibility checks across Python versions and CPU architectures; later assess interval-validated bounds where feasible.
- Do not claim universal or world-leading compression without fair independent benchmarks against established codecs.
