"""LRSC v1 fitted-channel coefficient quantization experiment.

A numerical feasibility study, not a finished codec.
"""
import json
from pathlib import Path
import numpy as np

M, K, A, THETA = 99, 49, 0.5, 0.08
n = np.arange(M)

x = 1 + A * np.cos(2 * np.pi * K * n / M)
left = np.roll(x, 1)
right = np.roll(x, -1)

j = x - np.minimum(np.minimum(left, x), right)
stress = 0.5 * ((x-left)**2 + (x-right)**2)
mask = (stress > THETA).astype(float)

hj = np.fft.fft(j) / M
hm = np.fft.fft(mask) / M
hy = np.fft.fft(mask * j) / M

stencil = np.cos(2 * np.pi * n / M) - 1

target = np.fft.ifft(stencil * hy).real

V = np.zeros((50, M), dtype=complex)
V[0] = stencil * hj[0] * hm

for r in range(1, 50):
    V[r] = stencil * (
        hj[r] * np.roll(hm, r) +
        hj[M-r] * np.roll(hm, M-r)
    )

D = np.fft.ifft(V, axis=1).real.T

witness = [0, 1, 3, 42, 43, 44, 45, 46, 47, 48, 49]
selected = D[:, witness]

coefficients = np.linalg.lstsq(
    selected, target, rcond=1e-12
)[0]

def error(values):
    reconstructed = selected @ values
    return float(
        np.linalg.norm(target - reconstructed) /
        np.linalg.norm(target)
    )

unit_error = error(np.ones(11))
fitted_error = error(coefficients)

records = []

for dtype in (np.float16, np.float32, np.float64):
    quantized = coefficients.astype(dtype)
    restored = quantized.astype(np.float64)

    bits = np.dtype(dtype).itemsize * 8
    relative_error = error(restored)

    # Estimated format only:
    # 16-byte header, 7-byte channel bitmap,
    # and 11 stored scalar coefficients.
    # Not an actual serialized bitstream yet.
    estimated_bytes = 16 + 7 + quantized.nbytes

    records.append({
        "coefficient_bits": bits,
        "relative_l2_error": relative_error,
        "passes_0_001": relative_error <= 0.001,
        "coefficient_bytes": int(quantized.nbytes),
        "estimated_total_bytes": estimated_bytes
    })

report = {
    "status": "experimental_not_certified",
    "sample_count": M,
    "channels_selected": len(witness),
    "unit_weight_error": unit_error,
    "fitted_float64_error": fitted_error,
    "coefficient_tests": records,
    "note": (
        "Estimated bytes are not an encoded file. "
        "The LRSC target is generated from known parameters; "
        "a parameter-only model is an important baseline."
    )
}

path = Path(
    r"D:\2111\results\v1\coefficient_quantization.json"
)
path.write_text(
    json.dumps(report, indent=2) + "\n",
    encoding="utf-8"
)

print(json.dumps(report, indent=2))
print("\nQUANTIZATION EXPERIMENT COMPLETE")
print("Saved:", path)
