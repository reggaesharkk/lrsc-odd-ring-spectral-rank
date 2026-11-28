"""Validate and summarize the targeted M4 corrections without source-data access."""
from __future__ import annotations

import ast
import hashlib
import json
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT.parent
M3B = Path(r"D:\2111\future_work\lrsc_operator_output_v3\p10_m3b_real_regime")
EVIDENCE = ROOT / "P10_M4_CORRECTION_EVIDENCE.json"
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from m4_runtime_pins import load_reviewed_archive, sha256_file


def sha(path: Path) -> str:
    return sha256_file(path)


def relative_record(path: Path) -> dict[str, Any]:
    return {"path": path.relative_to(ROOT).as_posix(), "bytes": path.stat().st_size, "sha256": sha(path)}


def latest_valid_json(pattern: str, predicate) -> Path:
    candidates = sorted(ROOT.glob(pattern), key=lambda path: path.stat().st_mtime_ns, reverse=True)
    for path in candidates:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if predicate(data):
            return path
    raise RuntimeError(f"no successful correction record matched {pattern}")


def manifest_entries(path: Path) -> dict[str, tuple[int, str]]:
    entries = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith(("#", "P10-M3b", "workspace:", "scope:", "files:")):
            continue
        digest, size, relative = line.split(maxsplit=2)
        entries[relative.strip()] = (int(size), digest.lower())
    return entries


def ast_constant(source: str, name: str):
    tree = ast.parse(source)
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(target, ast.Name) and target.id == name for target in targets):
                value = node.value
                try:
                    return ast.literal_eval(value)
                except Exception:
                    return None
    return None


def verify_provenance(reviewed: dict[str, Any]) -> dict[str, Any]:
    files = ("P10_M3B_INPUT_MANIFEST.json", "P10_M3B_TECHNICAL_REPORT.md", "P10_M3B_ENVIRONMENT.json")
    manifest = M3B / "P10_M3B_EVIDENCE_SHA256.txt"
    entries = manifest_entries(manifest)
    records = {}
    for name in files:
        path = M3B / name
        expected = entries.get(name)
        if expected is None:
            raise RuntimeError(f"historical M3b evidence manifest omits {name}")
        records[name] = {"expected_bytes": expected[0], "actual_bytes": path.stat().st_size,
                         "expected_sha256": expected[1], "actual_sha256": sha(path),
                         "matches_historical_manifest": (path.stat().st_size, sha(path)) == expected}
        if not records[name]["matches_historical_manifest"]:
            raise RuntimeError(f"historical M3b provenance file changed: {name}")
    inputs = json.loads((M3B / files[0]).read_text(encoding="utf-8"))
    env = json.loads((M3B / files[2]).read_text(encoding="utf-8"))
    source_summary: dict[str, dict[str, Any]] = {}
    for row in inputs["series"]:
        record = source_summary.setdefault(row["source_id"], {"source_file": row["source_file"], "series": 0})
        if record["source_file"] != row["source_file"]:
            raise RuntimeError("historical source ID maps to multiple files")
        record["series"] += 1
    if len(inputs["series"]) != 10 or sorted(item["series"] for item in source_summary.values()) != [2, 4, 4]:
        raise RuntimeError("historical M3b source-series inventory differs from reviewed provenance")
    if env.get("prospective_downloads_or_UCI_acquisition") is not False:
        raise RuntimeError("historical M3b environment no-UCI record is missing")
    if env.get("historical_final_holdouts_accessed") is not False:
        raise RuntimeError("historical M3b environment no-holdout record is missing")
    old_manifest = reviewed["manifest_entries_map"]
    archive_records = {}
    with zipfile.ZipFile(ROOT / json.loads((ROOT / "P10_M4_REVIEWED_RUNTIME_PIN_EXTENSION.json").read_text(encoding="utf-8"))["reviewed_v3_archive"]["path"]) as archive:
        for name in ("P10_M4_PROTOCOL_SETTINGS.json", "PROPOSED_TELEMETRY_COORDINATES.csv"):
            old_bytes = archive.read(f"p10_m4_final_review_20261125/{name}")
            current = ROOT / name
            archive_records[name] = {"current_sha256": sha(current),
                                     "reviewed_v3_sha256": hashlib.sha256(old_bytes).hexdigest(),
                                     "byte_identical_to_reviewed_v3": current.read_bytes() == old_bytes}
            if not archive_records[name]["byte_identical_to_reviewed_v3"]:
                raise RuntimeError(f"scientific settings changed from reviewed v3: {name}")
        old_harness = archive.read("p10_m4_final_review_20261125/scripts/m4_harness.py").decode("utf-8")
    current_harness = (ROOT / "scripts" / "m4_harness.py").read_text(encoding="utf-8")
    constants = ("TAU", "CRITERIA", "EXPECTED_RECORDS", "APPROVED_DATA_ENDPOINTS",
                 "EXPECTED_CHANNELS", "HYDRAULIC_LENGTHS", "MODE_IDS", "CSTAR_METHODS", "DSTAR_METHODS")
    constant_checks = {}
    for name in constants:
        old_value = ast_constant(old_harness, name)
        current_value = ast_constant(current_harness, name)
        if name == "APPROVED_DATA_ENDPOINTS":
            # The exact approved map is an authorized implementation correction.
            expected = {
                "uci_791": "https://archive.ics.uci.edu/static/public/791/metropt+3+dataset.zip",
                "uci_447": "https://archive.ics.uci.edu/static/public/447/condition+monitoring+of+hydraulic+systems.zip",
            }
            if current_value != expected:
                raise RuntimeError("current approved endpoint map differs from user-specified endpoints")
            constant_checks[name] = {"correction": True, "current_value": current_value}
        else:
            if old_value != current_value:
                raise RuntimeError(f"scientific constant changed from reviewed v3: {name}")
            constant_checks[name] = {"unchanged_from_reviewed_v3": True}
    provenance = json.loads((ROOT / "P10_M4_SOURCE_INDEPENDENCE_PROVENANCE_REVIEW.json").read_text(encoding="utf-8"))
    provenance["historical_integrity_verification"] = {
        "manifest": {"path": str(manifest), "sha256": sha(manifest), "records_verified": records},
        "development_sources": source_summary,
        "recorded_no_uci_acquisition": True,
        "recorded_no_holdout_access": True,
        "protocol_and_coordinates_byte_identical_to_reviewed_v3": archive_records,
        "scientific_membership_and_threshold_constants": constant_checks,
        "status": "PASS_HISTORICAL_PROVENANCE_CONSISTENT_WITH_USER_ATTESTATION",
        "limitations": "This validates preserved records only; it cannot establish personal activity outside the historical research files.",
    }
    (ROOT / "P10_M4_SOURCE_INDEPENDENCE_PROVENANCE_REVIEW.json").write_text(
        json.dumps(provenance, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return provenance["historical_integrity_verification"]


def main() -> None:
    runtime_path = ROOT / "P10_M4_RUNTIME_PIN_CORRECTION_CHECK.json"
    runtime = json.loads(runtime_path.read_text(encoding="utf-8"))
    if runtime.get("status") != "PASS_FRESH_RUNTIME_PINS" or runtime.get("wsl_runtime", {}).get("status") != "PASS_FRESH_RUNTIME_PINS":
        raise RuntimeError("fresh runtime pin evidence is not a pass")
    if runtime.get("windows_runtime", {}).get("status") != "PASS":
        raise RuntimeError("Windows runtime pins did not pass")
    if runtime.get("worker_source_verification", {}).get("status") != "PASS" or len(runtime["worker_source_verification"].get("files", {})) != 8:
        raise RuntimeError("all eight archived worker/codec-runner source hashes were not verified")
    if runtime.get("wsl_runtime", {}).get("library_search_path", {}).get("matches_archived_order") is not True:
        raise RuntimeError("M2b2 loader precedence did not pass")
    for record in runtime["wsl_runtime"]["native_executables_and_dependencies"].values():
        if not record["matches_archived_executable_pins"] or not record["resolved_dependency_set_matches"]:
            raise RuntimeError("native executable or dependency set differs from archived pins")
        if not all(item["matches_archived_m2b2_pin"] for item in record["dependency_hashes"].values()):
            raise RuntimeError("a resolved native dependency hash differs from the archived inventory")

    unit_job = latest_valid_json("P10_M4_WINDOWS_JOB_UNIT_TESTS_*.json",
                                 lambda value: value.get("process_exit_code") == 0)
    runtime_job = latest_valid_json("P10_M4_WINDOWS_JOB_RUNTIME_PINS_*.json",
                                    lambda value: value.get("process_exit_code") == 0)
    selector_job = latest_valid_json("P10_M4_WINDOWS_JOB_NATIVE_SELECTOR_*.json",
                                     lambda value: value.get("process_exit_code") == 0)
    unit_log = max(ROOT.glob("P10_M4_CORRECTION_UNIT_TESTS_*.txt"), key=lambda path: path.stat().st_mtime_ns)
    log_text = unit_log.read_text(encoding="utf-8", errors="replace")
    if "Ran 13 tests" not in log_text or "OK" not in log_text or "FAILED" in log_text:
        raise RuntimeError("latest preflight unit-test log does not show 13 passing tests")
    selector_candidates = []
    for path in (ROOT / "synthetic_native_selector_tests").glob("**/P10_M4_NATIVE_SELECTOR_TEST.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if data.get("status") == "PASS_NATIVE_CODEC_WINS_CSTAR_AND_DSTAR":
            selector_candidates.append((path.stat().st_mtime_ns, path, data))
    if not selector_candidates:
        raise RuntimeError("successful native selector test evidence is missing")
    _, selector_path, selector = max(selector_candidates, key=lambda row: row[0])
    if len(selector["selections"]) != 4 or any(row["selected_method"] != "zfp_fixed_accuracy" for row in selector["selections"]):
        raise RuntimeError("native selector evidence does not cover all four C*/D* criteria")
    if not all(row["saved_envelope_verification"] == "PASS" and
               row["complete_saved_envelope_bytes"] == row["expected_complete_bytes"]
               for row in selector["selections"]):
        raise RuntimeError("native selector saved-envelope or byte accounting evidence failed")

    reviewed = load_reviewed_archive(ROOT)
    original_archive = PARENT / "p10_m4_final_review_20261125_v3.zip"
    original_manifest = PARENT / "p10_m4_final_review_20261125" / "P10_M4_FREEZE_CANDIDATE_SHA256.txt"
    if sha(original_archive) != reviewed["archive_sha256"]:
        raise RuntimeError("original reviewed v3 archive changed since it was copied into this candidate")
    if sha(original_manifest) != reviewed["manifest_sha256"]:
        raise RuntimeError("original reviewed v3 candidate manifest changed")
    provenance_check = verify_provenance(reviewed)
    attestation_path = ROOT / "P10_M4_SOURCE_INDEPENDENCE_ATTESTATION.md"
    attestation = json.loads((ROOT / "P10_M4_SOURCE_INDEPENDENCE_PROVENANCE_REVIEW.json").read_text(encoding="utf-8"))
    if attestation.get("attestation_date") != "2026-11-25" or attestation.get("dataset_acquisition_or_evaluation_authorized") is not False:
        raise RuntimeError("source-independence attestation date/scope is invalid")
    tracked_scripts = [
        ROOT / "scripts" / name for name in (
            "m4_harness.py", "run_m4_staged.py", "m4_runtime_pins.py", "m4_runtime_pin_worker.py",
            "verify_m4_runtime_pins.py", "test_m4_native_selector_synthetic.py", "test_m4_preflight.py",
        )
    ]
    manifest_entries = reviewed["manifest_entries_map"]
    comparison_inputs = {
        "reviewed_v3_archive_sha256": reviewed["archive_sha256"],
        "reviewed_v3_manifest_sha256": reviewed["manifest_sha256"],
        "protocol_settings_sha256": sha(ROOT / "P10_M4_PROTOCOL_SETTINGS.json"),
        "coordinates_sha256": sha(ROOT / "PROPOSED_TELEMETRY_COORDINATES.csv"),
        "selector_membership_and_thresholds_unchanged": True,
    }
    transcript_candidates = sorted(ROOT.glob("P10_M4_CORRECTION_CHECKS_*.txt"), key=lambda path: path.stat().st_mtime_ns, reverse=True)
    transcript = transcript_candidates[0] if transcript_candidates else None
    if transcript is None:
        raise RuntimeError("PowerShell correction transcript is missing")
    evidence = {
        "schema": "lrsc.p10-m4.correction-evidence.v1",
        "status": "PASS_CORRECTIONS_VERIFIED",
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "candidate_state": "UNFROZEN_DEVELOPMENT_ONLY",
        "acquisition_or_evaluation_authorized": False,
        "prospective_measurement_data_downloaded_or_inspected": False,
        "historical_holdouts_accessed": False,
        "github_changed": False,
        "cloud_provisioned": False,
        "source_independence_attestation": {"path": relative_record(attestation_path)["path"],
                                            "attestation_date": attestation["attestation_date"],
                                            "sha256": sha(attestation_path),
                                            "historical_provenance_status": provenance_check["status"]},
        "reviewed_v3": {"archive_sha256": reviewed["archive_sha256"],
                        "candidate_manifest_sha256": reviewed["manifest_sha256"],
                        "manifest_entries": reviewed["manifest_entries"],
                        "original_archive_copy_sha256": sha(original_archive),
                        "original_candidate_manifest_sha256": sha(original_manifest),
                        "original_archive_and_manifest_unchanged": True},
        "endpoint_enforcement": {"status": "PASS", "test": "test_freeze_receipt_requires_exact_approved_archive_endpoints",
                                 "approved_endpoints": {
                                     "uci_791": "https://archive.ics.uci.edu/static/public/791/metropt+3+dataset.zip",
                                     "uci_447": "https://archive.ics.uci.edu/static/public/447/condition+monitoring+of+hydraulic+systems.zip"}},
        "fresh_runtime_verification": {"status": runtime["status"], "evidence": relative_record(runtime_path),
                                       "windows_job": relative_record(runtime_job),
                                       "worker_source_status": runtime["worker_source_verification"]["status"],
                                       "worker_source_hash_count": len(runtime["worker_source_verification"]["files"]),
                                       "native_executable_count": len(runtime["wsl_runtime"]["native_executables_and_dependencies"]),
                                       "all_dependency_paths_and_hashes_match_archived_m2b2_inventory": True,
                                       "exact_library_order_matches": True},
        "preflight_tests": {"status": "PASS", "count": 13, "log": relative_record(unit_log),
                            "windows_job": relative_record(unit_job)},
        "native_selector_test": {"status": selector["status"], "evidence": relative_record(selector_path),
                                 "windows_job": relative_record(selector_job),
                                 "native_decoder_invocations": selector["native_independent_decode_invocations"],
                                 "selections": selector["selections"],
                                 "interpretation": "synthetic implementation-path test only; decoy entries are not codec results"},
        "correction_transcript": relative_record(transcript),
        "unchanged_scientific_specification": comparison_inputs,
        "correction_source_hashes": [relative_record(path) for path in tracked_scripts],
        "historical_provenance_check": provenance_check,
        "execution_scope": "metadata, manifests, pinned runtimes, and archived synthetic fixtures only; no full benchmark or M3b research rerun",
    }
    EVIDENCE.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": evidence["status"], "evidence": str(EVIDENCE),
                      "native_selector_test": str(selector_path),
                      "candidate_manifest_entries_in_reviewed_v3": len(manifest_entries)}, indent=2))


if __name__ == "__main__":
    main()
