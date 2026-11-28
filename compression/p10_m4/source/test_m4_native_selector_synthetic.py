"""Target native-selector-path test using only previously archived synthetic streams.

The actual ZFP M2b2 frame is re-decoded through the pinned native decoder.
Non-native selector entries are explicitly marked as oversized synthetic
decoys: they exercise C*/D* bookkeeping but are not compression results.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import struct
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import m4_harness as harness
import run_m4_staged as staged

SMOKE = ROOT / "synthetic_smoke" / "M4_SYNTHETIC_20261125T092034Z_9aff7dee"
SERIES_ID = "uci_791__TP2__00"
NATIVE_METHOD = "zfp_fixed_accuracy"
CRITERION_FILES = {
    "joint_relL2_and_range_normalized_Linf": "joint_relL2_and_range_normalized_Linf",
    "relL2_only": "relL2_only",
}


def _find_row(path: Path, criterion: str) -> dict[str, str]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        rows = [row for row in csv.DictReader(stream)
                if row.get("series_id") == SERIES_ID
                and row.get("criterion") == criterion
                and row.get("method") == NATIVE_METHOD]
    if len(rows) != 1:
        raise RuntimeError(f"expected one archived synthetic ZFP row, found {len(rows)}: {criterion}")
    return rows[0]


def _reference() -> tuple[float, ...]:
    raw = (SMOKE / "engine" / "inputs" / f"{SERIES_ID}.f64").read_bytes()
    if not raw or len(raw) % 8:
        raise RuntimeError("archived synthetic binary64 fixture has invalid length")
    values = struct.unpack("<" + "d" * (len(raw) // 8), raw)
    if not all(map(__import__("math").isfinite, values)):
        raise RuntimeError("archived synthetic binary64 fixture contains nonfinite values")
    return tuple(values)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-parent", type=Path, default=ROOT / "synthetic_native_selector_tests")
    args = parser.parse_args()
    output_parent = args.output_parent.resolve()
    if output_parent.drive.upper() != "D:":
        raise SystemExit("native selector test output must be on D:")
    if not SMOKE.is_dir():
        raise RuntimeError(f"archived synthetic smoke fixture is absent: {SMOKE}")
    output_parent.mkdir(parents=True, exist_ok=True)
    run_root = output_parent / ("M4_NATIVE_SELECTOR_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + uuid.uuid4().hex[:8])
    run_root.mkdir(exist_ok=False)
    evidence_path = run_root / "P10_M4_NATIVE_SELECTOR_TEST.json"
    started = time.perf_counter()
    evidence: dict[str, object] = {
        "schema": "lrsc.p10-m4.native-selector-synthetic-test.v1",
        "status": "FAIL",
        "fixture_source": "archived M4 synthetic smoke only; no prospective measurement data",
        "series_id": SERIES_ID,
        "sample_count": 0,
        "actual_native_candidate_method": NATIVE_METHOD,
        "native_candidate_frame_reused_from_archived_synthetic_smoke": True,
        "decoy_candidate_streams_are_synthetic_and_not_codec_results": True,
        "dataset_downloaded": False,
        "holdout_accessed": False,
        "selections": [],
    }
    try:
        reference = _reference()
        samples = len(reference)
        evidence["sample_count"] = samples
        engine = run_root / "engine"
        engine.mkdir()
        staged._copy_engine_sources(engine)
        staged._prepare_engine_output_dirs(engine)
        decode_dir = run_root / "decoder_verification"
        decode_dir.mkdir()

        def independent_native_decode(method: str, frame: bytes) -> tuple[float, ...]:
            if method != NATIVE_METHOD:
                raise RuntimeError(f"targeted test expected native ZFP winner, got {method}")
            return staged._decode_native(method, frame, samples, engine, decode_dir, timeout=300)

        selections = []
        native_decode_count = 0
        for criterion, criterion_file in CRITERION_FILES.items():
            row = _find_row(SMOKE / "engine" / "P10_M3B_NATIVE_CASES_TAU_1e-03.csv", criterion)
            source_frame = SMOKE / "engine" / row["stream_path"]
            native_frame = source_frame.read_bytes()
            if len(native_frame) != int(row["serialized_bytes"]):
                raise RuntimeError("archived native frame byte count differs from its case row")
            if int(row["native_payload_bytes"]) + int(row["framing_bytes"]) != len(native_frame):
                raise RuntimeError("archived native payload plus framing does not equal serialized frame bytes")
            native_decoded = independent_native_decode(NATIVE_METHOD, native_frame)
            native_decode_count += 1
            measured = harness.error_metrics(reference, native_decoded)
            for metric in ("relative_l2", "range_normalized_max", "max_abs_error", "MAE"):
                archived_value = float(row[metric])
                if abs(measured[metric] - archived_value) > 1e-12 * max(1.0, abs(archived_value)):
                    raise RuntimeError(f"fresh native reconstruction metric differs from archived smoke: {metric}")

            selectors = []
            for selector, members in (("C*", harness.CSTAR_METHODS), ("D*", harness.DSTAR_METHODS)):
                candidates = {}
                decoy_size = len(native_frame) + 128
                for method in members:
                    if method == NATIVE_METHOD:
                        stream = native_frame
                    else:
                        prefix = b"M4_NATIVE_SELECTOR_SYNTHETIC_DECOY\0" + method.encode("ascii") + b"\0"
                        stream = prefix + bytes(max(0, decoy_size - len(prefix)))
                    candidates[method] = harness.Candidate(method, stream, native_decoded)

                result = harness.select_star(selector, reference, candidates, criterion,
                                             independent_native_decode, tau=harness.TAU)
                native_decode_count += 1
                if result["selected_method"] != NATIVE_METHOD:
                    raise RuntimeError(f"native codec did not win synthetic {selector} selector for {criterion}")
                if result["bytes"] != len(native_frame) + 13:
                    raise RuntimeError("selector complete-byte accounting omitted native or M4 framing")
                saved_path = run_root / "selector_streams" / f"{selector.replace('*','star')}__{criterion}.m4s"
                saved_path.parent.mkdir(parents=True, exist_ok=True)
                saved_path.write_bytes(result["frame"])
                verified = harness.verify_saved_selector_stream(
                    saved_path, str(result["stream_sha256"]), NATIVE_METHOD,
                    int(result["selected_mode_id"]), reference,
                    str(result["decoded_sha256"]), result["metrics"], criterion,
                    independent_native_decode, tau=harness.TAU,
                )
                native_decode_count += 1
                if verified["status"] != "PASS":
                    raise RuntimeError("saved native selector envelope verification failed")
                if result["candidate_count"] != len(members):
                    raise RuntimeError("selector candidate membership count changed")
                selection = {
                    "selector": selector,
                    "criterion": criterion,
                    "selected_method": result["selected_method"],
                    "candidate_count": result["candidate_count"],
                    "native_m2b2_frame_bytes": len(native_frame),
                    "native_payload_bytes": int(row["native_payload_bytes"]),
                    "native_framing_bytes": int(row["framing_bytes"]),
                    "m4_selector_framing_bytes": int(result["framing_bytes"]),
                    "complete_saved_envelope_bytes": saved_path.stat().st_size,
                    "expected_complete_bytes": int(row["native_payload_bytes"]) + int(row["framing_bytes"]) + 13,
                    "payload_sha256": result["payload_sha256"],
                    "saved_envelope_sha256": harness.sha256_file(saved_path),
                    "decoded_sha256": verified["decoded_sha256"],
                    "metrics": verified["metrics"],
                    "saved_envelope_verification": verified["status"],
                    "saved_envelope_path": saved_path.relative_to(run_root).as_posix(),
                }
                if selection["complete_saved_envelope_bytes"] != selection["expected_complete_bytes"]:
                    raise RuntimeError("complete byte accounting does not equal native payload+framing+selector")
                selectors.append(selection)
            selections.extend(selectors)

        evidence.update({
            "status": "PASS_NATIVE_CODEC_WINS_CSTAR_AND_DSTAR",
            "selections": selections,
            "native_independent_decode_invocations": native_decode_count,
            "all_selected_reconstructions_passed_requested_error_gates": True,
            "saved_envelopes_verified_after_write": True,
            "complete_bytes_include_payload_native_frame_and_m4_envelope": True,
            "selection_fixture_note": (
                "Only ZFP bytes/reconstruction are an actual native codec candidate. Other methods are deliberately "
                "oversized synthetic selector fixtures sharing the verified reconstruction; this test validates "
                "native winner routing, framing, decoder verification, gates, and accounting, not method performance."
            ),
            "elapsed_seconds": time.perf_counter() - started,
        })
    except Exception as exc:
        evidence.update({"error_type": type(exc).__name__, "error": str(exc),
                        "elapsed_seconds": time.perf_counter() - started})
        evidence_path.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        raise
    evidence_path.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": evidence["status"], "evidence": str(evidence_path),
                      "native_decodes": evidence["native_independent_decode_invocations"]}, indent=2))


if __name__ == "__main__":
    main()
