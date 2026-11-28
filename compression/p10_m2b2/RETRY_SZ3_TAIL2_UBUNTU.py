#!/usr/bin/env python3
"""Retry only first-pass SZ3 tail2 failures with recorded parameter backoff."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import shlex
import subprocess
import tempfile
import time
from pathlib import Path

import numpy as np

from benchmark_m2b2 import (
    CRITERIA,
    METHODS,
    ROOT,
    TAUS,
    file_sha,
    frame,
    enumerate_decoder_costs,
    make_report,
    metrics,
    passes,
    search_codec,
    tool_paths,
    unpack_frame,
    verify_inputs,
    write_evidence_manifest,
)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    output = ROOT
    index, audit = verify_inputs()
    case_path = output / "P10_M2B2_CASES.csv"
    with case_path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
        fields = list(rows[0])
    with (output / "P10_M2B2_STREAM_VERIFICATION.json").open(encoding="utf-8") as f:
        verification_doc = json.load(f)
    with (output / "P10_M2B2_SUMMARY.json").open(encoding="utf-8") as f:
        summary = json.load(f)
    with (output / "P10_M2B2_ENVIRONMENT.json").open(encoding="utf-8") as f:
        environment = json.load(f)
    with (output / "first_pass/P10_M2B2_CASES.csv").open(newline="", encoding="utf-8") as f:
        first_pass_rows = list(csv.DictReader(f))
    initial_failed = [r for r in first_pass_rows if r["status"] == "EXECUTION_FAILED"]
    targets = [r for r in rows if r["status"] == "EXECUTION_FAILED"]
    if len(initial_failed) != 20 or len(targets) != 20:
        raise RuntimeError(f"Expected exactly 20 preserved first-pass failures and 20 current targets; got {len(initial_failed)}, {len(targets)}")
    if any(r["series"] != "tail2" or r["method"] not in ("sz3_abs", "sz3_rel") for r in targets):
        raise RuntimeError("Unexpected failed row; recovery is scoped only to first-pass SZ3 tail2 candidates.")
    (output / "temp").mkdir(exist_ok=True)
    tools = tool_paths()
    raw_path = ROOT / "references/m2a/fixtures/tail2.f64"
    raw = raw_path.read_bytes()
    x = np.frombuffer(raw, dtype="<f8").copy()
    if digest(raw) != index["tail2"]["sha256"] or len(x) != 258:
        raise RuntimeError("tail2 fixed-input hash or sample-count verification failed")

    with (output / "P10_M2B2_SZ3_TAIL2_RECOVERY.json").open("x", encoding="utf-8") as f:
        # Reserve the final recovery record path before mutating result tables.
        f.write("{}\n")

    recovered = []
    for old_row in targets:
        tau = float(old_row["tau"])
        criterion = old_row["criterion"]
        method = old_row["method"]
        result = search_codec(method, x, raw_path, tau, criterion, tools)
        framed = frame(result["payload"], method, len(x), result["parameter"])
        payload, parameter = unpack_frame(framed, method, len(x))
        if payload != result["payload"] or parameter != result["parameter"]:
            raise RuntimeError("Recovered frame failed self-validation")
        relative = Path("streams") / "tail2" / f"{method}__{criterion}__tau_{tau:.5g}.bin"
        stream_path = output / relative
        with stream_path.open("xb") as f:
            f.write(framed)
        with tempfile.TemporaryDirectory(prefix="p10_m2b2_recover_", dir=output / "temp") as tmp_name:
            tmp = Path(tmp_name)
            payload_path = tmp / "native_payload.bin"
            decoded_path = tmp / "decoded.f64"
            payload_path.write_bytes(payload)
            dec = [str(tools["sz3_api"]), "decode", "--input", str(payload_path), "--output", str(decoded_path)]
            started = time.perf_counter()
            decp = subprocess.run(dec, env=dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1"), stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
            final_decode_s = time.perf_counter() - started
            if decp.returncode != 0 or not decoded_path.is_file():
                raise RuntimeError(f"Recovered saved-frame decode failed: rc={decp.returncode} {decp.stderr.decode('utf-8','replace')[-2000:]}")
            decoded = decoded_path.read_bytes()
        if len(decoded) != len(raw):
            raise RuntimeError("Recovered SZ3 output has the wrong length")
        y = np.frombuffer(decoded, dtype="<f8").copy()
        measured = metrics(x, y)
        if not passes(measured, tau, criterion):
            raise RuntimeError(f"Recovered SZ3 stream failed measured gate: {measured}")

        row = next(r for r in rows if r["status"] == "EXECUTION_FAILED" and r["series"] == "tail2" and r["criterion"] == criterion and float(r["tau"]) == tau and r["method"] == method)
        row.update({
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
            "stream_path": relative.as_posix(),
            "encode_command": result["encode_command"],
            "decode_command": shlex.join(dec),
            "error": "",
        })
        verify_row = next(v for v in verification_doc["rows"] if v["status"] == "EXECUTION_FAILED" and v["series"] == "tail2" and v["criterion"] == criterion and float(v["tau"]) == tau and v["method"] == method)
        verify_row.clear()
        verify_row.update({
            "series": "tail2",
            "criterion": criterion,
            "tau": tau,
            "method": method,
            "status": "PASS",
            "stream_sha256": digest(framed),
            "decoded_sha256": digest(decoded),
            "decoded_matches_input_bits": decoded == raw,
            "relative_l2": measured["relL2"],
            "range_normalized_max": measured["normalizedLinf"],
            "MAE": measured["MAE"],
            "payload_crc32": __import__("zlib").crc32(payload) & 0xFFFFFFFF,
        })
        log_path = output / "native_logs" / method / f"tail2__{criterion}__tau_{tau:.5g}.json"
        with log_path.open("x", encoding="utf-8") as f:
            json.dump({
                "encode_stderr": result["encode_stderr"],
                "decode_stderr": decp.stderr.decode("utf-8", "replace"),
                "final_decode_command": shlex.join(dec),
                "search_candidate_failures": result["search_candidate_failures"],
                "recovered_after_initial_error": old_row["error"],
            }, f, indent=2, sort_keys=True)
            f.write("\n")
        recovered.append({
            "series": "tail2",
            "criterion": criterion,
            "tau": tau,
            "method": method,
            "selected_parameter": format(result["parameter"], ".17g"),
            "bytes": len(framed),
            "relative_l2": measured["relL2"],
            "range_normalized_max": measured["normalizedLinf"],
            "MAE": measured["MAE"],
            "candidate_count": result["search_candidates"],
            "candidate_failures": result["search_candidate_failures"],
            "initial_first_pass_error": old_row["error"],
            "stream_sha256": digest(framed),
        })

    # Preserve a verifiable copy of the initial completed run and its failure rows.
    with (output / "first_pass/P10_M2B2_EVIDENCE_SHA256.txt").open("x", encoding="utf-8") as f:
        pass
    snapshot_lines = []
    for p in sorted((output / "first_pass").rglob("*")):
        if p.is_file() and p.name != "P10_M2B2_EVIDENCE_SHA256.txt":
            snapshot_lines.append(f"{file_sha(p)}  {p.relative_to(output / 'first_pass').as_posix()}\n")
    (output / "first_pass/P10_M2B2_EVIDENCE_SHA256.txt").write_text("".join(snapshot_lines), encoding="utf-8")

    with case_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    verification_doc["passed"] = sum(v["status"] == "PASS" for v in verification_doc["rows"])
    verification_doc["failed"] = sum(v["status"] != "PASS" for v in verification_doc["rows"])
    verification_doc["recovery_json"] = "P10_M2B2_SZ3_TAIL2_RECOVERY.json"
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
            if valid:
                best = min(valid.values())
                winners.append({"tau": tau, "criterion": criterion, "aggregate_bytes": valid, "winner": [m for m, v in valid.items() if v == best], "winning_bytes": best})
            else:
                winners.append({"tau": tau, "criterion": criterion, "aggregate_bytes": totals, "winner": [], "winning_bytes": None, "status": "no_method_completed_all_13_series"})
    summary["status"] = "COMPLETED" if len(successful) == len(rows) else "COMPLETED_WITH_CODEC_CASE_STATUS_REVIEW_REQUIRED"
    summary["passed_rows"] = len(successful)
    summary["failed_or_unavailable_rows"] = len(rows) - len(successful)
    summary["aggregate_winners_by_threshold"] = winners
    summary["post_run_recovery"] = "20 initial SZ3 tail2 CLI failures were rerun through the same pinned SZ3 public API with its official output-size bound; exact inputs and codec algorithms unchanged."
    with (output / "P10_M2B2_SUMMARY.json").open("w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")

    recovery_doc = {
        "status": "COMPLETED" if len(recovered) == 20 else "INCOMPLETE",
        "initial_failed_rows_preserved_under": "first_pass/P10_M2B2_CASES.csv",
        "initial_failed_count": len(initial_failed),
        "recovered_count": len(recovered),
        "recovery_method": "Same SZ3 ABS/REL algorithms and exact tail2 fixture; use the official public API allocating compression function after the upstream CLI's fixed 2x input buffer failed. Measured error-gated bracketing and bisection are unchanged; every recovered stream is independently decoded.",
        "recovery_timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "rows": recovered,
    }
    with (output / "P10_M2B2_SZ3_TAIL2_RECOVERY.json").open("w", encoding="utf-8") as f:
        json.dump(recovery_doc, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")
    environment["run_status"] = summary["status"]
    environment["native_build"] = json.loads((output / "P10_M2B2_NATIVE_BUILD.json").read_text(encoding="utf-8"))
    environment["codec_binaries"] = enumerate_decoder_costs(tools)
    environment["wsl_inventory_observed"]["sz3"] = "v3.3.2 official public API wrapper; upstream CLI built but has an insufficient fixed output buffer for the 258-sample tail2 fixture."
    environment["post_run_recovery"] = {
        "recovered_rows": len(recovered),
        "first_pass_failed_rows_preserved": len(initial_failed),
        "cause": "SZ3 v3.3.2 CLI allocates 2 * input_bytes for compressed output; SZ_compress_size_bound exceeds this for N=258 and the CLI throws 'The buffer for compressed data is not large enough.' before compression.",
        "action": "Use the same pinned SZ3 public API wrapper and its official allocating compression call; candidate errors and final independent decode are recorded.",
    }
    with (output / "P10_M2B2_ENVIRONMENT.json").open("w", encoding="utf-8") as f:
        json.dump(environment, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")
    report = make_report(summary, environment)
    with (output / "P10_M2B2_TECHNICAL_REPORT.md").open("w", encoding="utf-8") as f:
        f.write(report)
    (output / "P10_M2B2_EVIDENCE_SHA256.txt").unlink()
    write_evidence_manifest(output)
    print(json.dumps({"summary_status": summary["status"], "passed_rows": summary["passed_rows"], "failed_rows": summary["failed_or_unavailable_rows"], "winners": winners}, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
