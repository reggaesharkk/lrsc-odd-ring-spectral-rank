"""Seeded, transparent *size/error* comparison (not a speed benchmark)."""
from __future__ import annotations

import json
import math
import struct
import zlib

from experiments.lrsc_codec.codec import RAW, bitstream_info, decode, encode, relative_l2
from experiments.lrsc_codec.test_codec import lrsc_fixed_target, signals


def rows(tolerance: float = 1e-3):
    cases = signals()
    cases["LRSC-fixed-target"] = lrsc_fixed_target()[1]
    report = []
    for name, samples in cases.items():
        buf64 = RAW.pack(*samples)
        buf32 = struct.pack("<99f", *samples)
        encoded = encode(samples, tolerance)
        info = bitstream_info(encoded)
        report.append({
            "signal": name,
            "float64_bytes": len(buf64),
            "zlib_float64_bytes": len(zlib.compress(buf64, 9)),
            "float32_bytes": len(buf32),
            "zlib_float32_bytes": len(zlib.compress(buf32, 9)),
            "lrcl_mode": info["mode"],
            "lrcl_bytes": len(encoded),
            "ratio_vs_raw_float64": round(len(buf64) / len(encoded), 4),
            "observed_relative_l2": relative_l2(samples, decode(encoded)),
        })
    return report


def main():
    print(json.dumps({
        "research_scope": "experimental conventional Fourier coder; not original LRSC K11 channel certificate",
        "input": "99 finite float64 samples per signal",
        "tolerance": 1e-3,
        "results": rows(),
    }, indent=2))


if __name__ == "__main__":
    main()
