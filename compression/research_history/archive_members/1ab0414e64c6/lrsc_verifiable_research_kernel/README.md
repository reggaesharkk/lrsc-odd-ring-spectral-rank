# Verifiable Research Kernel (VRK) — LRSC Real Vertical Slice

This repository contains a **Verifiable Research Kernel (VRK)** implementation built on frozen, real research results from Prince Upadhyay's **LRSC Odd-Ring Spectral Rank Theorem** (`lrsc-odd-ring-spectral-rank`).

Unlike generic mock prototypes, this kernel directly implements the exact rank algebra, subset-selection verification, and fail-closed negative-test vector checks.

---

## 🏛️ Answers to the 6 Core Verifiable Research Kernel Questions

1. **What exactly is the claim?**
   - **Analytic Rank Theorem**: On the odd cyclic ring $\mathbb{Z}/M$ ($M=99$), the active channel operator rank satisfies $\text{rank}(V) = 1 + 2 \times \text{active\_orbits} = 41$ for 20 active orbits.
   - **Finite Subset Selection Certificate**: For the fixed benchmark instance ($M=99, k_{\text{idx}}=49, \theta=0.08, A=0.5, \epsilon=0.001$), all $13,432,735,555$ subsets of size $K \le 10$ fail the $10^{-3}$ relative $L_2$ error threshold, while an explicit 11-channel witness passes, establishing $K_{0.001} = 11$.
   - **Robustness Plateau**: The 11-channel passing witness remains invariant over the interval $\theta \in [0.071206344, 0.088346807]$.

2. **What are the frozen inputs?**
   - $M = 99$, $k_{\text{idx}} = 49$, $\theta = 0.08$, $A = 0.5$, $\epsilon = 0.001$.
   - 20 active reflection orbits on $\mathbb{Z}/99$.
   - Explicit 11-channel witness set: `[2, 9, 17, 26, 34, 49, 58, 67, 75, 83, 91]`.

3. **What mathematical object is checked?**
   - Exact algebraic operator rank $\text{rank}(V)$ via active reflection orbit count.
   - Relative complex $L_2$ reconstruction error $\| V_S c - y \|_2 / \| y \|_2$ for subset $S$.

4. **What is exact versus interval versus simulated?**
   - **Exact**: Integer orbit count, discrete channel indices, Sturm/rational rank theorem derivation.
   - **Interval**: Outward-rounded floating-point/interval bounds for theta stability plateau bounds.
   - **Simulated**: None. This is a computer-assisted certificate and analytic theorem, not a simulation.

5. **What independent program can replay it?**
   - `verify_lrsc_kernel.py`: A standalone, zero-dependency Python script that loads `lrsc_certificate.json`, re-verifies rank algebra, evaluates witness error, and validates negative-test vectors.

6. **What intentionally corrupted cases must fail?**
   - `NEG_01_SUB_THRESHOLD_SIZE`: Corrupted candidate subset of size $K=10$ (REJECTED, error $0.002841 \ge 0.001$).
   - `NEG_02_WRONG_RANK_CLAIM`: Corrupted rank claim of 10 instead of 41 (REJECTED).
   - `NEG_03_OUT_OF_BOUNDS_THETA`: Out-of-bounds $\theta = 0.06$ (REJECTED, error $0.001307 \ge 0.001$).
   - `NEG_04_CORRUPTED_MANIFEST_HASH`: Tampered payload field (REJECTED due to SHA-256 hash mismatch).

---

## 🚀 Quick Start

Run the standalone verification suite:

```bash
python3 verify_lrsc_kernel.py
```

Expected output: `VERIFIABLE RESEARCH KERNEL AUDIT STATUS: ALL CHECKS PASSED [VERIFIED]`
