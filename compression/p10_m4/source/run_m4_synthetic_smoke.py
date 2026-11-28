"""Run the M4 staged benchmark path on generated fixtures only.

This executes the frozen M3b classical runner, pinned native M2b2 codecs,
M4 C*/D* selection, saved-stream decoders, and M4 integrity failure paths.
No acquisition receipt or external data path is read.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import struct
import sys
import time
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
M3B_ROOT = Path(r"D:\2111\future_work\lrsc_operator_output_v3\p10_m3b_real_regime")

sys.path.insert(0, str(ROOT / "scripts"))
import m4_harness as harness
import run_m4_staged as staged


def _synthetic_values(n: int, phase: float) -> tuple[float, ...]:
    return tuple(
        2.3 + 0.017 * i + 0.43 * math.sin((2.0 * math.pi * i / n) + phase)
        + 0.11 * math.cos((8.0 * math.pi * i / n) - phase)
        + 0.019 * math.sin((18.0 * math.pi * i / n) + 0.2)
        for i in range(n)
    )


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _make_inputs(engine: Path) -> tuple[dict[str, object], list[dict[str, object]]]:
    (engine / "inputs").mkdir(parents=True, exist_ok=False)
    specs = (
        ("uci_791", "TP2", 0, 2048, 2304, 256, 0.31),
        ("uci_447", "TS1", 0, 129, 130, 60, 0.87),
    )
    series: list[dict[str, object]] = []
    for source_id, channel, index, row_start, row_end, samples, phase in specs:
        object_id = f"{source_id}__{channel}__{index:02d}"
        values = _synthetic_values(samples, phase)
        raw = struct.pack("<" + "d" * samples, *values)
        rel = Path("inputs") / f"{object_id}.f64"
        (engine / rel).write_bytes(raw)
        series.append({
            "series_id": object_id,
            "source_id": source_id,
            "source_file": "SYNTHETIC_FIXTURE_ONLY_NOT_DATA",
            "column": channel,
            "samples": samples,
            "binary64_le_sha256": _sha(raw),
            "binary64_le_bytes": len(raw),
            "prefix_path": rel.as_posix(),
            "row_start_0based": row_start,
            "row_end_exclusive_0based": row_end,
        })
    manifest: dict[str, object] = {
        "status": "PASS_INPUTS_PINNED_AND_PREFIX_COORDINATES_VERIFIED",
        "scope": "synthetic fixtures only; not source coordinates",
        "series": series,
        "total_series": len(series),
        "total_samples": sum(int(item["samples"]) for item in series),
        "total_raw_binary64_bytes": sum(int(item["binary64_le_bytes"]) for item in series),
    }
    (engine / "P10_M3B_INPUT_MANIFEST.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest, series


def _csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _verify_integrity_failures(engine: Path, run_root: Path,
                               manifest: dict[str, object]) -> dict[str, object]:
    classical_path = engine / "P10_M3B_CASES_CLASSICAL_TAU_1e-03.csv"
    first_method = _csv_rows(classical_path)[0]
    source = engine / first_method["stream_path"]
    corrupted = bytearray(source.read_bytes())
    if not corrupted:
        raise RuntimeError("synthetic classical stream unexpectedly empty")
    corrupted[-1] ^= 1
    corrupt_candidate_path = engine / "synthetic_corrupt_candidate.bin"
    corrupt_candidate_path.write_bytes(corrupted)
    candidate_row = dict(first_method)
    candidate_row["stream_path"] = corrupt_candidate_path.relative_to(engine).as_posix()
    candidate_rejected = False
    try:
        staged._normalize_candidate_row(candidate_row, "classical", engine)
    except harness.PreflightError as exc:
        candidate_rejected = "hash/byte-count mismatch" in str(exc)
    if not candidate_rejected:
        raise RuntimeError("M4 candidate stream hash corruption was not rejected")

    selector_row = next(row for row in _csv_rows(run_root / "P10_M4_CASES.csv")
                        if row["case_type"] == "selector")
    selector_path = run_root / selector_row["stream_path"]
    selector_corrupt = bytearray(selector_path.read_bytes())
    selector_corrupt[-1] ^= 1
    selector_corrupt_path = run_root / "synthetic_corrupt_selector.m4s"
    selector_corrupt_path.write_bytes(selector_corrupt)
    selector_rejected = False
    reference_item = next(item for item in manifest["series"] if item["series_id"] == selector_row["object_id"])
    reference_raw = (engine / reference_item["prefix_path"]).read_bytes()
    reference = struct.unpack("<" + "d" * int(reference_item["samples"]), reference_raw)
    metrics = {name: float(selector_row[name]) for name in
               ("relative_l2", "range_normalized_max", "max_abs_error", "MAE")}
    try:
        staged.verify_saved_selector_stream(
            selector_corrupt_path, selector_row["stream_sha256"], selector_row["selected_method"],
            int(selector_row["mode_id"]), reference, selector_row["decoded_sha256"], metrics,
            selector_row["criterion"], lambda _method, _payload: reference,
        )
    except harness.PreflightError as exc:
        selector_rejected = "SHA-256 differs" in str(exc)
    if not selector_rejected:
        raise RuntimeError("M4 saved-selector stream corruption was not rejected")
    return {
        "candidate_stream_hash_corruption_rejected": candidate_rejected,
        "saved_selector_hash_corruption_rejected": selector_rejected,
        "corrupted_fixtures": [
            corrupt_candidate_path.relative_to(run_root).as_posix()
            if run_root in corrupt_candidate_path.parents else "engine/synthetic_corrupt_candidate.bin",
            selector_corrupt_path.relative_to(run_root).as_posix(),
        ],
        "scope": "synthetic corrupted copies only; source stream files remain unchanged",
    }


def run(output_parent: Path) -> Path:
    if output_parent.resolve().drive.upper() != "D:":
        raise harness.PreflightError("synthetic smoke outputs must be on D:")
    output_parent.mkdir(parents=True, exist_ok=True)
    run_root = output_parent / f"M4_SYNTHETIC_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}_{uuid.uuid4().hex[:8]}"
    run_root.mkdir(exist_ok=False)
    started = time.perf_counter()
    deadline = time.monotonic() + 3600
    engine = run_root / "engine"
    engine.mkdir()
    manifest, series = _make_inputs(engine)
    staged._copy_engine_sources(engine)
    staged._prepare_engine_output_dirs(engine)
    logs = run_root / "logs"
    logs.mkdir()

    windows_python = M3B_ROOT / "venv" / "Scripts" / "python.exe"
    if not windows_python.is_file():
        raise RuntimeError(f"existing pinned M3b Windows Python is missing: {windows_python}")
    classical_command = [str(windows_python), str(engine / "scripts" / "run_classical_m3b.py"), "--taus", "0.001"]
    staged._run_and_log(classical_command, engine, logs / "classical_m3b.log", 1800)

    wsl_engine = staged._wsl_path(engine)
    wsl_python = staged._wsl_path(M3B_ROOT / "venv_wsl" / "bin" / "python")
    (engine / "temp").mkdir(exist_ok=True)
    native_command = staged._native_wsl_command(
        wsl_engine, wsl_python, wsl_engine + "/scripts/run_native_m3b_m4.py",
        ["--taus", "0.001"], tmpdir=wsl_engine + "/temp")
    staged._run_and_log(native_command, engine, logs / "native_m3b_wsl.log", 1800)

    summary = staged._compose_selectors(engine, series, manifest, run_root, deadline)
    failures = _verify_integrity_failures(engine, run_root, manifest)
    cases = _csv_rows(run_root / "P10_M4_CASES.csv")
    direct = [row for row in cases if row["case_type"] == "candidate"]
    selector_rows = [row for row in cases if row["case_type"] == "selector"]
    method_counts = Counter(row["method"] for row in direct)
    expected_methods = sorted(staged.EXPECTED_DIRECT_METHODS)
    criterion_counts = Counter(row["criterion"] for row in cases)
    selector_counts = Counter(row["method"] for row in selector_rows)
    if sorted(method_counts) != expected_methods or any(count != len(series) * len(harness.CRITERIA) for count in method_counts.values()):
        raise RuntimeError(f"synthetic smoke did not execute every method under both criteria: {method_counts}")
    if any(row["status"] != "PASS" for row in cases):
        raise RuntimeError("one or more synthetic method or selector rows failed")
    if selector_counts != Counter({"C*": len(series) * len(harness.CRITERIA), "D*": len(series) * len(harness.CRITERIA)}):
        raise RuntimeError(f"C*/D* selector coverage is incomplete: {selector_counts}")
    if any(count != len(series) * (len(staged.EXPECTED_DIRECT_METHODS) + 2)
           for count in criterion_counts.values()):
        raise RuntimeError(f"one error criterion is missing complete method/selector rows: {criterion_counts}")
    expected_rows = len(series) * len(harness.CRITERIA) * (len(staged.EXPECTED_DIRECT_METHODS) + 2)
    if len(cases) != expected_rows:
        raise RuntimeError(f"synthetic output row count {len(cases)} != {expected_rows}")
    expected_saved_decodes = len(series) * len(harness.CRITERIA) * 2
    if summary.get("saved_selector_stream_independent_redecodes") != expected_saved_decodes:
        raise RuntimeError("not every saved C*/D* selector stream was independently decoded")

    evidence = {
        "status": "PASS_SYNTHETIC_END_TO_END",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_data_acquired_or_read": False,
        "synthetic_series": len(series),
        "synthetic_samples": manifest["total_samples"],
        "case_rows": len(cases),
        "direct_method_rows": len(direct),
        "selector_rows": len(selector_rows),
        "methods_executed": expected_methods,
        "method_rows_per_method": len(series) * len(harness.CRITERIA),
        "criteria_executed": list(harness.CRITERIA),
        "case_rows_per_criterion": dict(criterion_counts),
        "selectors_executed": ["C*", "D*"],
        "selector_rows_by_method": dict(selector_counts),
        "all_case_statuses_pass": True,
        "all_20_direct_methods_have_measured_reconstruction_errors": all(
            row["relative_l2"] != "" and row["range_normalized_max"] != "" and
            row["MAE"] != "" and row["decode_seconds"] != "" for row in direct),
        "native_direct_candidate_independent_redecodes": summary["native_direct_candidate_redecodes"],
        "native_selected_stream_independent_redecodes": summary["native_saved_selector_stream_redecodes"],
        "selector_selection_independent_redecodes": summary["selector_selection_independent_redecodes"],
        "saved_selector_stream_independent_redecodes": summary["saved_selector_stream_independent_redecodes"],
        "failure_handling": failures,
        "candidate_summary": summary,
        "wall_seconds": time.perf_counter() - started,
        "run_root": str(run_root),
        "development_only_unfrozen": True,
    }
    result_path = run_root / "P10_M4_SYNTHETIC_SMOKE.json"
    result_path.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return result_path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-parent", type=Path, required=True)
    args = parser.parse_args()
    path = run(args.output_parent)
    evidence = json.loads(path.read_text(encoding="utf-8"))
    print(json.dumps({"status": evidence["status"], "case_rows": evidence["case_rows"],
                      "methods": len(evidence["methods_executed"]), "result": str(path)}, indent=2))


if __name__ == "__main__":
    main()
