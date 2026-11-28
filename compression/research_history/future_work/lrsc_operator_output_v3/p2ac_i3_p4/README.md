# P2AC-I3-P4: archived scientific attribution audit

- Run the source-level scientific audit of 142 previously explored derived-output windows and 95 artificial P2Y windows. This is **not** a new compression algorithm, a new blind test, or an LRSC-off ablation.
- Does not import the source encoder, run codecs, access any source/holdout dataset or contact a network endpoint. Pure Python standard library.
- Inputs are included, SHA-256 pinned, and source archive provenance is recorded in `RESEARCH_ORIGIN.json`.
- For Windows: use `RUN_I3_P4_WINDOWS.ps1` after extraction. For Ubuntu: `bash RUN_I3_P4_UBUNTU.sh`.
- Both outputs are versioned independent result folders. The scientific claim status is not allowed to move to production GO.
- Source-level finding: historical `P2C:index` exploits inverse Laplacian sparse preimage rather than the archived LRSC K11 channel certificate. A truly LRSC-specific codec and ablation need separate implementation.
