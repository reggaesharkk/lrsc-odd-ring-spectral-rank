#!/usr/bin/env python3
"""Deterministically seal the current unfrozen M4 candidate file inventory."""
from __future__ import annotations
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "P10_M4_FREEZE_CANDIDATE_SHA256.txt"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    files = [p for p in ROOT.rglob("*") if p.is_file() and p != MANIFEST
             and "__pycache__" not in p.parts and p.suffix not in (".pyc", ".pyo")]
    files.sort(key=lambda p: p.relative_to(ROOT).as_posix())
    lines = [
        "P10-M4 candidate checksum manifest (self-excluded; review must bind this file SHA-256)",
        f"workspace: {ROOT}",
        f"files: {len(files)}",
        "# SHA256 BYTES RELATIVE_PATH",
    ]
    for path in files:
        rel = path.relative_to(ROOT).as_posix()
        lines.append(f"{sha256(path)} {path.stat().st_size} {rel}")
    MANIFEST.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"sealed_files={len(files)}")
    print(f"manifest_sha256={sha256(MANIFEST)}")


if __name__ == "__main__":
    main()
