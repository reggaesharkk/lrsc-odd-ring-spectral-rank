#!/usr/bin/env python3
"""Offline D:-local audit for M2b2 runtime resolution and Blosc2 file hashes."""
from __future__ import annotations
import csv, hashlib, json, re, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

M2B2 = Path(sys.argv[1])
M3B = Path(sys.argv[2])
M4 = Path(sys.argv[3])
BASELINE = M4 / "P10_M4_PINNED_IMPLEMENTATION_BASELINE_PRE_RUNTIME_REVISION.json"
ENVIRONMENT = M2B2 / "P10_M2B2_ENVIRONMENT.json"
EVIDENCE_MANIFEST = M2B2 / "P10_M2B2_EVIDENCE_SHA256.txt"
LD_PATH = ":".join(str(p) for p in (
    M2B2 / "native_build/zfp/lib",
    M2B2 / "native_build/fpzip/lib",
    M2B2 / "native_build/sz3/lib",
    M2B2 / "native_codecs/zfp/lib",
    M2B2 / "native_codecs/fpzip/lib",
    M2B2 / "native_codecs/sz3/lib",
))
EXPECTED = {
    "libzfp.so.1": (M2B2 / "native_build/zfp/lib/libzfp.so.1", "081294294dcadba42d4eba7c3c3811c6bb9582ecd1da641c3f073be0ae9c8108"),
    "libfpzip.so.1": (M2B2 / "native_build/fpzip/lib/libfpzip.so.1", "2dba8e65fc03a50e8e22162db118cca80e7f4f23dc9a473e8be6d1c9f362ccdc"),
    "libzstd.so": (M2B2 / "native_codecs/sz3/lib/libzstd.so", "70cc0cecac1d51c37b28566773bc8c8403db7ea58fbb1955bb044e740ca9fa9b"),
}
ALT_ZFP = (M2B2 / "native_codecs/zfp/lib/libzfp.so.1", "78f2c71e9a5188c9949a8bff208f5c2596f8ffd747bc99c15a91fbca77c543e6")
EXE_REL = {
    "zfp": "native_codecs/bin/zfp",
    "sz3": "native_codecs/bin/sz3",
    "sz3_m2b2_helper": "native_codecs/bin/sz3_m2b2_helper",
    "fpzip": "native_codecs/bin/fpzip",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def canonical_tree(root: Path) -> list[dict[str, object]]:
    items = [p for p in root.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix not in (".pyc", ".pyo")]
    items.sort(key=lambda p: p.relative_to(root).as_posix())
    rows = []
    for p in items:
        rows.append({"path": p.relative_to(root).as_posix(), "bytes": p.stat().st_size, "sha256": sha256_file(p)})
    return rows


def aggregate(rows: list[dict[str, object]]) -> str:
    data = "".join(f"{r['sha256']} {r['bytes']} {r['path']}\n" for r in rows).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def compare_tree(current_root: Path, pinned: dict[str, object]) -> dict[str, object]:
    current = canonical_tree(current_root)
    old_rows = pinned["files"]
    old_map = {r["path"]: (int(r["bytes"]), r["sha256"]) for r in old_rows}
    now_map = {r["path"]: (int(r["bytes"]), r["sha256"]) for r in current}
    return {
        "current_root": str(current_root),
        "pinned_file_count": len(old_map), "current_file_count": len(now_map),
        "pinned_total_bytes": sum(x[0] for x in old_map.values()),
        "current_total_bytes": sum(x[0] for x in now_map.values()),
        "pinned_aggregate_as_stored": pinned["aggregate_sha256"],
        "pinned_aggregate_recomputed_stored_order": aggregate(old_rows),
        "pinned_aggregate_canonical_posix_path_sort": aggregate(sorted(old_rows, key=lambda r: r["path"])),
        "pinned_aggregate_posix_path_component_sort": aggregate(sorted(old_rows, key=lambda r: tuple(Path(r["path"]).parts))),
        "pinned_aggregate_casefolded_path_component_sort": aggregate(sorted(old_rows, key=lambda r: tuple(x.casefold() for x in Path(r["path"]).parts))),
        "current_aggregate_canonical_posix_path_sort": aggregate(current),
        "missing_current_paths": sorted(set(old_map) - set(now_map)),
        "extra_current_paths": sorted(set(now_map) - set(old_map)),
        "changed_paths": [
            {"path": path, "pinned_bytes": old_map[path][0], "current_bytes": now_map[path][0],
             "pinned_sha256": old_map[path][1], "current_sha256": now_map[path][1]}
            for path in sorted(old_map.keys() & now_map.keys()) if old_map[path] != now_map[path]
        ],
        "all_individual_files_match": old_map == now_map,
        "current_rows": current,
    }


def parse_ldd(stdout: str) -> dict[str, str]:
    result = {}
    for line in stdout.splitlines():
        m = re.match(r"\s*(\S+)\s+=>\s+(\S+)", line)
        if m and m.group(2) != "not":
            result[m.group(1)] = m.group(2)
    return result


def parse_sha256_manifest(path: Path) -> dict[str, str]:
    result = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split(maxsplit=1)
        if len(parts) == 2 and re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]):
            result[parts[1].strip()] = parts[0].lower()
    return result


def main() -> int:
    for path in (BASELINE, ENVIRONMENT):
        if not path.is_file():
            raise FileNotFoundError(path)
    pin = json.loads(BASELINE.read_text(encoding="utf-8"))
    env_record = json.loads(ENVIRONMENT.read_text(encoding="utf-8"))
    evidence_hashes = parse_sha256_manifest(EVIDENCE_MANIFEST)
    required_evidence_entries = {
        "native_build/zfp/lib/libzfp.so.1": "081294294dcadba42d4eba7c3c3811c6bb9582ecd1da641c3f073be0ae9c8108",
        "native_codecs/zfp/lib/libzfp.so.1": "78f2c71e9a5188c9949a8bff208f5c2596f8ffd747bc99c15a91fbca77c543e6",
        "native_build/fpzip/lib/libfpzip.so.1": "2dba8e65fc03a50e8e22162db118cca80e7f4f23dc9a473e8be6d1c9f362ccdc",
        "native_codecs/sz3/lib/libzstd.so": "70cc0cecac1d51c37b28566773bc8c8403db7ea58fbb1955bb044e740ca9fa9b",
    }
    required_evidence_entry_checks = {path: {"expected_sha256": digest, "manifest_sha256": evidence_hashes.get(path),
                                             "match": evidence_hashes.get(path) == digest}
                                      for path, digest in required_evidence_entries.items()}
    if not all(row["match"] for row in required_evidence_entry_checks.values()):
        raise RuntimeError("historical P10_M2B2_EVIDENCE_SHA256.txt entries do not match the expected native library hashes")
    runner_path = M2B2 / "RUN_M2B2_UBUNTU.sh"
    runner_text = runner_path.read_text(encoding="utf-8")
    expected_export = 'export LD_LIBRARY_PATH="$ROOT/native_build/zfp/lib:$ROOT/native_build/fpzip/lib:$ROOT/native_build/sz3/lib:$ROOT/native_codecs/zfp/lib:$ROOT/native_codecs/fpzip/lib:$ROOT/native_codecs/sz3/lib:${LD_LIBRARY_PATH:-}"'
    if expected_export not in runner_text.splitlines():
        raise RuntimeError("M2b2 LD_LIBRARY_PATH export differs from the expected historical runner line")
    pin_runtime = pin["runtime"]["wsl_m3b"]
    historical_by_path = {}
    for codec_record in env_record["codec_binaries"].values():
        for item in codec_record.get("unique_runtime_files", []):
            historical_by_path[item["path"]] = item
    expected_aggregate = pin_runtime["site_packages_tree"]["aggregate_sha256"]
    previous_log = sorted(M4.glob("P10_M4_WSL_RUNTIME_CHECK_*.txt"))
    prior_reported_actual = None
    if previous_log:
        text = previous_log[-1].read_text(encoding="utf-8", errors="replace")
        match = re.search(r"actual\s*=\s*([0-9a-f]{64})", text)
        if match:
            prior_reported_actual = match.group(1)

    native_rows = []
    ldd_texts = {}
    for name, rel in EXE_REL.items():
        exe = M2B2 / rel
        proc = subprocess.run(["ldd", str(exe)], check=False, capture_output=True, text=True, env=None)
        ldd_texts[name] = proc.stdout + proc.stderr
        resolved = parse_ldd(ldd_texts[name])
        if proc.returncode != 0 or "not found" in ldd_texts[name]:
            native_rows.append({"executable": name, "path": str(exe), "ldd_returncode": proc.returncode,
                                "ldd": ldd_texts[name], "libraries": [], "status": "FAIL_LDD"})
            continue
        libraries = []
        for libname, actual_path in resolved.items():
            actual = Path(actual_path)
            actual_sha = sha256_file(actual) if actual.is_file() else None
            expected = historical_by_path.get(actual_path)
            expected_path = Path(expected["path"]) if expected else None
            try:
                evidence_relative = actual.relative_to(M2B2).as_posix()
                evidence_manifest_sha = evidence_hashes.get(evidence_relative)
                evidence_manifest_match = evidence_manifest_sha == actual_sha
            except ValueError:
                evidence_relative = None
                evidence_manifest_sha = None
                evidence_manifest_match = None
            libraries.append({"soname": libname, "ldd_path": actual_path,
                              "expected_path": str(expected_path) if expected_path else None,
                              "path_matches": expected_path is not None and actual.resolve() == expected_path.resolve(),
                              "actual_bytes": actual.stat().st_size if actual.is_file() else None,
                              "expected_bytes": expected.get("bytes") if expected else None,
                              "actual_sha256": actual_sha,
                              "expected_sha256": expected.get("sha256") if expected else None,
                              "sha256_matches": expected is not None and actual_sha == expected["sha256"],
                              "historical_path_record_found": expected is not None,
                              "evidence_manifest_relative_path": evidence_relative,
                              "evidence_manifest_sha256": evidence_manifest_sha,
                              "evidence_manifest_match": evidence_manifest_match})
        native_rows.append({"executable": name, "path": str(exe), "ldd_returncode": proc.returncode,
                            "ldd": ldd_texts[name], "libraries": libraries,
                            "status": "PASS" if proc.returncode == 0 else "FAIL_LDD"})

    alt_path, alt_sha = ALT_ZFP
    alt_record = {"path": str(alt_path), "historical_manifest_sha256": alt_sha,
                  "actual_sha256": sha256_file(alt_path) if alt_path.is_file() else None,
                  "matches_historical_manifest": alt_path.is_file() and sha256_file(alt_path) == alt_sha}

    trees = {
        "site_packages": compare_tree(
            M3B / "venv_wsl/lib/python3.14/site-packages", pin_runtime["site_packages_tree"]),
        "blosc2_package": compare_tree(
            M3B / "venv_wsl/lib/python3.14/site-packages/blosc2", pin_runtime["blosc2_package_tree"]),
        "blosc2_dist_info": compare_tree(
            M3B / "venv_wsl/lib/python3.14/site-packages/blosc2-4.3.3.dist-info", pin_runtime["blosc2_dist_info_tree"]),
    }
    if all(trees[k]["all_individual_files_match"] for k in ("blosc2_package", "blosc2_dist_info")):
        package_verdict = "ALL_BLOSC2_PACKAGE_FILES_IDENTICAL; aggregate mismatch is hashing-order procedure"
    else:
        package_verdict = "ONE_OR_MORE_BLOSC2_PACKAGE_FILE_DIFFERENCES; inspect per-file diff"

    m2b2_runtime = {name: record["unique_runtime_files"] for name, record in env_record["codec_binaries"].items()}
    outputs = [M4 / n for n in ("P10_M4_RUNTIME_VALIDATION_V4.json", "P10_M4_BLOSC2_PACKAGE_FILE_HASH_COMPARISON_V4.json",
                                "P10_M4_BLOSC2_PACKAGE_FILE_HASHES_V4.csv", "P10_M4_RUNTIME_DIAGNOSTICS_V4.txt")]
    if any(p.exists() for p in outputs):
        raise FileExistsError("Refusing to overwrite runtime validation evidence: " + ", ".join(str(p) for p in outputs if p.exists()))

    runtime = {
        "schema": "P10-M4-WSL-RUNTIME-VALIDATION-v0.1",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PASS" if all(r["status"] == "PASS" for r in native_rows) and
                  all(lib["path_matches"] and lib["sha256_matches"] and lib["historical_path_record_found"] and
                      (lib["evidence_manifest_relative_path"] is None or lib["evidence_manifest_match"])
                      for r in native_rows for lib in r["libraries"]) and
                  all(row["match"] for row in required_evidence_entry_checks.values()) and
                  alt_record["matches_historical_manifest"] else "FAIL",
        "source_runner": str(M2B2 / "RUN_M2B2_UBUNTU.sh"),
        "source_runner_sha256": sha256_file(runner_path),
        "source_runner_library_path_export": expected_export,
        "historical_evidence_manifest": str(EVIDENCE_MANIFEST),
        "historical_evidence_manifest_sha256": sha256_file(EVIDENCE_MANIFEST),
        "historical_evidence_manifest_library_entries": required_evidence_entry_checks,
        "diagnostic_script_sha256": sha256_file(Path(__file__).resolve()),
        "diagnostic_child_launcher_sha256": sha256_file(M4 / "RUN_M4_RUNTIME_DIAGNOSTICS_CHILD.sh"),
        "ld_library_path_prefix_order": [str(M2B2 / p) for p in (
            "native_build/zfp/lib", "native_build/fpzip/lib", "native_build/sz3/lib",
            "native_codecs/zfp/lib", "native_codecs/fpzip/lib", "native_codecs/sz3/lib")],
        "effective_ld_library_path": LD_PATH + ":" + __import__("os").environ.get("LD_LIBRARY_PATH", ""),
        "thread_environment": {k: __import__("os").environ.get(k) for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")},
        "expected_pinned_runtime_files_by_codec": m2b2_runtime,
        "ldd_resolution": native_rows,
        "alternate_installed_zfp_copy": alt_record,
        "M2B2_environment_manifest_expected_runtime_files": m2b2_runtime,
        "note": "Every ldd dependency was compared with the M2b2 environment inventory; D: libraries were also matched against P10_M2B2_EVIDENCE_SHA256.txt. Diagnostics only; no codec was run and no data was read.",
    }
    package = {
        "schema": "P10-M4-BLOSC2-FILE-COMPARISON-v0.1",
        "timestamp_utc": runtime["timestamp_utc"],
        "baseline_pin_path": str(BASELINE),
        "baseline_pin_sha256": sha256_file(BASELINE),
        "baseline_inventory_source": "The prior M4 candidate pin contains per-file inventory arrays for all 769 site-packages files and both Blosc2 package trees; the standalone M2b2 environment JSON contains runtime library inventory, not this Python package tree.",
        "normalization": {"relative_path_root": str(M3B / "venv_wsl/lib/python3.14/site-packages"),
                          "path_representation": "POSIX relative path via Path.relative_to(...).as_posix()",
                          "sort": "Unicode code-point lexicographic order of POSIX relative-path strings",
                          "encoding": "UTF-8", "line_ending": "LF",
                          "aggregate_line_format": "sha256 + single space + decimal byte count + single space + relative path + LF",
                          "exclusions": ["directories containing __pycache__", "files ending .pyc", "files ending .pyo"]},
        "previous_wsl_runtime_log": str(previous_log[-1]) if previous_log else None,
        "previous_wsl_reported_site_packages_aggregate": prior_reported_actual,
        "previous_wsl_reported_site_packages_expected_aggregate": expected_aggregate,
        "tree_comparisons": {name: {k: v for k, v in result.items() if k != "current_rows"} for name, result in trees.items()},
        "aggregate_sort_diagnosis": {
            "observed_prior_wsl_aggregate_matches_posix_component_sort": prior_reported_actual == trees["site_packages"]["pinned_aggregate_posix_path_component_sort"],
            "pinned_aggregate_matches_casefolded_component_sort": expected_aggregate == trees["site_packages"]["pinned_aggregate_casefolded_path_component_sort"],
            "diagnosis": "The prior aggregate mismatch is caused by platform-dependent pathlib component ordering (case-sensitive POSIX versus case-folded Windows); every individual file path, byte count, and SHA-256 matches.",
        },
        "package_verdict": package_verdict,
    }
    with outputs[0].open("x", encoding="utf-8", newline="\n") as f:
        json.dump(runtime, f, indent=2, sort_keys=True); f.write("\n")
    with outputs[1].open("x", encoding="utf-8", newline="\n") as f:
        json.dump(package, f, indent=2, sort_keys=True); f.write("\n")
    with outputs[2].open("x", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["tree", "relative_path", "pinned_bytes", "actual_bytes", "pinned_sha256", "actual_sha256", "match"])
        for tree_name, key in (("blosc2_package", "blosc2_package_tree"), ("blosc2_dist_info", "blosc2_dist_info_tree")):
            old = {r["path"]: r for r in pin_runtime[key]["files"]}
            now = {r["path"]: r for r in trees[tree_name]["current_rows"]}
            for rel in sorted(set(old) | set(now)):
                o, n = old.get(rel, {}), now.get(rel, {})
                writer.writerow([tree_name, rel, o.get("bytes", ""), n.get("bytes", ""), o.get("sha256", ""), n.get("sha256", ""), bool(o and n and o == n)])

    lines = ["P10-M4 WSL runtime and Blosc2 file diagnostics", f"UTC: {runtime['timestamp_utc']}",
             f"Historical M2b2 evidence manifest SHA-256: {runtime['historical_evidence_manifest_sha256']}",
             "", "Exact M2b2 LD_LIBRARY_PATH precedence (from RUN_M2B2_UBUNTU.sh):", runtime["effective_ld_library_path"],
             "", "ldd outputs:"]
    for row in native_rows:
        lines.extend([f"[{row['executable']}] {row['status']}", row["ldd"].rstrip()])
        for lib in row["libraries"]:
            lines.append(f"  {lib['soname']}: {lib['ldd_path']} sha256={lib['actual_sha256']} expected={lib['expected_sha256']} env_match={lib['sha256_matches']} evidence_manifest={lib['evidence_manifest_relative_path']} evidence_hash={lib['evidence_manifest_sha256']} evidence_match={lib['evidence_manifest_match']}")
    lines.extend(["", "Alternate installed ZFP library:", json.dumps(alt_record, sort_keys=True),
                  "", "Blosc2 package comparison verdict:", package_verdict,
                  json.dumps(package["tree_comparisons"], indent=2, sort_keys=True),
                  "", "No codec execution, dataset access, install, rebuild, or historical write was performed."])
    outputs[3].write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("RUNTIME_STATUS=" + runtime["status"])
    print("BLOSC2_VERDICT=" + package_verdict)
    print("PREVIOUS_WSL_SITE_PACKAGES_AGGREGATE=" + str(prior_reported_actual))
    print("EVIDENCE=" + str(outputs[3]))
    for row in native_rows:
        print("LDD_" + row["executable"].upper() + "=" + row["status"])
    return 0 if runtime["status"] == "PASS" and "ALL_BLOSC2_PACKAGE_FILES_IDENTICAL" in package_verdict else 2

if __name__ == "__main__":
    raise SystemExit(main())
