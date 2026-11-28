"""Final post-run integrity check and full-workspace SHA-256 manifest builder."""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import shutil
import sys
import zipfile
from pathlib import Path

WORK = Path(r"D:\2111\future_work\lrsc_operator_output_v3\p10_m4_real_evaluation_20261125")
CANDIDATE = Path(r"D:\2111\future_work\lrsc_operator_output_v3\p10_m4_final_review_corrections_20261125")
RUN = WORK / "M4_COMPLETE_20261125T104911Z_17a607c0"
EXPECTED_MANIFEST = "c70476a7549b49215eaf3799ba25cbcae49cb366b716398807c82acd0166643d"
EXPECTED_REVIEW_ZIP = "c7fcc72cfa2874a8f29393dcffdefe5a955722d4d209caa115202a23a8859819"


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def hash_stream(stream, chunk_size: int = 1024 * 1024) -> tuple[int, str]:
    h = hashlib.sha256()
    count = 0
    for block in iter(lambda: stream.read(chunk_size), b""):
        count += len(block)
        h.update(block)
    return count, h.hexdigest()


def dump(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> None:
    sys.dont_write_bytecode = True
    if WORK.resolve().drive.upper() != "D:" or CANDIDATE.resolve().drive.upper() != "D:":
        raise SystemExit("D: only paths required")
    attestation_source = CANDIDATE / "P10_M4_SOURCE_INDEPENDENCE_ATTESTATION.md"
    candidate_inventory_source = CANDIDATE / "P10_M4_FREEZE_CANDIDATE_SHA256.txt"
    shutil.copy2(attestation_source, WORK / "P10_M4_SOURCE_INDEPENDENCE_ATTESTATION.md")
    shutil.copy2(candidate_inventory_source, WORK / "P10_M4_APPROVED_CANDIDATE_SHA256.txt")

    # Revalidate the approved candidate inventory using its own fail-closed checker.
    manifest_path = CANDIDATE / "P10_M4_FREEZE_CANDIDATE_SHA256.txt"
    archive_zip = CANDIDATE.parent / (CANDIDATE.name + ".zip")
    if sha(manifest_path) != EXPECTED_MANIFEST or sha(archive_zip) != EXPECTED_REVIEW_ZIP:
        raise SystemExit("approved candidate or review ZIP identity changed")
    spec = importlib.util.spec_from_file_location("m4_final_integrity_harness", CANDIDATE / "scripts" / "m4_harness.py")
    if spec is None or spec.loader is None:
        raise SystemExit("could not load pinned candidate manifest verifier")
    harness = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = harness
    spec.loader.exec_module(harness)
    if harness.freeze_manifest_digest() != EXPECTED_MANIFEST:
        raise SystemExit("one or more approved candidate files changed")

    acquisition_path = WORK / "P10_M4_ACQUISITION_RECEIPT.json"
    structural_path = WORK / "P10_M4_ARCHIVE_STRUCTURAL_VERIFICATION_COMPLETE_SCHEMA.json"
    source_receipt_path = WORK / "P10_M4_SOURCE_RECEIPT.json"
    evaluation_receipt_path = WORK / "P10_M4_EVALUATION_RECEIPT.json"
    acquisition = json.loads(acquisition_path.read_text(encoding="utf-8"))
    structural = json.loads(structural_path.read_text(encoding="utf-8"))
    source_receipt = json.loads(source_receipt_path.read_text(encoding="utf-8"))
    evaluation_receipt = json.loads(evaluation_receipt_path.read_text(encoding="utf-8"))
    if structural.get("status") != "PASS_SOURCE_STRUCTURE_MATCHES_REVIEWED_PARSER_CONTRACT":
        raise SystemExit("source schema verification status changed")
    if evaluation_receipt.get("reviewed_candidate_manifest_sha256") != EXPECTED_MANIFEST:
        raise SystemExit("evaluation receipt does not bind the authorized candidate manifest")
    if evaluation_receipt.get("approved_source_receipt_sha256") != sha(source_receipt_path):
        raise SystemExit("evaluation receipt no longer binds source custody")

    # Independently verify both archive containers and every file-member pin recorded in custody.
    archive_members_verified = 0
    for source_id, ds in source_receipt["datasets"].items():
        archive_path = WORK.joinpath(*ds["archive_path"].split("/"))
        if archive_path.stat().st_size != ds["archive_bytes"] or sha(archive_path) != ds["archive_sha256"]:
            raise SystemExit(f"archive hash/size mismatch: {source_id}")
        with zipfile.ZipFile(archive_path, "r") as zf:
            names = {i.filename for i in zf.infolist() if not i.is_dir()}
            if names != set(ds["member_records"]):
                raise SystemExit(f"archive member set mismatch: {source_id}")
            for name, expected in ds["member_records"].items():
                with zf.open(name, "r") as member:
                    size, digest = hash_stream(member)
                if size != int(expected["bytes"]) or digest != expected["sha256"]:
                    raise SystemExit(f"archive member hash/size mismatch: {source_id}/{name}")
                archive_members_verified += 1

    cases_path = RUN / "P10_M4_CASES.csv"
    summary_path = RUN / "P10_M4_SUMMARY.json"
    with cases_path.open("r", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    if len(rows) != 7744 or summary.get("case_rows") != 7744 or summary.get("status") != "PASS_COMPLETE":
        raise SystemExit("completed run fails the 7,744 row contract")
    if sum(r["case_type"] == "candidate" for r in rows) != 7040 or sum(r["case_type"] == "selector" for r in rows) != 704:
        raise SystemExit("direct/selector row count mismatch")
    if any(r["status"] != "PASS" for r in rows):
        raise SystemExit("at least one result failed its decoded reconstruction gate")
    if sha(WORK / "P10_M4_CASES.csv") != sha(cases_path) or sha(WORK / "P10_M4_SUMMARY.json") != sha(summary_path):
        raise SystemExit("workspace-root result copies differ from the completed harness results")

    # Verify every final case stream reference and its actual file hash/size.
    streams_verified = 0
    for row in rows:
        rel = Path(row["stream_path"])
        base = RUN if row["case_type"] == "selector" else RUN / "engine"
        stream_path = base / rel
        if not stream_path.is_file():
            raise SystemExit(f"case stream is missing: {row['object_id']} / {row['method']} / {rel}")
        if sha(stream_path) != row["stream_sha256"]:
            raise SystemExit(f"case stream SHA-256 differs from CSV: {row['object_id']} / {row['method']}")
        if stream_path.stat().st_size != int(row["complete_bytes"]):
            raise SystemExit(f"case complete-byte count differs from serialized stream: {row['object_id']} / {row['method']}")
        streams_verified += 1

    runtime_path = RUN / "P10_M4_RUNTIME_PIN_VERIFICATION.json"
    runtime = json.loads(runtime_path.read_text(encoding="utf-8"))
    if runtime.get("status") != "PASS_FRESH_RUNTIME_PINS" or not runtime.get("verified_before_prospective_codec_execution"):
        raise SystemExit("fresh runtime-pin verification did not pass")
    enforcement = json.loads((RUN / "P10_M4_RESOURCE_ENFORCEMENT.json").read_text(encoding="utf-8"))
    if enforcement.get("status") != "PASS_WINDOWS_JOB_AND_WSL_CGROUP_REQUIRED":
        raise SystemExit("resource enforcement record did not pass")
    job_candidates = sorted((WORK / "execution_records").glob("P10_M4_WINDOWS_JOB_RUN_*.json"))
    successful_jobs = [json.loads(p.read_text(encoding="utf-8")) for p in job_candidates
                       if json.loads(p.read_text(encoding="utf-8")).get("process_exit_code") == 0]
    if not successful_jobs:
        raise SystemExit("successful Windows Job receipt is absent")
    job = successful_jobs[-1]
    if not job.get("peak_job_memory_within_limit") or not job.get("peak_process_memory_within_limit"):
        raise SystemExit("Windows Job Object peak memory exceeded the reviewed limit")

    # A final acquisition status is recorded as a new immutable derivative; the original receipt stays untouched.
    acquisition_final = dict(acquisition)
    acquisition_final["status"] = "ACQUIRED_AND_STRUCTURALLY_VERIFIED"
    acquisition_final["structural_verification_sha256"] = sha(structural_path)
    acquisition_final["source_receipt_sha256"] = sha(source_receipt_path)
    dump(WORK / "P10_M4_ACQUISITION_RECEIPT_FINAL.json", acquisition_final)

    wsl = runtime.get("wsl_runtime", {})
    windows = runtime.get("windows_runtime", {})
    environment = {
        "schema": "lrsc.p10-m4.execution-environment.v1",
        "status": "PASS_PINNED_RUNTIME_VERIFIED_BEFORE_CODEC_EXECUTION",
        "approved_candidate_manifest_sha256": EXPECTED_MANIFEST,
        "candidate_runtime_validation": runtime,
        "windows_python": {
            "executable": windows.get("python_executable"),
            "version": windows.get("python_version_actual"),
            "sha256": windows.get("python_executable_sha256"),
            "numpy_version": windows.get("packages", {}).get("numpy", {}).get("package_version_actual"),
            "scipy_version": windows.get("packages", {}).get("scipy", {}).get("package_version_actual"),
            "package_pin_status": {name: entry.get("status") for name, entry in windows.get("packages", {}).items()},
        },
        "wsl": {
            "runtime_status": wsl.get("status"),
            "python": wsl.get("python"),
            "library_search_path": wsl.get("library_search_path"),
            "native_executables_and_dependencies": wsl.get("native_executables_and_dependencies"),
            "site_packages": wsl.get("site_packages"),
            "worker_exit_code": runtime.get("wsl_worker_exit_code"),
        },
        "execution_limits": {
            "windows_job_memory_limit_bytes": enforcement.get("windows_job", {}).get("job_memory_limit_bytes"),
            "windows_job_peak_memory_bytes": job.get("peak_job_memory_bytes"),
            "windows_job_peak_process_memory_bytes": job.get("peak_process_memory_bytes"),
            "wsl_cgroup_memory_max_bytes": enforcement.get("wsl_scope", {}).get("memory_max_bytes"),
            "wsl_memory_swap_max_bytes": enforcement.get("wsl_scope", {}).get("memory_swap_max_bytes"),
            "wsl_tasks_max": enforcement.get("wsl_scope", {}).get("tasks_max"),
            "wsl_peak_memory_measurement": "not recorded by the scoped runner",
        },
        "native_engine_source_and_binary_manifest": "The M4 complete run contains the copied frozen M3b/M2a/M2b1/M2b2 runner sources and native worker logs. Runtime binaries and dependency hashes were freshly resolved against the reviewed v3 pins; see the embedded candidate_runtime_validation and engine/references/m2b2_native/P10_M2B2_ENVIRONMENT.json.",
    }
    dump(WORK / "P10_M4_ENVIRONMENT.json", environment)
    decision_report = WORK / "P10_M4_SCIENTIFIC_DECISION_REPORT.md"
    report_text = decision_report.read_text(encoding="utf-8")
    attestation_note = (
        f"- Source-independence attestation dated November 25, 2026 is included as "
        f"`P10_M4_SOURCE_INDEPENDENCE_ATTESTATION.md` (SHA-256 `{sha(WORK / 'P10_M4_SOURCE_INDEPENDENCE_ATTESTATION.md')}`); "
        "the copied approved file inventory is `P10_M4_APPROVED_CANDIDATE_SHA256.txt`.\n"
    )
    anchor = "## Work executed and custody\n\n"
    if attestation_note not in report_text:
        report_text = report_text.replace(anchor, anchor + attestation_note)
        decision_report.write_text(report_text, encoding="utf-8")
    shutil.copy2(decision_report, WORK / "P10_M4_TECHNICAL_REPORT.md")

    # Final full-workspace manifest. Its sidecar is deliberately outside the manifest to avoid circular hashing.
    manifest_file = WORK / "P10_M4_EVIDENCE_SHA256.txt"
    sidecar = WORK / "P10_M4_EVIDENCE_SHA256.txt.sha256"
    manifest_entries = []
    for path in sorted(WORK.rglob("*"), key=lambda p: p.relative_to(WORK).as_posix().casefold()):
        if path.is_file() and path not in (manifest_file, sidecar):
            rel = path.relative_to(WORK).as_posix()
            manifest_entries.append(f"{sha(path)}  {path.stat().st_size}  {rel}")
    manifest_file.write_text(
        "# P10-M4 real evaluation SHA-256 evidence manifest v1\n"
        f"# files: {len(manifest_entries)}\n" + "\n".join(manifest_entries) + "\n", encoding="utf-8")
    manifest_hash = sha(manifest_file)
    sidecar.write_text(f"{manifest_hash}  P10_M4_EVIDENCE_SHA256.txt\n", encoding="ascii")

    # Verify every manifest line after writing, including all persisted streams and extracted source members.
    manifest_verified = 0
    for line in manifest_file.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        expected_hash, byte_text, rel = line.split("  ", 2)
        path = WORK.joinpath(*rel.split("/"))
        if not path.is_file() or path.stat().st_size != int(byte_text) or sha(path) != expected_hash:
            raise SystemExit(f"evidence manifest verification failed: {rel}")
        manifest_verified += 1
    if manifest_verified != len(manifest_entries):
        raise SystemExit("evidence manifest count changed during verification")

    execution_receipt = {
        "schema": "lrsc.p10-m4.real-execution-receipt.v1",
        "status": "PASS_COMPLETE",
        "authorization_manifest_sha256": EXPECTED_MANIFEST,
        "authorization_review_zip_sha256": EXPECTED_REVIEW_ZIP,
        "approved_candidate_file_inventory_sha256": sha(WORK / "P10_M4_APPROVED_CANDIDATE_SHA256.txt"),
        "source_independence_attestation_sha256": sha(WORK / "P10_M4_SOURCE_INDEPENDENCE_ATTESTATION.md"),
        "user_authorization_reference": "P10_M4_USER_AUTHORIZATION_RECORD.md",
        "source_receipt_sha256": sha(source_receipt_path),
        "evaluation_receipt_sha256": sha(evaluation_receipt_path),
        "acquisition_final_receipt_sha256": sha(WORK / "P10_M4_ACQUISITION_RECEIPT_FINAL.json"),
        "run_directory": RUN.name,
        "run_summary_sha256": sha(summary_path),
        "case_rows": len(rows), "direct_method_rows": 7040, "selector_rows": 704,
        "object_count": 176, "sample_count": 661312, "criteria": ["joint_relL2_and_range_normalized_Linf", "relL2_only"],
        "all_case_rows_pass_reconstruction_gate": True,
        "archive_member_hashes_verified": archive_members_verified,
        "case_stream_references_and_hashes_verified": streams_verified,
        "fresh_runtime_pin_status": runtime["status"],
        "windows_job_receipt": {"process_exit_code": job.get("process_exit_code"),
                                 "memory_limit_bytes": job.get("memory_limit_bytes"),
                                 "peak_job_memory_bytes": job.get("peak_job_memory_bytes")},
        "wsl_scope": enforcement["wsl_scope"],
        "evidence_manifest_file_count_before_receipt": manifest_verified,
        "evidence_manifest_verification": "PASS_ALL_ENTRIES",
        "completed_utc": job.get("timestamp_utc"),
    }
    dump(WORK / "P10_M4_EXECUTION_RECEIPT.json", execution_receipt)
    # Bind the execution receipt itself by refreshing the manifest one last time, then verify its entry.
    # This is separate from earlier checks to make the final receipt an ordinary manifest-covered artifact.
    manifest_entries = []
    for path in sorted(WORK.rglob("*"), key=lambda p: p.relative_to(WORK).as_posix().casefold()):
        if path.is_file() and path not in (manifest_file, sidecar):
            rel = path.relative_to(WORK).as_posix()
            manifest_entries.append(f"{sha(path)}  {path.stat().st_size}  {rel}")
    manifest_file.write_text(
        "# P10-M4 real evaluation SHA-256 evidence manifest v1\n"
        f"# files: {len(manifest_entries)}\n" + "\n".join(manifest_entries) + "\n", encoding="utf-8")
    manifest_hash = sha(manifest_file)
    sidecar.write_text(f"{manifest_hash}  P10_M4_EVIDENCE_SHA256.txt\n", encoding="ascii")
    final_manifest = manifest_file.read_text(encoding="utf-8").splitlines()
    for line in final_manifest:
        if not line or line.startswith("#"):
            continue
        expected_hash, byte_text, rel = line.split("  ", 2)
        path = WORK.joinpath(*rel.split("/"))
        if not path.is_file() or path.stat().st_size != int(byte_text) or sha(path) != expected_hash:
            raise SystemExit(f"final evidence manifest verification failed: {rel}")
    print(json.dumps({
        "status": "PASS_EVIDENCE_INTEGRITY_VERIFIED",
        "candidate_manifest_sha256": EXPECTED_MANIFEST,
        "source_archive_members_verified": archive_members_verified,
        "case_rows": len(rows), "case_streams_verified": streams_verified,
        "evidence_files_sha256_verified": len(manifest_entries),
        "evidence_manifest_sha256": manifest_hash,
        "windows_job_peak_bytes": job.get("peak_job_memory_bytes"),
        "wsl_memory_max_bytes": enforcement["wsl_scope"].get("memory_max_bytes"),
    }, indent=2))


if __name__ == "__main__":
    main()
