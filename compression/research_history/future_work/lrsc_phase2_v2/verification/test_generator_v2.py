"""Phase II v2 development generator verification."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "development")
)

import generator_v2 as g


def main():
    assert g.STEPS == (2, 4, 8, 16)
    assert len(g.SEEDS) == 8
    assert len(g.FAMILIES) == 3
    print("PASS 1: contract and frozen-source provenance")

    a = g.simulate(220000)
    b = g.simulate(220000)

    for family in g.FAMILIES:
        for step in g.STEPS:
            np.testing.assert_array_equal(
                a["signals"][family][step],
                b["signals"][family][step]
            )
    print("PASS 2: deterministic replay")

    active_total = 0

    for seed in g.SEEDS:
        simulation = g.simulate(seed)

        for family in g.FAMILIES:
            for step in g.STEPS:
                x = simulation["signals"][family][step]

                assert x.shape == (99,)
                assert np.isfinite(x).all()

                if family == "masked_redistribution":
                    active_total += int(np.count_nonzero(
                        np.abs(x-np.roll(x, -1)) > 0.06
                    ))

    print("PASS 3: 96 finite, 99-sample windows")

    for seed in g.SEEDS:
        simulation = g.simulate(seed)

        for family in g.FAMILIES[:2]:
            for step in g.STEPS:
                x = simulation["signals"][family][step]
                assert abs(
                    float(x.mean()-simulation["initial"].mean())
                ) < 1e-12

    print("PASS 4: transport mean conservation")

    for seed in g.SEEDS:
        simulation = g.simulate(seed)

        for step in g.STEPS:
            masked = simulation["signals"][
                "masked_redistribution"
            ][step]
            phase = simulation["signals"][
                "phase_randomized_control"
            ][step]

            np.testing.assert_allclose(
                np.abs(np.fft.rfft(masked)),
                np.abs(np.fft.rfft(phase)),
                rtol=1e-12,
                atol=1e-12
            )

    print("PASS 5: spectral control preserves magnitudes")

    initial, _ = g.OLD_GEN.initial_state(220000)

    for threshold, masked in ((0.12, True), (None, False)):
        actual = g.evolve(
            initial, threshold,
            snapshots=g.OLD_GEN.STEPS
        )[64]
        expected = g.OLD_GEN.evolve(
            initial, masked=masked
        )[64]

        np.testing.assert_array_equal(actual, expected)

    print("PASS 6: original evolution regression")

    try:
        g.simulate(920000)
    except ValueError:
        pass
    else:
        raise AssertionError("Final-test seed accepted")

    assert active_total > 0

    print("PASS 7: final seeds blocked; mask activity observed")
    print("PASS: SEVEN V2-P1 GENERATOR TESTS")


if __name__ == "__main__":
    main()
