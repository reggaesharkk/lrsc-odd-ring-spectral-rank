#!/usr/bin/env python3
"""Write a deterministic SHA256SUMS.txt for the deliverable package."""
from hashlib import sha256
from pathlib import Path

ROOT=Path(__file__).resolve().parent
FILES=(
    "LRSC_S2_RESEARCH_REPORT.md",
    "README.md",
    "S2_BB_INTERVALS.txt",
    "S2_INDEPENDENT_CHECK_K25.json",
    "S2_WITNESS_K25.json",
    "make_manifest.py",
    "reproduce.sh",
    "s2_certify.py",
    "s2_exact_box_bb.cpp",
    "s2_independent_verify.py",
    "s2_search_heuristic.py",
    "test_s2_joint.py",
    "logs/S2_BB_SEARCH.log",
    "logs/S2_BUILD.log",
    "logs/S2_HEURISTIC_DISCOVERY.log",
    "logs/S2_K25_CERTIFY.log",
    "logs/S2_K25_INDEPENDENT.log",
    "logs/S2_TESTS.log",
)

lines=[]
for name in FILES:
    path=ROOT/name
    if not path.is_file():
        raise SystemExit(f"missing manifest input: {name}")
    lines.append(f"{sha256(path.read_bytes()).hexdigest()}  {name}")
(ROOT/"SHA256SUMS.txt").write_text("\n".join(lines)+"\n",encoding="ascii")
print(f"WROTE SHA256SUMS.txt ({len(FILES)} files)")
