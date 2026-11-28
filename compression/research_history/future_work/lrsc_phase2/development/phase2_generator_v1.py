"""LRSC Phase II prospective signal generator v1.

Development-only command-line entry point.
The final evaluation seeds are never generated here.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

M = 99
STEPS = (16, 32, 48, 64)
FAMILIES = (
    "masked_redistribution",
    "ungated_transport_control",
    "phase_randomized_control",
)
DEV_SEEDS = tuple(range(210000, 210008))


def initial_state(seed):
    rng = np.random.default_rng(
        np.random.SeedSequence([seed, 0])
    )

    k = int(rng.choice([3, 7, 17, 49]))
    phi = float(rng.uniform(0, 2*np.pi))
    center = int(rng.integers(0, M))

    n = np.arange(M)
    distance = np.minimum(
        (n-center) % M,
        (center-n) % M
    )

    state = (
        1.0
        + 0.35*np.cos(2*np.pi*k*n/M + phi)
        + 0.20*np.exp(-(distance**2)/32)
        + 0.03*rng.standard_normal(M)
    )

    return state, {
        "k": k,
        "phi": phi,
        "center": center,
    }


def evolve(initial, masked):
    u = initial.copy()
    snapshots = {}

    for step in range(1, 65):
        right = np.roll(u, -1)
        left = np.roll(u, 1)

        gate = (
            (np.abs(u-right) > 0.12).astype(float)
            if masked else np.ones(M)
        )

        flux = gate*(u-right)

        u = (
            u
            - 0.08*(flux-np.roll(flux, 1))
            + 0.01*(left-2*u+right)
        )

        if step in STEPS:
            snapshots[step] = u.copy()

    return snapshots


def phase_randomize(signal, seed, step):
    rng = np.random.default_rng(
        np.random.SeedSequence([seed, 1, step])
    )

    spectrum = np.fft.rfft(signal)
    randomized = spectrum.copy()

    phases = rng.uniform(
        0, 2*np.pi, size=len(spectrum)-1
    )

    # M=99 is odd; all positive-frequency entries
    # outside DC have conjugate partners.
    randomized[1:] = (
        np.abs(spectrum[1:])
        * np.exp(1j*phases)
    )

    return np.fft.irfft(randomized, n=M)


def simulate(seed):
    initial, parameters = initial_state(seed)

    masked = evolve(initial, masked=True)
    ungated = evolve(initial, masked=False)

    randomized = {
        step: phase_randomize(masked[step], seed, step)
        for step in STEPS
    }

    return {
        "parameters": parameters,
        "initial": initial,
        "signals": {
            "masked_redistribution": masked,
            "ungated_transport_control": ungated,
            "phase_randomized_control": randomized,
        },
    }


def generate_development(out):
    phase = Path(__file__).resolve().parents[1]

    contract_path = phase / "EXPERIMENT_CONTRACT_v1.json"
    contract = json.loads(
        contract_path.read_text(encoding="utf-8-sig")
    )

    expected = {
        "protocol": "LRSC_PHASE2_v1",
        "sample_count": M,
        "relative_l2_tolerance": 0.001,
        "development_seed_start": DEV_SEEDS[0],
        "development_seed_count": len(DEV_SEEDS),
        "snapshots": list(STEPS),
        "families": list(FAMILIES),
        "generate_final_test_now": False,
    }

    for key, value in expected.items():
        if contract.get(key) != value:
            raise RuntimeError(
                f"Protocol mismatch: {key}"
            )

    out.mkdir(parents=True, exist_ok=True)

    data_path = out / "development_windows.npy"
    meta_path = out / "development_index.json"

    if data_path.exists() or meta_path.exists():
        raise RuntimeError(
            "Development evidence exists; refusing overwrite"
        )

    windows = []
    rows = []

    for seed in DEV_SEEDS:
        simulation = simulate(seed)

        for family in FAMILIES:
            for step in STEPS:
                signal = simulation["signals"][family][step]

                if signal.shape != (M,):
                    raise AssertionError("Invalid signal shape")

                if not np.isfinite(signal).all():
                    raise AssertionError("Nonfinite signal")

                windows.append(signal.astype(np.float64))

                rows.append({
                    "index": len(windows)-1,
                    "seed": seed,
                    "family": family,
                    "step": step,
                    "parameters": simulation["parameters"],
                })

    array = np.stack(windows)

    if array.shape != (96, 99):
        raise AssertionError("Wrong development shape")

    np.save(data_path, array)

    sha = lambda b: hashlib.sha256(b).hexdigest()

    metadata = {
        "status": "development_only",
        "protocol": "LRSC_PHASE2_v1",
        "shape": list(array.shape),
        "dtype": str(array.dtype),
        "numpy": np.__version__,
        "generator_sha256": sha(Path(__file__).read_bytes()),
        "contract_sha256": sha(contract_path.read_bytes()),
        "data_sha256": sha(data_path.read_bytes()),
        "rows": rows,
        "warning": (
            "Seed and model parameters are provenance only. "
            "Do not pass them to a compressor or decoder."
        ),
    }

    meta_path.write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8"
    )

    print("PASS: DEVELOPMENT DATA GENERATED")
    print("Windows:", array.shape[0])
    print("Shape:", array.shape)
    print("Families:", len(FAMILIES))
    print("Development seeds:", len(DEV_SEEDS))
    print("Final-test windows generated: 0")
    print("Dataset SHA256:", metadata["data_sha256"])
    print("Saved:", data_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--development",
        action="store_true",
        required=True
    )
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    generate_development(Path(args.out))
