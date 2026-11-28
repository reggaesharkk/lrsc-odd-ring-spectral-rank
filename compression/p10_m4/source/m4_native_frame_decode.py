"""Independently decode an M2b2 native frame selected by the M4 wrapper.

This helper is invoked only by the post-approval WSL evaluation path. The
preflight test suite never invokes it or a native codec.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np

METHODS = {"zfp_fixed_accuracy", "sz3_abs", "sz3_rel", "fpzip_lossless"}


def load_m2b2(path: Path):
    spec = importlib.util.spec_from_file_location("m4_pinned_m2b2_frame", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load pinned M2b2 implementation: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--method", required=True)
    parser.add_argument("--input-frame", type=Path, required=True)
    parser.add_argument("--output-f64", type=Path, required=True)
    parser.add_argument("--samples", type=int, required=True)
    parser.add_argument("--m2b2-root", type=Path, required=True)
    args = parser.parse_args()
    if args.method not in METHODS or args.samples <= 0:
        raise ValueError("unsupported native method or invalid sample count")
    engine_root = Path(__file__).resolve().parents[1]
    module = load_m2b2(engine_root / "references" / "m2b2_native" / "benchmark_m2b2.py")
    module.ROOT = args.m2b2_root.resolve()
    frame = args.input_frame.read_bytes()
    payload, parameter = module.unpack_frame(frame, args.method, args.samples)
    tools = module.tool_paths()
    for name in ("zfp", "sz3_api", "fpzip"):
        if not tools[name].is_file():
            raise RuntimeError(f"pinned native executable unavailable: {tools[name]}")
    args.output_f64.parent.mkdir(parents=True, exist_ok=True)
    (engine_root / "temp").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="m4_native_decode_", dir=engine_root / "temp") as td:
        temp = Path(td)
        payload_path = temp / "native_payload.bin"
        payload_path.write_bytes(payload)
        if args.method == "zfp_fixed_accuracy":
            command = [str(tools["zfp"]), "-h", "-q", "-z", str(payload_path), "-o", str(args.output_f64)]
        elif args.method in ("sz3_abs", "sz3_rel"):
            command = [str(tools["sz3_api"]), "decode", "--input", str(payload_path), "--output", str(args.output_f64)]
        else:
            command = [str(tools["fpzip"]), "-d", "-t", "double", "-i", str(payload_path), "-o", str(args.output_f64), "-1", str(args.samples)]
        env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
        result = subprocess.run(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        if result.returncode != 0 or not args.output_f64.is_file():
            raise RuntimeError(f"native decoder failed rc={result.returncode}: {result.stderr.decode('utf-8','replace')[-2000:]}")
    decoded = args.output_f64.read_bytes()
    if len(decoded) != args.samples * 8:
        raise RuntimeError(f"decoded byte length {len(decoded)} != expected {args.samples*8}")
    values = np.frombuffer(decoded, dtype="<f8")
    if not np.isfinite(values).all():
        raise RuntimeError("native decoder produced nonfinite output")
    print(json.dumps({"status": "PASS", "method": args.method, "samples": args.samples,
                      "m2b2_parameter": format(parameter, ".17g"),
                      "decoded_sha256": hashlib.sha256(decoded).hexdigest(),
                      "decoded_bytes": len(decoded)}, sort_keys=True))


if __name__ == "__main__":
    main()
