#!/usr/bin/env python3
"""Rerun all SZ3 cases through one official public-API implementation."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import shlex
import subprocess
import tempfile
import time
import zlib
from pathlib import Path

import numpy as np

from benchmark_m2b2 import (
    CRITERIA, METHODS, ROOT, TAUS, enumerate_decoder_costs, file_sha, frame,
    make_report, metrics, passes, search_codec, tool_paths, unpack_frame,
    verify_inputs, write_evidence_manifest,
)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    index, audit = verify_inputs()
    output = ROOT
    with (output / "P10_M2B2_CASES.csv").open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
        fields = list(rows[0])
    with (output / "P10_M2B2_STREAM_VERIFICATION.json").open(encoding="utf-8") as f:
        verification_doc = json.load(f)
    with (output / "P10_M2B2_SUMMARY.json").open(encoding="utf-8") as f:
        summary = json.load(f)
    with (output / "P10_M2B2_ENVIRONMENT.json").open(encoding="utf-8") as f:
        environment = json.load(f)
    targets = [r for r in rows if r["method"] in ("sz3_abs", "sz3_rel")]
    if len(targets) != 260 or any(r["status"] != "PASS" for r in targets):
        raise RuntimeError(f"Expected 260 already completed SZ3 cases, got {len(targets)}")

    tools = tool_paths()
    raw_cache = {}
    staged = []
    started_all = time.perf_counter()
    for ordinal, old in enumerate(targets, 1):
        name = old["series"]
        if name not in raw_cache:
            raw_path = ROOT / "references/m2a/fixtures" / f"{name}.f64"
            raw = raw_path.read_bytes()
            if digest(raw) != index[name]["sha256"]:
                raise RuntimeError(f"Fixed input hash mismatch: {name}")
            raw_cache[name] = (raw_path, raw, np.frombuffer(raw, dtype="<f8").copy())
        raw_path, raw, x = raw_cache[name]
        tau = float(old["tau"])
        criterion = old["criterion"]
        method = old["method"]
        result = search_codec(method, x, raw_path, tau, criterion, tools)
        framed = frame(result["payload"], method, len(x), result["parameter"])
        payload, parameter = unpack_frame(framed, method, len(x))
        if payload != result["payload"] or parameter != result["parameter"]:
            raise RuntimeError(f"Frame self-check failed: {name} {method} {tau} {criterion}")
        with tempfile.TemporaryDirectory(prefix="p10_m2b2_uniform_", dir=ROOT / "temp") as tmp_name:
            tmp = Path(tmp_name)
            payload_path = tmp / "native_payload.bin"
            decoded_path = tmp / "decoded.f64"
            payload_path.write_bytes(payload)
            dec = [str(tools["sz3_api"]), "decode", "--input", str(payload_path), "--output", str(decoded_path)]
            t0 = time.perf_counter()
            dp = subprocess.run(dec, env=dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1"), stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
            final_decode_s = time.perf_counter() - t0
            if dp.returncode != 0 or not decoded_path.is_file():
                raise RuntimeError(f"Final API frame decode failed for {name}: rc={dp.returncode} {dp.stderr.decode('utf-8','replace')[-1500:]}")
            decoded = decoded_path.read_bytes()
        if len(decoded) != len(raw):
            raise RuntimeError(f"Wrong final output length: {name} {len(decoded)}")
        y = np.frombuffer(decoded, dtype="<f8").copy()
        measured = metrics(x, y)
        if not passes(measured, tau, criterion):
            raise RuntimeError(f"Final API frame failed measured gate: {name} {method} {tau} {criterion} {measured}")

        rel = Path("streams") / name / f"{method}__{criterion}__tau_{tau:.5g}.bin"
        new_row = dict(old)
        new_row.update({
            "status": "PASS",
            "native_parameter": format(result["parameter"], ".17g"),
            "bytes": len(framed),
            "bits_per_original_sample": format(8 * len(framed) / len(x), ".12g"),
            "relative_l2": format(measured["relL2"], ".17g"),
            "range_normalized_max": format(measured["normalizedLinf"], ".17g"),
            "MAE": format(measured["MAE"], ".17g"),
            "encoding_seconds": format(result["encode_s"], ".9g"),
            "decoding_seconds": format(final_decode_s, ".9g"),
            "parameter_search_seconds": format(result["search_s"], ".9g"),
            "search_candidates": result["search_candidates"],
            "native_payload_bytes": len(payload),
            "stream_sha256": digest(framed),
            "decoded_sha256": digest(decoded),
            "stream_path": rel.as_posix(),
            "encode_command": result["encode_command"],
            "decode_command": shlex.join(dec),
            "error": "",
        })
        verify_row = next(v for v in verification_doc["rows"] if v["series"] == name and v["method"] == method and v["criterion"] == criterion and float(v["tau"]) == tau)
        new_verify = {
            "series": name, "criterion": criterion, "tau": tau, "method": method,
            "status": "PASS", "stream_sha256": digest(framed),
            "decoded_sha256": digest(decoded), "decoded_matches_input_bits": decoded == raw,
            "relative_l2": measured["relL2"], "range_normalized_max": measured["normalizedLinf"],
            "MAE": measured["MAE"], "payload_crc32": zlib.crc32(payload) & 0xFFFFFFFF,
        }
        log = {
            "encode_stderr": result["encode_stderr"],
            "decode_stderr": dp.stderr.decode("utf-8", "replace"),
            "final_decode_command": shlex.join(dec),
            "search_candidate_failures": result["search_candidate_failures"],
            "native_implementation": "SZ3 v3.3.2 public C++ API helper with official allocating SZ_compress function",
        }
        staged.append({
            "key": (name, method, criterion, tau),
            "row": new_row,
            "verify": new_verify,
            "frame": framed,
            "log": log,
            "relative_path": rel,
            "log_path": Path("native_logs") / method / f"{name}__{criterion}__tau_{tau:.5g}.json",
            "selected_parameter": format(result["parameter"], ".17g"),
            "bytes": len(framed),
            "candidate_count": result["search_candidates"],
            "candidate_failures": result["search_candidate_failures"],
        })
        if ordinal % 20 == 0:
            print(f"Measured {ordinal}/{len(targets)} SZ3 rows", flush=True)

    row_index = {(r["series"], r["method"], r["criterion"], float(r["tau"])): i for i, r in enumerate(rows)}
    verify_index = {(v["series"], v["method"], v["criterion"], float(v["tau"])): i for i, v in enumerate(verification_doc["rows"])}
    for item in staged:
        key = item["key"]
        rows[row_index[key]] = item["row"]
        verification_doc["rows"][verify_index[key]] = item["verify"]
        with (output / item["relative_path"]).open("wb") as f:
            f.write(item["frame"])
        with (output / item["log_path"]).open("w", encoding="utf-8") as f:
            json.dump(item["log"], f, indent=2, sort_keys=True)
            f.write("\n")

    with (output / "P10_M2B2_CASES.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    verification_doc["passed"] = sum(v["status"] == "PASS" for v in verification_doc["rows"])
    verification_doc["failed"] = sum(v["status"] != "PASS" for v in verification_doc["rows"])
    verification_doc["sz3_implementation_uniformization"] = "All 260 SZ3 ABS/REL rows were rerun through the same official public API helper and decoded from saved frames."
    with (output / "P10_M2B2_STREAM_VERIFICATION.json").open("w", encoding="utf-8") as f:
        json.dump(verification_doc, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")

    successful = [r for r in rows if r["status"] == "PASS"]
    winners = []
    for tau in TAUS:
        for criterion in CRITERIA:
            totals = {m: sum(int(r["bytes"]) for r in successful if r["method"] == m and float(r["tau"]) == tau and r["criterion"] == criterion) for m in METHODS}
            complete = {m: sum(1 for r in successful if r["method"] == m and float(r["tau"]) == tau and r["criterion"] == criterion) == len(index) for m in METHODS}
            valid = {m: v for m, v in totals.items() if complete[m]}
            best = min(valid.values()) if valid else None
            winners.append({"tau": tau, "criterion": criterion, "aggregate_bytes": valid, "winner": [m for m, v in valid.items() if v == best] if valid else [], "winning_bytes": best})
    summary["status"] = "COMPLETED" if len(successful) == len(rows) else "COMPLETED_WITH_CODEC_CASE_STATUS_REVIEW_REQUIRED"
    summary["passed_rows"] = len(successful)
    summary["failed_or_unavailable_rows"] = len(rows) - len(successful)
    summary["aggregate_winners_by_threshold"] = winners
    summary["sz3_api_uniformization"] = "All 260 SZ3 ABS/REL rows use the same official public API helper; pre-uniform output and SZ3 streams are preserved under pre_api_uniform/."
    with (output / "P10_M2B2_SUMMARY.json").open("w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")

    uniform_rows = [{
        "series": item["row"]["series"],
        "method": item["row"]["method"],
        "criterion": item["row"]["criterion"],
        "tau": float(item["row"]["tau"]),
        "selected_parameter": item["selected_parameter"],
        "bytes": item["bytes"],
        "candidate_count": item["candidate_count"],
        "candidate_failures": item["candidate_failures"],
        "stream_sha256": item["row"]["stream_sha256"],
    } for item in staged]
    uniform_doc = {
        "status": "COMPLETED" if len(staged) == 260 else "INCOMPLETE",
        "rows_rerun": len(staged),
        "implementation": "Pinned SZ3 v3.3.2 public C++ API helper; same SZ3 default algorithm, native stream format, full-series input, ABS/REL mode.",
        "upstream_cli_limitation": "The pinned upstream CLI allocates 2*input_bytes; for N=258 the official SZ_compress_size_bound exceeds that cap, causing a pre-compression invalid_argument. This is separately recorded in P10_M2B2_SZ3_CLI_LIMITATION.json.",
        "preserved_pre_uniform_snapshot": "pre_api_uniform/P10_M2B2_SNAPSHOT_SHA256.txt",
        "run_timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "elapsed_seconds": time.perf_counter() - started_all,
        "rows": uniform_rows,
    }
    with (output / "P10_M2B2_SZ3_API_UNIFORMIZATION.json").open("x", encoding="utf-8") as f:
        json.dump(uniform_doc, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")
    environment["run_status"] = summary["status"]
    environment["native_build"] = json.loads((output / "P10_M2B2_NATIVE_BUILD.json").read_text(encoding="utf-8"))
    environment["codec_binaries"] = enumerate_decoder_costs(tools)
    environment["sz3_api_uniformization"] = {"rows_rerun": len(staged), "all_series_and_thresholds_use_same_helper": True, "upstream_cli_limitation_recorded": True}
    environment["wsl_inventory_observed"]["sz3"] = "v3.3.2 official public API helper for all 260 ABS/REL rows; upstream CLI limitation documented."
    with (output / "P10_M2B2_ENVIRONMENT.json").open("w", encoding="utf-8") as f:
        json.dump(environment, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")
    report = make_report(summary, environment)
    with (output / "P10_M2B2_TECHNICAL_REPORT.md").open("w", encoding="utf-8") as f:
        f.write(report)
    (output / "P10_M2B2_EVIDENCE_SHA256.txt").unlink()
    write_evidence_manifest(output)
    print(json.dumps({"status": summary["status"], "passed_rows": summary["passed_rows"], "failed_rows": summary["failed_or_unavailable_rows"], "winners": winners}, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
