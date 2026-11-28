"""Post-approval staged evaluator. No downloader is implemented here.

The program refuses to inspect a source staging directory unless the
candidate checksum manifest, separate user/reviewer receipt, and post-download
source custody receipt all match. It then runs unchanged M3b candidates and
adds the C*/D* matched selector envelopes. This script is not run in pre-freeze.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import os
import shlex
import shutil
import subprocess
import sys
import time
import struct
import uuid
from datetime import datetime, timezone
from pathlib import Path

from m4_harness import MODE_IDS

# Keep the mode families explicit and match the pinned M3b/M2b2 source names.
NATIVE_METHODS = ("zfp_fixed_accuracy", "sz3_abs", "sz3_rel", "fpzip_lossless")
CLASSICAL_METHODS = (
    "dst", "dst_outer_zstd", "dct", "dct_outer_zstd", "affine", "affine_outer_zstd",
    "constant_near_constant", "constant_near_constant_outer_zstd", "sparse_curvature",
    "sparse_curvature_outer_zstd", "piecewise_linear", "piecewise_linear_outer_zstd",
    "dense_shuffle_zstd", "dense_shuffle_zstd_outer_zstd", "lossless_zstd", "lossless_zstd_outer_zstd",
)
EXPECTED_DIRECT_METHODS = set(CLASSICAL_METHODS) | set(NATIVE_METHODS)
M3B_ROOT = Path(r"D:\2111\future_work\lrsc_operator_output_v3\p10_m3b_real_regime")
M2B2_ROOT = Path(r"D:\2111\future_work\lrsc_operator_output_v3\p10_m2b2")
TIMEOUT_SECONDS = 43_200

from m4_harness import (
    ROOT, TAU, CRITERIA, EXPECTED_CHANNELS, AuthorizationRequired, PreflightError, authorize_evaluation,
    build_future_input_manifest, parse_authorized_stage, select_star_from_evidence,
    error_metrics, require_approved_freeze_receipt, sha256_bytes, sha256_file,
    verify_parsed_object_set, verify_saved_selector_stream, verify_source_receipt,
)
from m4_runtime_pins import verify_fresh_runtime


def _wsl_path(path: Path) -> str:
    resolved = path.resolve()
    if resolved.drive.upper() != "D:":
        raise PreflightError(f"WSL runner path must be under D:, got {resolved}")
    rel = resolved.relative_to(Path("D:\\"))
    return "/mnt/d/" + rel.as_posix()


def _native_wsl_command(wsl_engine: str, wsl_python: str, wsl_script: str,
                        script_args: list[str], tmpdir: str | None = None) -> list[str]:
    """Launch pinned native tools in a bounded WSL scope and exact M2b2 library order."""
    library_dirs = (
        "native_build/zfp/lib", "native_build/fpzip/lib", "native_build/sz3/lib",
        "native_codecs/zfp/lib", "native_codecs/fpzip/lib", "native_codecs/sz3/lib",
    )
    prefix = ":".join(_wsl_path(M2B2_ROOT / rel.replace("/", "\\")) for rel in library_dirs)
    statements = [
        f"cd {shlex.quote(wsl_engine)}",
        "unset LD_PRELOAD LD_AUDIT PYTHONPATH PYTHONHOME",
        "export OMP_NUM_THREADS=1",
        "export OPENBLAS_NUM_THREADS=1",
        "export MKL_NUM_THREADS=1",
        f"export LD_LIBRARY_PATH={shlex.quote(prefix)}",
        "export PYTHONNOUSERSITE=1",
        "export PYTHONDONTWRITEBYTECODE=1",
    ]
    if tmpdir is not None:
        statements.append(f"export LRSC_M4_TMPDIR={shlex.quote(tmpdir)}")
    command = " ".join(shlex.quote(part) for part in [wsl_python, wsl_script, *script_args])
    statements.append("exec " + command)
    limits = json.loads((ROOT / "P10_M4_RESOURCE_LIMITS.json").read_text(encoding="utf-8"))
    memory_bytes = int(limits["wsl_cgroup_memory_max_bytes"])
    tasks_max = int(limits["wsl_tasks_max"])
    script = "; ".join(statements)
    return [
        "wsl.exe", "--cd", wsl_engine, "/usr/bin/systemd-run", "--user", "--scope",
        "--property=MemoryMax=" + str(memory_bytes),
        "--property=MemorySwapMax=0",
        "--property=TasksMax=" + str(tasks_max), "--",
        "/usr/bin/env", "-u", "LD_PRELOAD", "-u", "LD_AUDIT", "-u", "LD_LIBRARY_PATH",
        "-u", "PYTHONPATH", "-u", "PYTHONHOME",
        "/bin/bash", "--noprofile", "--norc", "-c", script,
    ]


def _remaining_seconds(deadline: float) -> int:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("P10-M4 total run limit of 12 hours was reached")
    return max(1, int(remaining))


def _copy_engine_sources(engine: Path) -> None:
    refs = engine / "references"
    scripts = engine / "scripts"
    scripts.mkdir(parents=True, exist_ok=False)
    refs.mkdir(parents=True, exist_ok=False)
    for name in ("run_classical_m3b.py", "run_native_m3b.py", "m3b_encoders.py", "m3b_wire.py",
                 "blosc2_worker.py"):
        shutil.copy2(ROOT / "references" / "m3b" / "scripts" / name, scripts / name)
    shutil.copy2(ROOT / "scripts" / "m4_blosc2_remote.py", scripts / "blosc2_remote.py")
    shutil.copy2(ROOT / "P10_M4_RESOURCE_LIMITS.json", engine / "P10_M4_RESOURCE_LIMITS.json")
    shutil.copy2(ROOT / "scripts" / "run_native_m3b_m4.py", scripts / "run_native_m3b_m4.py")
    shutil.copy2(ROOT / "scripts" / "m4_native_frame_decode.py", scripts / "m4_native_frame_decode.py")
    shutil.copy2(ROOT / "references" / "m3b" / "P10_M3B_PIECEWISE_PREDECLARATION.md",
                 refs / "P10_M3B_PIECEWISE_PREDECLARATION.md")
    for source_name, target_name in (("frozen_m2a", "frozen_m2a"),
                                     ("frozen_m2b1", "frozen_m2b1"),
                                     ("m2b2_native", "m2b2_native")):
        source = ROOT / "references" / "m3b" / source_name
        shutil.copytree(source, refs / target_name)


def _prepare_engine_output_dirs(engine: Path) -> None:
    """Create documented result parents before the frozen runners write files."""
    for name in ("streams", "native_streams", "native_logs", "temp"):
        (engine / name).mkdir(exist_ok=True)


def _run_and_log(command: list[str], cwd: Path, log_path: Path, timeout: int,
                 env_overrides: dict[str, str] | None = None) -> None:
    system_root = os.environ.get("SystemRoot", r"C:\Windows")
    controlled_path = [
        str(M3B_ROOT / "venv" / "Scripts"),
        str(Path(system_root) / "System32"),
        system_root,
        str(Path(system_root) / "System32" / "Wbem"),
    ]
    temp_root = ROOT / "temp"
    temp_root.mkdir(parents=True, exist_ok=True)
    env = {
        "SystemRoot": system_root,
        "WINDIR": system_root,
        "COMSPEC": str(Path(system_root) / "System32" / "cmd.exe"),
        "PATH": ";".join(controlled_path),
        "TEMP": str(temp_root),
        "TMP": str(temp_root),
        "TMPDIR": str(temp_root),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONNOUSERSITE": "1",
        "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
    }
    if env_overrides:
        env.update(env_overrides)
    started = time.perf_counter()
    try:
        result = subprocess.run(command, cwd=cwd, env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, check=False, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        log_path.write_bytes((exc.stdout or b"") + b"\nP10-M4 controller timeout exceeded; checkpoint retained.\n")
        raise RuntimeError(f"timed out after {timeout}s: {command[0]}") from exc
    elapsed = time.perf_counter() - started
    log_path.write_bytes(result.stdout or b"")
    if result.returncode != 0:
        tail = (result.stdout or b"").decode("utf-8", "replace")[-3000:]
        raise RuntimeError(f"runner exited {result.returncode} after {elapsed:.3f}s; see {log_path}\n{tail}")


def _import_classical(engine: Path):
    scripts = engine / "scripts"
    frozen_m2a = engine / "references" / "frozen_m2a"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    if str(frozen_m2a) not in sys.path:
        sys.path.insert(0, str(frozen_m2a))
    spec = importlib.util.spec_from_file_location("m4_engine_classical", scripts / "run_classical_m3b.py")
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load copied frozen M3b classical runner")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    import m2_codec
    import wire_decoder as m2a_wire
    return module, m2_codec, m2a_wire


def _read_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _normalize_candidate_row(row: dict[str, str], family: str, engine: Path) -> dict[str, object]:
    if family == "native":
        size = int(row["serialized_bytes"])
        stream_hash = row["serialized_stream_sha256"]
        framing = int(row.get("framing_bytes", "44") or 44)
        payload_bytes = int(row["native_payload_bytes"])
    else:
        size = int(row["bytes"])
        stream_hash = row["stream_sha256"]
        framing = int(row.get("framing_bytes", 0) or 0)
        payload_bytes = int(row.get("native_payload_bytes", 0) or 0)
    path = (engine / row["stream_path"]).resolve()
    if engine.resolve() not in path.parents or not path.is_file():
        raise PreflightError(f"candidate stream missing or outside M4 run: {row['stream_path']}")
    data = path.read_bytes()
    if len(data) != size or sha256_bytes(data) != stream_hash.lower():
        raise PreflightError(f"candidate stream hash/byte-count mismatch: {row['stream_path']}")
    normalized = dict(row)
    normalized.update({"bytes": size, "stream_sha256": stream_hash.lower(), "framing_bytes": framing,
                       "native_payload_bytes": payload_bytes, "stream": data, "family": family})
    return normalized


def _decode_native(method: str, frame: bytes, samples: int, engine: Path,
                   decode_dir: Path, timeout: int) -> tuple[float, ...]:
    decode_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{method}_{hashlib.sha256(frame).hexdigest()[:16]}"
    frame_path = decode_dir / f"{stem}.frame.bin"
    decoded_path = decode_dir / f"{stem}.decoded.f64"
    frame_path.write_bytes(frame)
    wsl_engine = _wsl_path(engine)
    wsl_helper = wsl_engine + "/scripts/m4_native_frame_decode.py"
    wsl_python = _wsl_path(M3B_ROOT / "venv_wsl" / "bin" / "python")
    wsl_m2b2 = _wsl_path(M2B2_ROOT)
    command = _native_wsl_command(
        wsl_engine, wsl_python, wsl_helper,
        ["--method", method, "--input-frame", _wsl_path(frame_path),
         "--output-f64", _wsl_path(decoded_path), "--samples", str(samples),
         "--m2b2-root", wsl_m2b2])
    _run_and_log(command, engine, decode_dir / f"{stem}.log", timeout=min(300, timeout))
    raw = decoded_path.read_bytes()
    if len(raw) != samples * 8:
        raise PreflightError("independent native frame decode returned the wrong length")
    return tuple(struct.unpack("<" + "d" * samples, raw))


def _case_row(item: dict[str, object], criterion: str, tau: float,
              method: str, source: Mapping[str, object], family: str,
              stream_path: str | None = None) -> dict[str, object]:
    native = family == "native"
    size = int(source["bytes"])
    samples = int(item["samples"])
    row = {
        "source_id": item["source_id"], "channel": item["column"],
        "object_index": item["series_id"].rsplit("__", 1)[-1],
        "object_id": item["series_id"],
        "selected_coordinate_start": item["row_start_0based"],
        "selected_coordinate_end_exclusive": item["row_end_exclusive_0based"],
        "source_member": item["source_file"], "samples": samples,
        "input_sha256": item["binary64_le_sha256"],
        "criterion": criterion, "tau": tau, "case_type": "candidate",
        "method": method, "mode_id": MODE_IDS[method], "status": source["status"],
        "complete_bytes": size, "bits_per_original_value": 8 * size / samples,
        "native_payload_bytes": source["native_payload_bytes"], "framing_bytes": source["framing_bytes"],
        "relative_l2": source["relative_l2"], "range_normalized_max": source["range_normalized_max"],
        "max_abs_error": source.get("max_abs_error", source.get("max_abs_error", "")),
        "MAE": source.get("MAE", ""), "encode_seconds": source.get("encoding_seconds", ""),
        "decode_seconds": source.get("decoding_seconds", ""),
        "search_seconds": source.get("search_seconds", source.get("search_s", "")),
        "search_candidates": source.get("search_candidates", ""),
        "fallback_count": source.get("fallback_count", ""),
        "native_parameter": source.get("native_parameter", ""),
        "search_candidate_failures": source.get("search_candidate_failures", ""),
        "decoded_sha256": source["decoded_sha256"], "stream_sha256": source["stream_sha256"],
        "stream_path": stream_path or source["stream_path"], "error": source.get("error", ""),
    }
    if native:
        row["native_parameter"] = source.get("native_parameter", "")
        row["native_full_series"] = True
    else:
        row["native_full_series"] = False
    return row


def _compose_selectors(engine: Path, objects: list[dict[str, object]],
                       input_manifest: dict[str, object], run_root: Path,
                       deadline: float) -> dict[str, object]:
    classical_csv = engine / "P10_M3B_CASES_CLASSICAL_TAU_1e-03.csv"
    native_csv = engine / "P10_M3B_NATIVE_CASES_TAU_1e-03.csv"
    classical_rows = _read_rows(classical_csv)
    native_rows = _read_rows(native_csv)
    classical_module, _, m2a_wire = _import_classical(engine)
    remote_class = classical_module.RemoteBlosc2
    verify_dir = run_root / "decoder_verification"
    verify_dir.mkdir(exist_ok=False)
    stream_dir = run_root / "streams" / "cstar_dstar"
    stream_dir.mkdir(parents=True, exist_ok=False)
    all_rows: list[dict[str, object]] = []
    object_by_id = {str(item["series_id"]): item for item in input_manifest["series"]}
    classical_index = {(r["series_id"], r["criterion"], r["method"]): r for r in classical_rows}
    native_index = {(r["series_id"], r["criterion"], r["method"]): r for r in native_rows}
    if len(classical_index) != len(classical_rows):
        raise PreflightError("duplicate M3b classical case keys")
    if len(native_index) != len(native_rows):
        raise PreflightError("duplicate M3b native case keys")
    expected_classical_keys = {(sid, criterion, method) for sid in object_by_id for criterion in CRITERIA for method in CLASSICAL_METHODS}
    expected_native_keys = {(sid, criterion, method) for sid in object_by_id for criterion in CRITERIA for method in NATIVE_METHODS}
    missing_classical = expected_classical_keys - set(classical_index)
    missing_native = expected_native_keys - set(native_index)
    if missing_classical or missing_native:
        raise PreflightError(f"M3b runners did not return every required method case: classical_missing={len(missing_classical)} native_missing={len(missing_native)}")

    native_candidate_redecode_count = 0
    native_selector_selection_redecode_count = 0
    native_saved_selector_redecode_count = 0
    selector_selection_redecode_count = 0
    saved_selector_stream_redecode_count = 0
    with remote_class() as remote:
        remote.install_module_proxy()
        m2b1 = classical_module.load_module("m4_frozen_m2b1", engine / "references" / "frozen_m2b1" / "run_m2b1.py")
        for sid, item in object_by_id.items():
            _remaining_seconds(deadline)
            raw = (engine / item["prefix_path"]).read_bytes()
            if sha256_bytes(raw) != item["binary64_le_sha256"]:
                raise PreflightError(f"generated future input changed: {sid}")
            n = int(item["samples"])
            reference = struct.unpack("<" + "d" * n, raw)
            for criterion in CRITERIA:
                candidate_evidence: dict[str, dict[str, object]] = {}
                for method in sorted(EXPECTED_DIRECT_METHODS):
                    idx = native_index if method in NATIVE_METHODS else classical_index
                    raw_row = idx[(sid, criterion, method)]
                    family = "native" if method in NATIVE_METHODS else "classical"
                    normalized = _normalize_candidate_row(raw_row, family, engine)
                    if family == "native":
                        decode_started = time.perf_counter()
                        candidate_decoded = _decode_native(method, normalized["stream"], n, engine,
                                                           verify_dir / "native_candidates", _remaining_seconds(deadline))
                        candidate_decode_seconds = time.perf_counter() - decode_started
                        candidate_metrics = error_metrics(reference, candidate_decoded)
                        candidate_decoded_sha = sha256_bytes(struct.pack("<" + "d" * n, *candidate_decoded))
                        if candidate_decoded_sha != str(normalized["decoded_sha256"]).lower():
                            raise PreflightError(f"fresh native candidate decode hash mismatch: {sid} {method} {criterion}")
                        for metric_name in ("relative_l2", "range_normalized_max", "max_abs_error", "MAE"):
                            prior = float(normalized[metric_name])
                            current = float(candidate_metrics[metric_name])
                            if abs(prior - current) > 1e-12 * max(1.0, abs(prior)):
                                raise PreflightError(f"fresh native candidate metric mismatch: {sid} {method} {criterion} {metric_name}")
                            normalized[metric_name] = current
                        normalized["decoding_seconds"] = candidate_decode_seconds
                        native_candidate_redecode_count += 1
                    candidate_evidence[method] = normalized
                    all_rows.append(_case_row(item, criterion, TAU, method, normalized, family))

                def independently_decode(method: str, stream: bytes, selected: str,
                                         phase: str = "selection") -> tuple[float, ...]:
                    nonlocal native_selector_selection_redecode_count, native_saved_selector_redecode_count
                    nonlocal selector_selection_redecode_count, saved_selector_stream_redecode_count
                    if phase == "saved":
                        saved_selector_stream_redecode_count += 1
                    else:
                        selector_selection_redecode_count += 1
                    if method in NATIVE_METHODS:
                        if phase == "saved":
                            native_saved_selector_redecode_count += 1
                        else:
                            native_selector_selection_redecode_count += 1
                        return _decode_native(method, stream, n, engine, verify_dir / "native",
                                              _remaining_seconds(deadline))
                    array = classical_module.method_decoder(method, stream, m2a_wire, m2b1, remote)
                    values = tuple(float(v) for v in array)
                    selected_stem = selected.lower().replace("*", "star")
                    dest = verify_dir / f"{selected_stem}_{sid}_{criterion}.decoded.f64"
                    dest.write_bytes(struct.pack("<" + "d" * len(values), *values))
                    return values

                for selector in ("C*", "D*"):
                    selected = select_star_from_evidence(
                        selector, reference, candidate_evidence, criterion,
                        lambda method, payload, selected_name=selector: independently_decode(method, payload, selected_name, "selection"),
                        TAU,
                    )
                    series_dir = stream_dir / sid
                    series_dir.mkdir(parents=True, exist_ok=True)
                    name = selector.lower().replace("*", "star") + f"__{criterion}.m4s"
                    stream_path = series_dir / name
                    stream_path.write_bytes(selected["frame"])
                    saved_verification = verify_saved_selector_stream(
                        stream_path, str(selected["stream_sha256"]), str(selected["selected_method"]),
                        int(selected["selected_mode_id"]), reference, str(selected["decoded_sha256"]),
                        selected["metrics"], criterion,
                        lambda method, payload, selected_name=selector: independently_decode(method, payload, selected_name, "saved"),
                        TAU,
                    )
                    rel_path = stream_path.relative_to(run_root).as_posix()
                    all_rows.append({
                        "source_id": item["source_id"], "channel": item["column"],
                        "object_index": sid.rsplit("__", 1)[-1], "object_id": sid,
                        "selected_coordinate_start": item["row_start_0based"],
                        "selected_coordinate_end_exclusive": item["row_end_exclusive_0based"],
                        "source_member": item["source_file"], "samples": n,
                        "input_sha256": item["binary64_le_sha256"], "criterion": criterion,
                        "tau": TAU, "case_type": "selector", "method": selector,
                        "mode_id": selected["selected_mode_id"], "selected_method": selected["selected_method"],
                        "status": selected["status"], "complete_bytes": selected["bytes"],
                        "bits_per_original_value": 8 * int(selected["bytes"]) / n,
                        "native_payload_bytes": "", "framing_bytes": 13,
                        "relative_l2": saved_verification["metrics"]["relative_l2"],
                        "range_normalized_max": saved_verification["metrics"]["range_normalized_max"],
                        "max_abs_error": saved_verification["metrics"]["max_abs_error"],
                        "MAE": saved_verification["metrics"]["MAE"], "encode_seconds": selected["encoding_seconds"],
                        "decode_seconds": saved_verification["decoding_seconds"],
                        "search_seconds": selected["search_seconds"],
                        "search_candidates": selected["candidate_count"], "fallback_count": "",
                        "decoded_sha256": selected["decoded_sha256"],
                        "stream_sha256": selected["stream_sha256"], "stream_path": rel_path,
                        "error": "", "native_full_series": False,
                        "candidate_evidence_sha256": sha256_bytes(json.dumps(selected["candidate_evidence"], sort_keys=True, default=str).encode("utf-8")),
                    })

    expected_rows = len(object_by_id) * len(CRITERIA) * (len(EXPECTED_DIRECT_METHODS) + 2)
    if len(all_rows) != expected_rows:
        raise PreflightError(f"future output row count {len(all_rows)} != expected {expected_rows}")
    if any(row["status"] != "PASS" for row in all_rows):
        raise PreflightError("one or more mandatory method/selector rows failed")
    fields = []
    for row in all_rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    csv_path = run_root / "P10_M4_CASES.csv"
    with csv_path.open("x", newline="", encoding="utf-8",) as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(all_rows)

    def summarize_scope(rows: list[dict[str, object]]) -> dict[str, object]:
        direct = [r for r in rows if r["case_type"] == "candidate"]
        selector_rows = [r for r in rows if r["case_type"] == "selector"]
        c_by_object = {str(r["object_id"]): int(r["complete_bytes"]) for r in selector_rows if r["method"] == "C*"}
        d_by_object = {str(r["object_id"]): int(r["complete_bytes"]) for r in selector_rows if r["method"] == "D*"}
        if set(c_by_object) != set(d_by_object):
            raise PreflightError("C*/D* summary object sets differ")
        paired = {sid: c_by_object[sid] - d_by_object[sid] for sid in sorted(c_by_object)}
        cbytes, dbytes = sum(c_by_object.values()), sum(d_by_object.values())
        return {
            "objects": len(c_by_object),
            "direct_method_complete_bytes": {method: sum(int(r["complete_bytes"]) for r in direct if r["method"] == method)
                                              for method in sorted(EXPECTED_DIRECT_METHODS)},
            "Cstar_bytes": cbytes, "Dstar_bytes": dbytes,
            "fraction_saved": (cbytes - dbytes) / cbytes if cbytes else None,
            "object_wins": sum(v > 0 for v in paired.values()),
            "object_ties": sum(v == 0 for v in paired.values()),
            "object_losses": sum(v < 0 for v in paired.values()),
            "bytes_saved_by_object": paired,
        }

    source_totals: dict[str, dict[str, object]] = {}
    channel_totals: dict[str, dict[str, object]] = {}
    for source_id in ("uci_791", "uci_447"):
        source_totals[source_id] = {}
        channel_totals[source_id] = {}
        for criterion in CRITERIA:
            source_rows = [r for r in all_rows if r["source_id"] == source_id and r["criterion"] == criterion]
            source_totals[source_id][criterion] = summarize_scope(source_rows)
            channel_totals[source_id][criterion] = {}
            for channel in EXPECTED_CHANNELS[source_id]:
                channel_rows = [r for r in source_rows if r["channel"] == channel]
                channel_totals[source_id][criterion][channel] = summarize_scope(channel_rows)
    primary = {source_id: source_totals[source_id][CRITERIA[0]] for source_id in source_totals}
    go = all(x["fraction_saved"] is not None and x["fraction_saved"] >= 0.05 and
             x["object_wins"] >= (28 if sid == "uci_791" else 16)
             for sid, x in primary.items())
    summary = {
        "status": "PASS_COMPLETE" if len(all_rows) == expected_rows else "INCOMPLETE",
        "tau": TAU, "criteria": list(CRITERIA), "objects": len(object_by_id),
        "samples": input_manifest["total_samples"], "case_rows": len(all_rows),
        "candidate_method_rows": len(object_by_id) * len(CRITERIA) * len(EXPECTED_DIRECT_METHODS),
        "selector_rows": len(object_by_id) * len(CRITERIA) * 2,
        "independently_decoded_selected_envelopes": len(object_by_id) * len(CRITERIA) * 2,
        "selector_selection_independent_redecodes": selector_selection_redecode_count,
        "saved_selector_stream_independent_redecodes": saved_selector_stream_redecode_count,
        "native_selector_selection_redecodes": native_selector_selection_redecode_count,
        "native_saved_selector_stream_redecodes": native_saved_selector_redecode_count,
        "native_direct_candidate_redecodes": native_candidate_redecode_count,
        "source_totals": source_totals,
        "channel_totals": channel_totals,
        "predeclared_primary_go_no_go_pass": go,
        "decision_rule": "At joint tau=.001 require all methods/objects pass, >=5% C* to D* size reduction per source, and >=25% strict object wins in each source (28 MetroPT, 16 hydraulic).",
        "independent_statistical_inference": False,
        "p10_frozen": False,
    }
    (run_root / "P10_M4_SUMMARY.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return summary


def run(args: argparse.Namespace) -> Path:
    # Establish the D:-only boundary without opening any receipt or staged data.
    # Receipt verification then precedes all stage-root reads and telemetry parsing.
    if args.receipt.resolve().drive.upper() != "D:":
        raise AuthorizationRequired("freeze receipt must be stored on D:")
    if args.stage_root.resolve().drive.upper() != "D:":
        raise AuthorizationRequired("staged source root must be on D:")
    if args.output_parent.resolve().drive.upper() != "D:":
        raise AuthorizationRequired("M4 run outputs must be on D:")
    freeze_receipt = require_approved_freeze_receipt(args.receipt)
    limits = json.loads((ROOT / "P10_M4_RESOURCE_LIMITS.json").read_text(encoding="utf-8"))
    from run_with_windows_job import verify_current_job_limits
    windows_memory_bytes = int(limits["windows_job_memory_max_bytes"])
    windows_job_evidence = verify_current_job_limits(windows_memory_bytes)
    source_receipt = verify_source_receipt(args.stage_root, freeze_receipt)
    deadline = time.monotonic() + TIMEOUT_SECONDS
    output_parent = args.output_parent.resolve()
    output_parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    staging = output_parent / f"M4_STAGING_{stamp}_{uuid.uuid4().hex[:8]}"
    staging.mkdir(exist_ok=False)
    try:
        (staging / "P10_M4_RESOURCE_ENFORCEMENT.json").write_text(json.dumps({
            "status": "PASS_WINDOWS_JOB_AND_WSL_CGROUP_REQUIRED",
            "windows_job": windows_job_evidence,
            "wsl_scope": {
                "memory_max_bytes": int(limits["wsl_cgroup_memory_max_bytes"]),
                "memory_swap_max_bytes": int(limits["wsl_swap_max_bytes"]),
                "tasks_max": int(limits["wsl_tasks_max"]),
                "enforced_by": "/usr/bin/systemd-run --user --scope",
            },
        }, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        objects, source_files = parse_authorized_stage(args.stage_root, staging / "source_extracted", freeze_receipt, source_receipt)
        _remaining_seconds(deadline)
        coordinates = __import__("m4_harness").load_coordinates()
        verify_parsed_object_set(objects, coordinates)
        engine = staging / "engine"
        input_manifest = build_future_input_manifest(objects, engine, source_files)
        input_manifest["status"] = "PASS_INPUTS_PINNED_AND_PREFIX_COORDINATES_VERIFIED"
        input_manifest["source_receipt_sha256"] = sha256_file(args.stage_root / "P10_M4_SOURCE_RECEIPT.json")
        input_manifest["coordinates_sha256"] = sha256_file(ROOT / "PROPOSED_TELEMETRY_COORDINATES.csv")
        input_manifest["input_audit"] = {
            "coordinate_plan_verified": True,
            "all_selected_objects_finite_and_exact_length": True,
            "all_prefix_sha256_values_recorded": True,
            "status_note": "M4 selected-only parser and coordinate verification; no excluded row values were converted.",
        }
        (engine / "P10_M3B_INPUT_MANIFEST.json").write_text(json.dumps(input_manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        _copy_engine_sources(engine)
        _prepare_engine_output_dirs(engine)
        logs = staging / "logs"
        logs.mkdir()
        windows_python = M3B_ROOT / "venv" / "Scripts" / "python.exe"
        if not windows_python.is_file():
            raise RuntimeError(f"existing pinned M3b Windows Python is missing: {windows_python}")
        # This verification is immediately before the first prospective codec
        # runner. It checks the current Windows/WSL runtimes against the
        # archived, reviewed v3 inventories and fails closed on any drift.
        wsl_root = _wsl_path(ROOT)
        wsl_python = _wsl_path(M3B_ROOT / "venv_wsl" / "bin" / "python")
        wsl_pin_worker = wsl_root + "/scripts/m4_runtime_pin_worker.py"
        runtime_pin_command = _native_wsl_command(
            wsl_root, wsl_python, wsl_pin_worker, [], tmpdir=wsl_root + "/temp")
        verify_fresh_runtime(
            ROOT, runtime_pin_command,
            staging / "P10_M4_RUNTIME_PIN_VERIFICATION.json",
            timeout_seconds=900,
        )
        classical_cmd = [str(windows_python), str(engine / "scripts" / "run_classical_m3b.py"), "--taus", "0.001"]
        _run_and_log(classical_cmd, engine, logs / "classical_m3b.log", _remaining_seconds(deadline))
        wsl_engine = _wsl_path(engine)
        (engine / "temp").mkdir(exist_ok=True)
        native_cmd = _native_wsl_command(
            wsl_engine, wsl_python, wsl_engine + "/scripts/run_native_m3b_m4.py",
            ["--taus", "0.001"], tmpdir=wsl_engine + "/temp")
        _run_and_log(native_cmd, engine, logs / "native_m3b_wsl.log", _remaining_seconds(deadline))
        summary = _compose_selectors(engine, objects_as_manifest(input_manifest), input_manifest, staging, deadline)
        summary["input_source_receipt_sha256"] = input_manifest["source_receipt_sha256"]
        summary["freeze_receipt_candidate_manifest_sha256"] = freeze_receipt["reviewed_candidate_manifest_sha256"]
        expected_rows = len(input_manifest["series"]) * len(CRITERIA) * (len(EXPECTED_DIRECT_METHODS) + 2)
        summary["status"] = "PASS_COMPLETE" if summary["case_rows"] == expected_rows else "INCOMPLETE"
        (staging / "P10_M4_SUMMARY.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        if _remaining_seconds(deadline) <= 0:
            raise TimeoutError("P10-M4 total run limit of 12 hours was reached before promotion")
        extracted_source_root = (staging / "source_extracted").resolve()
        persistent_bytes = sum(path.stat().st_size for path in staging.rglob("*")
                               if path.is_file() and extracted_source_root not in path.resolve().parents)
        if persistent_bytes > 512 * 1024 * 1024:
            raise PreflightError(f"staged run exceeded the 512 MiB persistent-output cap: {persistent_bytes}")
        complete = output_parent / staging.name.replace("M4_STAGING_", "M4_COMPLETE_", 1)
        staging.rename(complete)
        return complete
    except Exception as exc:
        failure = {"status": "INCOMPLETE_NOT_PROMOTED", "error_type": type(exc).__name__, "error": str(exc),
                   "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                   "frozen_manifest_sha256": freeze_receipt["reviewed_candidate_manifest_sha256"]}
        (staging / "P10_M4_FAILURE.json").write_text(json.dumps(failure, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        raise


def objects_as_manifest(manifest: dict[str, object]) -> list[dict[str, object]]:
    return list(manifest["series"])


def main() -> None:
    parser = argparse.ArgumentParser(description="Run only after separate freeze and data-acquisition approvals.")
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--stage-root", type=Path, required=True)
    parser.add_argument("--output-parent", type=Path, default=ROOT / "runs")
    args = parser.parse_args()
    completed = run(args)
    print(json.dumps({"status": "PASS_COMPLETE", "run_directory": str(completed)}, indent=2))


if __name__ == "__main__":
    main()
