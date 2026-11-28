# LRSC One-Step Formula Audit v0.1

**Author:** Prince Upadhyay, Independent Research  
**Purpose:** Reproducible floating-point checks of selected one-step formulas for the locked baseline `M=99`, `k_idx=49`, `theta=0.08`.  
**Status:** Verification supplement draft; not a replacement or amendment to the frozen LRSC v1.1 or v1.2 releases.

## Contents

- `verify_one_step.py` — standalone NumPy verifier.
- `VERIFICATION_OUTPUT.txt` — captured output from the verifier.
- `AUDIT_NOTE.md` — formulas, interpretation, and scope limits.
- `SHA256SUMS.txt` — file integrity hashes.

Run with Python 3 and NumPy:

```bash
python verify_one_step.py
```

The script directly constructs the spatial update, compares it with the Fourier stencil identity, checks the normalized product-convolution formula, checks the centered modular Dirichlet mask formula, and reports the carrier-pair truncation error over the stated amplitude sweep.

All numeric comparisons use ordinary IEEE double precision. A `PASS` means the stated floating-point checks met their tolerances; it is not an interval-arithmetic proof. This package makes no new claim about subset-optimal `K`, multi-step dynamics, or a universal rank/compression law.
