"""LRSC V3-P2 prospective development generator.

Produces only operator outputs, not codec side information.
Final-test seed range is deliberately unsupported.
"""
import csv
import hashlib
import json
import platform
import sys
import traceback
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(r"D:\2111")
WORK = ROOT / "future_work/lrsc_operator_output_v3/prospective_p2"
OUT = ROOT / "results/lrsc_operator_output_v3/p2_development"

M = 99
THETA = 0.08
DEV_SEEDS = tuple(range(330000, 330008))
REPLICATES = range(4)
FAMILIES = (
    "lrsc_sparse",
    "generic_sparse",
    "lrsc_rough"
)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def stencil(z):
    return 0.5 * (
        np.roll(z, -1) + np.roll(z, 1)
    ) - z


def source_preimage(x):
    left = np.roll(x, 1)
    right = np.roll(x, -1)

    j = x - np.minimum(
        np.minimum(left, x), right
    )

    stress = 0.5 * (
        (x-left)**2 + (x-right)**2
    )

    return np.where(stress > THETA, j, 0.0)


def generate_case(seed, replicate):
    if seed not in DEV_SEEDS or replicate not in REPLICATES:
        raise ValueError("Development seeds only")

    n = np.arange(M)

    # LRSC source with isolated localized excitations.
    rng = np.random.default_rng(
        np.random.SeedSequence([seed, replicate, 111])
    )

    sparse_x = (
        1.0
        + 0.015*np.cos(
            2*np.pi*7*n/M + rng.uniform(0, 2*np.pi)
        )
    )

    anchors = 5 + 10*np.arange(9)
    count = (2, 4, 6, 8)[replicate]

    positions = (
        rng.choice(anchors, size=count, replace=False)
        + rng.integers(-2, 3, size=count)
    ) % M

    for position in positions:
        distance = np.minimum(
            (n-position) % M,
            (position-n) % M
        )
        amplitude = rng.uniform(0.65, 1.25)
        width = rng.uniform(0.55, 0.90)

        sparse_x = sparse_x + amplitude*np.exp(
            -0.5*(distance/width)**2
        )

    z_sparse = source_preimage(sparse_x)

    # A generic Laplacian control with matching preimage
    # support count and coefficient multiset.
    rng_generic = np.random.default_rng(
        np.random.SeedSequence([seed, replicate, 333])
    )

    coefficients = z_sparse[z_sparse != 0].copy()
    rng_generic.shuffle(coefficients)

    generic_positions = rng_generic.choice(
        M, size=len(coefficients), replace=False
    )

    z_generic = np.zeros(M, dtype=np.float64)
    z_generic[generic_positions] = coefficients

    # LRSC operator applied to a rough, dense source.
    rng_rough = np.random.default_rng(
        np.random.SeedSequence([seed, replicate, 222])
    )

    rough_x = 1.0 + 0.70*rng_rough.standard_normal(M)
    z_rough = source_preimage(rough_x)

    preimages = {
        "lrsc_sparse": z_sparse,
        "generic_sparse": z_generic,
        "lrsc_rough": z_rough,
    }

    outputs = {
        name: stencil(z)
        for name, z in preimages.items()
    }

    return outputs, preimages


def recover_sparse_preimage(y):
    eigen = np.cos(
        2*np.pi*np.arange(M)/M
    ) - 1.0

    frequency = np.fft.fft(y)
    inverse = np.zeros(M, dtype=np.complex128)

    inverse[1:] = frequency[1:]/eigen[1:]

    recovered = np.fft.ifft(inverse).real
    return recovered - np.median(recovered)


def verify_design():
    contract = json.loads(
        (WORK/"V3_P2_CONTRACT.json")
        .read_text(encoding="utf-8-sig")
    )

    required = {
        "protocol": "LRSC_OPERATOR_OUTPUT_V3_P2",
        "sample_count": M,
        "stress_threshold": THETA,
        "families": list(FAMILIES),
        "development_seeds": list(DEV_SEEDS),
        "replicates_per_seed": 4,
        "development_outputs": 96,
        "final_outputs": 240,
        "generate_final_now": False,
    }

    for key, expected in required.items():
        if contract.get(key) != expected:
            raise RuntimeError(
                f"Design contract mismatch: {key}"
            )

    with (WORK/"V3_P2_DESIGN_SHA256.csv").open(
        encoding="utf-8-sig", newline=""
    ) as file:
        entries = list(csv.DictReader(file))

    if len(entries) != 2:
        raise RuntimeError("Invalid design manifest")

    for entry in entries:
        if sha(entry["Path"]).lower() != (
            entry["SHA256"].lower()
        ):
            raise RuntimeError("Design lock mismatch")

    return contract


def main():
    contract = verify_design()

    data_path = OUT/"development_outputs.npy"
    index_path = OUT/"development_index.json"
    summary_path = OUT/"development_summary.json"

    if any(p.exists() for p in (
        data_path, index_path, summary_path
    )):
        raise RuntimeError(
            "Development evidence exists; refusing overwrite"
        )

    data = []
    rows = []
    support_stats = {name: [] for name in FAMILIES}
    maximum_sparse_recovery_error = 0.0

    for seed in DEV_SEEDS:
        for replicate in REPLICATES:
            outputs, preimages = generate_case(
                seed, replicate
            )

            # Deterministic replay.
            repeat, _ = generate_case(seed, replicate)

            for family in FAMILIES:
                y = outputs[family]
                z = preimages[family]

                np.testing.assert_array_equal(
                    y, repeat[family]
                )

                if y.shape != (M,) or not np.isfinite(y).all():
                    raise AssertionError("Invalid output")

                if np.linalg.norm(y) <= 1e-8:
                    raise AssertionError(
                        "Unexpected degenerate output"
                    )

                if abs(float(y.mean())) > 1e-12:
                    raise AssertionError(
                        "Stencil DC conservation failed"
                    )

                # Spectral and spatial operator identities.
                q = np.arange(M)
                eigen = np.cos(2*np.pi*q/M)-1

                spectral = np.fft.ifft(
                    eigen*np.fft.fft(z)
                ).real

                np.testing.assert_allclose(
                    y, spectral, rtol=1e-12, atol=1e-12
                )

                support = int(np.count_nonzero(z))
                support_stats[family].append(support)

                # Recovery must use y alone.
                if family in (
                    "lrsc_sparse", "generic_sparse"
                ):
                    if support >= M/2:
                        raise AssertionError(
                            "Sparse-family majority assumption failed"
                        )

                    recovered = recover_sparse_preimage(y)

                    err = float(
                        np.linalg.norm(recovered-z)
                        / max(np.linalg.norm(z), 1e-15)
                    )

                    maximum_sparse_recovery_error = max(
                        maximum_sparse_recovery_error, err
                    )

                    if err > 1e-10:
                        raise AssertionError(
                            "Source-blind sparse recovery failed"
                        )

                row = {
                    "index": len(data),
                    "seed": seed,
                    "replicate": replicate,
                    "family": family,
                    "output_sha256": hashlib.sha256(
                        np.ascontiguousarray(y).tobytes()
                    ).hexdigest(),
                }

                rows.append(row)
                data.append(y)

    samples = np.stack(data)

    assert samples.shape == (96, M)
    assert samples.dtype == np.float64
    assert len(rows) == 96

    assert Counter(
        r["family"] for r in rows
    ) == {name: 32 for name in FAMILIES}

    assert all(
        len(set(r["output_sha256"] for r in rows)) == 96
        for _ in range(1)
    )

    # Save operator outputs ONLY.
    # The original x and z are not serialized.
    with data_path.open("xb") as file:
        np.save(file, samples, allow_pickle=False)

    index = {
        "status": "V3_P2_DEVELOPMENT_ONLY",
        "shape": [96, 99],
        "dtype": "float64",
        "dataset_sha256": sha(data_path),
        "generator_sha256": sha(Path(__file__)),
        "contract_sha256": sha(
            WORK/"V3_P2_CONTRACT.json"
        ),
        "rows": rows,
        "note": (
            "Seeds, replicate IDs and family labels "
            "are audit metadata, not encoder inputs."
        ),
    }

    index_path.write_text(
        json.dumps(index, indent=2)+"\n",
        encoding="utf-8"
    )

    summary = {
        "status": "V3_P2_DEVELOPMENT_GENERATED",
        "development_outputs": 96,
        "nonzero_outputs": 96,
        "family_counts": dict(Counter(
            r["family"] for r in rows
        )),
        "mean_true_preimage_support": {
            name: float(np.mean(values))
            for name, values in support_stats.items()
        },
        "max_source_blind_sparse_recovery_error": (
            maximum_sparse_recovery_error
        ),
        "final_outputs_generated": 0,
        "original_phase2_final_holdout_accessed": False,
        "numpy_version": np.__version__,
        "platform": platform.platform(),
        "dataset_sha256": sha(data_path),
        "index_sha256": sha(index_path),
        "generator_sha256": sha(Path(__file__)),
        "experimental_scope": (
            "Fresh synthetic development outputs. "
            "Not an independent compression victory."
        ),
    }

    summary_path.write_text(
        json.dumps(summary, indent=2)+"\n",
        encoding="utf-8"
    )

    print(json.dumps(summary, indent=2))
    print("\nPASS: V3-P2 96 NEW DEVELOPMENT OUTPUTS")
    print("Final-test outputs generated: 0")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc(file=sys.stdout)
        sys.exit(1)
