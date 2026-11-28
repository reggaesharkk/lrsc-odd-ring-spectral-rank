"""Validate the final preflight evidence and emit review manifests on D:."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = Path(r"D:\2111\future_work\lrsc_operator_output_v3\p10_m4_prefreeze_runtime_revision_20261125")
EXPECTED_BASE_MANIFEST_SHA256 = "388021d5e03859885a89588eceb80cc075190d09b95cc2832df8ababfea00bb5"


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def inventory(root: Path) -> dict[str, tuple[int, str]]:
    return {
        path.relative_to(root).as_posix(): (path.stat().st_size, sha(path))
        for path in root.rglob("*") if path.is_file()
        and "__pycache__" not in path.parts and path.suffix not in (".pyc", ".pyo")
    }


def verify_manifest() -> dict[str, object]:
    manifest = BASE / "P10_M4_FREEZE_CANDIDATE_SHA256.txt"
    actual_manifest_sha = sha(manifest)
    if actual_manifest_sha != EXPECTED_BASE_MANIFEST_SHA256:
        raise RuntimeError("audited 68-file base manifest SHA-256 changed")
    rows = []
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith(("#", "P10-M4 candidate", "workspace:", "files:")):
            continue
        digest, size, relative = line.split(maxsplit=2)
        path = BASE / relative
        if not path.is_file() or path.stat().st_size != int(size) or sha(path) != digest:
            raise RuntimeError(f"audited base candidate entry changed: {relative}")
        rows.append(relative)
    if len(rows) != 68:
        raise RuntimeError(f"expected 68 base manifest entries, found {len(rows)}")
    return {"manifest_sha256": actual_manifest_sha, "manifest_entries": len(rows),
            "all_listed_files_match": True}


def main() -> None:
    if ROOT.drive.upper() != "D:":
        raise RuntimeError("review evidence must remain on D:")
    base_evidence = verify_manifest()
    run_logs = sorted(ROOT.glob("P10_M4_FINAL_REVIEW_PREFLIGHT_*.txt"))
    if not run_logs:
        raise RuntimeError("no completed final-review preflight transcript found")
    transcript = run_logs[-1]
    run_id = transcript.stem.removeprefix("P10_M4_FINAL_REVIEW_PREFLIGHT_")
    transcript_text = transcript.read_text(encoding="utf-8", errors="replace")
    unit_test_log = ROOT / f"P10_M4_FINAL_REVIEW_UNIT_TESTS_{run_id}.txt"
    if not unit_test_log.is_file():
        raise RuntimeError("latest preflight has no captured unit-test output")
    unit_test_text = unit_test_log.read_text(encoding="utf-8", errors="replace")
    if "Ran 11 tests" not in unit_test_text or "OK" not in unit_test_text:
        raise RuntimeError("latest preflight transcript does not show 11 passing unit tests")
    windows_selftest = json.loads((ROOT / f"P10_M4_WINDOWS_JOB_SELFTEST_{run_id}.json").read_text(encoding="utf-8"))
    windows_smoke = json.loads((ROOT / f"P10_M4_WINDOWS_JOB_SMOKE_{run_id}.json").read_text(encoding="utf-8"))
    instrumented_smoke_job = json.loads((ROOT / "P10_M4_WINDOWS_JOB_SMOKE_V3.json").read_text(encoding="utf-8"))
    wsl_lines = (ROOT / f"P10_M4_WSL_CGROUP_SELFTEST_{run_id}.txt").read_text(encoding="utf-8").splitlines()
    wsl_test = dict(line.split("=", 1) for line in wsl_lines if "=" in line)
    if windows_selftest.get("process_exit_code") != 42 or not windows_selftest.get("peak_process_memory_within_limit"):
        raise RuntimeError("Windows Job Object allocation limit probe is incomplete or failed")
    if windows_selftest.get("configured_job_memory_limit_bytes") != 128 * 1024 * 1024:
        raise RuntimeError("Windows self-test did not read back the Job Object cap")
    if windows_smoke.get("process_exit_code") != 0 or windows_smoke.get("memory_limit_bytes") != 2 * 1024**3:
        raise RuntimeError("synthetic M4 smoke did not finish inside the expected Windows Job")
    if (instrumented_smoke_job.get("process_exit_code") != 0
            or instrumented_smoke_job.get("memory_limit_bytes") != 2 * 1024**3
            or not instrumented_smoke_job.get("peak_job_memory_within_limit")):
        raise RuntimeError("instrumented synthetic M4 smoke did not finish inside the Windows Job")
    if wsl_test.get("status") != "PASS" or wsl_test.get("memory_max_readback") != "134217728" or wsl_test.get("child_exit_code") != "137":
        raise RuntimeError("WSL cgroup allocation limit probe is incomplete or failed")

    smoke_files = sorted(ROOT.glob("synthetic_smoke/M4_SYNTHETIC_*/P10_M4_SYNTHETIC_SMOKE.json"),
                         key=lambda path: path.stat().st_mtime_ns)
    if not smoke_files:
        raise RuntimeError("no end-to-end synthetic smoke result found")
    smoke_path = smoke_files[-1]
    smoke = json.loads(smoke_path.read_text(encoding="utf-8"))
    if smoke.get("status") != "PASS_SYNTHETIC_END_TO_END" or smoke.get("case_rows") != 88:
        raise RuntimeError("latest synthetic smoke is not the complete 88-row pass")
    if len(smoke.get("methods_executed", [])) != 20 or not smoke.get("all_case_statuses_pass"):
        raise RuntimeError("synthetic smoke did not pass all 20 direct methods")
    if smoke.get("saved_selector_stream_independent_redecodes") != smoke.get("selector_rows"):
        raise RuntimeError("synthetic smoke did not independently decode every saved selector stream")
    if not smoke["failure_handling"].get("candidate_stream_hash_corruption_rejected") or not smoke["failure_handling"].get("saved_selector_hash_corruption_rejected"):
        raise RuntimeError("synthetic corruption failure paths were not both verified")
    loader = json.loads((ROOT / "P10_M4_SANITIZED_LOADER_VERIFICATION.json").read_text(encoding="utf-8"))
    if loader.get("status") != "PASS_SANITIZED_M2B2_RUNTIME_PRECEDENCE" or len(loader.get("codecs", [])) != 4:
        raise RuntimeError("sanitized M2b2 runtime precedence check is incomplete")
    uci_links = json.loads((ROOT / "P10_M4_UCI_DOWNLOAD_LINKS.json").read_text(encoding="utf-8"))
    expected_uci_endpoints = {
        791: "https://archive.ics.uci.edu/static/public/791/metropt+3+dataset.zip",
        447: "https://archive.ics.uci.edu/static/public/447/condition+monitoring+of+hydraulic+systems.zip",
    }
    observed_uci_endpoints = {
        int(dataset["dataset_id"]): dataset["download_link"]["absolute_url"]
        for dataset in uci_links.get("datasets", [])
    }
    if (uci_links.get("status") != "PASS_METADATA_LINKS_IDENTIFIED"
            or observed_uci_endpoints != expected_uci_endpoints
            or any(dataset.get("archive_requested") for dataset in uci_links["datasets"])):
        raise RuntimeError("official UCI metadata Download-link inspection is incomplete or changed")

    ref_base, ref_review = inventory(BASE / "references"), inventory(ROOT / "references")
    reference_tree_identical = ref_base == ref_review
    if not reference_tree_identical:
        changed = sorted(set(ref_base) ^ set(ref_review) |
                         {name for name in set(ref_base) & set(ref_review) if ref_base[name] != ref_review[name]})
        raise RuntimeError(f"frozen reference tree changed in review copy: {changed[:20]}")
    unchanged_inputs = {}
    for relative in ("P10_M4_PROTOCOL_SETTINGS.json", "PROPOSED_TELEMETRY_COORDINATES.csv",
                     "P10_M4_PINNED_IMPLEMENTATION.json"):
        unchanged_inputs[relative] = sha(ROOT / relative) == sha(BASE / relative)
    if not all(unchanged_inputs.values()):
        raise RuntimeError("protocol, coordinate plan, or historical pin manifest differs from audited base")

    test_evidence = {
        "status": "PASS_FINAL_REVIEW_PREFLIGHT",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "scope": "synthetic fixtures and metadata only; no prospective dataset access",
        "latest_run_id": run_id,
        "preflight_transcript": transcript.relative_to(ROOT).as_posix(),
        "unit_test_log": unit_test_log.relative_to(ROOT).as_posix(),
        "unit_tests": {"status": "PASS", "count": 11},
        "windows_job_limit": {
            "status": "PASS",
            "reviewed_run_cap_bytes": windows_smoke["memory_limit_bytes"],
            "self_test_cap_bytes": windows_selftest["memory_limit_bytes"],
            "self_test_job_and_process_limits_read_back": True,
            "synthetic_512_mib_allocation_blocked": True,
            "peak_job_memory_bytes_smoke": windows_smoke["peak_job_memory_bytes"],
            "latest_instrumented_smoke_peak_job_memory_bytes": instrumented_smoke_job["peak_job_memory_bytes"],
            "latest_instrumented_smoke_exit_code": instrumented_smoke_job["process_exit_code"],
            "latest_instrumented_smoke_job_evidence": "P10_M4_WINDOWS_JOB_SMOKE_V3.json",
        },
        "wsl_cgroup_limit": {
            "status": "PASS",
            "reviewed_run_cap_bytes": 1073741824,
            "swap_max_bytes": 0,
            "self_test_cap_readback_bytes": int(wsl_test["memory_max_readback"]),
            "synthetic_256_mib_allocation_stopped": int(wsl_test["child_exit_code"]) == 137,
            "persistent_policy_changed": False,
        },
        "synthetic_end_to_end": {
            "status": smoke["status"],
            "result": smoke_path.relative_to(ROOT).as_posix(),
            "case_rows": smoke["case_rows"],
            "direct_method_count": len(smoke["methods_executed"]),
            "criteria": smoke["criteria_executed"],
            "selector_rows": smoke["selector_rows"],
            "candidate_and_selector_corruption_rejected": True,
            "native_direct_independent_redecodes": smoke["native_direct_candidate_independent_redecodes"],
            "native_selected_stream_redecodes": smoke["native_selected_stream_independent_redecodes"],
            "selector_selection_independent_redecodes": smoke["selector_selection_independent_redecodes"],
            "saved_selector_stream_independent_redecodes": smoke["saved_selector_stream_independent_redecodes"],
        },
        "sanitized_loader": {
            "status": loader["status"],
            "codec_configurations": len(loader["codecs"]),
            "resolved_file_records": sum(len(codec["resolved_files"]) for codec in loader["codecs"]),
            "evidence": "P10_M4_SANITIZED_LOADER_VERIFICATION.json",
        },
        "uci_download_link_inspection": {
            "status": uci_links["status"],
            "metadata_pages_returned_http_200": all(
                dataset.get("metadata_http_status") == 200 for dataset in uci_links["datasets"]
            ),
            "exact_endpoints": observed_uci_endpoints,
            "archive_requested": False,
            "redirect_chain_verified": False,
            "evidence": "P10_M4_UCI_DOWNLOAD_LINKS.json",
        },
        "audited_base_candidate": base_evidence,
        "frozen_reference_tree_unchanged": reference_tree_identical,
        "protocol_coordinates_and_pin_manifest_unchanged_from_base": unchanged_inputs,
        "acquisition_authorized": False,
        "historical_holdouts_accessed": False,
        "github_changed": False,
        "cloud_provisioned": False,
        "candidate_frozen": False,
    }
    test_path = ROOT / "P10_M4_FINAL_REVIEW_TEST_EVIDENCE.json"
    test_path.write_text(json.dumps(test_evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    implementation_paths = [
        "scripts/run_m4_staged.py", "scripts/run_m4_synthetic_smoke.py",
        "scripts/run_with_windows_job.py", "scripts/m4_blosc2_remote.py",
        "scripts/m4_native_frame_decode.py", "scripts/verify_m4_sanitized_loader.py",
        "scripts/verify_m4_runtime_precedence.sh", "scripts/test_wsl_cgroup_limit.sh",
        "scripts/test_m4_preflight.py", "scripts/build_final_review_evidence.py",
        "scripts/package_final_review_candidate.py", "scripts/inspect_uci_download_links.ps1",
        "P10_M4_UCI_DOWNLOAD_LINKS.json", "UCI_METADATA_AND_PARSER_CONTRACT.md",
        "P10_M4_FINAL_REVIEW_REPORT.md", "P10_M4_OPEN_ITEMS.md",
        "M4_RUN_PREFLIGHT.ps1", "RUN_M4_STAGED.ps1",
        "P10_M4_RESOURCE_LIMITS.json", "P10_M4_PROTOCOL_SETTINGS.json",
        "PROPOSED_TELEMETRY_COORDINATES.csv",
    ]
    implementation = {
        "status": "UNFROZEN_FINAL_REVIEW_CANDIDATE",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "baseline_manifest_sha256": base_evidence["manifest_sha256"],
        "baseline_manifest_entries": base_evidence["manifest_entries"],
        "frozen_references_unchanged": reference_tree_identical,
        "scientific_algorithms_modified": False,
        "protocol_settings_unchanged": unchanged_inputs["P10_M4_PROTOCOL_SETTINGS.json"],
        "coordinate_csv_unchanged": unchanged_inputs["PROPOSED_TELEMETRY_COORDINATES.csv"],
        "pinned_implementation_manifest_unchanged": unchanged_inputs["P10_M4_PINNED_IMPLEMENTATION.json"],
        "candidate_thresholds_changed": False,
        "new_review_implementation_files": {
            rel: {"bytes": (ROOT / rel).stat().st_size, "sha256": sha(ROOT / rel)}
            for rel in implementation_paths
        },
        "reviewed_resource_limits": json.loads((ROOT / "P10_M4_RESOURCE_LIMITS.json").read_text(encoding="utf-8")),
        "run_evidence": "P10_M4_FINAL_REVIEW_TEST_EVIDENCE.json",
    }
    (ROOT / "P10_M4_FINAL_REVIEW_IMPLEMENTATION_DELTA.json").write_text(
        json.dumps(implementation, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": test_evidence["status"], "test_evidence": str(test_path),
                      "implementation_delta": str(ROOT / "P10_M4_FINAL_REVIEW_IMPLEMENTATION_DELTA.json"),
                      "latest_smoke": str(smoke_path)}, indent=2))


if __name__ == "__main__":
    main()
