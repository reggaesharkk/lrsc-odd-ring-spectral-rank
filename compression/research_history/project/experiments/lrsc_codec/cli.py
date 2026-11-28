"""Minimal CLI for the experimental 99 x float64 LRCL bitstream."""
from __future__ import annotations

import argparse
import json
import struct
from pathlib import Path

from experiments.lrsc_codec.codec import RAW, CodecError, bitstream_info, decode, encode


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Research-only 99-sample LRCL codec")
    sub = parser.add_subparsers(dest="action", required=True)
    enc = sub.add_parser("encode", help="Read 99 little-endian float64 samples")
    enc.add_argument("input", type=Path)
    enc.add_argument("output", type=Path)
    enc.add_argument("--tolerance", type=float, default=1e-3)
    dec = sub.add_parser("decode", help="Decode to 99 little-endian float64 samples")
    dec.add_argument("input", type=Path)
    dec.add_argument("output", type=Path)
    info = sub.add_parser("inspect", help="Validate format and display bitstream information")
    info.add_argument("input", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.action == "encode":
            raw = args.input.read_bytes()
            if len(raw) != RAW.size:
                raise CodecError(f"input must contain exactly {RAW.size} bytes")
            stream = encode(RAW.unpack(raw), tolerance=args.tolerance)
            args.output.write_bytes(stream)
            print(json.dumps(bitstream_info(stream), indent=2))
        elif args.action == "decode":
            samples = decode(args.input.read_bytes())
            args.output.write_bytes(RAW.pack(*samples))
        elif args.action == "inspect":
            print(json.dumps(bitstream_info(args.input.read_bytes()), indent=2))
    except (CodecError, OSError, struct.error) as exc:
        parser.exit(2, f"error: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
