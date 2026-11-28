"""Diagnostic replay of nine v6 real-data windows.

No encoder changes. Measures ideal FP64 OMP error,
serialized FP16 error and byte-budget feasibility.
"""
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(r"D:\2111")
SOURCE = ROOT / "future_work/lrsc_shift_hybrid_v6"
OUT = ROOT / "results/v6_diagnostics"

sys.path.insert(0, str(SOURCE))

import run_v6 as v6
from independent_lsh6_decoder import decode_lsh6

v1_path = (
    ROOT / "future_work/lrsc_channel_codec_v1"
    / "codec_bitstream_v1.py"
)
v1 = v6.import_from_file("lrsc_v1_diagnostic", v1_path)

_, reference_dictionary = v1.reference()
D = v6.build_normalized_dictionary(reference_dictionary)

v5_report = json.loads(
    (ROOT / "results/v5/real_data_summary.json")
    .read_text(encoding="utf-8-sig")
)

windows = v6.load_v5_windows(ROOT, v5_report)

with (
    ROOT / "results/v6/v6_real_data_comparison.csv"
).open(encoding="utf-8-sig", newline="") as f:
    previous = list(csv.DictReader(f))

assert len(windows) == len(previous) == 67

lookup = {
    (row["dataset"], int(row["start_index"])): row
    for row in previous
}

selected_windows = []

for dataset in v5_report["datasets"]:
    group = [
        item for item in windows
        if item[0] == dataset
    ]
    for i in sorted({0, len(group)//2, len(group)-1}):
        selected_windows.append(group[i])

results = []

for dataset, start, signal in selected_windows:
    old = lookup[(dataset, start)]
    budget_bytes = int(old["baseline_v5_bytes"])

    # Strictly smaller than the existing baseline.
    budget_k = min(48, max(
        0, (budget_bytes - 37)//4
    ))

    dc = float(np.float32(signal.mean()))
    centered = signal - dc
    scale = max(float(np.linalg.norm(signal)), 1.0)

    residual = centered.copy()
    chosen = []

    first_fp64_pass = None
    first_fp16_pass = None
    first_smaller_pass = None

    best_fp16 = float("inf")
    best_fp16_within_budget = float("inf")

    fp64_last = None
    fp16_last = None
    max_coefficient = 0.0

    for k in range(1, 49):
        scores = np.abs(D.T @ residual)

        if chosen:
            scores[chosen] = -1.0

        atom_id = int(np.argmax(scores))

        if (
            not np.isfinite(scores[atom_id])
            or scores[atom_id] <= 1e-13*scale
        ):
            break

        chosen.append(atom_id)

        matrix = D[:, chosen]

        coefficients = np.linalg.lstsq(
            matrix, centered, rcond=1e-12
        )[0]

        residual = centered - matrix @ coefficients

        ideal_error = float(
            np.linalg.norm(signal - (dc + matrix @ coefficients))
            / scale
        )

        fp64_last = ideal_error

        if ideal_error <= 0.001 and first_fp64_pass is None:
            first_fp64_pass = k

        if not np.isfinite(coefficients).all():
            continue

        max_coefficient = max(
            max_coefficient,
            float(np.max(np.abs(coefficients)))
        )

        if max_coefficient > np.finfo(np.float16).max:
            continue

        fp16 = coefficients.astype("<f2")
        blob = v6.serialize_lsh6(chosen, fp16, dc)

        # Authoritative standalone decoder.
        restored = np.asarray(
            decode_lsh6(blob), dtype=np.float64
        )

        quant_error = float(
            np.linalg.norm(signal - restored) / scale
        )

        fp16_last = quant_error
        best_fp16 = min(best_fp16, quant_error)

        if k <= budget_k:
            best_fp16_within_budget = min(
                best_fp16_within_budget, quant_error
            )

        if quant_error <= 0.001:
            if first_fp16_pass is None:
                first_fp16_pass = k

            if len(blob) < budget_bytes:
                if first_smaller_pass is None:
                    first_smaller_pass = k

    results.append({
        "dataset": dataset,
        "start_index": start,
        "baseline_bytes": budget_bytes,
        "max_atoms_to_beat_baseline": budget_k,
        "atoms_examined": len(chosen),
        "fp64_error_at_last_atom": fp64_last,
        "fp16_error_at_last_valid_atom": fp16_last,
        "best_fp16_error": (
            best_fp16 if np.isfinite(best_fp16) else None
        ),
        "best_fp16_error_within_byte_budget": (
            best_fp16_within_budget
            if np.isfinite(best_fp16_within_budget)
            else None
        ),
        "first_fp64_passing_atoms": first_fp64_pass,
        "first_fp16_passing_atoms": first_fp16_pass,
        "first_size_winning_atoms": first_smaller_pass,
        "max_abs_coefficient": max_coefficient,
    })

    print(
        f"{dataset} offset={start} "
        f"budget={budget_bytes}B Klimit={budget_k} "
        f"FP64={fp64_last:.6g} "
        f"bestFP16={best_fp16:.6g} "
        f"FP64pass={first_fp64_pass} "
        f"FP16pass={first_fp16_pass}",
        flush=True
    )

report = {
    "status": "numerical_diagnostic_not_certified",
    "sampled_windows": len(results),
    "source_sha256": hashlib.sha256(
        (SOURCE / "run_v6.py").read_bytes()
    ).hexdigest(),
    "tolerance": 0.001,
    "records": results
}

OUT.mkdir(parents=True, exist_ok=True)

(OUT / "diagnostic_summary.json").write_text(
    json.dumps(report, indent=2) + "\n",
    encoding="utf-8"
)

with (OUT / "diagnostic_cases.csv").open(
    "w", encoding="utf-8", newline=""
) as f:
    writer = csv.DictWriter(
        f, fieldnames=list(results[0])
    )
    writer.writeheader()
    writer.writerows(results)

print("\nPASS: NINE V6 DIAGNOSTIC WINDOWS")
print("Saved:", OUT)
