#!/usr/bin/env python3
"""Local wire/metric tests using generated vectors only; no research CSV input."""
from __future__ import annotations

import math
import unittest

import numpy as np

from m3b_encoders import crc_corruption_test, decode_selector, encode_constant, encode_piecewise, wrap_selector
from m3b_wire import decode_constant as decode_constant_wire
from m3b_wire import decode_piecewise


class ConstantWireTests(unittest.TestCase):
    def test_scalar_near_constant_roundtrip_and_error(self):
        x = np.full(80, 12.0) + np.linspace(-1e-5, 1e-5, 80)
        stream, info = encode_constant(x, 0.001, False)
        y = np.asarray(decode_constant_wire(stream))
        self.assertEqual(y.shape, x.shape)
        self.assertLessEqual(math.hypot(*(x - y)), 0.001 * math.hypot(*x))
        self.assertEqual(info["raw_blocks"], 0)
        self.assertTrue(crc_corruption_test(stream, decode_constant_wire))

    def test_scalar_raw_fallback_preserves_values(self):
        x = np.sin(np.linspace(0.0, 9.0, 300))
        stream, info = encode_constant(x, 0.001, True)
        y = np.asarray(decode_constant_wire(stream))
        self.assertEqual(y.tobytes(), x.astype("<f8").tobytes())
        self.assertGreater(info["raw_blocks"], 0)


class PiecewiseWireTests(unittest.TestCase):
    def test_piecewise_roundtrip_with_quantized_anchors(self):
        t = np.arange(150, dtype=np.float64)
        x = np.where(t < 60, 0.5 * t + 2.0, 32.0 - 0.1 * (t - 60))
        stream, info = encode_piecewise(x, 0.001, True)
        y = np.asarray(decode_piecewise(stream))
        self.assertEqual(y.shape, x.shape)
        self.assertLessEqual(math.hypot(*(x - y)), 0.001 * math.hypot(*x))
        self.assertTrue(crc_corruption_test(stream, decode_piecewise))
        self.assertLessEqual(max(info["knot_counts"]), 150)

    def test_piecewise_raw_fallback_is_bit_exact(self):
        x = np.sin(np.arange(301, dtype=np.float64) * 0.123456789)
        stream, info = encode_piecewise(x, 0.0, True)
        y = np.asarray(decode_piecewise(stream))
        self.assertEqual(y.tobytes(), x.astype("<f8").tobytes())
        self.assertGreater(info["raw_blocks"], 0)


class SelectorFrameTests(unittest.TestCase):
    def test_shared_mode_frame_and_crc(self):
        payload = b"opaque codec payload"
        frame = wrap_selector(payload, 7)
        mode, decoded = decode_selector(frame)
        self.assertEqual(mode, 7)
        self.assertEqual(decoded, payload)
        corrupt = bytearray(frame)
        corrupt[9] ^= 1
        with self.assertRaises(ValueError):
            decode_selector(bytes(corrupt))


if __name__ == "__main__":
    unittest.main(verbosity=2)
