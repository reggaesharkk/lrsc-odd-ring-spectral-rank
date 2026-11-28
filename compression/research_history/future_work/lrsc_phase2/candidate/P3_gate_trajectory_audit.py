"""Phase II P3: development-only threshold-mask trajectory audit."""
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(r"D:\2111")
PHASE = ROOT / "future_work/lrsc_phase2"
OUT = ROOT / "results/phase2/p3_gate_trajectory"
DATA = ROOT / "results/phase2/development_windows.npy"
INDEX = ROOT / "results/phase2/development_index.json"

sys.path.insert(0, str(PHASE / "development"))
import phase2_generator_v1 as g


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


metadata = json.loads(INDEX.read_text(encoding="utf-8-sig"))
data = np.load(DATA, allow_pickle=False)

assert sha(DATA) == metadata["data_sha256"]
assert sha(PHASE / "development/phase2_generator_v1.py") == (
    metadata["generator_sha256"]
)
assert data.shape == (96, 99)

lookup = {
    (r["seed"], r["step"], r["family"]): data[r["index"]]
    for r in metadata["rows"]
}

records = []
snapshots = []

for seed in g.DEV_SEEDS:
    initial, _ = g.initial_state(seed)
    masked = initial.copy()
    ungated = initial.copy()
    reference = g.simulate(seed)

    for step in range(1, 65):
        right = np.roll(masked, -1)
        left = np.roll(masked, 1)

        # Measure the mask BEFORE this evolution step.
        gate = np.abs(masked - right) > 0.12
        active_before = int(np.count_nonzero(gate))

        flux = gate.astype(float) * (masked - right)

        masked = (
            masked
            - 0.08 * (flux - np.roll(flux, 1))
            + 0.01 * (left - 2*masked + right)
        )

        right_u = np.roll(ungated, -1)
        left_u = np.roll(ungated, 1)
        flux_u = ungated - right_u

        ungated = (
            ungated
            - 0.08 * (flux_u - np.roll(flux_u, 1))
            + 0.01 * (left_u - 2*ungated + right_u)
        )

        active_after = int(np.count_nonzero(
            np.abs(masked - np.roll(masked, -1)) > 0.12
        ))

        separation = float(
            np.linalg.norm(masked - ungated)
            / max(np.linalg.norm(masked), 1e-15)
        )

        records.append({
            "seed": seed,
            "step": step,
            "active_before": active_before,
            "active_after": active_after,
            "masked_std": float(np.std(masked)),
            "ungated_std": float(np.std(ungated)),
            "relative_trajectory_separation": separation,
        })

        if step in g.STEPS:
            # Validate trajectory against both frozen generator
            # outputs and the original saved development data.
            np.testing.assert_array_equal(
                masked,
                reference["signals"][
                    "masked_redistribution"
                ][step]
            )
            np.testing.assert_array_equal(
                ungated,
                reference["signals"][
                    "ungated_transport_control"
                ][step]
            )
            np.testing.assert_array_equal(
                masked,
                lookup[(seed, step, "masked_redistribution")]
            )

            snapshots.append(records[-1].copy())

assert len(records) == 8*64
assert len(snapshots) == 8*4

with (OUT / "gate_steps.csv").open(
    "w", newline="", encoding="utf-8"
) as f:
    writer = csv.DictWriter(f, fieldnames=list(records[0]))
    writer.writeheader()
    writer.writerows(records)

with (OUT / "gate_snapshots.csv").open(
    "w", newline="", encoding="utf-8"
) as f:
    writer = csv.DictWriter(f, fieldnames=list(snapshots[0]))
    writer.writeheader()
    writer.writerows(snapshots)

def aggregate(rows):
    return {
        "evaluations": len(rows),
        "total_active_edges": sum(
            r["active_before"] for r in rows
        ),
        "steps_with_active_gate": sum(
            r["active_before"] > 0 for r in rows
        ),
        "mean_active_edges": float(np.mean([
            r["active_before"] for r in rows
        ])),
        "max_active_edges": max(
            r["active_before"] for r in rows
        ),
        "mean_relative_masked_ungated_separation": float(
            np.mean([
                r["relative_trajectory_separation"]
                for r in rows
            ])
        ),
    }

by_period = {}
for label, start, end in (
    ("steps_1_to_16", 1, 16),
    ("steps_17_to_32", 17, 32),
    ("steps_33_to_48", 33, 48),
    ("steps_49_to_64", 49, 64),
):
    by_period[label] = aggregate([
        r for r in records
        if start <= r["step"] <= end
    ])

# Compare the snapshot statistic to the existing P3 preflight.
preflight = json.loads(
    (
        ROOT / "results/phase2/p3_preflight/"
        "P3_preflight_summary.json"
    ).read_text(encoding="utf-8-sig")
)

snapshot_mean = float(np.mean([
    r["active_after"] for r in snapshots
]))

assert abs(
    snapshot_mean
    - preflight["mean_active_edges"]["masked_redistribution"]
) < 1e-12

report = {
    "status": "DEVELOPMENT_DIAGNOSTIC_NOT_P3_LOCK",
    "seeds": len(g.DEV_SEEDS),
    "steps_per_seed": 64,
    "snapshot_count": len(snapshots),
    "final_test_windows_generated": 0,
    "overall": aggregate(records),
    "by_period": by_period,
    "snapshot_active_edges_total": sum(
        r["active_after"] for r in snapshots
    ),
    "snapshot_active_edges_mean": snapshot_mean,
    "development_data_sha256": sha(DATA),
    "generator_source_sha256": sha(
        PHASE / "development/phase2_generator_v1.py"
    ),
    "audit_source_sha256": sha(Path(__file__)),
    "note": (
        "Gate activity measured before each update. "
        "Snapshot activity measured after each update."
    ),
}

(OUT / "gate_trajectory.json").write_text(
    json.dumps(report, indent=2) + "\n",
    encoding="utf-8"
)

print(json.dumps(report, indent=2))
print("\nPASS: 512 DEVELOPMENT TRAJECTORY STEPS")
print("Final test: NOT GENERATED")
