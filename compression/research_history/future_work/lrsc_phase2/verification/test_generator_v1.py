"""LRSC Phase II generator validation tests."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "development")
)

import phase2_generator_v1 as g


class GeneratorTests(unittest.TestCase):

    def test_configuration(self):
        self.assertEqual(g.M, 99)
        self.assertEqual(g.STEPS, (16, 32, 48, 64))
        self.assertEqual(len(g.DEV_SEEDS), 8)
        self.assertEqual(len(g.FAMILIES), 3)

    def test_determinism(self):
        a = g.simulate(210000)
        b = g.simulate(210000)

        for family in g.FAMILIES:
            for step in g.STEPS:
                np.testing.assert_array_equal(
                    a["signals"][family][step],
                    b["signals"][family][step]
                )

    def test_shape_and_finiteness(self):
        for seed in g.DEV_SEEDS:
            result = g.simulate(seed)

            for family in g.FAMILIES:
                for step in g.STEPS:
                    x = result["signals"][family][step]
                    self.assertEqual(x.shape, (99,))
                    self.assertTrue(np.isfinite(x).all())

    def test_transport_conserves_mean(self):
        result = g.simulate(210000)
        initial_mean = result["initial"].mean()

        for family in (
            "masked_redistribution",
            "ungated_transport_control"
        ):
            for step in g.STEPS:
                mean = result["signals"][family][step].mean()
                self.assertLess(
                    abs(mean-initial_mean), 1e-12
                )

    def test_phase_control_preserves_spectrum(self):
        result = g.simulate(210001)

        for step in g.STEPS:
            masked = result["signals"][
                "masked_redistribution"
            ][step]

            control = result["signals"][
                "phase_randomized_control"
            ][step]

            np.testing.assert_allclose(
                np.abs(np.fft.rfft(masked)),
                np.abs(np.fft.rfft(control)),
                rtol=1e-12,
                atol=1e-12,
            )

    def test_mask_changes_dynamics(self):
        differences = []

        for seed in g.DEV_SEEDS:
            result = g.simulate(seed)
            differences.append(np.linalg.norm(
                result["signals"][
                    "masked_redistribution"
                ][64]
                -
                result["signals"][
                    "ungated_transport_control"
                ][64]
            ))

        self.assertGreater(max(differences), 1e-6)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(
        GeneratorTests
    )

    result = unittest.TextTestRunner(
        stream=sys.stdout,
        verbosity=2
    ).run(suite)

    sys.exit(0 if result.wasSuccessful() else 1)
