"""Phase II exploratory gate pilot.

Development seeds only. Does not modify the locked
generator or generate final-test data.
"""
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(r"D:\2111")
PHASE = ROOT / "future_work/lrsc_phase2"
OUT = ROOT / "results/phase2/p3_generator_pilot_v2"

sys.path.insert(0, str(PHASE / "development"))
import phase2_generator_v1 as g

THRESHOLDS = (0.04, 0.06, 0.08, 0.10, 0.12)
CHECK_STEPS = (2, 4, 8, 16, 32, 48, 64)


def advance(u, threshold):
    right = np.roll(u, -1)
    left = np.roll(u, 1)

    if threshold is None:
        gate = np.ones(g.M)
    else:
        gate = (np.abs(u - right) > threshold).astype(float)

    flux = gate * (u - right)

    return (
        u - 0.08 * (flux - np.roll(flux, 1))
        + 0.01 * (left - 2*u + right)
    )


rows = []

for threshold in THRESHOLDS:
    for seed in g.DEV_SEEDS:
        initial, _ = g.initial_state(seed)

        masked = initial.copy()
        ungated = initial.copy()

        # Frozen generator reference, dev seeds only.
        reference = (
            g.simulate(seed)
            if threshold == 0.12
            else None
        )

        for step in range(1, 65):
            masked = advance(masked, threshold)
            ungated = advance(ungated, None)

            if reference is not None and step in g.STEPS:
                np.testing.assert_array_equal(
                    masked,
                    reference["signals"][
                        "masked_redistribution"
                    ][step]
                )

            if step not in CHECK_STEPS:
                continue

            edges = np.abs(masked - np.roll(masked, -1))
            active = int(np.count_nonzero(edges > threshold))

            separation = float(
                np.linalg.norm(masked - ungated)
                / max(np.linalg.norm(masked), 1e-15)
            )

            rows.append({
                "threshold": threshold,
                "seed": seed,
                "step": step,
                "active_edges": active,
                "relative_ungated_separation": separation,
            })

assert len(rows) == (
    len(THRESHOLDS) * len(g.DEV_SEEDS) * len(CHECK_STEPS)
)

summary = []

for threshold in THRESHOLDS:
    for step in CHECK_STEPS:
        group = [
            row for row in rows
            if row["threshold"] == threshold
            and row["step"] == step
        ]

        summary.append({
            "threshold": threshold,
            "step": step,
            "mean_active_edges": float(np.mean([
                row["active_edges"] for row in group
            ])),
            "seeds_with_active_gate": sum(
                row["active_edges"] > 0 for row in group
            ),
            "maximum_active_edges": max(
                row["active_edges"] for row in group
            ),
            "mean_trajectory_separation": float(np.mean([
                row["relative_ungated_separation"]
                for row in group
            ])),
        })

OUT.mkdir(parents=True, exist_ok=True)

for filename, records in (
    ("pilot_cases.csv", rows),
    ("pilot_table.csv", summary),
):
    with (OUT / filename).open(
        "w", encoding="utf-8", newline=""
    ) as file:
        writer = csv.DictWriter(
            file, fieldnames=list(records[0])
        )
        writer.writeheader()
        writer.writerows(records)

sha = lambda path: hashlib.sha256(
    path.read_bytes()
).hexdigest()

report = {
    "status": "EXPLORATORY_NOT_LOCKED",
    "development_seeds": len(g.DEV_SEEDS),
    "thresholds": THRESHOLDS,
    "steps": CHECK_STEPS,
    "final_test_windows_generated": 0,
    "frozen_generator_consistency_checked": True,
    "source_sha256": sha(Path(__file__)),
    "frozen_generator_sha256": sha(
        PHASE / "development/phase2_generator_v1.py"
    ),
    "results": summary,
}

(OUT / "pilot_summary.json").write_text(
    json.dumps(report, indent=2) + "\n",
    encoding="utf-8"
)

print("THRESHOLD  STEP  MEAN_EDGES  ACTIVE_SEEDS/8  SEPARATION")

for row in summary:
    print(
        f"{row['threshold']:9.2f} "
        f"{row['step']:5d} "
        f"{row['mean_active_edges']:10.3f} "
        f"{row['seeds_with_active_gate']:13d} "
        f"{row['mean_trajectory_separation']:11.6f}"
    )

print("\nPASS: DEVELOPMENT-ONLY GATE PILOT")
print("Final-test windows generated: 0")
print("Evidence:", OUT)
