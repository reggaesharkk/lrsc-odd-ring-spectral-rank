#!/usr/bin/env python3
"""Native full-series P10 M2b2 codec comparison; no downloads or installs."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
import platform
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
M2A_ZIP = ROOT / "references/packages/LRSC_P10_M2A_Raw_Signal_Development.zip"
M2B1_ZIP = ROOT / "references/packages/LRSC_P10_M2B1_Spectral_And_Shuffle_Comparison.zip"
M2A_FIXTURES = ROOT / "references/m2a/fixtures"
EXPECTED_M2A = "10a5042fe07d2e7eec83ac7e7d126257bcb50dd4efd40f28a0de2fcebfe04380"
EXPECTED_M2B1 = "3dd9b3b27c420c4b27d3a20e50cf6c2aa67404695520a5b09b7865b96b31b32b"
TAUS = (0.1, 0.01, 0.001, 0.0001, 0.00001)
CRITERIA = ("relL2_only", "joint_relL2_and_range_normalized_Linf")
METHODS = ("zfp_fixed_accuracy", "sz3_abs", "sz3_rel", "fpzip_lossless")
MAGIC = b"P10M2B2\0"
HEADER = struct.Struct("<8sBBBBQQdI")
HEADER_PREFIX = struct.Struct("<8sBBBBQQd")
CODEC_IDS = {"zfp_fixed_accuracy": 1, "sz3_abs": 2, "sz3_rel": 3, "fpzip_lossless": 4}
MODE_IDS = {"zfp_fixed_accuracy": 1, "sz3_abs": 2, "sz3_rel": 3, "fpzip_lossless": 4}
FRAME_VERSION = 1
DTYPE_F64_LE = 1
SEARCH_STEPS = 12
ENV = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def crc(data: bytes) -> int:
    return zlib.crc32(data) & 0xFFFFFFFF


def read_manifest(base: Path, manifest: Path, root_prefix: str = "") -> tuple[int, list[str]]:
    count = 0
    errors: list[str] = []
    for line in manifest.read_text(encoding="utf-8").splitlines():
        parts = line.split(None, 1)
        if len(parts) != 2:
            continue
        expected, relative = parts
        relative = relative.strip().lstrip("*")
        target = base / root_prefix / relative
        count += 1
        if not target.is_file():
            errors.append(f"missing:{target}")
        elif file_sha(target).lower() != expected.lower():
            errors.append(f"hash_mismatch:{target}")
    return count, errors


def verify_inputs() -> tuple[dict[str, dict], dict]:
    if sys.byteorder != "little":
        raise RuntimeError("This benchmark requires little-endian native CLI streams.")
    if file_sha(M2A_ZIP) != EXPECTED_M2A:
        raise RuntimeError("M2a archive hash changed; refusing to proceed.")
    if file_sha(M2B1_ZIP) != EXPECTED_M2B1:
        raise RuntimeError("M2b1 archive hash changed; refusing to proceed.")
    m2a_count, m2a_errors = read_manifest(ROOT / "references/m2a", ROOT / "references/m2a/SHA256SUMS.txt")
    frozen_count, frozen_errors = read_manifest(ROOT / "references/m2a", ROOT / "references/m2a/FROZEN_WIRE_SHA256.txt")
    m2b1_count, m2b1_errors = read_manifest(ROOT / "references/m2b1", ROOT / "references/m2b1/local_evidence/P10_M2B1_SHA256.txt", "local_evidence")
    historical = {}
    historical_errors = []
    for plat in ("windows", "ubuntu"):
        folder = ROOT / "references" / "historical_m2a" / plat
        count, errors = read_manifest(folder, folder / "P10_M2A_EVIDENCE_SHA256.txt")
        historical[plat] = {"verified_entries": count, "status": "PASS" if not errors else "FAIL"}
        historical_errors.extend(errors)
    if any((m2a_errors, frozen_errors, m2b1_errors, historical_errors)):
        raise RuntimeError(f"Reference source manifest failed: {m2a_errors + frozen_errors + m2b1_errors + historical_errors}")
    index = json.loads((M2A_FIXTURES / "index.json").read_text(encoding="utf-8"))
    if len(index) != 13:
        raise RuntimeError(f"Expected 13 fixed fixtures, found {len(index)}")
    for name, entry in index.items():
        path = M2A_FIXTURES / f"{name}.f64"
        b = path.read_bytes()
        if len(b) != int(entry["samples"]) * 8 or sha256(b) != entry["sha256"]:
            raise RuntimeError(f"Fixture hash/length mismatch: {name}")
    audit = {
        "m2a_archive_sha256": file_sha(M2A_ZIP),
        "m2a_expected_sha256": EXPECTED_M2A,
        "m2a_source_manifest_entries_verified": m2a_count,
        "m2a_frozen_wire_entries_verified": frozen_count,
        "m2b1_archive_sha256": file_sha(M2B1_ZIP),
        "m2b1_expected_sha256": EXPECTED_M2B1,
        "m2b1_evidence_manifest_entries_verified": m2b1_count,
        "historical_m2a_evidence_manifests": historical,
        "fixtures_verified": len(index),
        "fixture_hashes": {name: entry["sha256"] for name, entry in sorted(index.items())},
        "source_manifests_status": "PASS",
    }
    return index, audit


def metrics(x: np.ndarray, y: np.ndarray) -> dict[str, float]:
    if x.shape != y.shape or x.ndim != 1:
        raise ValueError("Decoder returned the wrong one-dimensional shape.")
    if not np.isfinite(y).all():
        raise ValueError("Decoder returned a nonfinite value.")
    dx = [float(a) - float(b) for a, b in zip(x, y)]
    l2_error = math.hypot(*dx)
    l2_input = math.hypot(*(float(v) for v in x))
    absmax = max((abs(v) for v in dx), default=0.0)
    value_range = float(np.max(x)) - float(np.min(x))
    rel = l2_error / l2_input if l2_input else (0.0 if l2_error == 0.0 else math.inf)
    nlinf = absmax / value_range if value_range else (0.0 if absmax == 0.0 else math.inf)
    mae = math.fsum(abs(v) for v in dx) / len(dx) if dx else 0.0
    return {"relL2": rel, "normalizedLinf": nlinf, "max_abs": absmax, "MAE": mae}


def passes(m: dict[str, float], tau: float, criterion: str) -> bool:
    if m["relL2"] > tau:
        return False
    return criterion == "relL2_only" or m["normalizedLinf"] <= tau


def frame(payload: bytes, method: str, n: int, parameter: float) -> bytes:
    prefix = HEADER_PREFIX.pack(MAGIC, FRAME_VERSION, CODEC_IDS[method], MODE_IDS[method], DTYPE_F64_LE, n, len(payload), parameter)
    header = prefix + struct.pack("<I", crc(prefix))
    return header + payload + struct.pack("<I", crc(payload))


def unpack_frame(data: bytes, method: str, n: int) -> tuple[bytes, float]:
    if len(data) < HEADER.size + 4:
        raise ValueError("short M2b2 frame")
    magic, version, codec_id, mode_id, dtype_id, samples, payload_len, parameter, header_crc = HEADER.unpack_from(data)
    prefix = data[: HEADER.size - 4]
    if (magic, version, codec_id, mode_id, dtype_id, samples) != (MAGIC, FRAME_VERSION, CODEC_IDS[method], MODE_IDS[method], DTYPE_F64_LE, n):
        raise ValueError("M2b2 header metadata mismatch")
    if crc(prefix) != header_crc or len(data) != HEADER.size + payload_len + 4:
        raise ValueError("M2b2 header CRC or payload length mismatch")
    payload = data[HEADER.size : HEADER.size + payload_len]
    (payload_crc,) = struct.unpack_from("<I", data, HEADER.size + payload_len)
    if crc(payload) != payload_crc:
        raise ValueError("M2b2 payload CRC mismatch")
    return payload, parameter


def tool_paths() -> dict[str, Path]:
    root_bin = ROOT / "native_codecs/bin"
    return {"zfp":root_bin / "zfp", "sz3":root_bin / "sz3", "sz3_api":root_bin / "sz3_m2b2_helper", "fpzip":root_bin / "fpzip"}


def native_encode_decode(method: str, parameter: float, raw_path: Path, n: int, tmp: Path, tools: dict[str, Path]) -> dict:
    payload_path = tmp / "native_payload.bin"
    decoded_path = tmp / "decoded.f64"
    if payload_path.exists(): payload_path.unlink()
    if decoded_path.exists(): decoded_path.unlink()
    pval = format(parameter, ".17g")
    if method == "zfp_fixed_accuracy":
        enc = [str(tools["zfp"]), "-h", "-q", "-d", "-1", str(n), "-a", pval, "-i", str(raw_path), "-z", str(payload_path)]
        dec = [str(tools["zfp"]), "-h", "-q", "-z", str(payload_path), "-o", str(decoded_path)]
    elif method == "sz3_abs":
        enc = [str(tools["sz3_api"]), "encode", "--mode", "ABS", "--error-bound", pval, "--samples", str(n), "--input", str(raw_path), "--output", str(payload_path)]
        dec = [str(tools["sz3_api"]), "decode", "--input", str(payload_path), "--output", str(decoded_path)]
    elif method == "sz3_rel":
        enc = [str(tools["sz3_api"]), "encode", "--mode", "REL", "--error-bound", pval, "--samples", str(n), "--input", str(raw_path), "--output", str(payload_path)]
        dec = [str(tools["sz3_api"]), "decode", "--input", str(payload_path), "--output", str(decoded_path)]
    elif method == "fpzip_lossless":
        # FPZIP's CLI receives the full vector in one dimension, no P10 blocking.
        enc = [str(tools["fpzip"]), "-t", "double", "-i", str(raw_path), "-o", str(payload_path), "-1", str(n), "-p", "64"]
        dec = [str(tools["fpzip"]), "-d", "-t", "double", "-i", str(payload_path), "-o", str(decoded_path), "-1", str(n)]
    else:
        raise ValueError(method)
    t0 = time.perf_counter()
    encp = subprocess.run(enc, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    enc_s = time.perf_counter() - t0
    if encp.returncode != 0 or not payload_path.is_file():
        raise RuntimeError(f"encode failed rc={encp.returncode}: {encp.stderr.decode('utf-8','replace')[-2000:]} command={shlex.join(enc)}")
    t0 = time.perf_counter()
    decp = subprocess.run(dec, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    dec_s = time.perf_counter() - t0
    if decp.returncode != 0 or not decoded_path.is_file():
        raise RuntimeError(f"decode failed rc={decp.returncode}: {decp.stderr.decode('utf-8','replace')[-2000:]} command={shlex.join(dec)}")
    dec_bytes = decoded_path.read_bytes()
    if len(dec_bytes) != n * 8:
        raise RuntimeError(f"native decoder returned {len(dec_bytes)} bytes; expected {n*8}; command={shlex.join(dec)}")
    return {"payload": payload_path.read_bytes(), "decoded": np.frombuffer(dec_bytes, dtype="<f8").copy(), "encode_s": enc_s, "decode_s": dec_s, "encode_command": shlex.join(enc), "decode_command": shlex.join(dec), "encode_stderr": encp.stderr.decode("utf-8", "replace"), "decode_stderr": decp.stderr.decode("utf-8", "replace")}


def parameter_start(x: np.ndarray, tau: float, criterion: str, method: str) -> float:
    n = len(x)
    s = math.hypot(*(float(v) for v in x))
    r = float(np.max(x)) - float(np.min(x))
    abs_seed = tau * s / math.sqrt(n) if s else 0.0
    if criterion != "relL2_only":
        abs_seed = min(abs_seed, tau * r)
    if method == "sz3_rel":
        if r == 0.0:
            return max(tau, 2.0 ** -52)
        return max(abs_seed / r, 2.0 ** -52)
    scale = max(abs(float(np.min(x))), abs(float(np.max(x))), r, s / math.sqrt(n), 1.0)
    return max(abs_seed, scale * 2.0 ** -52)


def search_codec(method: str, x: np.ndarray, raw_path: Path, tau: float, criterion: str, tools: dict[str, Path]) -> dict:
    start = parameter_start(x, tau, criterion, method)
    max_parameter = max(abs(float(np.min(x))), abs(float(np.max(x))), float(np.max(x) - np.min(x)), 1.0) * (2.0 ** 24)
    results: list[tuple[float, dict | None, dict | None, bool]] = []
    candidate_failures: list[dict] = []
    search_s = 0.0

    def test_candidate(parameter: float) -> tuple[float, dict | None, dict | None, bool]:
        nonlocal search_s
        t0 = time.perf_counter()
        try:
            result = native_encode_decode(method, parameter, raw_path, len(x), temp, tools)
        except Exception as exc:
            elapsed = time.perf_counter() - t0
            search_s += elapsed
            candidate_failures.append({
                "parameter": format(parameter, ".17g"),
                "elapsed_seconds": elapsed,
                "error": f"{type(exc).__name__}: {exc}",
            })
            item = (parameter, None, None, False)
            results.append(item)
            return item
        measured = metrics(x, result["decoded"])
        ok = passes(measured, tau, criterion)
        search_s += result["encode_s"] + result["decode_s"]
        item = (parameter, result, measured, ok)
        results.append(item)
        return item

    # Every candidate is judged from an independently decoded native stream.
    # If an extreme starting bound triggers a codec execution error, preserve
    # that attempt and halve the bound before deciding the case is unavailable.
    (ROOT / "temp").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="p10_m2b2_", dir=ROOT / "temp") as temp_name:
        temp = Path(temp_name)
        first = test_candidate(start)
        for _ in range(24):
            if first[1] is not None:
                break
            start /= 2.0
            if start == 0.0:
                break
            first = test_candidate(start)
        if first[1] is None:
            raise RuntimeError(f"No candidate encoded after parameter backoff: {json.dumps(candidate_failures, sort_keys=True)}")
        first_pass = first[3]
        if not first_pass:
            # Shrink the initial sufficient-bound estimate if native rounding
            # or finite-precision details make it fail the measured gate.
            bad = start
            good = None
            for _ in range(24):
                candidate = bad / 2.0
                if candidate == 0.0:
                    break
                item = test_candidate(candidate)
                if item[1] is None:
                    bad = candidate
                    continue
                if item[3]:
                    good = candidate
                    break
                bad = candidate
            if good is None:
                raise RuntimeError("No candidate passed measured error gate")
            # Continue downward refinement to locate the largest passing value.
            lo, hi = good, bad
        else:
            lo = start
            hi = min(max_parameter, start * 2.0)
            for _ in range(24):
                item = test_candidate(hi)
                if item[1] is None or not item[3] or hi >= max_parameter:
                    break
                lo = hi
                hi = min(max_parameter, hi * 2.0)
            if results[-1][3] and results[-1][1] is not None:
                # The range ended without a failing point; retain the best
                # measured passing candidate, with no extrapolation.
                hi = lo
        if hi > lo:
            for _ in range(SEARCH_STEPS):
                mid = (lo + hi) / 2.0
                if mid <= lo or mid >= hi:
                    break
                item = test_candidate(mid)
                if item[1] is not None and item[3]:
                    lo = mid
                else:
                    hi = mid
        passing = [item for item in results if item[1] is not None and item[3]]
        if not passing:
            raise RuntimeError("No measured candidate met the threshold")
        # Among the tested passing points, select the shortest complete native
        # payload; ties resolve by larger codec parameter, then lower SHA-256.
        selected = min(passing, key=lambda item: (len(item[1]["payload"]), -item[0], sha256(item[1]["payload"])))
        return {"parameter": selected[0], "payload": selected[1]["payload"], "metrics": selected[2], "encode_s": selected[1]["encode_s"], "decode_s": selected[1]["decode_s"], "search_s": search_s, "search_candidates": len(results), "search_candidate_failures": candidate_failures, "encode_command": selected[1]["encode_command"], "decode_command": selected[1]["decode_command"], "encode_stderr": selected[1]["encode_stderr"], "decode_stderr": selected[1]["decode_stderr"]}


def run_fpzip(x: np.ndarray, raw_path: Path, tools: dict[str, Path]) -> dict:
    # Lossless stream is invariant across target thresholds and criteria.
    (ROOT / "temp").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="p10_m2b2_fpzip_", dir=ROOT / "temp") as temp_name:
        temp = Path(temp_name)
        result = native_encode_decode("fpzip_lossless", 0.0, raw_path, len(x), temp, tools)
    if result["decoded"].tobytes() != x.tobytes():
        raise RuntimeError("FPZIP lossless did not preserve all original binary64 bits")
    return result


def enumerate_decoder_costs(tools: dict[str, Path]) -> dict:
    costs = {}
    for method, names in {"zfp_fixed_accuracy":["zfp"], "sz3_abs":["sz3_api"], "sz3_rel":["sz3_api"], "fpzip_lossless":["fpzip"]}.items():
        unique = {}
        for name in names:
            p = tools[name].resolve()
            unique[str(p)] = {"path":str(p),"bytes":p.stat().st_size,"sha256":file_sha(p)}
            ldd = subprocess.run(["ldd",str(p)],text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,check=False).stdout
            for line in ldd.splitlines():
                if "=> /" in line:
                    dep = Path(line.split("=>",1)[1].strip().split(" ",1)[0])
                    if dep.is_file(): unique[str(dep)]={"path":str(dep),"bytes":dep.stat().st_size,"sha256":file_sha(dep)}
        costs[method]={"unique_runtime_files":list(unique.values()),"unique_runtime_bytes":sum(v["bytes"] for v in unique.values()),"scope":"CLI executable plus directly resolved shared libraries; Python interpreter and OS are excluded."}
    return costs


def write_json_exclusive(path: Path, data) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")


def json_number(value: float):
    if math.isfinite(value):
        return value
    if value > 0:
        return "Infinity"
    if value < 0:
        return "-Infinity"
    return "NaN"


def run(output: Path) -> None:
    index, audit = verify_inputs()
    if not output.exists():
        output.mkdir(parents=True)
    expected_outputs = ["P10_M2B2_CASES.csv", "P10_M2B2_SUMMARY.json", "P10_M2B2_ENVIRONMENT.json", "P10_M2B2_TECHNICAL_REPORT.md", "P10_M2B2_EVIDENCE_SHA256.txt", "P10_M2B2_STREAM_VERIFICATION.json"]
    conflicts = [name for name in expected_outputs if (output / name).exists()]
    if conflicts:
        raise RuntimeError(f"Refusing to overwrite existing evidence: {conflicts}")
    tools = tool_paths()
    missing = {k:str(v) for k,v in tools.items() if not v.is_file()}
    if missing:
        raise RuntimeError(f"Native codec build missing binaries: {missing}; run BUILD_NATIVE_CODECS_UBUNTU.sh after installation permission.")
    build_path = ROOT / "P10_M2B2_NATIVE_BUILD.json"
    if not build_path.is_file():
        raise RuntimeError("Native build provenance file missing; build and hash all three upstream codecs first.")
    build_record = json.loads(build_path.read_text(encoding="utf-8"))
    for p in tools.values():
        p.chmod(p.stat().st_mode | 0o111)

    cases: list[dict] = []
    verification: list[dict] = []
    stream_root = output / "streams"
    log_root = output / "native_logs"
    stream_root.mkdir(exist_ok=False)
    log_root.mkdir(exist_ok=False)

    for name, meta in sorted(index.items()):
        raw = (M2A_FIXTURES / f"{name}.f64").read_bytes()
        x = np.frombuffer(raw, dtype="<f8").copy()
        raw_path = M2A_FIXTURES / f"{name}.f64"
        series_dir = stream_root / name
        series_dir.mkdir()
        fpzip_result = None
        fpzip_error = None
        try:
            fpzip_result = run_fpzip(x, raw_path, tools)
        except Exception as exc:
            fpzip_error = f"{type(exc).__name__}: {exc}"
        for tau in TAUS:
            for criterion in CRITERIA:
                for method in METHODS:
                    row = {
                        "series": name, "samples": len(x), "criterion": criterion, "tau": tau,
                        "method": method, "status": "not_run", "native_parameter": "",
                        "bytes": "", "bits_per_original_sample": "", "relative_l2": "",
                        "range_normalized_max": "", "MAE": "", "encoding_seconds": "",
                        "decoding_seconds": "", "parameter_search_seconds": "", "search_candidates": "", "encoding_result_reused": (method == "fpzip_lossless"),
                        "framing_bytes": 44, "native_payload_bytes": "", "input_sha256": sha256(raw),
                        "stream_sha256": "", "decoded_sha256": "", "stream_path": "",
                        "encode_command": "", "decode_command": "", "error": ""
                    }
                    try:
                        if method == "fpzip_lossless":
                            if fpzip_result is None:
                                raise RuntimeError(fpzip_error or "FPZIP not available")
                            result = {"parameter":0.0,"payload":fpzip_result["payload"],"metrics":metrics(x,fpzip_result["decoded"]),"encode_s":fpzip_result["encode_s"],"decode_s":fpzip_result["decode_s"],"search_s":0.0,"search_candidates":1,"encode_command":fpzip_result["encode_command"],"decode_command":fpzip_result["decode_command"],"encode_stderr":fpzip_result["encode_stderr"],"decode_stderr":fpzip_result["decode_stderr"]}
                        else:
                            result = search_codec(method, x, raw_path, tau, criterion, tools)
                        framed = frame(result["payload"], method, len(x), result["parameter"])
                        parsed_payload, parsed_parameter = unpack_frame(framed, method, len(x))
                        if parsed_payload != result["payload"] or parsed_parameter != result["parameter"]:
                            raise RuntimeError("outer frame self-check failed")
                        stream_rel = Path("streams") / name / f"{method}__{criterion}__tau_{tau:.5g}.bin"
                        stream_path = output / stream_rel
                        with stream_path.open("xb") as f:
                            f.write(framed)
                        # Independent final decode reads the saved serialized
                        # P10 frame, extracts its checked native payload, and
                        # invokes the external decoder again.
                        (ROOT / "temp").mkdir(exist_ok=True)
                        with tempfile.TemporaryDirectory(prefix="p10_m2b2_verify_", dir=ROOT / "temp") as tmp_name:
                            tmp = Path(tmp_name)
                            payload_path = tmp / "native_payload.bin"
                            decoded_path = tmp / "final_decode.f64"
                            payload_path.write_bytes(parsed_payload)
                            pval = format(parsed_parameter, ".17g")
                            if method == "zfp_fixed_accuracy":
                                dec = [str(tools["zfp"]),"-h","-q","-z",str(payload_path),"-o",str(decoded_path)]
                            elif method in ("sz3_abs","sz3_rel"):
                                dec = [str(tools["sz3_api"]),"decode","--input",str(payload_path),"--output",str(decoded_path)]
                            else:
                                dec = [str(tools["fpzip"]),"-d","-t","double","-i",str(payload_path),"-o",str(decoded_path),"-1",str(len(x))]
                            t0=time.perf_counter(); dp=subprocess.run(dec,env=ENV,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False); final_dec_s=time.perf_counter()-t0
                            if dp.returncode != 0 or not decoded_path.is_file():
                                raise RuntimeError(f"serialized-frame decoder failed rc={dp.returncode}: {dp.stderr.decode('utf-8','replace')[-1500:]}")
                            decoded_bytes=decoded_path.read_bytes()
                            if len(decoded_bytes)!=len(raw): raise RuntimeError("final decoded byte length mismatch")
                            y=np.frombuffer(decoded_bytes,dtype="<f8").copy()
                            final_metrics=metrics(x,y)
                            if not passes(final_metrics,tau,criterion): raise RuntimeError(f"final saved-stream reconstruction failed requested gate: {final_metrics}")
                            if method == "fpzip_lossless" and decoded_bytes != raw: raise RuntimeError("final FPZIP stream failed bitwise input parity")
                        row.update({
                            "status":"PASS", "native_parameter":format(result["parameter"],".17g"),
                            "bytes":len(framed), "bits_per_original_sample":format(8*len(framed)/len(x),".12g"),
                            "relative_l2":format(final_metrics["relL2"],".17g"),
                            "range_normalized_max":format(final_metrics["normalizedLinf"],".17g"),
                            "MAE":format(final_metrics["MAE"],".17g"),
                            "encoding_seconds":format(result["encode_s"],".9g"),
                            "decoding_seconds":format(final_dec_s,".9g"),
                            "parameter_search_seconds":format(result["search_s"],".9g"),
                            "search_candidates":result["search_candidates"],
                            "native_payload_bytes":len(parsed_payload),"stream_sha256":sha256(framed),
                            "decoded_sha256":sha256(decoded_bytes),"stream_path":stream_rel.as_posix(),
                            "encode_command":result["encode_command"],"decode_command":shlex.join(dec),
                            "error":""
                        })
                        verification.append({"series":name,"criterion":criterion,"tau":tau,"method":method,"status":"PASS","stream_sha256":sha256(framed),"decoded_sha256":sha256(decoded_bytes),"decoded_matches_input_bits":decoded_bytes==raw,"relative_l2":json_number(final_metrics["relL2"]),"range_normalized_max":json_number(final_metrics["normalizedLinf"]),"MAE":json_number(final_metrics["MAE"]),"payload_crc32":crc(parsed_payload)})
                        log_dir=log_root/method; log_dir.mkdir(exist_ok=True)
                        log_name=f"{name}__{criterion}__tau_{tau:.5g}.json"
                        write_json_exclusive(log_dir/log_name,{"encode_stderr":result["encode_stderr"],"decode_stderr":dp.stderr.decode("utf-8","replace"),"final_decode_command":shlex.join(dec),"search_candidate_failures":result.get("search_candidate_failures",[])})
                    except Exception as exc:
                        row["status"]="EXECUTION_FAILED"
                        row["error"]=f"{type(exc).__name__}: {exc}"
                        verification.append({"series":name,"criterion":criterion,"tau":tau,"method":method,"status":"EXECUTION_FAILED","error":row["error"]})
                    cases.append(row)
        print(f"Completed {name}: {sum(1 for c in cases if c['series']==name)} rows",flush=True)

    fields=list(cases[0])
    with (output/"P10_M2B2_CASES.csv").open("x",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=fields,lineterminator="\n");writer.writeheader();writer.writerows(cases)
    write_json_exclusive(output/"P10_M2B2_STREAM_VERIFICATION.json",{"rows":verification,"passed":sum(v["status"]=="PASS" for v in verification),"failed":sum(v["status"]!="PASS" for v in verification)})

    successful=[r for r in cases if r["status"]=="PASS"]
    winners=[]
    for tau in TAUS:
        for criterion in CRITERIA:
            totals={m:sum(int(r["bytes"]) for r in successful if r["method"]==m and float(r["tau"])==tau and r["criterion"]==criterion) for m in METHODS}
            complete={m:sum(1 for r in successful if r["method"]==m and float(r["tau"])==tau and r["criterion"]==criterion)==len(index) for m in METHODS}
            valid={m:v for m,v in totals.items() if complete[m]}
            if valid:
                best=min(valid.values()); winner=[m for m,v in valid.items() if v==best]
                winners.append({"tau":tau,"criterion":criterion,"aggregate_bytes":valid,"winner":winner,"winning_bytes":best})
            else:
                winners.append({"tau":tau,"criterion":criterion,"aggregate_bytes":totals,"winner":[],"winning_bytes":None,"status":"no_method_completed_all_13_series"})

    historical={}
    m2b1csv=ROOT/"references/m2b1/local_evidence/P10_M2B1_CASES.csv"
    with m2b1csv.open(newline="",encoding="utf-8") as f:
        old=list(csv.DictReader(f))
    for tau in TAUS:
        for criterion,oldcrit in (("relL2_only","relL2"),("joint_relL2_and_range_normalized_Linf","joint")):
            totals={m:sum(int(r["bytes"]) for r in old if float(r["tau"])==tau and r["criterion"]==oldcrit and r["method"]==m) for m in sorted({r["method"] for r in old})}
            best=min(totals.values())
            historical[f"{tau:g}|{criterion}"]={"aggregate_bytes":totals,"winner":[m for m,v in totals.items() if v==best],"winning_bytes":best,"frozen_evidence_rows":sum(1 for r in old if float(r["tau"])==tau and r["criterion"]==oldcrit)}

    frozen_m2a = {}
    for plat in ("windows", "ubuntu"):
        case_path=ROOT/"references"/"historical_m2a"/plat/"P10_M2A_CASES.csv"
        with case_path.open(newline="",encoding="utf-8") as f:
            m2a_rows=list(csv.DictReader(f))
        primary=[r for r in m2a_rows if r["N"]=="256" and r["criterion"]=="joint" and float(r["tau"])==0.001]
        frozen_m2a[plat]={"primary_N":256,"criterion":"joint","tau":0.001,"aggregate_bytes":{m:sum(int(r["bytes"]) for r in primary if r["method"]==m) for m in ("sparse_curvature","affine_only")},"raw64_wire_bytes":sum(int(r["raw64_wire_bytes"]) for r in primary if r["method"]=="sparse_curvature"),"raw_input_bytes":sum(int(r["raw_input_bytes"]) for r in primary if r["method"]=="sparse_curvature"),"rows":len(primary)}

    environment={
        "run_status":"COMPLETED_WITH_CODEC_CASE_STATUS_REVIEW_REQUIRED" if len(successful)<len(cases) else "COMPLETED",
        "run_timestamp_utc":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
        "host":{"platform":platform.platform(),"machine":platform.machine(),"python":sys.version,"byteorder":sys.byteorder,"numpy":np.__version__},
        "input_audit":audit,"native_build":build_record,
        "codec_binaries":enumerate_decoder_costs(tools),
        "thread_environment":{"OMP_NUM_THREADS":ENV["OMP_NUM_THREADS"],"OPENBLAS_NUM_THREADS":ENV["OPENBLAS_NUM_THREADS"],"MKL_NUM_THREADS":ENV["MKL_NUM_THREADS"]},
        "windows_inventory_observed":{"python":"3.12.10 ARM64","numpy":"2.5.3","scipy":"1.18.1","native_codec_commands":"ZFP/SZ3/FPZIP/Zstandard/Blosc2 not found"},
        "wsl_inventory_observed":{"os":"Ubuntu 26.04.1 LTS","machine":"aarch64","python":"3.14.4","numpy":"2.3.5","scipy":"not installed","zstandard_runtime":"1.5.7+dfsg-3","zfp":"source build recorded above","sz3":"source build recorded above","fpzip":"source build recorded above","blosc2":"not installed; M2b1 evidence retained without rerun"},
        "historical_final_holdouts_accessed":False,"prospective_dataset_downloads":False,"uci_acquisition":False,"github_repository_changes":False,"historical_evidence_modified":False,"p10_frozen":False
    }
    write_json_exclusive(output/"P10_M2B2_ENVIRONMENT.json",environment)
    summary={
        "status":environment["run_status"],"development_only":True,"protocol_frozen":False,
        "series":len(index),"thresholds":list(TAUS),"criteria":list(CRITERIA),"methods":list(METHODS),
        "planned_rows":len(cases),"passed_rows":len(successful),"failed_or_unavailable_rows":len(cases)-len(successful),
        "all_successful_rows_actual_independently_decoded":True,
        "primary_total_input_bytes":sum(int(v["samples"])*8 for v in index.values()),
        "charged_m2b2_outer_frame_bytes":44,"full_series_native_streams":True,
        "aggregate_winners_by_threshold":winners,"frozen_m2a_comparison":frozen_m2a,"frozen_m2b1_comparison":historical,
        "no_final_holdout_access":True,"no_prospective_data":True,"no_LRSC_specific_novelty_or_performance_claim":True
    }
    write_json_exclusive(output/"P10_M2B2_SUMMARY.json",summary)
    report=make_report(summary,environment)
    with (output/"P10_M2B2_TECHNICAL_REPORT.md").open("x",encoding="utf-8",newline="\n") as f: f.write(report)
    write_evidence_manifest(output)
    print(json.dumps(summary,indent=2,allow_nan=False))


def make_report(summary: dict, environment: dict) -> str:
    winners=summary["aggregate_winners_by_threshold"]
    m2a=summary["frozen_m2a_comparison"]
    hist=summary["frozen_m2b1_comparison"]
    out=[
        "# P10-M2b2 technical report",
        "",
        "Status: offline synthetic development evidence only. P10 is not preregistered or frozen. No LRSC-specific novelty or world-class performance claim is made.",
        "",
        "## Scope and fixed inputs",
        "",
        "The benchmark uses the exact 13 little-endian binary64 fixtures from the verified M2a archive. Each codec receives one complete series, including the 258-sample tail fixture. No 256-sample external-codec blocking is used. M2a and M2b1 archives and internal manifests are checked before execution.",
        "",
        "## Methods and accounting",
        "",
        "Methods: ZFP fixed-accuracy, SZ3 ABS, SZ3 REL, and FPZIP lossless. ZFP and FPZIP use the native CLI; SZ3 uses a small C++ wrapper over the pinned upstream v3.3.2 public API because its CLI allocates a fixed 2×input-size output buffer that is too small for the 258-sample full-series case. The wrapper uses the official allocating SZ_compress API and its declared output-size bound; it does not block or alter the data. Every lossy candidate is independently decoded. Native parameters are selected by a deterministic bounded geometric bracket and bisection based on measured decoded reconstruction errors; codec parameter names are never treated as equivalent to the requested relative-L2 thresholds. Each final saved frame is parsed, CRC-checked, independently decoded again, and gated using relative L2 and range-normalized maximum error.",
        "",
        "The serialized output adds a 40-byte metadata header and 4-byte payload CRC to each native stream. Bits/sample use the complete framed output. Decoder runtime distribution costs are reported in the environment JSON separately from stream sizes. Timings include native CLI process launch and file I/O; parameter search time is reported separately. Candidate-level native execution errors and any parameter backoff are retained in the corresponding per-case log.",
        "",
        "## Results",
        "",
        f"Executed {summary['passed_rows']} of {summary['planned_rows']} planned method × series × threshold × criterion cases. The full results and failures are in `P10_M2B2_CASES.csv`; verified saved-stream decode records are in `P10_M2B2_STREAM_VERIFICATION.json`.",
        "",
        "| Threshold | Criterion | Aggregate winner | Winner bytes |",
        "|---:|---|---|---:|",
    ]
    for item in winners:
        who=", ".join(item.get("winner",[])) or "No complete method"
        bytes_value=item.get("winning_bytes")
        out.append(f"| {item['tau']:g} | {item['criterion']} | {who} | {bytes_value if bytes_value is not None else '—'} |")
    recovery = environment.get("post_run_recovery")
    if recovery:
        out += ["", "## Candidate-level recovery", "", f"{recovery['recovered_rows']} rows were recovered using the pinned SZ3 public API wrapper after the upstream CLI failed on the 258-sample input. The wrapper calls SZ3's allocating compression API, which uses the codec's declared output-size bound; the codec, input, and full-series layout were unchanged. First-pass failures are preserved under first_pass/. Recovered candidates, any native candidate errors, parameters, and final decode checks are in P10_M2B2_SZ3_TAIL2_RECOVERY.json."]
    uniform = environment.get("sz3_api_uniformization")
    if uniform:
        out += ["", "## SZ3 implementation consistency", "", f"All {uniform['rows_rerun']} SZ3 ABS/REL rows were rerun through the same pinned public API helper so the 13 full series use one consistent SZ3 implementation path. The earlier complete output and its streams/logs are preserved under pre_api_uniform/."]
    out += ["", "## Frozen M2a comparison", "", "The Windows and Ubuntu M2a evidence folders were copied byte-for-byte into `references/historical_m2a/`; both manifests verify. The platform CSVs are preserved separately and differ as originally supplied, while the primary totals agree.", "", "| Platform evidence | Sparse curvature | Affine-only | Raw64 wire | Raw input |", "|---|---:|---:|---:|---:|"]
    for plat,item in m2a.items():
        out.append(f"| {plat} | {item['aggregate_bytes']['sparse_curvature']} | {item['aggregate_bytes']['affine_only']} | {item['raw64_wire_bytes']} | {item['raw_input_bytes']} |")
    out += ["", "## Frozen M2b1 comparison", "", "The archived M2b1 case CSV is used as-is. Its aggregate bytes are included in `P10_M2B2_SUMMARY.json`; that evidence is not recomputed or altered. M2b1 tested curvature, DST/DCT, shuffled Zstandard/Blosc2 and lossless Zstandard. It did not test ZFP or SZ3.", "", "| Threshold | Criterion | Frozen M2b1 smallest aggregate stream | Bytes |", "|---:|---|---|---:|"]
    for key,item in hist.items():
        tau,criterion=key.split("|",1)
        out.append(f"| {tau} | {criterion} | {', '.join(item['winner'])} | {item['winning_bytes']} |")
    out += ["", "## Environment and reproducibility", "", "Exact source commits, compiler/build settings, binary SHA-256 hashes, runtime dependency sizes, and OS/Python/NumPy versions are in `P10_M2B2_ENVIRONMENT.json` and `P10_M2B2_NATIVE_BUILD.json`. Benchmark commands and stderr logs are preserved under `native_logs/`. Native source checkouts and build directories are kept under this workspace.", "", "## Limitations and next step", "", "These small synthetic signals are previously explored development inputs. The aggregate is specific to this corpus; it does not establish external performance. No historical final holdout was accessed, no prospective datasets were downloaded, no UCI acquisition occurred, and P10 remains development-only. Preserve any failed rows as negative evidence. A next experiment should use a preregistered, independently sourced and legally cleared dataset only after separate authorization and protocol freeze; first retain this native comparison as exploratory and audit exact decoder compatibility and rate/quality curves.", ""]
    return "\n".join(out)


def write_evidence_manifest(output: Path) -> None:
    manifest=output/"P10_M2B2_EVIDENCE_SHA256.txt"
    lines=[]
    for path in sorted(output.rglob("*")):
        if path.is_file() and path != manifest:
            lines.append(f"{file_sha(path)}  {path.relative_to(output).as_posix()}\n")
    with manifest.open("x",encoding="utf-8",newline="\n") as f: f.writelines(lines)


def main() -> None:
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,default=ROOT)
    args=parser.parse_args()
    run(args.output.resolve())


if __name__=="__main__":
    main()
