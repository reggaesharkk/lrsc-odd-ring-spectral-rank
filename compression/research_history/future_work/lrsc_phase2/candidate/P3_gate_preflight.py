"""Phase II P3: paired, development-only structural diagnostic.

No final-test generation and no new compression claims.
"""
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(r"D:\2111")
PHASE = ROOT / "future_work/lrsc_phase2"
RESULTS = ROOT / "results/phase2"
OUT = RESULTS / "p3_preflight"

DATA = RESULTS / "development_windows.npy"
INDEX = RESULTS / "development_index.json"
CASES = RESULTS / "p2_extended/p2_extended_cases.csv"

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

metadata = json.loads(INDEX.read_text(encoding="utf-8-sig"))
contract = json.loads(
    (PHASE / "EXPERIMENT_CONTRACT_v1.json")
    .read_text(encoding="utf-8-sig")
)

assert sha(DATA) == metadata["data_sha256"]
assert contract["generate_final_test_now"] is False

signals = np.load(DATA, allow_pickle=False)
assert signals.shape == (96, 99)
assert signals.dtype == np.float64

with CASES.open(encoding="utf-8-sig", newline="") as f:
    cases = list(csv.DictReader(f))

assert len(cases) == len(metadata["rows"]) == 96

lookup = {}

for i, (record, case) in enumerate(zip(metadata["rows"], cases)):
    assert int(record["index"]) == i
    assert int(case["index"]) == i
    assert record["family"] == case["family"]
    assert int(record["seed"]) == int(case["seed"])
    assert int(record["step"]) == int(case["step"])

    key = (
        int(record["seed"]),
        int(record["step"]),
        record["family"]
    )
    assert key not in lookup
    lookup[key] = (signals[i], case)

def structure(x):
    edges = np.abs(x - np.roll(x, -1))
    active = edges > 0.12

    return {
        "active_edges": int(active.sum()),
        "mask_transitions": int(np.count_nonzero(
            active != np.roll(active, 1)
        )),
        "total_variation": float(edges.sum())
    }

pairs = []
family_bytes = defaultdict(int)

for case in cases:
    family_bytes[case["family"]] += int(case["encoded_bytes"])

for seed in range(210000, 210008):
    for step in (16, 32, 48, 64):
        masked, mcase = lookup[
            (seed, step, "masked_redistribution")
        ]
        ungated, ucase = lookup[
            (seed, step, "ungated_transport_control")
        ]
        phase, pcase = lookup[
            (seed, step, "phase_randomized_control")
        ]

        # Independent confirmation of matched spectra.
        mask_spectrum = np.abs(np.fft.rfft(masked))
        phase_spectrum = np.abs(np.fft.rfft(phase))

        np.testing.assert_allclose(
            mask_spectrum,
            phase_spectrum,
            rtol=2e-12,
            atol=2e-12
        )

        m = structure(masked)
        u = structure(ungated)
        p = structure(phase)

        mbytes = int(mcase["encoded_bytes"])
        ubytes = int(ucase["encoded_bytes"])
        pbytes = int(pcase["encoded_bytes"])

        passing_m = json.loads(mcase["passing_modes"])
        passing_p = json.loads(pcase["passing_modes"])

        pairs.append({
            "seed": seed,
            "step": step,
            "masked_bytes": mbytes,
            "ungated_bytes": ubytes,
            "phase_control_bytes": pbytes,
            "masked_minus_phase_bytes": mbytes - pbytes,
            "masked_active_edges": m["active_edges"],
            "phase_active_edges": p["active_edges"],
            "ungated_active_edges": u["active_edges"],
            "masked_mask_transitions": m["mask_transitions"],
            "phase_mask_transitions": p["mask_transitions"],
            "masked_total_variation": m["total_variation"],
            "phase_total_variation": p["total_variation"],
            "masked_fourier_bytes": passing_m.get("sparse_Fourier"),
            "phase_fourier_bytes": passing_p.get("sparse_Fourier")
        })

assert len(pairs) == 32

with (OUT / "P3_paired_profiles.csv").open(
    "w", encoding="utf-8", newline=""
) as f:
    writer = csv.DictWriter(
        f, fieldnames=list(pairs[0])
    )
    writer.writeheader()
    writer.writerows(pairs)

total_bytes = sum(family_bytes.values())
masked_total = family_bytes["masked_redistribution"]

# If only masked signals improve, how much must they save?
required_saving = int(np.ceil(total_bytes * 0.10))

summary = {
    "status": "P3_PREFLIGHT_NOT_CANDIDATE",
    "development_windows": 96,
    "paired_comparisons": len(pairs),
    "final_test_windows_evaluated": 0,
    "baseline_total_bytes": total_bytes,
    "masked_total_bytes": masked_total,
    "masked_mean_bytes": masked_total / 32,
    "minimum_total_saving_for_10pct": required_saving,
    "required_masked_mean_if_only_masked_improves": (
        (masked_total - required_saving) / 32
    ),
    "masked_cheaper_than_phase_pairs": sum(
        r["masked_bytes"] < r["phase_control_bytes"]
        for r in pairs
    ),
    "masked_more_expensive_than_phase_pairs": sum(
        r["masked_bytes"] > r["phase_control_bytes"]
        for r in pairs
    ),
    "mean_active_edges": {
        family: float(np.mean([
            structure(lookup[(seed, step, family)][0])[
                "active_edges"
            ]
            for seed in range(210000, 210008)
            for step in (16, 32, 48, 64)
        ]))
        for family in contract["families"]
    },
    "provenance": {
        "development_data_sha256": sha(DATA),
        "p2_cases_sha256": sha(CASES),
        "preflight_source_sha256": sha(Path(__file__))
    },
    "interpretation": (
        "Descriptive analysis only. Distinctive mask "
        "statistics do not prove compressibility or an "
        "advantage from LRSC."
    )
}

(OUT / "P3_preflight_summary.json").write_text(
    json.dumps(summary, indent=2) + "\n",
    encoding="utf-8"
)

print(json.dumps(summary, indent=2))
print("\nPASS: P3 DEVELOPMENT-ONLY PREFLIGHT")
print("Final-test windows evaluated: 0")
