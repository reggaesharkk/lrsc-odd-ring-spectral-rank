#!/usr/bin/env python3
"""Run native full-series codecs in the D:-local WSL environment."""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import math
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

os.environ["OMP_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["TMPDIR"] = "/mnt/d/2111/future_work/lrsc_operator_output_v3/p10_m3b_real_regime/temp"

import numpy as np

WORK = Path(__file__).resolve().parents[1]
M2B2_COPY = WORK / "references" / "m2b2_native" / "benchmark_m2b2.py"
M2B2_NATIVE = Path("/mnt/d/2111/future_work/lrsc_operator_output_v3/p10_m2b2")
TOOLS = {
    "zfp": M2B2_NATIVE / "native_codecs" / "bin" / "zfp",
    "sz3_api": M2B2_NATIVE / "native_codecs" / "bin" / "sz3_m2b2_helper",
    "fpzip": M2B2_NATIVE / "native_codecs" / "bin" / "fpzip",
}
METHODS = ("zfp_fixed_accuracy", "sz3_abs", "sz3_rel", "fpzip_lossless")
CRITERIA = ("joint_relL2_and_range_normalized_Linf", "relL2_only")
ALLOWED_TAUS = (0.001, 0.01, 0.0001)


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load_m2b2_module():
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("m2b2_native_pinned", M2B2_COPY)
    if spec is None or spec.loader is None:
        raise RuntimeError("Cannot import the copied M2b2 native procedure.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.ROOT = WORK
    return module


def decode_saved_payload(method: str, payload_path: Path, sample_count: int, temp_dir: Path) -> tuple[np.ndarray, str, str]:
    decoded_path = temp_dir / "final_native_decode.f64"
    if method == "zfp_fixed_accuracy":
        command = [str(TOOLS["zfp"]), "-h", "-q", "-z", str(payload_path), "-o", str(decoded_path)]
    elif method in ("sz3_abs", "sz3_rel"):
        command = [str(TOOLS["sz3_api"]), "decode", "--input", str(payload_path), "--output", str(decoded_path)]
    elif method == "fpzip_lossless":
        command = [str(TOOLS["fpzip"]), "-d", "-t", "double", "-i", str(payload_path), "-o", str(decoded_path), "-1", str(sample_count)]
    else:
        raise ValueError(method)
    result = subprocess.run(command, env=dict(os.environ, OMP_NUM_THREADS="1"), capture_output=True, check=False)
    if result.returncode != 0 or not decoded_path.is_file():
        raise RuntimeError(
            f"saved native decoder failed ({method}, rc={result.returncode}): "
            f"{result.stderr.decode('utf-8', 'replace')[-2000:]}"
        )
    decoded_bytes = decoded_path.read_bytes()
    if len(decoded_bytes) != sample_count * 8:
        raise RuntimeError(f"native decoder length mismatch: {len(decoded_bytes)} != {sample_count * 8}")
    return np.frombuffer(decoded_bytes, dtype="<f8").copy(), " ".join(command), result.stderr.decode("utf-8", "replace")


def safe_name(value: str) -> str:
    return "".join(c if c.isalnum() or c in "_-" else "_" for c in value)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--taus", nargs="+", type=float, required=True)
    args = parser.parse_args()
    taus = tuple(args.taus)
    if not taus or any(tau not in ALLOWED_TAUS for tau in taus):
        raise ValueError(f"taus must be selected from {ALLOWED_TAUS}")

    manifest = json.loads((WORK / "P10_M3B_INPUT_MANIFEST.json").read_text(encoding="utf-8"))
    if manifest["status"] != "PASS_INPUTS_PINNED_AND_PREFIX_COORDINATES_VERIFIED":
        raise RuntimeError("Input audit has not passed.")
    build = json.loads((WORK / "references" / "m2b2_native" / "P10_M2B2_NATIVE_BUILD.json").read_text(encoding="utf-8"))
    expected_tool_hashes = {
        "zfp": build["binaries"]["zfp"]["sha256"],
        "sz3_api": build["binaries"]["sz3_m2b2_helper"]["sha256"],
        "fpzip": build["binaries"]["fpzip"]["sha256"],
    }
    actual_tool_hashes = {}
    for tool_name, tool_path in TOOLS.items():
        if not tool_path.is_file():
            raise RuntimeError(f"Required prebuilt native tool unavailable: {tool_path}")
        actual = sha_file(tool_path)
        if actual != expected_tool_hashes[tool_name]:
            raise RuntimeError(f"Prebuilt tool hash changed: {tool_name}")
        actual_tool_hashes[tool_name] = actual

    m2b2 = load_m2b2_module()
    m2b2_tools = {"zfp": TOOLS["zfp"], "sz3_api": TOOLS["sz3_api"], "fpzip": TOOLS["fpzip"]}
    (WORK / "native_streams").mkdir(exist_ok=True)
    (WORK / "native_logs").mkdir(exist_ok=True)
    (WORK / "temp").mkdir(exist_ok=True)
    case_path = WORK / ("P10_M3B_NATIVE_CASES_TAU_" + format(taus[0], ".0e") + ".csv")
    verification_path = WORK / ("P10_M3B_NATIVE_VERIFICATION_TAU_" + format(taus[0], ".0e") + ".json")
    if case_path.exists() or verification_path.exists():
        raise RuntimeError(f"Native result output already exists for tau set {taus}; refusing overwrite.")

    rows = []
    verification = []
    start_all = time.perf_counter()
    for item in manifest["series"]:
        series_id = item["series_id"]
        x_path = WORK / item["prefix_path"]
        raw_bytes = x_path.read_bytes()
        if sha_bytes(raw_bytes) != item["binary64_le_sha256"]:
            raise RuntimeError(f"Input prefix changed: {series_id}")
        x = np.frombuffer(raw_bytes, dtype="<f8").copy()
        seq_dir = WORK / "native_streams" / series_id
        log_dir = WORK / "native_logs" / series_id
        seq_dir.mkdir(exist_ok=True)
        log_dir.mkdir(exist_ok=True)
        fpzip_result = None
        fpzip_payload_path = None

        for tau in taus:
            # Required primary cases are written first. The caller invokes sensitivity phases only
            # after all tau=0.001 joint and relative-L2 rows from both runners pass their audit.
            for criterion in CRITERIA:
                for method in METHODS:
                    t0 = time.perf_counter()
                    row = {
                        "series_id": series_id,
                        "source_id": item["source_id"],
                        "column": item["column"],
                        "samples": len(x),
                        "criterion": criterion,
                        "tau": tau,
                        "method": method,
                        "full_series_native": True,
                        "framing_bytes": 44,
                        "status": "ERROR",
                        "error": "",
                    }
                    try:
                        if method == "fpzip_lossless":
                            if fpzip_result is None:
                                fpzip_result = m2b2.run_fpzip(x, x_path, m2b2_tools)
                                fpzip_payload_path = seq_dir / "fpzip_lossless.payload.bin"
                                if fpzip_payload_path.exists():
                                    raise RuntimeError(f"Refusing to overwrite {fpzip_payload_path}")
                                fpzip_payload_path.write_bytes(fpzip_result["payload"])
                            result = {
                                "parameter": 0.0,
                                "payload": fpzip_result["payload"],
                                "metrics": m2b2.metrics(x, fpzip_result["decoded"]),
                                "encode_s": fpzip_result["encode_s"],
                                "decode_s": fpzip_result["decode_s"],
                                "search_s": fpzip_result["encode_s"] + fpzip_result["decode_s"],
                                "search_candidates": 1,
                                "search_candidate_failures": [],
                                "encode_command": fpzip_result["encode_command"],
                                "decode_command": fpzip_result["decode_command"],
                                "encoding_result_reused": True,
                            }
                        else:
                            result = m2b2.search_codec(method, x, x_path, tau, criterion, m2b2_tools)

                        payload = result["payload"]
                        parameter = float(result["parameter"])
                        frame = m2b2.frame(payload, method, len(x), parameter)
                        payload_name = f"{method}__{criterion}__tau_{format(tau, '.0e')}.payload.bin"
                        frame_name = f"{method}__{criterion}__tau_{format(tau, '.0e')}.frame.bin"
                        payload_path = fpzip_payload_path if method == "fpzip_lossless" else seq_dir / payload_name
                        if method != "fpzip_lossless":
                            if payload_path.exists():
                                raise RuntimeError(f"Refusing to overwrite {payload_path}")
                            payload_path.write_bytes(payload)
                        frame_path = seq_dir / frame_name
                        if frame_path.exists():
                            raise RuntimeError(f"Refusing to overwrite {frame_path}")
                        frame_path.write_bytes(frame)
                        unpacked, unpacked_parameter = m2b2.unpack_frame(frame_path.read_bytes(), method, len(x))
                        if unpacked != payload or unpacked_parameter != parameter:
                            raise RuntimeError("M2b2 frame did not restore native payload/parameter")

                        with __import__("tempfile").TemporaryDirectory(prefix="m3b_saved_decode_", dir=WORK / "temp") as temp_name:
                            decode_temp = Path(temp_name)
                            stored_payload_path = decode_temp / "stored_payload.bin"
                            stored_payload_path.write_bytes(unpacked)
                            decoded, decode_command, decode_stderr = decode_saved_payload(method, stored_payload_path, len(x), decode_temp)
                            (log_dir / (frame_path.stem + ".decode.stderr.txt")).write_text(decode_stderr, encoding="utf-8")

                        measured = m2b2.metrics(x, decoded)
                        if method == "fpzip_lossless":
                            selected_decoded = np.asarray(fpzip_result["decoded"], dtype="<f8")
                            matches_search = (
                                selected_decoded.shape == decoded.shape
                                and selected_decoded.tobytes() == decoded.tobytes()
                            )
                        else:
                            matches_search = measured == result["metrics"]
                        if not matches_search:
                            raise RuntimeError("independent decode of saved selected stream differed from parameter-search decode")
                        if not m2b2.passes(measured, tau, criterion):
                            raise RuntimeError(f"saved full-series decode fails measured {criterion} gate at tau={tau}")
                        if method == "fpzip_lossless" and decoded.tobytes() != x.tobytes():
                            raise RuntimeError("FPZIP did not preserve original binary64 bits")

                        row.update({
                            "status": "PASS",
                            "native_parameter": format(parameter, ".17g"),
                            "native_payload_bytes": len(payload),
                            "serialized_bytes": len(frame),
                            "bits_per_original_value": 8 * len(frame) / len(x),
                            "relative_l2": measured["relL2"],
                            "range_normalized_max": measured["normalizedLinf"],
                            "max_abs_error": measured["max_abs"],
                            "MAE": measured["MAE"],
                            "encoding_seconds": result["encode_s"],
                            "decoding_seconds": result["decode_s"],
                            "search_seconds": result["search_s"],
                            "search_candidates": result["search_candidates"],
                            "search_candidate_failures": json.dumps(result["search_candidate_failures"], separators=(",", ":")),
                            "encoding_result_reused": result.get("encoding_result_reused", False),
                            "input_sha256": item["binary64_le_sha256"],
                            "native_payload_sha256": sha_bytes(payload),
                            "serialized_stream_sha256": sha_bytes(frame),
                            "decoded_sha256": sha_bytes(decoded.tobytes()),
                            "native_payload_path": payload_path.relative_to(WORK).as_posix(),
                            "stream_path": frame_path.relative_to(WORK).as_posix(),
                            "encode_command": result["encode_command"],
                            "search_decode_command": result["decode_command"],
                            "saved_stream_decode_command": decode_command,
                            "error": "",
                        })
                        verification.append({
                            "series_id": series_id,
                            "method": method,
                            "criterion": criterion,
                            "tau": tau,
                            "status": "PASS",
                            "frame_crc_ok": True,
                            "payload_sha256": sha_bytes(payload),
                            "decoded_matches_search_result": matches_search,
                            "decoded_sha256": sha_bytes(decoded.tobytes()),
                            "decoded_matches_input_bits": decoded.tobytes() == x.tobytes(),
                            "relative_l2": measured["relL2"],
                            "range_normalized_max": measured["normalizedLinf"],
                            "saved_stream_decode_command": decode_command,
                        })
                    except Exception as exc:
                        row.update({
                            "status": "ERROR",
                            "error": f"{type(exc).__name__}: {exc}",
                            "elapsed_wall_seconds": time.perf_counter() - t0,
                        })
                        verification.append({
                            "series_id": series_id,
                            "method": method,
                            "criterion": criterion,
                            "tau": tau,
                            "status": "ERROR",
                            "error": f"{type(exc).__name__}: {exc}",
                        })
                    rows.append(row)
                print(f"NATIVE {series_id} tau={tau:g} criterion={criterion} completed", flush=True)

    fields = sorted({key for row in rows for key in row})
    with case_path.open("x", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    summary = {
        "status": "PASS" if all(row["status"] == "PASS" for row in rows) else "COMPLETED_WITH_ERRORS",
        "phase_taus": list(taus),
        "rows": len(rows),
        "passed": sum(row["status"] == "PASS" for row in rows),
        "failed": sum(row["status"] != "PASS" for row in rows),
        "series": len(manifest["series"]),
        "methods": list(METHODS),
        "criteria": list(CRITERIA),
        "native_full_series": True,
        "m2b2_frame_bytes": 44,
        "tools": {name: {"path": str(path), "sha256": actual_tool_hashes[name]} for name, path in TOOLS.items()},
        "source_commits": {name: item["commit"] for name, item in build["sources"].items()},
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": sys.version.split()[0],
        "numpy": np.__version__,
        "elapsed_seconds": time.perf_counter() - start_all,
        "case_csv": case_path.name,
    }
    verification_doc = {
        "status": summary["status"],
        "rows": len(verification),
        "passed": sum(item["status"] == "PASS" for item in verification),
        "failed": sum(item["status"] != "PASS" for item in verification),
        "cases": verification,
        "summary": summary,
    }
    verification_path.write_text(json.dumps(verification_doc, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in summary.items() if key != "tools"}, indent=2))
    print(f"CASE_CSV={case_path}")
    print(f"VERIFICATION_JSON={verification_path}")


if __name__ == "__main__":
    main()
