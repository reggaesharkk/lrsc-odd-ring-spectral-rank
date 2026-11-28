"""Create provenance-only M4 pin and precheck records; never evaluates data."""
from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
M3B = Path(r"D:\2111\future_work\lrsc_operator_output_v3\p10_m3b_real_regime")
M2B2 = Path(r"D:\2111\future_work\lrsc_operator_output_v3\p10_m2b2")
EXPECTED_ARCHIVE_SHA256 = "116e5f8fe49359b45cbbd4c11c2c5287575c4123f1ec7ec9e1671cea9b4080e7"
ARCHIVE_NAMES = {
    "CODEX_M4_PREFREEZE_TASK.md",
    "LRSC_TECHNICAL_CLOSURE_THROUGH_M3B.md",
    "M3B_REPORT_LEVEL_REAUDIT.json",
    "P10_M4_TELEMETRY_PROTOCOL_DRAFT_v0_1.md",
    "PROPOSED_TELEMETRY_COORDINATES.csv",
    "SHA256SUMS.txt",
}
PINNED_CODE = (
    "scripts/m4_harness.py",
    "scripts/run_m4_staged.py",
    "scripts/run_native_m3b_m4.py",
    "scripts/m4_native_frame_decode.py",
    "scripts/test_m4_preflight.py",
    "scripts/seal_m4_precheck.py",
    "M4_RUN_PREFLIGHT.ps1",
    "P10_M4_PROTOCOL_SETTINGS.json",
    "PROPOSED_TELEMETRY_COORDINATES.csv",
    "RUN_M4_RUNTIME_DIAGNOSTICS_CHILD.sh",
    "scripts/verify_wsl_runtime.py",
    "scripts/seal_candidate_manifest.py",
)


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def hash_tree(path: Path) -> dict[str, object]:
    rows = []
    items = [item for item in path.rglob("*")
             if item.is_file() and "__pycache__" not in item.parts and item.suffix not in (".pyc", ".pyo")]
    # Sort the POSIX relative-path strings explicitly so WindowsPath case-folding
    # and pathlib component-order semantics cannot change the aggregate.
    items.sort(key=lambda item: item.relative_to(path).as_posix())
    for item in items:
        rows.append({"path": item.relative_to(path).as_posix(), "bytes": item.stat().st_size, "sha256": sha_file(item)})
    aggregate = sha_bytes("".join(f"{r['sha256']} {r['bytes']} {r['path']}\n" for r in rows).encode("utf-8"))
    return {"file_count": len(rows), "total_bytes": sum(int(r["bytes"]) for r in rows),
            "aggregate_sha256": aggregate, "files": rows}


def compare_trees(original: Path, copied: Path) -> dict[str, object]:
    a, b = hash_tree(original), hash_tree(copied)
    a_map = {r["path"]: (r["bytes"], r["sha256"]) for r in a["files"]}
    b_map = {r["path"]: (r["bytes"], r["sha256"]) for r in b["files"]}
    return {"original": str(original), "copy": str(copied), "original_files": len(a_map),
            "copy_files": len(b_map), "match": a_map == b_map,
            "missing_from_copy": sorted(set(a_map) - set(b_map)),
            "extra_in_copy": sorted(set(b_map) - set(a_map)),
            "changed": sorted(k for k in a_map.keys() & b_map.keys() if a_map[k] != b_map[k])}


def compare_reference_subset(original: Path, copied: Path) -> dict[str, object]:
    a, b = hash_tree(original), hash_tree(copied)
    a_map = {r["path"]: (r["bytes"], r["sha256"]) for r in a["files"]}
    b_map = {r["path"]: (r["bytes"], r["sha256"]) for r in b["files"]}
    changed_or_unmatched = sorted(path for path, value in b_map.items() if a_map.get(path) != value)
    return {"original": str(original), "copy": str(copied), "original_files": len(a_map),
            "copied_files": len(b_map), "copied_files_are_byte_exact_subset": not changed_or_unmatched,
            "intentionally_not_copied": sorted(set(a_map) - set(b_map)),
            "changed_or_unmatched_copies": changed_or_unmatched}


def compare_selected_files(original: Path, copied: Path, names: tuple[str, ...]) -> dict[str, object]:
    rows = []
    for name in names:
        src, dst = original / name, copied / name
        rows.append({"path": name, "source_exists": src.is_file(), "copy_exists": dst.is_file(),
                     "source_sha256": sha_file(src) if src.is_file() else None,
                     "copy_sha256": sha_file(dst) if dst.is_file() else None,
                     "match": src.is_file() and dst.is_file() and src.stat().st_size == dst.stat().st_size and sha_file(src) == sha_file(dst)})
    return {"original": str(original), "copy": str(copied), "selected_file_count": len(names),
            "match": all(r["match"] for r in rows), "files": rows}


def parse_manifest(path: Path) -> list[tuple[str, int, str]]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^([0-9a-f]{64})\s+(\d+)\s+(.+?)\s*$", line)
        if match:
            rows.append((match.group(1), int(match.group(2)), match.group(3)))
    return rows


def main() -> None:
    archive_path = ROOT / "LRSC_P10_M4_Closure_And_PreFreeze.zip"
    source_archive_path = Path(r"C:\Users\Asus\Downloads\LRSC_P10_M4_Closure_And_PreFreeze.zip")
    archive_hash = sha_file(archive_path)
    if archive_hash != EXPECTED_ARCHIVE_SHA256:
        raise SystemExit(f"copied M4 archive SHA-256 mismatch: {archive_hash}")
    source_archive_hash = sha_file(source_archive_path) if source_archive_path.is_file() else None
    if source_archive_hash != EXPECTED_ARCHIVE_SHA256:
        raise SystemExit(f"source Downloads archive is absent or has unexpected SHA-256: {source_archive_hash}")

    import zipfile
    with zipfile.ZipFile(archive_path) as zf:
        if set(zf.namelist()) != ARCHIVE_NAMES or zf.testzip() is not None:
            raise SystemExit("M4 archive member list or CRC verification failed")
        sums_bytes = zf.read("SHA256SUMS.txt")
        if not (ROOT / "SHA256SUMS.txt").is_file() or (ROOT / "SHA256SUMS.txt").read_bytes() != sums_bytes:
            raise SystemExit("extracted internal SHA256SUMS.txt does not match the archive member")
        sums = sums_bytes.decode("utf-8").splitlines()
        internal_rows = []
        for line in sums:
            digest, rel = line.split(maxsplit=1)
            data = zf.read(rel)
            actual = sha_bytes(data)
            extracted = ROOT / rel
            match = actual == digest.lower() and extracted.is_file() and sha_file(extracted) == actual
            internal_rows.append({"path": rel, "expected_sha256": digest.lower(), "actual_sha256": actual,
                                  "bytes": len(data), "archive_and_extracted_match": match})
        if len(internal_rows) != 5 or not all(r["archive_and_extracted_match"] for r in internal_rows):
            raise SystemExit("M4 internal SHA256SUMS audit failed")

    m3b_manifest = M3B / "P10_M3B_EVIDENCE_SHA256.txt"
    manifest_rows = parse_manifest(m3b_manifest)
    local_checks = []
    for digest, size, rel in manifest_rows:
        target = (M3B / Path(*Path(rel).parts)).resolve()
        if M3B.resolve() not in target.parents:
            raise SystemExit(f"unsafe path in M3b evidence manifest: {rel}")
        exists = target.is_file()
        actual_size = target.stat().st_size if exists else None
        actual_hash = sha_file(target) if exists else None
        local_checks.append({"path": rel, "expected_sha256": digest, "actual_sha256": actual_hash,
                             "expected_bytes": size, "actual_bytes": actual_size,
                             "match": exists and actual_size == size and actual_hash == digest})
    expected_count_match = len(manifest_rows) == 892
    if not expected_count_match or not all(r["match"] for r in local_checks):
        raise SystemExit("M3b local evidence manifest audit failed")

    re_audit = json.loads((ROOT / "M3B_REPORT_LEVEL_REAUDIT.json").read_text(encoding="utf-8"))
    upload_checks = []
    for name, expect in re_audit["verified_uploads"].items():
        target = M3B / name
        actual = {"sha256": sha_file(target), "bytes": target.stat().st_size}
        upload_checks.append({"path": name, "expected": expect, "actual": actual, "match": actual == expect})
    if not all(r["match"] for r in upload_checks):
        raise SystemExit("M3b report-level uploaded-file re-audit mismatch")

    ref_checks = [
        compare_selected_files(M3B / "scripts", ROOT / "references" / "m3b" / "scripts", (
            "run_classical_m3b.py", "run_native_m3b.py", "m3b_encoders.py", "m3b_wire.py",
            "blosc2_remote.py", "blosc2_worker.py")),
        compare_reference_subset(M3B / "references" / "frozen_m2a", ROOT / "references" / "m3b" / "frozen_m2a"),
        compare_reference_subset(M3B / "references" / "frozen_m2b1", ROOT / "references" / "m3b" / "frozen_m2b1"),
        compare_reference_subset(M3B / "references" / "m2b2_native", ROOT / "references" / "m3b" / "m2b2_native"),
    ]
    if not all(r.get("match", r.get("copied_files_are_byte_exact_subset", False)) for r in ref_checks):
        raise SystemExit("one or more copied M3b source files differ from the original workspace")

    build_path = ROOT / "references" / "m3b" / "m2b2_native" / "P10_M2B2_NATIVE_BUILD.json"
    env_path = ROOT / "references" / "m3b" / "m2b2_native" / "P10_M2B2_ENVIRONMENT.json"
    configs_path = ROOT / "references" / "m3b" / "m2b2_native" / "P10_M2B2_NATIVE_CONFIGS.json"
    build, environment, configs = (json.loads(p.read_text(encoding="utf-8")) for p in (build_path, env_path, configs_path))
    binary_paths = {
        "zfp": M2B2 / "native_codecs" / "bin" / "zfp",
        "sz3": M2B2 / "native_codecs" / "bin" / "sz3",
        "sz3_m2b2_helper": M2B2 / "native_codecs" / "bin" / "sz3_m2b2_helper",
        "fpzip": M2B2 / "native_codecs" / "bin" / "fpzip",
    }
    binary_audit = {}
    for name, path in binary_paths.items():
        recorded = build["binaries"][name]
        actual_hash = sha_file(path)
        binary_audit[name] = {"path": str(path), "bytes": path.stat().st_size,
                              "recorded_sha256": recorded["sha256"], "actual_sha256": actual_hash,
                              "matches_build_record": actual_hash == recorded["sha256"] and path.stat().st_size == recorded["bytes"]}
    if not all(r["matches_build_record"] for r in binary_audit.values()):
        raise SystemExit("native executable binary audit failed")

    library_paths = {
        "libzfp.so.1": M2B2 / "native_build" / "zfp" / "lib" / "libzfp.so.1",
        "libfpzip.so.1": M2B2 / "native_build" / "fpzip" / "lib" / "libfpzip.so.1",
        "libzstd.so": M2B2 / "native_codecs" / "sz3" / "lib" / "libzstd.so",
    }
    recorded_runtime = environment["codec_binaries"]
    recorded_libraries = {}
    for codec_record in recorded_runtime.values():
        for item in codec_record.get("unique_runtime_files", []):
            recorded_libraries[item["path"]] = item
    library_audit = {}
    for name, path in library_paths.items():
        expected_suffix = "/".join(path.parts[-4:])
        expected = next((item for recorded_path, item in recorded_libraries.items()
                         if recorded_path.replace("/mnt/d/", "D:/").endswith(expected_suffix)), None)
        try:
            actual_bytes, actual_hash = path.stat().st_size, sha_file(path)
            access_status = "FRESHLY_HASHED_FROM_WINDOWS"
        except OSError as exc:
            actual_bytes, actual_hash = None, None
            access_status = f"NOT_FRESHLY_ACCESSIBLE_FROM_WINDOWS: {type(exc).__name__}: {exc}"
        library_audit[name] = {"path": str(path), "actual_bytes": actual_bytes, "actual_sha256": actual_hash,
                               "recorded_m2b2_bytes": expected.get("bytes") if expected else None,
                               "recorded_m2b2_sha256": expected.get("sha256") if expected else None,
                               "fresh_hash_from_windows_on_D_drive": actual_hash is not None,
                               "access_status": access_status}

    python_path = M3B / "venv" / "Scripts" / "python.exe"
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", TEMP=str(ROOT / "temp"), TMP=str(ROOT / "temp"), TMPDIR=str(ROOT / "temp"))
    python_probe = subprocess.run([str(python_path), "-c",
        "import sys,numpy,scipy,json; print(json.dumps({'python':sys.version.split()[0],'numpy':numpy.__version__,'scipy':scipy.__version__}))"],
        cwd=ROOT, env=env, capture_output=True, check=True, text=True)
    windows_runtime = {**json.loads(python_probe.stdout.strip()), "python_executable": str(python_path),
                       "python_executable_sha256": sha_file(python_path),
                       "package_tree_hashes": {
                           "numpy": hash_tree(Path(r"C:\Users\Asus\AppData\Local\Programs\Python\Python312-arm64\Lib\site-packages\numpy")),
                           "scipy": hash_tree(Path(r"C:\Users\Asus\AppData\Local\Programs\Python\Python312-arm64\Lib\site-packages\scipy")),
                       }}
    site_packages = M3B / "venv_wsl" / "lib" / "python3.14" / "site-packages"
    wsl_runtime_record = json.loads((M3B / "P10_M3B_ENVIRONMENT.json").read_text(encoding="utf-8"))["wsl_blosc2_worker"]
    runtime_validation_path = ROOT / "P10_M4_RUNTIME_VALIDATION_V4.json"
    package_validation_path = ROOT / "P10_M4_BLOSC2_PACKAGE_FILE_HASH_COMPARISON_V4.json"
    inventory_path = ROOT / "P10_M4_BLOSC2_PACKAGE_FILE_HASHES_V4.csv"
    if not all(p.is_file() for p in (runtime_validation_path, package_validation_path, inventory_path)):
        raise SystemExit("fresh child-Bash runtime and Blosc2 per-file validation evidence is required")
    runtime_validation = json.loads(runtime_validation_path.read_text(encoding="utf-8"))
    package_validation = json.loads(package_validation_path.read_text(encoding="utf-8"))
    m2b2_runner = M2B2 / "RUN_M2B2_UBUNTU.sh"
    expected_ld_export = 'export LD_LIBRARY_PATH="$ROOT/native_build/zfp/lib:$ROOT/native_build/fpzip/lib:$ROOT/native_build/sz3/lib:$ROOT/native_codecs/zfp/lib:$ROOT/native_codecs/fpzip/lib:$ROOT/native_codecs/sz3/lib:${LD_LIBRARY_PATH:-}"'
    if expected_ld_export not in m2b2_runner.read_text(encoding="utf-8").splitlines():
        raise SystemExit("original M2b2 LD_LIBRARY_PATH runner export changed")
    if runtime_validation.get("source_runner_sha256") != sha_file(m2b2_runner):
        raise SystemExit("runtime diagnostic did not pin the current original M2b2 launcher")
    historical_evidence_manifest = M2B2 / "P10_M2B2_EVIDENCE_SHA256.txt"
    if runtime_validation.get("historical_evidence_manifest_sha256") != sha_file(historical_evidence_manifest):
        raise SystemExit("runtime diagnostic did not pin the original M2b2 evidence manifest")
    if runtime_validation.get("status") != "PASS":
        raise SystemExit("fresh WSL ldd/runtime library validation did not pass")
    if "ALL_BLOSC2_PACKAGE_FILES_IDENTICAL" not in package_validation.get("package_verdict", ""):
        raise SystemExit("fresh Blosc2 package-file hash comparison did not pass")
    wsl_runtime = {"recorded_environment": wsl_runtime_record,
                   "blosc2_package_tree": hash_tree(site_packages / "blosc2"),
                   "blosc2_dist_info_tree": hash_tree(site_packages / "blosc2-4.3.3.dist-info"),
                   "site_packages_tree": hash_tree(site_packages),
                   "site_packages_path": str(site_packages),
                   "execution_status": "RUNTIME_DEPENDENCY_AUDIT_PASS; no codec executed",
                   "runtime_validation_path": str(runtime_validation_path),
                   "runtime_validation_sha256": sha_file(runtime_validation_path),
                   "package_file_validation_path": str(package_validation_path),
                   "package_file_validation_sha256": sha_file(package_validation_path),
                   "package_file_validation_verdict": package_validation["package_verdict"],
                   "aggregate_sort_diagnosis": package_validation["aggregate_sort_diagnosis"]}

    harness = __import__("m4_harness")
    settings = json.loads((ROOT / "P10_M4_PROTOCOL_SETTINGS.json").read_text(encoding="utf-8"))
    def literal_assignment(path: Path, name: str):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == name for target in node.targets):
                return ast.literal_eval(node.value)
        raise SystemExit(f"pinned assignment {name} not found in {path}")
    m3b_classical = M3B / "scripts" / "run_classical_m3b.py"
    m3b_native = M3B / "scripts" / "run_native_m3b.py"
    source_selectors = literal_assignment(m3b_classical, "SELECTOR_SETS")
    source_ids = literal_assignment(m3b_classical, "MODE_IDS")
    source_classical_methods = literal_assignment(m3b_classical, "SERIAL_METHODS")
    source_native_methods = literal_assignment(m3b_native, "METHODS")
    settings_selectors = settings["selectors"]["existing_m3b_selectors"]
    if {k: list(v) for k, v in source_selectors.items()} != settings_selectors:
        raise SystemExit("P10-M4 settings selector A/B/C/D membership differs from frozen M3b source")
    if any(source_ids.get(name) != mode_id for name, mode_id in harness.MODE_IDS.items() if mode_id <= 16):
        raise SystemExit("P10-M4 mode IDs 1-16 differ from frozen M3b source")
    if set(source_classical_methods) | set(source_native_methods) != set(harness.MODE_IDS):
        raise SystemExit("P10-M4 20 direct candidate names differ from frozen M3b and M2b2 source")
    code_hashes = {name: {"bytes": (ROOT / name).stat().st_size, "sha256": sha_file(ROOT / name)} for name in PINNED_CODE}
    reference_hashes = {path.relative_to(ROOT).as_posix(): {"bytes": path.stat().st_size, "sha256": sha_file(path)}
                        for path in sorted((ROOT / "references" / "m3b").rglob("*"))
                        if path.is_file() and "__pycache__" not in path.parts and path.suffix not in (".pyc", ".pyo")}
    adapter_path = ROOT / "scripts" / "run_native_m3b_m4.py"
    original_native = (ROOT / "references" / "m3b" / "scripts" / "run_native_m3b.py").read_text(encoding="utf-8")
    adapted_native = adapter_path.read_text(encoding="utf-8")
    old_tmp = 'os.environ["TMPDIR"] = "/mnt/d/2111/future_work/lrsc_operator_output_v3/p10_m3b_real_regime/temp"'
    new_tmp = 'os.environ["TMPDIR"] = os.environ["LRSC_M4_TMPDIR"]'
    if original_native.count(old_tmp) != 1 or adapted_native != original_native.replace(old_tmp, new_tmp):
        raise SystemExit("M4 native runner adapter differs beyond its D:-local temp path override")

    pinned = {
        "schema": "P10-M4-PINNED-IMPLEMENTATION-v0.1",
        "status": "CANDIDATE_NOT_APPROVED_NOT_FROZEN",
        "dataset_evaluation_performed": False,
        "candidate_code": code_hashes,
        "protocol_settings_sha256": sha_file(ROOT / "P10_M4_PROTOCOL_SETTINGS.json"),
        "coordinate_sha256": sha_file(ROOT / "PROPOSED_TELEMETRY_COORDINATES.csv"),
        "m3b_reference_audit": {"evidence_manifest_sha256": sha_file(m3b_manifest),
                                "manifest_entries": len(manifest_rows), "all_entries_verified": True,
                                "all_copied_source_files_byte_exact": True, "tree_checks": ref_checks},
        "m3b_frozen_algorithms": {"reference_source_hashes": reference_hashes,
                                  "mode_ids": harness.MODE_IDS,
                                  "existing_selector_sets_from_source": {k: list(v) for k, v in source_selectors.items()},
                                  "classical_method_names_from_source": list(source_classical_methods),
                                  "native_method_names_from_source": list(source_native_methods),
                                  "Cstar": list(harness.CSTAR_METHODS), "Dstar": list(harness.DSTAR_METHODS),
                                  "native_ids_reserved": {k: harness.MODE_IDS[k] for k in ("zfp_fixed_accuracy", "sz3_abs", "sz3_rel", "fpzip_lossless")}},
        "native_codecs": {"sources": build["sources"], "build_settings": build["build"],
                          "compiler": build["compiler"], "configs_sha256": sha_file(configs_path),
                          "build_manifest_sha256": sha_file(build_path), "environment_manifest_sha256": sha_file(env_path),
                          "historical_evidence_manifest_sha256": sha_file(historical_evidence_manifest),
                          "executables": binary_audit, "D_drive_shared_libraries": library_audit,
                          "WSL_system_libraries": "Freshly resolved by ldd and rehashed under the exact M2b2 LD_LIBRARY_PATH precedence; see runtime validation evidence.",
                          "runtime_validation_sha256": sha_file(runtime_validation_path),
                          "library_path_source_runner": str(M2B2 / "RUN_M2B2_UBUNTU.sh"),
                          "library_path_source_runner_sha256": sha_file(m2b2_runner),
                          "library_path_order": ["native_build/zfp/lib", "native_build/fpzip/lib", "native_build/sz3/lib",
                                                 "native_codecs/zfp/lib", "native_codecs/fpzip/lib", "native_codecs/sz3/lib"],
                          "configurations": configs},
        "runtime": {"windows_m3b": windows_runtime, "wsl_m3b": wsl_runtime,
                    "wsl_cli_access": "Fresh child-Bash diagnostics completed; no native codec was executed."},
        "native_frame": {"bytes": 44, "layout_reference": "P10_M2B2_NATIVE_CONFIGS.json", "whole_object_native_streams": True},
        "selector_frame": {"bytes": 13, "layout": "8-byte magic/version || 1-byte global ID || payload || uint32 little-endian CRC32", "wire_source_sha256": harness.M3B_WIRE_SHA256, "encoder_source_sha256": harness.M3B_ENCODERS_SHA256},
        "adapter_note": {"original_run_native_m3b_sha256": sha_file(ROOT / "references" / "m3b" / "scripts" / "run_native_m3b.py"),
                         "adapter_change": "single TMPDIR assignment redirects WSL temp files from historical M3b to the current D:-local M4 run engine via LRSC_M4_TMPDIR; no codec or search code changed.",
                         "adapter_sha256": sha_file(adapter_path),
                         "wsl_launch_environment_change": "M4 controller and native decoder launch under bash -lc child processes with the exact M2b2 LD_LIBRARY_PATH directory order and thread variables; the native runner and decoder inherit that environment. No historical M3b/M2b2 source was edited.",
                         "pre_revision_pin_sha256": sha_file(ROOT / "P10_M4_PINNED_IMPLEMENTATION_BASELINE_PRE_RUNTIME_REVISION.json")},
        "m3b_historical_negative_result": "At joint tau=.001, C and D both totaled 15,883 bytes; under relL2-only, C=14,429 B and D=14,379 B (50 B, adjusted CO2 only).",
    }
    (ROOT / "P10_M4_PINNED_IMPLEMENTATION.json").write_text(json.dumps(pinned, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    test_log_path = ROOT / "P10_M4_TESTS.txt"
    test_log = test_log_path.read_text(encoding="utf-8") if test_log_path.is_file() else ""
    if "Ran 10 tests" not in test_log or "OK" not in test_log:
        raise SystemExit("P10_M4_TESTS.txt does not record the required 10-test passing synthetic preflight")
    precheck = {
        "schema": "P10-M4-PRECHECK-v0.1",
        "status": "PASS_PREFREEZE_AUDIT_WITH_OPEN_ITEMS",
        "candidate_status": "NOT_APPROVED_NOT_FROZEN",
        "archive": {"source_download_path": str(source_archive_path), "source_download_sha256": source_archive_hash,
                    "source_download_available": source_archive_hash is not None,
                    "source_matches_copy": source_archive_hash == archive_hash,
                    "path": str(archive_path), "expected_sha256": EXPECTED_ARCHIVE_SHA256,
                    "actual_sha256": archive_hash, "matches": archive_hash == EXPECTED_ARCHIVE_SHA256,
                    "internal_manifest_checks": internal_rows},
        "m3b_local_evidence_manifest": {"path": str(m3b_manifest), "entries_declared": 892,
                                         "entries_parsed": len(manifest_rows), "all_entries_match": True,
                                         "manifest_sha256": sha_file(m3b_manifest)},
        "m3b_uploaded_report_level_audit": {"status": re_audit["status"], "checks": upload_checks,
                                            "cases_checked": re_audit["cases_checked"], "payload_replay": False},
        "copied_reference_trees": ref_checks,
        "native_binary_hashes": binary_audit,
        "D_drive_native_library_hashes": library_audit,
        "synthetic_preflight": {"evidence_path": "P10_M4_TESTS.txt", "status": "PASS", "test_count": 10,
                                "evidence_sha256": sha_file(test_log_path), "evidence_bytes": test_log_path.stat().st_size},
        "dataset_access": False,
        "holdout_access": False,
        "network_or_prospective_download": False,
        "github_or_cloud_changes": False,
        "wsl_execution": "CHILD_BASH_RUNTIME_DIAGNOSTICS_PASS; exact M2b2 LD_LIBRARY_PATH order applied; all ldd-resolved dependency paths and hashes match P10_M2B2_ENVIRONMENT.json, with every D:-resident runtime library also cross-checked against P10_M2B2_EVIDENCE_SHA256.txt; no codec was executed.",
        "blosc2_package_file_hashes": {"status": package_validation["package_verdict"],
                                       "file_inventory_csv": inventory_path.name,
                                       "file_inventory_csv_sha256": sha_file(inventory_path),
                                       "comparison_sha256": sha_file(package_validation_path),
                                       "all_files_match": True,
                                       "mismatch_cause": "Platform-dependent pathlib component sort order; no package files changed."},
        "wsl_runtime_validation": {"status": runtime_validation["status"],
                                   "evidence_json": runtime_validation_path.name,
                                   "evidence_sha256": sha_file(runtime_validation_path),
                                   "diagnostic_log": "P10_M4_RUNTIME_DIAGNOSTICS_V4.txt",
                                   "diagnostic_log_sha256": sha_file(ROOT / "P10_M4_RUNTIME_DIAGNOSTICS_V4.txt"),
                                   "ldd_executables": {row["executable"]: row["status"] for row in runtime_validation["ldd_resolution"]},
                                   "direct_dependencies_verified": sum(len(row["libraries"]) for row in runtime_validation["ldd_resolution"]),
                                   "historical_m2b2_evidence_manifest_sha256": runtime_validation["historical_evidence_manifest_sha256"],
                                   "alternate_installed_zfp_copy_matches_historical_hash": runtime_validation["alternate_installed_zfp_copy"]["matches_historical_manifest"]},
        "independence": "UNRESOLVED; user attestation and provenance review are still required.",
        "license_and_source_layout": "Metadata/license claims are copied from the supplied draft; exact official endpoint, license evidence, archive/member layout, file names and full headers remain pending review.",
        "historical_evidence_modified": False,
    }
    (ROOT / "P10_M4_PRECHECK.json").write_text(json.dumps(precheck, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "scripts"))
    main()
