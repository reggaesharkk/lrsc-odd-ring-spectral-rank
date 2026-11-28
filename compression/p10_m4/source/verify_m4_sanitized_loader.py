"""Verify only ELF dependency resolution under the reviewed exact LD path."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import time
from pathlib import Path

M2B2 = Path("/mnt/d/2111/future_work/lrsc_operator_output_v3/p10_m2b2")
ENVIRONMENT = M2B2 / "P10_M2B2_ENVIRONMENT.json"
LIBRARY_DIRS = (
    "native_build/zfp/lib", "native_build/fpzip/lib", "native_build/sz3/lib",
    "native_codecs/zfp/lib", "native_codecs/fpzip/lib", "native_codecs/sz3/lib",
)
BINARIES = {
    "fpzip_lossless": M2B2 / "native_codecs/bin/fpzip",
    "sz3_abs": M2B2 / "native_codecs/bin/sz3_m2b2_helper",
    "sz3_rel": M2B2 / "native_codecs/bin/sz3_m2b2_helper",
    "zfp_fixed_accuracy": M2B2 / "native_codecs/bin/zfp",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def run(output_path: Path) -> None:
    if not str(output_path).startswith("/mnt/d/"):
        raise RuntimeError("loader verification evidence must be written on D:")
    expected = json.loads(ENVIRONMENT.read_text(encoding="utf-8"))["codec_binaries"]
    env = {k: v for k, v in os.environ.items() if k not in {
        "LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH", "PYTHONPATH", "PYTHONHOME"}}
    env["LD_LIBRARY_PATH"] = ":".join(str(M2B2 / item) for item in LIBRARY_DIRS)
    records = []
    for codec, binary in BINARIES.items():
        expected_files = {item["path"]: item for item in expected[codec]["unique_runtime_files"]}
        if not binary.is_file() or str(binary) not in expected_files:
            raise RuntimeError(f"pinned runtime binary missing from environment inventory: {codec}")
        result = subprocess.run(["/usr/bin/ldd", str(binary)], capture_output=True,
                                text=True, check=False, env=env)
        if result.returncode != 0:
            raise RuntimeError(f"ldd failed for {codec}: {result.stderr[-1000:]}")
        resolved = {str(binary)}
        for line in result.stdout.splitlines():
            match = re.match(r"\s*([^\s]+)\s+=>\s+(\S+)", line)
            if match and match.group(2).startswith("/"):
                resolved.add(match.group(2))
            else:
                direct = re.match(r"\s*(/\S+)\s+\(0x[0-9a-fA-F]+\)", line)
                if direct:
                    resolved.add(direct.group(1))
        system_interpreters = sorted(path for path in resolved
                                     if path not in expected_files and
                                     Path(path).name.startswith("ld-linux") and
                                     path.startswith(("/lib/", "/usr/lib/")))
        missing_expected = sorted(path for path in resolved
                                  if path not in expected_files and path not in system_interpreters)
        if missing_expected:
            raise RuntimeError(f"unreviewed dependency path(s) resolved for {codec}: {missing_expected}")
        resolved_records = []
        for path in sorted(resolved):
            file_path = Path(path)
            digest = sha256(file_path)
            byte_count = file_path.stat().st_size
            if path in expected_files:
                record = expected_files[path]
                if digest != record["sha256"] or byte_count != int(record["bytes"]):
                    raise RuntimeError(f"pinned runtime dependency changed: {path}")
                pin_status = "MATCHES_HISTORICAL_M2B2_ENVIRONMENT"
            else:
                pin_status = "OS_ELF_INTERPRETER_OBSERVED_NOT_LISTED_IN_HISTORICAL_CODEC_INVENTORY"
            resolved_records.append({"path": path, "bytes": byte_count, "sha256": digest,
                                     "historical_pin_status": pin_status})
        records.append({"codec": codec, "binary": str(binary), "ldd": result.stdout,
                        "resolved_files": resolved_records, "status": "PASS"})
    evidence = {
        "status": "PASS_SANITIZED_M2B2_RUNTIME_PRECEDENCE",
        "timestamp_unix": time.time(),
        "ld_library_path": env["LD_LIBRARY_PATH"],
        "inherited_ld_library_path_suffix": False,
        "ld_preload_ld_audit_pythonpath_pythonhome_removed": True,
        "shell_profile_loaded": False,
        "codec_executed": False,
        "historical_manifest": str(ENVIRONMENT),
        "codecs": records,
    }
    output_path.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": evidence["status"],
                      "codec_count": len(records),
                      "resolved_dependency_file_records": sum(len(r["resolved_files"]) for r in records),
                      "evidence": str(output_path)}, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.output)


if __name__ == "__main__":
    main()
