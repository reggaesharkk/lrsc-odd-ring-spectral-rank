# LRSC One-Step Formula Audit v0.1

## Scope

This note checks the one-step Fourier and modular-mask formulas for the fixed odd-ring baseline

\[
M=99,\qquad k_{\rm idx}=49,\qquad \theta=0.08,
\]

over selected positive amplitudes. It is a local, reproducible audit of formulas and code. It does not revise the frozen LRSC v1.1 certificate, amend the v1.2 theorem, certify a new subset optimum, or establish a multi-step result.

## Definitions and normalization

Let \(\kappa=2\pi k_{\rm idx}/M\), \(X_i=1+A\cos(\kappa i)\),

\[
C_i=\tfrac12\big[(X_i-X_{i-1})^2+(X_i-X_{i+1})^2\big],\quad
m_i=\mathbf 1[C_i>\theta],\quad
j_i=X_i-\min(X_{i-1},X_i,X_{i+1}),\quad Y_i=m_i j_i.
\]

The synchronous conservative update is

\[
X_i'=X_i-Y_i+\tfrac12Y_{i-1}+\tfrac12Y_{i+1}.
\]

Use the normalized forward DFT

\[
\widehat x_q=\frac1M\sum_{i=0}^{M-1}x_i e^{-2\pi\mathrm{i}qi/M}.
\]

The spatial index in the exponential is \(i\). The stencil multiplier is \(\cos(2\pi q/M)-1\), so

\[
\widehat X'_q=\widehat X_q+(\cos(2\pi q/M)-1)\widehat Y_q.
\]

For this **normalized** DFT, the product rule is

\[
\widehat Y_q=\sum_{r=0}^{M-1}\widehat m_{q-r}\widehat j_r,
\]

with indices modulo \(M\), and with **no extra factor \(1/M\)**. An additional \(1/M\) belongs to the corresponding formula when both forward transforms are unnormalized.

In real space, the update acts on \(Y=mj\), not on the unmasked field \(j\) alone. The code line

```python
j_i = X_before - (X_before - np.min(X_before))
```

reduces to the constant \(\min(X_{\rm before})\); it is not the shedding field above and cannot be used to test carrier sidebands.

## Exact threshold formulas for the locked near-Nyquist mode

Writing \(c=\cos\kappa\) and \(\phi_i=\kappa i\), direct expansion gives

\[
C_i=A^2\left[(1-c)^2\cos^2\phi_i+\sin^2\kappa\sin^2\phi_i\right].
\]

For the locked mode, \(c<0\), so \((1-c)^2>\sin^2\kappa\). The maximum sampled stress occurs at \(i=0\), where \(\cos^2\phi_i=1\). Thus

\[
A_{\rm on}=\frac{\sqrt\theta}{1-\cos\kappa}
=0.141456965031\ldots.
\]

Because activation uses the strict inequality \(C_i>\theta\), the node at the maximum stress is not active at exact equality; activation starts immediately above the boundary. This closed form is asserted here for the locked near-Nyquist branch, not for arbitrary \(k\) without checking which sampled phase maximizes the stress.

The exact finite-ring all-active boundary is obtained from the smallest sampled unit-amplitude stress:

\[
A_{\rm all}^{(M)}=\sqrt{\frac{\theta}{\min_i C_i(A=1)}}=6.304387193913\ldots.
\]

All nodes are active only for \(A>A_{\rm all}^{(M)}\), again because the mask uses a strict threshold. For this odd near-Nyquist family, the large-\(M\) leading approximation is

\[
A_{\rm all}^{(M)}\sim \frac{M\sqrt\theta}{\sqrt2\,\pi},
\]

not \(M\sqrt\theta/(2\pi)\). The finite sampled expression, not the asymptotic approximation, supplies the reported \(M=99\) value.

## Centered modular mask and Dirichlet coefficients

Since the stress depends on \(\cos^2(\kappa i)\), its phase coordinate is

\[
s_i=(a i)\bmod M,\qquad a=2k_{\rm idx}\bmod M.
\]

For the locked baseline, \(a=98\) and its inverse is \(b=98\pmod{99}\). For the tested amplitudes, the active phase indices form a centered block \(s\in\{-L,\ldots,L\}\) modulo \(M\), with \(N_{\rm act}=2L+1\). Its normalized DFT is

\[
\widehat m_q=\frac1M\sum_{s=-L}^{L}e^{-2\pi\mathrm{i}(qb)s/M}
=\begin{cases}
N_{\rm act}/M,&\ell=0,\\[2mm]
\displaystyle\frac{\sin(N_{\rm act}\pi\ell/M)}{M\sin(\pi\ell/M)},&\ell\ne0,
\end{cases}
\qquad \ell=(qb)\bmod M.
\]

The sine-only form assumes the phase block is **centered**. A block indexed \(0,1,\ldots,N_{\rm act}-1\) instead has an additional phase factor. The verifier checks the actual threshold mask is the centered block before comparing its FFT with the Dirichlet formula.

At \(A=0.15\), the direct mask has \(N_{\rm act}=21\), with \(a=b=98\); the maximum absolute difference between direct normalized FFT coefficients and the centered Dirichlet formula is approximately \(2.11\times10^{-15}\).

## Amplitude scaling and carrier-pair diagnostic

For every \(A>0\), adding a constant and multiplying by a positive scalar commute with the local minimum, giving

\[
j_i(A)=A\,j_i(1).
\]

Therefore any normalized spectral power fraction formed solely from the unmasked \(j\) is independent of \(A\). For this baseline, the fraction including DC is \(49.9931605\%\); when the DC power is excluded from the denominator, the AC fraction is \(84.6905377\%\). These are distinct metrics and must be labeled separately.

The carrier-pair approximation retains only the \(r=49,50\) terms in the normalized convolution. The script computes its full-vector relative error against the exact one-step output. Results:

| \(A\) | Active nodes | Active fraction | Unmasked carrier fraction, all power | Carrier fraction, AC-only denominator | Carrier-pair relative error |
|---:|---:|---:|---:|---:|---:|
| 0.1415 | 1 | 1.010% | 49.993161% | 84.690538% | 49.494949% |
| 0.1500 | 21 | 21.212% | 49.993161% | 84.690538% | 10.344398% |
| 0.2000 | 49 | 49.495% | 49.993161% | 84.690538% | 5.737070% |
| 0.2500 | 61 | 61.616% | 49.993161% | 84.690538% | 4.418452% |
| 0.3000 | 69 | 69.697% | 49.993161% | 84.690538% | 3.595161% |
| 0.4000 | 77 | 77.778% | 49.993161% | 84.690538% | 2.801432% |
| 0.5000 | 81 | 81.818% | 49.993161% | 84.690538% | 2.419180% |

At \(A=0.15\), the largest non-carrier output mode is \(q=48\); its reflection partner is \(q=51\). The indices \(49,50\) are the conjugate carrier pair. This does not imply the full carrier-pair approximation is accurate: its relative vector error at this amplitude is about \(10.34\%\).

## Verification result and claim limits

The standalone script checks, in ordinary double precision:

1. Direct spatial synchronous update versus the Fourier stencil formula.
2. Normalized DFT product convolution versus the direct transform of \(mj\).
3. Full 50-channel conjugate-balanced closure.
4. Centered modular phase-block membership and its Dirichlet spectrum.
5. Positive homogeneity of \(j(A)\), amplitude invariance of its normalized spectral fractions, and the carrier-pair error sweep.

At the locked baseline \(A=0.50\), full-channel relative closure is \(2.38\times10^{-16}\). Other maximum absolute discrepancies and per-amplitude closure values are recorded in `VERIFICATION_OUTPUT.txt`.

These are reproducible finite-precision checks. They do not certify interval bounds, global subset optimality, \(K_{0.001}\), the v1.1 branch-and-bound tree, a rank theorem beyond the frozen v1.2 scope, or any recursive/multi-step behavior. The v1.1 and v1.2 releases remain untouched.
