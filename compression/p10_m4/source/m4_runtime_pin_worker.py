"""WSL-side runtime verifier; executes no codec and reads no data files."""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import platform
import re
import subprocess
import sys
import sysconfig
from pathlib import Path

from m4_runtime_pins import RuntimePinError, canonical_inventory, compare_inventory, load_reviewed_archive, sha256_file

ROOT = Path(__file__).resolve().parents[1]


def parse_ldd(text: str) -> dict[str, str]:
    resolved = {}
    for line in text.splitlines():
        match = re.match(r"\s*(\S+)\s+=>\s+(\S+)", line)
        if match and match.group(2) != "not":
            resolved[match.group(1)] = str(Path(match.group(2)).resolve())
    return resolved


def main() -> int:
    reviewed = load_reviewed_archive(ROOT)
    extension = reviewed["extension"]
    pin = reviewed["pinned_implementation"]
    environment = reviewed["m2b2_environment"]
    errors: list[str] = []

    wsl_pin = pin["runtime"]["wsl_m3b"]
    env_pin = wsl_pin["recorded_environment"]
    interpreter_pin = extension["additional_wsl_interpreter_pin"]
    actual_executable = Path(sys.executable)
    actual_executable_sha = sha256_file(actual_executable)
    executable_check = {
        "expected_path": interpreter_pin["path"], "actual_path": str(actual_executable),
        "path_matches": str(actual_executable) == interpreter_pin["path"],
        "expected_bytes": int(interpreter_pin["bytes"]), "actual_bytes": actual_executable.stat().st_size,
        "expected_sha256": interpreter_pin["sha256"], "actual_sha256": actual_executable_sha,
    }
    executable_check["matches"] = (
        executable_check["path_matches"]
        and executable_check["expected_bytes"] == executable_check["actual_bytes"]
        and executable_check["expected_sha256"] == actual_executable_sha
    )
    if not executable_check["matches"]:
        errors.append("WSL Python executable differs from the revised-candidate pin")

    actual_python = platform.python_version()
    actual_numpy = importlib.metadata.version("numpy")
    actual_blosc2 = importlib.metadata.version("blosc2")
    actual_platform = platform.system().lower()
    actual_machine = platform.machine()
    for name, actual, expected in (
        ("python", actual_python, env_pin["python"]),
        ("numpy", actual_numpy, env_pin["numpy"]),
        ("blosc2", actual_blosc2, env_pin["blosc2"]),
        ("platform", actual_platform, env_pin["platform"]),
        ("machine", actual_machine, interpreter_pin["machine"]),
    ):
        if str(actual) != str(expected):
            errors.append(f"WSL {name} version/platform differs from reviewed v3")

    package_root = Path(sysconfig.get_paths()["purelib"]).resolve()
    expected_package_path = Path(wsl_pin["site_packages_path"].replace("D:\\", "/mnt/d/").replace("\\", "/")).resolve()
    if package_root != expected_package_path:
        errors.append("WSL site-packages root differs from reviewed v3")
    package_inventory = canonical_inventory(package_root)
    package_comparison = compare_inventory(package_inventory, wsl_pin["site_packages_tree"])
    if package_comparison["status"] != "PASS":
        errors.append("WSL site-packages file set, sizes, or hashes differ from reviewed v3")

    expected_library_order = pin["native_codecs"]["library_path_order"]
    m2b2_root = Path("/mnt/d/2111/future_work/lrsc_operator_output_v3/p10_m2b2")
    expected_ld = ":".join(str(m2b2_root / relative) for relative in expected_library_order)
    actual_ld = os.environ.get("LD_LIBRARY_PATH", "")
    if actual_ld != expected_ld:
        errors.append("WSL LD_LIBRARY_PATH does not exactly match the reviewed M2b2 precedence")
    for variable in ("LD_PRELOAD", "LD_AUDIT", "PYTHONPATH", "PYTHONHOME"):
        if os.environ.get(variable):
            errors.append(f"WSL injected runtime variable is set: {variable}")

    m4_executables = pin["native_codecs"]["executables"]
    native_build = environment["native_build"]["binaries"]
    codec_records = environment["codec_binaries"]
    runtime_file_pins: dict[str, tuple[int, str]] = {}
    for codec in codec_records.values():
        for record in codec.get("unique_runtime_files", []):
            row = (int(record["bytes"]), str(record["sha256"]).lower())
            # Archived records may name a shared-library symlink (for
            # example libzfp.so.1) while ldd resolves its canonical SONAME
            # target (libzfp.so.1.0.1). Compare the resolved inventory path.
            resolved_pin_path = str(Path(str(record["path"])).resolve())
            prior = runtime_file_pins.get(resolved_pin_path)
            if prior is not None and prior != row:
                errors.append(f"archived M2b2 records conflict for {resolved_pin_path}")
            runtime_file_pins[resolved_pin_path] = row

    native_checks = {}
    for name in sorted(native_build):
        build_record = native_build[name]
        executable = Path(build_record["path"])
        actual_size = executable.stat().st_size if executable.is_file() else -1
        actual_sha = sha256_file(executable) if executable.is_file() else None
        m4_record = m4_executables[name]
        m4_path = str(m4_record["path"]).replace("D:\\", "/mnt/d/").replace("\\", "/")
        pin_matches = (
            str(executable) == m4_path
            and actual_size == int(build_record["bytes"]) == int(m4_record["bytes"])
            and actual_sha == str(build_record["sha256"]).lower() == str(m4_record["actual_sha256"]).lower()
        )
        ldd_run = subprocess.run(["ldd", str(executable)], capture_output=True, text=True,
                                 encoding="utf-8", errors="replace", check=False)
        actual_deps = parse_ldd(ldd_run.stdout + ldd_run.stderr)
        expected_deps = parse_ldd(str(build_record["ldd"]))
        dependency_paths_match = actual_deps == expected_deps
        dependency_hashes = {}
        for soname, resolved_path in sorted(actual_deps.items()):
            dependency = Path(resolved_path)
            actual_dep_size = dependency.stat().st_size if dependency.is_file() else -1
            actual_dep_sha = sha256_file(dependency) if dependency.is_file() else None
            expected_pin = runtime_file_pins.get(resolved_path)
            matches = expected_pin is not None and actual_dep_size == expected_pin[0] and actual_dep_sha == expected_pin[1]
            dependency_hashes[soname] = {
                "path": resolved_path, "expected_bytes": expected_pin[0] if expected_pin else None,
                "actual_bytes": actual_dep_size, "expected_sha256": expected_pin[1] if expected_pin else None,
                "actual_sha256": actual_dep_sha, "matches_archived_m2b2_pin": matches,
            }
            if not matches:
                errors.append(f"native dependency differs from archived M2b2 pin: {name}:{soname}")
        if ldd_run.returncode != 0 or "not found" in ldd_run.stdout + ldd_run.stderr:
            errors.append(f"ldd failed or reported missing dependencies for {name}")
        if not pin_matches:
            errors.append(f"native executable differs from archived M2b2/M4 pins: {name}")
        if not dependency_paths_match:
            errors.append(f"resolved dependency set differs from archived ldd set: {name}")
        native_checks[name] = {
            "path": str(executable), "bytes": actual_size, "sha256": actual_sha,
            "matches_archived_executable_pins": pin_matches,
            "expected_resolved_dependencies": expected_deps,
            "actual_resolved_dependencies": actual_deps,
            "resolved_dependency_set_matches": dependency_paths_match,
            "dependency_hashes": dependency_hashes,
        }

    result = {
        "schema": "lrsc.p10-m4.wsl-runtime-pin-worker.v1",
        "status": "PASS_FRESH_RUNTIME_PINS" if not errors else "FAIL",
        "dataset_or_holdout_accessed": False,
        "reviewed_v3_archive_sha256": reviewed["archive_sha256"],
        "reviewed_v3_manifest_sha256": reviewed["manifest_sha256"],
        "python": {"version_expected": env_pin["python"], "version_actual": actual_python,
                   "executable": executable_check, "numpy_expected": env_pin["numpy"],
                   "numpy_actual": actual_numpy, "blosc2_expected": env_pin["blosc2"],
                   "blosc2_actual": actual_blosc2, "platform_expected": env_pin["platform"],
                   "platform_actual": actual_platform,
                   "machine_expected": interpreter_pin["machine"], "machine_actual": actual_machine},
        "site_packages": {"root_expected": str(expected_package_path), "root_actual": str(package_root),
                           **package_comparison},
        "library_search_path": {"expected": expected_ld, "actual": actual_ld,
                                 "matches_archived_order": actual_ld == expected_ld},
        "native_executables_and_dependencies": native_checks,
        "errors": errors,
    }
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0 if not errors else 2


if __name__ == "__main__":
    raise SystemExit(main())
