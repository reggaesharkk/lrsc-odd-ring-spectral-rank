"""Verify the sealed review candidate, then create one reproducible ZIP on D:."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT.parent
MANIFEST = ROOT / "P10_M4_FREEZE_CANDIDATE_SHA256.txt"
ZIP_PATH = PARENT / f"{ROOT.name}_v3.zip"
ZIP_SHA_PATH = PARENT / f"{ROOT.name}_v3_ZIP_SHA256.txt"


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def candidate_inventory() -> tuple[list[Path], list[tuple[str, int, str]]]:
    if ROOT.drive.upper() != "D:" or PARENT.drive.upper() != "D:":
        raise RuntimeError("candidate and ZIP must be on D:")
    if not MANIFEST.is_file():
        raise RuntimeError("candidate checksum manifest is missing")
    files = sorted(
        (path for path in ROOT.rglob("*") if path.is_file()
         and "__pycache__" not in path.parts and path.suffix not in (".pyc", ".pyo")),
        key=lambda path: path.relative_to(ROOT).as_posix(),
    )
    expected = []
    declared_count = None
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():
        if line.startswith("files:"):
            declared_count = int(line.split(":", 1)[1].strip())
        elif line and not line.startswith(("#", "P10-M4 candidate", "workspace:")):
            digest, size, relative = line.split(maxsplit=2)
            expected.append((relative, int(size), digest.lower()))
    if declared_count != len(expected):
        raise RuntimeError("manifest declared entry count does not match its entries")
    actual_nonmanifest = {path.relative_to(ROOT).as_posix() for path in files if path != MANIFEST}
    expected_names = {row[0] for row in expected}
    if actual_nonmanifest != expected_names:
        raise RuntimeError("candidate inventory differs from its SHA-256 manifest")
    for relative, size, digest in expected:
        path = ROOT / Path(*relative.split("/"))
        if path.stat().st_size != size or sha(path) != digest:
            raise RuntimeError(f"candidate file does not match manifest: {relative}")
    return files, expected


def main() -> None:
    if ZIP_PATH.exists() or ZIP_SHA_PATH.exists():
        raise FileExistsError(f"refusing to overwrite final review package or hash: {ZIP_PATH}")
    files, expected = candidate_inventory()
    fd, temporary_name = tempfile.mkstemp(prefix=f"{ROOT.name}_", suffix=".zip.tmp", dir=PARENT)
    os.close(fd)
    temporary = Path(temporary_name)
    try:
        with zipfile.ZipFile(temporary, mode="w", compression=zipfile.ZIP_DEFLATED,
                             compresslevel=6, allowZip64=True) as archive:
            for path in files:
                arcname = f"{ROOT.name}/{path.relative_to(ROOT).as_posix()}"
                archive.write(path, arcname=arcname)
        with zipfile.ZipFile(temporary, mode="r") as archive:
            bad_member = archive.testzip()
            expected_members = {f"{ROOT.name}/{path.relative_to(ROOT).as_posix()}" for path in files}
            actual_members = set(archive.namelist())
            if bad_member is not None or actual_members != expected_members:
                raise RuntimeError(f"ZIP verification failed (bad={bad_member}, members_match={actual_members == expected_members})")
            if len(files) != len(expected) + 1:
                raise RuntimeError("ZIP inventory count differs from the self-excluded checksum manifest")
        os.replace(temporary, ZIP_PATH)
        record = {
            "zip": ZIP_PATH.name,
            "sha256": sha(ZIP_PATH),
            "bytes": ZIP_PATH.stat().st_size,
            "included_candidate_files": len(files),
            "manifest_covered_files": len(expected),
            "zip_testzip": "PASS",
            "candidate_manifest_sha256": sha(MANIFEST),
        }
        with ZIP_SHA_PATH.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(f"{record['sha256']} {record['bytes']} {record['zip']}\n")
            stream.write(f"candidate_manifest_sha256 {record['candidate_manifest_sha256']}\n")
        print(json.dumps(record, indent=2))
    finally:
        if temporary.exists():
            temporary.unlink()


if __name__ == "__main__":
    main()
