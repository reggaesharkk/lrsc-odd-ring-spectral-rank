"""Standalone numerical reconstruction of the *original* fixed LRSC model.

It supplies regression witnesses for the codec lab, not certified proofs.
No imports from the historical theorem/certificate code are used.
"""
from __future__ import annotations

import math

M = 99
MODE_INDEX = 49
AMPLITUDE = 0.5
WITNESSES = {
    0.07: (0, 1, 2, 4, 5, 6, 42, 43, 44, 45, 46, 47, 48, 49),
    0.08: (0, 1, 3, 42, 43, 44, 45, 46, 47, 48, 49),
    0.09: (0, 1, 3, 41, 42, 43, 44, 45, 46, 47, 48, 49),
}


def stencil(values):
    return tuple(0.5 * (values[(t - 1) % M] + values[(t + 1) % M]) - values[t]
                 for t in range(M))


def build(theta: float = 0.08):
    if theta not in WITNESSES:
        raise ValueError("reference implements documented mask cells only")
    x = tuple(1.0 + AMPLITUDE * math.cos(2 * math.pi * MODE_INDEX * t / M)
              for t in range(M))
    j = tuple(x[t] - min(x[t], x[(t - 1) % M], x[(t + 1) % M])
              for t in range(M))
    stress = tuple(0.5 * ((x[t] - x[(t - 1) % M])**2 +
                          (x[t] - x[(t + 1) % M])**2)
                   for t in range(M))
    mask = tuple(1 if c > theta else 0 for c in stress)
    target = stencil(tuple(mask[t] * j[t] for t in range(M)))
    jhat = tuple(math.fsum(j[t] * math.cos(2 * math.pi * r * t / M)
                           for t in range(M)) / M for r in range(50))
    channels = []
    for r in range(50):
        before = tuple(mask[t] * (jhat[0] if r == 0 else
                     2 * jhat[r] * math.cos(2 * math.pi * r * t / M))
                     for t in range(M))
        channels.append(stencil(before))
    return {"mask": mask, "j": j, "jhat": jhat, "target": target,
            "channels": tuple(channels)}


def residual(model, indices):
    target, channels = model["target"], model["channels"]
    approximation = tuple(math.fsum(channels[r][t] for r in indices)
                          for t in range(M))
    denominator = math.hypot(*target)
    return math.hypot(*(target[t] - approximation[t] for t in range(M))) / denominator
