"""Dependency-free regression tests for experimental LRCL codec."""
import math
import random
import struct
import unittest
import tempfile
from pathlib import Path
from experiments.lrsc_codec.cli import main as cli_main
from experiments.lrsc_codec.lrsc_reference import build as lrsc_build, residual as lrsc_residual, WITNESSES, stencil

from experiments.lrsc_codec.codec import (
    CodecError, HEADER, MAGIC, M, MODE_SPECTRAL32, PAIR, RAW,
    SPECTRAL_PREFIX, bitstream_info, decode, encode, relative_l2,
)


def signals():
    return {
        "zeros": [0.0] * M,
        "constant": [3.25] * M,
        "one-tone": [1.0 + 0.5 * math.cos(2 * math.pi * 7 * t / M)
                     for t in range(M)],
        "near-nyquist": [1.0 + 0.5 * math.cos(2 * math.pi * 49 * t / M)
                         for t in range(M)],
        "two-tone": [0.2 + math.sin(2 * math.pi * 3 * t / M) +
                     0.25 * math.cos(2 * math.pi * 12 * t / M)
                     for t in range(M)],
        "impulse": [1.0 if t == 27 else 0.0 for t in range(M)],
        "random": [random.Random(42 + t).uniform(-1, 1) for t in range(M)],
        "alternating": [(-1.0)**t for t in range(M)],
    }


def lrsc_fixed_target():
    """Reference LRSC *spatial target*, not the 11-channel witness encoding."""
    amplitude, theta, carrier = 0.5, 0.08, 49
    x = [1 + amplitude * math.cos(2 * math.pi * carrier * t / M)
         for t in range(M)]
    j = [x[t] - min(x[(t - 1) % M], x[t], x[(t + 1) % M])
         for t in range(M)]
    c = [0.5 * ((x[t] - x[(t - 1) % M])**2 +
                (x[t] - x[(t + 1) % M])**2) for t in range(M)]
    mask = [value > theta for value in c]
    y = [j[t] * mask[t] for t in range(M)]
    target = [0.5 * (y[(t - 1) % M] + y[(t + 1) % M]) - y[t]
              for t in range(M)]
    return mask, target


class TestCodec(unittest.TestCase):
    def test_round_trip_lossless_exact_bits(self):
        for name, x in signals().items():
            with self.subTest(name=name):
                packed = encode(x, tolerance=0.0)
                self.assertEqual(RAW.pack(*decode(packed)), RAW.pack(*x))
        special = [0.0] * M
        special[0], special[1] = -0.0, 5e-324
        self.assertEqual(RAW.pack(*decode(encode(special, 0))), RAW.pack(*special))

    def test_lossy_numerical_budget_and_determinism(self):
        cases = signals()
        mask, target = lrsc_fixed_target()
        self.assertEqual(sum(mask), 81)
        cases["LRSC-fixed-target"] = target
        for name, x in cases.items():
            with self.subTest(name=name):
                data = encode(x, 1e-3)
                self.assertEqual(data, encode(x, 1e-3))
                decoded = decode(data)
                self.assertLessEqual(relative_l2(x, decoded), 1e-3)
                self.assertLess(len(data), 16 + RAW.size + 1)
                self.assertEqual(bitstream_info(data)["encoded_bytes"], len(data))

    def test_sparse_spectrum_is_compact(self):
        for case in ("zeros", "constant", "one-tone", "near-nyquist", "two-tone"):
            with self.subTest(case=case):
                data = encode(signals()[case], 1e-3)
                self.assertEqual(data[5], MODE_SPECTRAL32)
                self.assertLessEqual(len(data), 16 + 5 + 2 * 9)

    def test_independent_inverse_dft_reference(self):
        # This reconstruction is separate from codec.decode and uses cmath.exp.
        import cmath
        for case in ("one-tone", "near-nyquist", "two-tone", "random"):
            data = encode(signals()[case], 1e-3)
            if data[5] != MODE_SPECTRAL32:
                continue
            body = data[HEADER.size:]
            dc, count = SPECTRAL_PREFIX.unpack_from(body)
            pairs = [PAIR.unpack_from(body, SPECTRAL_PREFIX.size + i * PAIR.size)
                     for i in range(count)]
            recovered = []
            for t in range(M):
                recovered.append(float(dc) + sum(
                    2 * (complex(re, im) * cmath.exp(2j * math.pi * k * t / M)).real
                    for k, re, im in pairs))
            self.assertLess(relative_l2(recovered, decode(data)), 1e-12)

    def test_invalid_inputs(self):
        for x, tol in [([0.0] * 98, 1e-3), ([0.0] * 100, 1e-3),
                       ([math.inf] + [0.0] * 98, 1e-3),
                       ([0.0] * M, -0.1), ([0.0] * M, math.nan)]:
            with self.assertRaises(CodecError):
                encode(x, tol)

    def test_corrupt_header_and_trailing_bytes(self):
        data = encode(signals()["one-tone"], 1e-3)
        for bad in (b"", data[:-1], data + b"extra", b"XXXX" + data[4:],
                    data[:4] + bytes([2]) + data[5:]):
            with self.assertRaises(CodecError):
                decode(bad)
        # Duplicate coordinate and nonfinite coefficient in spectral payload.
        bad = HEADER.pack(MAGIC, 1, MODE_SPECTRAL32, M, 1e-3)
        bad += SPECTRAL_PREFIX.pack(0.0, 2) + PAIR.pack(1, 1., 0.) + PAIR.pack(1, 1., 0.)
        with self.assertRaises(CodecError):
            decode(bad)
        bad = HEADER.pack(MAGIC, 1, MODE_SPECTRAL32, M, 1e-3)
        bad += SPECTRAL_PREFIX.pack(0.0, 1) + PAIR.pack(1, math.nan, 0.)
        with self.assertRaises(CodecError):
            decode(bad)

    def test_original_lrsc_witness_reference(self):
        # Separately reconstruct the frozen operator, NOT the transform coder.
        expected = {0.07: (83, 0.000974040815024211),
                    0.08: (81, 0.000962369127664990),
                    0.09: (79, 0.000947945579)}
        for theta, (active, err) in expected.items():
            with self.subTest(theta=theta):
                model = lrsc_build(theta)
                self.assertEqual(sum(model["mask"]), active)
                reconstructed = [sum(ch[t] for ch in model["channels"])
                                 for t in range(M)]
                self.assertLess(relative_l2(model["target"], reconstructed), 5e-13)
                self.assertAlmostEqual(lrsc_residual(model, WITNESSES[theta]), err, delta=2e-9)

    def test_original_lrsc_rank_one_mask_transition(self):
        old, new = lrsc_build(0.08), lrsc_build(0.07)
        delta = [int(b - a) for a, b in zip(old["mask"], new["mask"])]
        self.assertEqual([i for i, v in enumerate(delta) if v], [41, 58])
        self.assertEqual(max(abs(a - b) for a, b in zip(old["target"], new["target"])), 0.0)
        h = stencil(delta)
        beta = [old["jhat"][0]] + [2 * old["jhat"][r] * math.cos(2 * math.pi * r * 41 / M)
                                    for r in range(1, 50)]
        discrepancy = max(abs(new["channels"][r][t] - old["channels"][r][t] - beta[r] * h[t])
                          for r in range(50) for t in range(M))
        self.assertLess(discrepancy, 1e-12)

    def test_cli_raw_file_round_trip(self):
        x = signals()["one-tone"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            raw = root / "input.f64"
            stream = root / "signal.lrcl"
            recovered = root / "decoded.f64"
            raw.write_bytes(RAW.pack(*x))
            # This is a lossy scientific signal; validate the tolerance.
            self.assertEqual(cli_main(["encode", str(raw), str(stream), "--tolerance", "0.001"]), 0)
            self.assertEqual(cli_main(["decode", str(stream), str(recovered)]), 0)
            self.assertLessEqual(relative_l2(x, RAW.unpack(recovered.read_bytes())), 0.001)
            # Exact mode preserves all raw float64 words.
            self.assertEqual(cli_main(["encode", str(raw), str(stream), "--tolerance", "0"]), 0)
            self.assertEqual(cli_main(["decode", str(stream), str(recovered)]), 0)
            self.assertEqual(raw.read_bytes(), recovered.read_bytes())

    def test_zlib_rejects_extra_trailing_data(self):
        x = [3.25] * M
        data = encode(x, 0.0)
        if data[5] == 1:
            with self.assertRaises(CodecError):
                decode(data + b"x")


if __name__ == "__main__":
    unittest.main()
