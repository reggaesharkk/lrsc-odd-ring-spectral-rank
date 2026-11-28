"""Phase II v2 deterministic, development-only generator."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np

PHASE = Path(__file__).resolve().parents[1]
ROOT = Path(__file__).resolve().parents[3]

OLD = (
    ROOT / "future_work/lrsc_phase2/development/"
    "phase2_generator_v1.py"
)

CONTRACT = PHASE / "EXPERIMENT_CONTRACT_v2.json"
PILOT = PHASE / "PILOT_PROVENANCE.json"

FAMILIES = (
    "masked_redistribution",
    "ungated_transport_control",
    "phase_randomized_control",
)
STEPS = (2, 4, 8, 16)
SEEDS = range(220000, 220008)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_dependencies():
    contract = json.loads(
        CONTRACT.read_text(encoding="utf-8-sig")
    )
    provenance = json.loads(
        PILOT.read_text(encoding="utf-8-sig")
    )

    required = {
        "protocol": "LRSC_PHASE2_v2",
        "status": "DESIGN_LOCK",
        "sample_count": 99,
        "threshold": 0.06,
        "snapshots": list(STEPS),
        "families": list(FAMILIES),
        "development_seed_start": 220000,
        "development_seed_count": 8,
        "final_seed_start": 920000,
        "final_seed_count": 20,
        "development_windows": 96,
        "final_windows": 240,
        "relative_l2_tolerance": 0.001,
        "generate_final_test_now": False,
    }

    for key, value in required.items():
        if contract.get(key) != value:
            raise RuntimeError(
                f"Frozen contract mismatch: {key}"
            )

    if sha(OLD).lower() != (
        provenance["OriginalGeneratorSHA256"].lower()
    ):
        raise RuntimeError(
            "Frozen v1 generator SHA256 mismatch"
        )

    spec = importlib.util.spec_from_file_location(
        "phase2_v1_frozen_generator", OLD
    )
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)

    if old.M != 99:
        raise RuntimeError("Original ring length mismatch")

    return old


OLD_GEN = load_dependencies()


def evolve(initial, threshold, snapshots=STEPS):
    u = np.asarray(initial, dtype=np.float64).copy()
    result = {}

    for step in range(1, max(snapshots) + 1):
        right = np.roll(u, -1)
        left = np.roll(u, 1)

        gate = (
            (np.abs(u-right) > threshold).astype(float)
            if threshold is not None
            else np.ones(99)
        )

        flux = gate * (u-right)

        u = (
            u - 0.08*(flux-np.roll(flux, 1))
            + 0.01*(left-2*u+right)
        )

        if step in snapshots:
            result[step] = u.copy()

    return result


def simulate(seed):
    if int(seed) not in SEEDS:
        raise ValueError(
            "V2-P1 permits development seeds only"
        )

    initial, parameters = OLD_GEN.initial_state(
        int(seed)
    )

    masked = evolve(initial, 0.06)
    ungated = evolve(initial, None)

    phase = {
        step: OLD_GEN.phase_randomize(
            masked[step], int(seed), step
        )
        for step in STEPS
    }

    return {
        "initial": initial,
        "parameters": parameters,
        "signals": dict(zip(
            FAMILIES, (masked, ungated, phase)
        )),
    }


def generate(out):
    out = Path(out)

    data_path = out / "development_windows_v2.npy"
    index_path = out / "development_index_v2.json"

    if data_path.exists() or index_path.exists():
        raise RuntimeError(
            "Development evidence exists; refusing overwrite"
        )

    rows = []
    windows = []
    activity = {family: [] for family in FAMILIES}

    for seed in SEEDS:
        simulation = simulate(seed)

        for family in FAMILIES:
            for step in STEPS:
                x = np.asarray(
                    simulation["signals"][family][step],
                    dtype=np.float64
                )

                if x.shape != (99,) or not np.isfinite(x).all():
                    raise AssertionError("Invalid signal")

                active = np.count_nonzero(
                    np.abs(x-np.roll(x, -1)) > 0.06
                )
                activity[family].append(int(active))

                rows.append({
                    "index": len(windows),
                    "seed": seed,
                    "family": family,
                    "step": step,
                })
                windows.append(x)

    data = np.stack(windows)

    if data.shape != (96, 99):
        raise AssertionError("Incorrect dataset shape")

    out.mkdir(parents=True, exist_ok=True)

    with data_path.open("xb") as f:
        np.save(f, data, allow_pickle=False)

    metadata = {
        "status": "V2_P1_DEVELOPMENT_ONLY",
        "protocol": "LRSC_PHASE2_v2",
        "shape": [96, 99],
        "dtype": str(data.dtype),
        "data_sha256": sha(data_path),
        "generator_sha256": sha(__file__),
        "v1_dependency_sha256": sha(OLD),
        "contract_sha256": sha(CONTRACT),
        "numpy_version": np.__version__,
        "final_test_windows_generated": 0,
        "mean_active_edges_by_family": {
            family: float(np.mean(activity[family]))
            for family in FAMILIES
        },
        "rows": rows,
        "warning": (
            "Seed and step are provenance only. "
            "Do not supply them to candidate encoders."
        ),
    }

    index_path.write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8"
    )

    print("PASS: V2-P1 DEVELOPMENT DATA GENERATED")
    print("Windows:", data.shape[0])
    print("Shape:", data.shape)
    print("Mean active edges:",
          metadata["mean_active_edges_by_family"])
    print("Data SHA256:", metadata["data_sha256"])
    print("FINAL-TEST WINDOWS GENERATED: 0")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--development", action="store_true", required=True
    )
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    generate(args.out)
