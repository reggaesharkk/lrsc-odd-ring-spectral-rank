#!/usr/bin/env python3
"""Line-oriented binary RPC for the D:-local WSL Blosc2 4.3.3 runtime."""
from __future__ import annotations

import base64
import json
import sys
import time

import blosc2
import numpy as np

blosc2.set_nthreads(1)

def answer(request: dict) -> dict:
    op = request["op"]
    if op == "hello":
        return {
            "ok": True,
            "blosc2": blosc2.__version__,
            "numpy": np.__version__,
            "python": sys.version.split()[0],
            "platform": sys.platform,
            "roundtrip_check": "worker provides Blosc2 compress/decompress using this interpreter",
        }
    if op == "close":
        return {"ok": True, "close": True}
    payload = base64.b64decode(request["data"], validate=True)
    if op == "compress":
        started = time.perf_counter()
        encoded = blosc2.compress(
            payload,
            typesize=int(request["typesize"]),
            clevel=int(request["clevel"]),
            filter=getattr(blosc2.Filter, request["filter"]),
            codec=getattr(blosc2.Codec, request["codec"]),
        )
        return {
            "ok": True,
            "data": base64.b64encode(encoded).decode("ascii"),
            "codec_seconds": time.perf_counter() - started,
        }
    if op == "decompress":
        started = time.perf_counter()
        decoded = blosc2.decompress(payload)
        return {
            "ok": True,
            "data": base64.b64encode(decoded).decode("ascii"),
            "codec_seconds": time.perf_counter() - started,
        }
    raise ValueError(f"unknown operation: {op}")


def main() -> None:
    for line in sys.stdin:
        try:
            request = json.loads(line)
            result = answer(request)
        except Exception as exc:  # preserve the exception for the calling harness
            result = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
        sys.stdout.write(json.dumps(result, separators=(",", ":")) + "\n")
        sys.stdout.flush()
        if result.get("close"):
            return


if __name__ == "__main__":
    main()
