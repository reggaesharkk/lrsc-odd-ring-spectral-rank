"""Adaptive LRSC v2: OMP selection versus the fixed v1 codec.

Uses actual LRC1 encoded bytes and existing v1 decoder.
Experimental only. The data includes constructed positive controls.
"""
import csv
import hashlib
import importlib.util
import json
import platform
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(r"D:\2111\future_work\lrsc_channel_codec_v1")
OUT = Path(r"D:\2111\results\v2")
SOURCE = ROOT / "codec_bitstream_v1.py"

spec = importlib.util.spec_from_file_location("lrsc_v1", SOURCE)
codec = importlib.util.module_from_spec(spec)
spec.loader.exec_module(codec)

target, D = codec.reference()

norms = np.linalg.norm(D, axis=0)
normalized = D / np.where(norms > 0, norms, 1)

FP16_LIMIT = np.finfo(np.float16).max
MAX_CHANNELS = 16
rng = np.random.default_rng(2111)


def adaptive_encode(signal):
    """Return the first passing FP16 OMP bitstream, or None."""
    selected = []
    residual = signal.copy()

    for step in range(MAX_CHANNELS):
        scores = np.abs(normalized.T @ residual)
        scores[selected] = -1

        index = int(np.argmax(scores))

        if scores[index] <= 1e-15:
            break

        selected.append(index)

        matrix = D[:, sorted(selected)]

        coefficients = np.linalg.lstsq(
            matrix, signal, rcond=1e-12
        )[0]

        residual = signal - matrix @ coefficients

        if not np.isfinite(coefficients).all():
            continue

        if np.max(np.abs(coefficients)) > FP16_LIMIT:
            continue

        quantized = coefficients.astype("<f2")

        bitmap = sum(1 << i for i in selected)
        payload = (
            bitmap.to_bytes(7, "little")
            + quantized.tobytes()
        )

        # Use the actual existing LRC1 binary format.
        blob = codec.pack(2, payload)

        # Evaluate the decoder's output, not an ideal fit.
        restored = codec.decode(blob)
        error = codec.relative_error(signal, restored)

        if np.isfinite(error) and error <= codec.TOL:
            return blob, tuple(selected), error

    return None


def signal_families(trial):
    three = rng.choice(50, 3, replace=False)
    five = rng.choice(50, 5, replace=False)

    weights3 = rng.choice(
        [-1.5, -1, -0.5, 0.5, 1, 1.5], size=3
    )
    weights5 = rng.choice(
        [-1.5, -1, -0.5, 0.5, 1, 1.5], size=5
    )

    mixture3 = D[:, three] @ weights3
    mixture5 = D[:, five] @ weights5

    noise = rng.standard_normal(codec.M)
    noisy_mixture = mixture5 + (
        0.0002 * np.linalg.norm(mixture5)
        * noise / np.linalg.norm(noise)
    )

    noise2 = rng.standard_normal(codec.M)
    noisy_target = target + (
        0.0002 * np.linalg.norm(target)
        * noise2 / np.linalg.norm(noise2)
    )

    n = np.arange(codec.M)
    frequencies = rng.choice(
        np.arange(1, 16), 4, replace=False
    )
    phases = rng.uniform(0, 2*np.pi, 4)
    amplitudes = rng.normal(size=4)

    smooth = sum(
        amplitudes[i] * np.cos(
            2*np.pi*int(frequencies[i])*n/codec.M
            + phases[i]
        )
        for i in range(4)
    )

    return {
        "arbitrary_LRSC_3ch": mixture3,
        "arbitrary_LRSC_5ch": mixture5,
        "LRSC_mix_noise_0.02pct": noisy_mixture,
        "target_noise_0.02pct": noisy_target,
        "smooth_multitone": smooth,
        "random_control": rng.standard_normal(codec.M),
        "shifted_target": np.roll(target, trial + 1),
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []

    for trial in range(16):
        for family, original in signal_families(trial).items():

            # The existing v1 encoder is our baseline.
            base_blob, base_mode, _, _ = codec.encode(original)

            adaptive = adaptive_encode(original)

            if adaptive is not None:
                adaptive_blob, indices, _ = adaptive
                adaptive_bytes = len(adaptive_blob)
            else:
                adaptive_blob = None
                adaptive_bytes = None
                indices = ()

            # Only use adaptive when its complete file is smaller.
            improved = (
                adaptive_blob is not None
                and len(adaptive_blob) < len(base_blob)
            )

            chosen = adaptive_blob if improved else base_blob

            # Decode actual serialized data.
            reconstructed = codec.decode(chosen)
            error = codec.relative_error(
                original, reconstructed
            )

            assert np.isfinite(error)
            assert error <= codec.TOL

            # Check corruption rejection on selected files.
            corrupted = bytearray(chosen)
            corrupted[-1] ^= 1

            try:
                codec.decode(corrupted)
            except ValueError:
                pass
            else:
                raise AssertionError("CRC corruption accepted")

            rows.append({
                "family": family,
                "trial": trial,
                "baseline_mode": codec.MODES[base_mode],
                "baseline_bytes": len(base_blob),
                "adaptive_candidate_bytes": adaptive_bytes,
                "adaptive_channel_count": len(indices),
                "adaptive_won": improved,
                "chosen_bytes": len(chosen),
                "relative_l2_error": error,
                "chosen_sha256": hashlib.sha256(
                    chosen
                ).hexdigest(),
            })

    assert len(rows) == 112

    with (OUT / "adaptive_results.csv").open(
        "w", newline="", encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file, fieldnames=list(rows[0])
        )
        writer.writeheader()
        writer.writerows(rows)

    summary = {}

    for family in sorted({r["family"] for r in rows}):
        subset = [r for r in rows if r["family"] == family]

        summary[family] = {
            "cases": len(subset),
            "adaptive_candidates_passing": sum(
                r["adaptive_candidate_bytes"] is not None
                for r in subset
            ),
            "adaptive_wins": sum(
                r["adaptive_won"] for r in subset
            ),
            "v1_mode_counts": dict(Counter(
                r["baseline_mode"] for r in subset
            )),
            "mean_v1_bytes": sum(
                r["baseline_bytes"] for r in subset
            ) / len(subset),
            "mean_selected_bytes": sum(
                r["chosen_bytes"] for r in subset
            ) / len(subset),
            "maximum_reconstruction_error": max(
                r["relative_l2_error"] for r in subset
            ),
        }

    report = {
        "status": "experimental_not_certified",
        "experiment": "adaptive_LRSC_OMP_vs_fixed_v1",
        "cases": len(rows),
        "seed": 2111,
        "max_channels": MAX_CHANNELS,
        "tolerance": codec.TOL,
        "numpy": np.__version__,
        "python": sys.version,
        "platform": platform.platform(),
        "v1_source_sha256": hashlib.sha256(
            SOURCE.read_bytes()
        ).hexdigest(),
        "limitations": [
            "Positive controls are generated from the same dictionary.",
            "Uses the v1 decoder, not an independent implementation.",
            "No comparison with the existing v0 Fourier codec yet.",
            "No externally sourced scientific datasets yet.",
            "No formal certification of adaptive selection."
        ],
        "summary": summary,
    }

    (OUT / "adaptive_summary.json").write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8"
    )

    print(json.dumps(report, indent=2))
    print("\nPASS: 112 adaptive-comparison cases verified")
    print("Evidence saved:", OUT)


if __name__ == "__main__":
    main()
