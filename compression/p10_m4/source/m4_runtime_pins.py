"""Fresh pre-execution runtime checks against the archived, reviewed v3 ZIP."""
from __future__ import annotations

import hashlib
import importlib
import importlib.metadata
import json
import os
import platform
import re
import subprocess
import sys
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

EXTENSION_NAME = "P10_M4_REVIEWED_RUNTIME_PIN_EXTENSION.json"
WINDOWS_PACKAGES = ("numpy", "scipy")


class RuntimePinError(RuntimeError):
    """A required runtime pin or reviewed archive check did not match."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def canonical_inventory(root: Path) -> list[dict[str, Any]]:
    if not root.is_dir():
        raise RuntimePinError(f"pinned package directory is missing: {root}")
    paths = [path for path in root.rglob("*") if path.is_file()
             and "__pycache__" not in path.parts and path.suffix not in (".pyc", ".pyo")]
    paths.sort(key=lambda path: path.relative_to(root).as_posix())
    return [{"path": path.relative_to(root).as_posix(), "bytes": path.stat().st_size,
             "sha256": sha256_file(path)} for path in paths]


def compare_inventory(actual: list[dict[str, Any]], expected: dict[str, Any]) -> dict[str, Any]:
    expected_files = {item["path"]: (int(item["bytes"]), str(item["sha256"]).lower())
                      for item in expected.get("files", [])}
    actual_files = {item["path"]: (int(item["bytes"]), str(item["sha256"]).lower())
                    for item in actual}
    missing = sorted(expected_files.keys() - actual_files.keys())
    extra = sorted(actual_files.keys() - expected_files.keys())
    changed = sorted(path for path in expected_files.keys() & actual_files.keys()
                     if expected_files[path] != actual_files[path])
    return {"status": "PASS" if not missing and not extra and not changed else "FAIL",
            "expected_file_count": len(expected_files), "actual_file_count": len(actual_files),
            "missing_paths": missing, "extra_paths": extra, "changed_paths": changed,
            "aggregate_sha256_expected": expected.get("aggregate_sha256"),
            "all_paths_sizes_and_hashes_match": not missing and not extra and not changed}


def _parse_candidate_manifest(data: bytes) -> tuple[str, dict[str, tuple[int, str]]]:
    text = data.decode("utf-8")
    declared = None
    entries: dict[str, tuple[int, str]] = {}
    for line in text.splitlines():
        if line.startswith("files:"):
            declared = int(line.split(":", 1)[1].strip())
        elif line and not line.startswith(("#", "P10-M4 candidate", "workspace:")):
            digest, size, relative = line.split(maxsplit=2)
            if relative in entries:
                raise RuntimePinError(f"duplicate entry in reviewed v3 manifest: {relative}")
            entries[relative] = (int(size), digest.lower())
    if declared is None or declared != len(entries):
        raise RuntimePinError("reviewed v3 manifest entry count is invalid")
    return sha256_bytes(data), entries


def load_reviewed_archive(root: Path) -> dict[str, Any]:
    extension_path = root / EXTENSION_NAME
    extension = json.loads(extension_path.read_text(encoding="utf-8"))
    archive_path = root / extension["reviewed_v3_archive"]["path"]
    actual_archive_sha = sha256_file(archive_path)
    expected_archive_sha = extension["reviewed_v3_archive"]["sha256"].lower()
    if actual_archive_sha != expected_archive_sha:
        raise RuntimePinError("embedded reviewed v3 ZIP hash does not match its reviewed pin")
    archive_root = str(extension["reviewed_v3_archive"]["archive_root"])
    with zipfile.ZipFile(archive_path, "r") as archive:
        manifest_member = f"{archive_root}/P10_M4_FREEZE_CANDIDATE_SHA256.txt"
        manifest_bytes = archive.read(manifest_member)
        manifest_sha, entries = _parse_candidate_manifest(manifest_bytes)
        if manifest_sha != extension["reviewed_v3_archive"]["internal_candidate_manifest_sha256"].lower():
            raise RuntimePinError("embedded reviewed v3 candidate manifest SHA-256 changed")
        if len(entries) != 1889:
            raise RuntimePinError(f"reviewed v3 manifest entry count changed: {len(entries)}")

        def read_pinned(relative: str) -> bytes:
            if relative not in entries:
                raise RuntimePinError(f"reviewed v3 manifest does not pin required file: {relative}")
            expected_bytes, expected_hash = entries[relative]
            member = f"{archive_root}/{relative}"
            data = archive.read(member)
            if len(data) != expected_bytes or sha256_bytes(data) != expected_hash:
                raise RuntimePinError(f"reviewed v3 archived inventory file failed its pin: {relative}")
            return data

        pin_rel = extension["reviewed_inventory_sources"]["p10_m4_pinned_implementation"]
        env_rel = extension["reviewed_inventory_sources"]["p10_m2b2_environment"]
        pinned_implementation = json.loads(read_pinned(pin_rel).decode("utf-8"))
        m2b2_environment = json.loads(read_pinned(env_rel).decode("utf-8"))
        workers = {}
        for relative in extension["required_worker_sources"]:
            data = read_pinned(relative)
            workers[relative] = {"bytes": len(data), "sha256": sha256_bytes(data), "data": data}
        return {"extension": extension, "archive_sha256": actual_archive_sha,
                "manifest_sha256": manifest_sha, "manifest_entries": len(entries),
                "pinned_implementation": pinned_implementation,
                "m2b2_environment": m2b2_environment, "worker_sources": workers,
                "manifest_entries_map": entries}


def verify_windows_runtime(root: Path, reviewed: dict[str, Any]) -> dict[str, Any]:
    pin = reviewed["pinned_implementation"]["runtime"]["windows_m3b"]
    errors: list[str] = []
    expected_exe = Path(pin["python_executable"]).resolve()
    actual_exe = Path(sys.executable).resolve()
    exe_bytes = actual_exe.stat().st_size if actual_exe.is_file() else -1
    exe_sha = sha256_file(actual_exe) if actual_exe.is_file() else None
    if os.path.normcase(str(actual_exe)) != os.path.normcase(str(expected_exe)):
        errors.append("Windows Python executable path differs from the reviewed pin")
    if exe_sha != pin["python_executable_sha256"]:
        errors.append("Windows Python executable SHA-256 differs from the reviewed pin")
    actual_version = platform.python_version()
    if actual_version != pin["python"]:
        errors.append("Windows Python version differs from the reviewed pin")

    package_results: dict[str, Any] = {}
    for package in WINDOWS_PACKAGES:
        module = importlib.import_module(package)
        actual_package_version = importlib.metadata.version(package)
        expected_version = pin[package]
        package_root = Path(module.__file__).resolve().parent
        actual_inventory = canonical_inventory(package_root)
        comparison = compare_inventory(actual_inventory, pin["package_tree_hashes"][package])
        comparison.update({"package_version_expected": expected_version,
                           "package_version_actual": actual_package_version,
                           "package_version_matches": actual_package_version == expected_version,
                           "package_root": str(package_root)})
        if actual_package_version != expected_version or comparison["status"] != "PASS":
            errors.append(f"Windows {package} package version or file inventory differs from reviewed v3")
        package_results[package] = comparison
    result = {"status": "PASS" if not errors else "FAIL", "python_executable": str(actual_exe),
              "python_executable_bytes": exe_bytes, "python_executable_sha256": exe_sha,
              "python_version_expected": pin["python"], "python_version_actual": actual_version,
              "python_executable_sha256_matches": exe_sha == pin["python_executable_sha256"],
              "packages": package_results, "errors": errors}
    return result


def verify_worker_source_copies(root: Path, reviewed: dict[str, Any]) -> dict[str, Any]:
    checks = {}
    for relative, item in reviewed["worker_sources"].items():
        current = root / Path(*PurePosixPath(relative).parts)
        actual_bytes = current.stat().st_size if current.is_file() else -1
        actual_sha = sha256_file(current) if current.is_file() else None
        matches = actual_bytes == item["bytes"] and actual_sha == item["sha256"]
        checks[relative] = {"expected_bytes": item["bytes"], "actual_bytes": actual_bytes,
                            "expected_sha256": item["sha256"], "actual_sha256": actual_sha,
                            "matches_reviewed_v3_archive": matches}
    return {"status": "PASS" if all(item["matches_reviewed_v3_archive"] for item in checks.values()) else "FAIL",
            "files": checks}


def _parse_last_json(stdout: str) -> dict[str, Any]:
    for line in reversed(stdout.splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                value = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict):
                return value
    raise RuntimePinError("WSL runtime pin worker returned no JSON evidence")


def verify_fresh_runtime(root: Path, wsl_command: list[str], evidence_path: Path,
                         timeout_seconds: int = 900) -> dict[str, Any]:
    """Verify Windows, WSL Python/Blosc2, native tools/dependencies, and workers."""
    evidence: dict[str, Any] = {
        "schema": "lrsc.p10-m4.fresh-runtime-verification.v1",
        "status": "FAIL_CLOSED",
        "verified_before_prospective_codec_execution": True,
        "dataset_or_holdout_accessed": False,
        "reviewed_inventory_source": "P10_M4_FINAL_REVIEW_V3.zip embedded in this candidate",
    }
    errors: list[str] = []
    try:
        reviewed = load_reviewed_archive(root)
        evidence["reviewed_v3_archive"] = {
            "sha256": reviewed["archive_sha256"], "manifest_sha256": reviewed["manifest_sha256"],
            "manifest_entries": reviewed["manifest_entries"],
            "pinned_inventory_sources": [
                "P10_M4_PINNED_IMPLEMENTATION.json",
                "references/m3b/m2b2_native/P10_M2B2_ENVIRONMENT.json",
            ],
        }
        windows = verify_windows_runtime(root, reviewed)
        workers = verify_worker_source_copies(root, reviewed)
        completed = subprocess.run(wsl_command, cwd=root, capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=timeout_seconds,
                                   check=False)
        try:
            wsl = _parse_last_json(completed.stdout)
        except Exception as exc:
            wsl = {"status": "FAIL", "stdout_tail": completed.stdout[-3000:],
                   "stderr_tail": completed.stderr[-3000:], "error": str(exc)}
        evidence["windows_runtime"] = windows
        evidence["wsl_runtime"] = wsl
        evidence["worker_source_verification"] = workers
        evidence["wsl_worker_exit_code"] = completed.returncode
        if windows["status"] != "PASS":
            errors.append("Windows Python/package pins failed")
        if workers["status"] != "PASS":
            errors.append("worker-source hashes differ from the reviewed v3 archive")
        if completed.returncode != 0 or wsl.get("status") != "PASS_FRESH_RUNTIME_PINS":
            errors.append("WSL Python/Blosc2/native dependency pins failed")
    except Exception as exc:
        errors.append(f"{type(exc).__name__}: {exc}")
        evidence["error"] = f"{type(exc).__name__}: {exc}"
    evidence["errors"] = errors
    evidence["status"] = "PASS_FRESH_RUNTIME_PINS" if not errors else "FAIL_CLOSED"
    evidence_path.parent.mkdir(parents=True, exist_ok=True)
    evidence_path.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if errors:
        raise RuntimePinError("fresh runtime verification failed closed; see " + str(evidence_path))
    return evidence
