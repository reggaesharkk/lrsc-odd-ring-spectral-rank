#!/usr/bin/env python3
"""Check real SZ3 parameter backoff against tail2 before case recovery."""
import json
import time
from pathlib import Path

import numpy as np

from benchmark_m2b2 import ROOT, search_codec, tool_paths, verify_inputs


index, _ = verify_inputs()
raw_path = ROOT / "references/m2a/fixtures/tail2.f64"
x = np.fromfile(raw_path, dtype="<f8")
results = {}
for method in ("sz3_abs", "sz3_rel"):
    result = search_codec(method, x, raw_path, 0.1, "relL2_only", tool_paths())
    results[method] = {
        "selected_parameter": format(result["parameter"], ".17g"),
        "payload_bytes": len(result["payload"]),
        "metrics": result["metrics"],
        "search_candidates": result["search_candidates"],
        "candidate_failures": result["search_candidate_failures"],
    }
record = {
    "input": "tail2",
    "input_sha256": index["tail2"]["sha256"],
    "samples": len(x),
    "status": "PASS",
    "results": results,
    "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
}
path = ROOT / "P10_M2B2_SZ3_BACKOFF_PREFLIGHT.json"
with path.open("x", encoding="utf-8") as f:
    json.dump(record, f, indent=2, sort_keys=True, allow_nan=False)
    f.write("\n")
print(json.dumps(record, indent=2, sort_keys=True, allow_nan=False))
