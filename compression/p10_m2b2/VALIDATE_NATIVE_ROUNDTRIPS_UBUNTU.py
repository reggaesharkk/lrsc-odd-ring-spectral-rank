#!/usr/bin/env python3
"""Exercise independently decoded native CLI streams before the full grid."""
import json
import math
import time
from pathlib import Path

import numpy as np

from benchmark_m2b2 import METHODS, ROOT, metrics, native_encode_decode, tool_paths, verify_inputs


def main():
    index, audit = verify_inputs()
    name = sorted(index)[0]
    entry = index[name]
    raw_path = ROOT / "references/m2a/fixtures" / f"{name}.f64"
    x = np.fromfile(raw_path, dtype="<f8")
    scale = max(float(np.max(x)) - float(np.min(x)), 1.0)
    params = {
        "zfp_fixed_accuracy": scale * 1e-5,
        "sz3_abs": scale * 1e-5,
        "sz3_rel": 1e-5,
        "fpzip_lossless": 0.0,
    }
    tools = tool_paths()
    out = {"input_name": name, "input_sha256": entry["sha256"], "samples": len(x), "source_audit": audit, "methods": {}}
    temp_root = ROOT / "temp"
    temp_root.mkdir(exist_ok=True)
    for ordinal, method in enumerate(METHODS):
        temp = temp_root / f"preflight_{ordinal}_{time.time_ns()}"
        temp.mkdir(exist_ok=False)
        result = native_encode_decode(method, params[method], raw_path, len(x), temp, tools)
        measured = metrics(x, result["decoded"])
        exact = result["decoded"].tobytes() == x.tobytes()
        if method == "fpzip_lossless" and not exact:
            raise RuntimeError("FPZIP full-precision stream did not reproduce original bytes")
        out["methods"][method] = {
            "parameter": params[method],
            "native_payload_bytes": len(result["payload"]),
            "independently_decoded": True,
            "exact_byte_parity": exact,
            "metrics": measured,
            "encode_seconds": result["encode_s"],
            "decode_seconds": result["decode_s"],
            "encode_command": result["encode_command"],
            "decode_command": result["decode_command"],
            "encode_stderr": result["encode_stderr"],
            "decode_stderr": result["decode_stderr"],
            "payload_sha256": __import__("hashlib").sha256(result["payload"]).hexdigest(),
        }
        for path in temp.iterdir():
            path.unlink()
        temp.rmdir()
    out["preflight_status"] = "PASS"
    out["run_timestamp_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    dest = ROOT / "P10_M2B2_NATIVE_ROUNDTRIP_PREFLIGHT.json"
    with dest.open("x", encoding="utf-8") as f:
        json.dump(out, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")
    print(json.dumps(out, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
