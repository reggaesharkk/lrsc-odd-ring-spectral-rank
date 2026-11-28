import csv
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np

ROOT = Path(r"D:\2111")
OUT = ROOT / "results/v5"
SOURCE = ROOT / "future_work/lrsc_real_data_v5/independent_decoder.py"

report = json.loads(
    (OUT / "real_data_summary.json").read_text(encoding="utf-8")
)

expected_sha = report["source_hashes"]["independent_decoder"]
actual_sha = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
assert actual_sha == expected_sha, "Decoder source has changed"

spec = importlib.util.spec_from_file_location(
    "independent_decoder_audit", SOURCE
)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

_, columns = mod.model()
D = np.column_stack(columns)

U, singular, _ = np.linalg.svd(D, full_matrices=False)
rank = int(np.sum(singular > singular[0] * 1e-10))
assert rank == 41

basis = U[:, :rank]
assert np.max(np.abs(D.mean(axis=0))) < 1e-12

results = {}

for name, meta in report["datasets"].items():
    filename = meta["source_url"].rsplit("/", 1)[-1]
    path = OUT / "datasets" / filename

    assert hashlib.sha256(path.read_bytes()).hexdigest() == (
        meta["source_sha256"]
    ), f"Dataset SHA256 mismatch: {name}"

    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        data_column = reader.fieldnames[1]
        values = np.array([
            float(row[data_column]) for row in reader
        ], dtype=np.float64)

    floors = []
    residuals = []

    for start in range(0, len(values) - 98, 99):
        x = values[start:start + 99]
        mean = float(x.mean())
        centered = x - mean
        norm = np.linalg.norm(x)

        # Fundamental lower bound without a DC channel.
        dc_floor = np.sqrt(99) * abs(mean) / norm

        # Best approximation using DC plus all LRSC channels.
        projection = basis @ (basis.T @ centered)
        best_error = np.linalg.norm(
            centered - projection
        ) / norm

        floors.append(float(dc_floor))
        residuals.append(float(best_error))

    assert len(floors) == meta["nonoverlapping_windows"]

    results[name] = {
        "windows": len(floors),
        "minimum_missing_dc_error": min(floors),
        "minimum_full_span_error_with_dc": min(residuals),
        "maximum_full_span_error_with_dc": max(residuals),
        "windows_passing_0_001_with_full_span": sum(
            error <= 0.001 for error in residuals
        )
    }

output = {
    "status": "numerical_diagnostic_not_formal_certificate",
    "dictionary_rank": rank,
    "decoder_source_sha256": actual_sha,
    "results": results
}

destination = OUT / "dc_span_audit.json"
destination.write_text(
    json.dumps(output, indent=2) + "\n",
    encoding="utf-8"
)

print(json.dumps(output, indent=2))
print("\nDC AND FULL-SPAN AUDIT COMPLETE")
print("Saved:", destination)
