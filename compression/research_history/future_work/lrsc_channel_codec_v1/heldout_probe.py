"""LRSC v1 held-out signal probe.
Exploratory generalization and mode-selection test.
"""
import csv
import hashlib
import importlib.util
import json
import platform
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(
    r"D:\2111\future_work\lrsc_channel_codec_v1"
)
OUT = Path(r"D:\2111\results\v1\heldout")
SOURCE = ROOT / "codec_bitstream_v1.py"

spec = importlib.util.spec_from_file_location(
    "lrsc_v1", SOURCE
)
codec = importlib.util.module_from_spec(spec)
spec.loader.exec_module(codec)

target, dictionary = codec.reference()
selected = dictionary[:, codec.WITNESS]

rng = np.random.default_rng(2111)
n = np.arange(codec.M)

rows = []

for trial in range(16):

    # Positive control: deliberately inside
    # the fixed 11-channel span.
    mixture = selected @ rng.normal(size=11)

    def noisy(relative_level):
        noise = rng.standard_normal(codec.M)
        noise *= (
            relative_level * np.linalg.norm(target)
            / np.linalg.norm(noise)
        )
        return target + noise

    frequencies = rng.choice(
        np.arange(1, 16), size=4, replace=False
    )
    phases = rng.uniform(0, 2*np.pi, size=4)
    amplitudes = rng.normal(size=4)

    smooth = sum(
        amplitudes[i] * np.cos(
            2*np.pi*int(frequencies[i])*n/codec.M
            + phases[i]
        )
        for i in range(4)
    )

    signals = {
        "constructed_11channel": mixture,
        "target_noise_0.02pct": noisy(0.0002),
        "target_noise_0.3pct": noisy(0.003),
        "target_noise_3pct": noisy(0.03),
        "smooth_multitone": smooth,
        "random_control": rng.standard_normal(codec.M),
        "shifted_lrsc_target": np.roll(
            target, trial + 1
        ),
    }

    for family, original in signals.items():

        blob, mode, _, candidates = codec.encode(
            original
        )

        # Decode from the actual serialized bytes.
        decoded = codec.decode(blob)

        error = codec.relative_error(
            original, decoded
        )

        assert len(decoded) == codec.M
        assert np.isfinite(decoded).all()
        assert error <= codec.TOL

        rows.append({
            "family": family,
            "trial": trial,
            "selected_mode": codec.MODES[mode],
            "encoded_bytes": len(blob),
            "relative_l2_error": error,
            "ratio_vs_raw_float64": (
                original.nbytes / len(blob)
            ),
            "sha256": hashlib.sha256(
                blob
            ).hexdigest(),
        })

OUT.mkdir(parents=True, exist_ok=True)

with (OUT / "heldout_results.csv").open(
    "w", newline="", encoding="utf-8"
) as f:
    writer = csv.DictWriter(
        f, fieldnames=list(rows[0])
    )
    writer.writeheader()
    writer.writerows(rows)

summary = {}

for family in sorted({r["family"] for r in rows}):
    subset = [
        r for r in rows
        if r["family"] == family
    ]

    summary[family] = {
        "cases": len(subset),
        "mode_counts": dict(Counter(
            r["selected_mode"] for r in subset
        )),
        "mean_encoded_bytes": sum(
            r["encoded_bytes"] for r in subset
        ) / len(subset),
        "max_relative_l2_error": max(
            r["relative_l2_error"] for r in subset
        ),
    }

report = {
    "status": "experimental_not_certified",
    "total_cases": len(rows),
    "seed": 2111,
    "numpy": np.__version__,
    "platform": platform.platform(),
    "codec_sha256": hashlib.sha256(
        SOURCE.read_bytes()
    ).hexdigest(),
    "summary": summary,
}

(OUT / "heldout_summary.json").write_text(
    json.dumps(report, indent=2) + "\n",
    encoding="utf-8"
)

print(json.dumps(report, indent=2))
print("\nPASS: ALL 112 SIGNALS ENCODED AND DECODED")
print("Results:", OUT)
