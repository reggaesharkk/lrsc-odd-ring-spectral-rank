#!/usr/bin/env python3
"""LRSC-L0: exploratory LOSSLESS baseline + reversible preprocessing comparison.

IMPORTANT: This is not the frozen LRSC P2M codec, and NOT evidence of LRSC-specific
compression gains. It only handles byte-exact reconstruction of existing files.
Runs entirely offline; default discovery is restricted to previously explored P2F
source snapshots. Never accesses prospective data or reserved final holdouts.
"""
from __future__ import annotations
import argparse
import csv
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import time

MAGIC = b"LRSC0"
MAX_INPUT = 10_000_000  # quick test only, 10 MB limit

P2F_SOURCES = {
    "EuStockMarkets.csv": "aa5513f3ca55daf51294accae9a3f946e957ba53f405dc4fafb4e125e5c03818",
    "seattle-weather.csv": "0845078a290b48e3149ab8639966824110a251db4e06fc144c06ebb534af23be",
    "co2-concentration.csv": "c1a4a970864145940a28225cae288618b156cb32f9a2a1b6606ba7124134febb",
}


def digest(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


_ZSTD_BACKEND = ""
try:
    import zstandard as zstd
    _ZSTD_BACKEND = f"python-zstandard {zstd.__version__}"
except ImportError:
    zstd = None
    _ZSTD_BACKEND = "zstd command-line executable"


def z_compress(data: bytes) -> bytes:
    if zstd is not None:
        return zstd.ZstdCompressor(level=6, write_content_size=True).compress(data)
    process = subprocess.run(["zstd", "-q", "-6", "-c"], input=data, capture_output=True, check=True)
    return process.stdout


def z_decompress(data: bytes) -> bytes:
    if zstd is not None:
        return zstd.ZstdDecompressor().decompress(data, max_output_size=MAX_INPUT)
    process = subprocess.run(["zstd", "-q", "-d", "-c"], input=data, capture_output=True, check=True)
    return process.stdout


def delta_encode(data: bytes) -> bytes:
    result = bytearray(len(data))
    prev = 0
    for i, b in enumerate(data):
        result[i] = (b - prev) & 255
        prev = b
    return bytes(result)


def delta_decode(data: bytes) -> bytes:
    result = bytearray(len(data))
    prev = 0
    for i, b in enumerate(data):
        prev = (prev + b) & 255
        result[i] = prev
    return bytes(result)


def xor_encode(data: bytes) -> bytes:
    result = bytearray(len(data))
    prev = 0
    for i, b in enumerate(data):
        result[i] = b ^ prev
        prev = b
    return bytes(result)


def xor_decode(data: bytes) -> bytes:
    result = bytearray(len(data))
    prev = 0
    for i, b in enumerate(data):
        prev ^= b
        result[i] = prev
    return bytes(result)


def shuffle_encode(data: bytes, step: int = 8) -> bytes:
    return b"".join(data[i::step] for i in range(step))


def shuffle_decode(data: bytes, step: int = 8) -> bytes:
    result = bytearray(len(data))
    offset = 0
    for i in range(step):
        length = len(range(i, len(data), step))
        result[i::step] = data[offset:offset + length]
        offset += length
    return bytes(result)


MODES = {0: ("raw_zstd", lambda b: b, lambda b: b),
         1: ("delta8_zstd", delta_encode, delta_decode),
         2: ("xor8_zstd", xor_encode, xor_decode),
         3: ("shuffle8_zstd", shuffle_encode, shuffle_decode)}


def candidate_encode(data: bytes) -> tuple[bytes, str]:
    # A selection flag + uncompressed length are counted in the stored bytes.
    best = None
    label = None
    for mode, (name, transform, _) in MODES.items():
        body = z_compress(transform(data))
        frame = MAGIC + bytes((mode,)) + struct.pack("<Q", len(data)) + body
        if best is None or len(frame) < len(best):
            best, label = frame, name
    assert best is not None and label is not None
    return best, label


def candidate_decode(stream: bytes) -> bytes:
    if len(stream) < 14 or not stream.startswith(MAGIC):
        raise ValueError("Bad candidate format header")
    mode = stream[len(MAGIC)]
    if mode not in MODES:
        raise ValueError("Unknown candidate mode")
    size, = struct.unpack("<Q", stream[6:14])
    if size > MAX_INPUT:
        raise ValueError("Refusing oversized output")
    payload = z_decompress(stream[14:])
    data = MODES[mode][2](payload)
    if len(data) != size:
        raise ValueError("Output length mismatch")
    return data


def self_test() -> None:
    import random
    rng = random.Random(20261123)
    vectors = [b"", b"a", b"abcd", b"zzzz"*100, bytes(range(256)),
               bytes(rng.randrange(256) for _ in range(8192)),
               (b"datetime,temp,rain\n2024-01-01,23,0\n" * 40)]
    for value in vectors:
        assert len(value) <= MAX_INPUT
        for _, transform, inverse in MODES.values():
            assert inverse(transform(value)) == value
        stream, label = candidate_encode(value)
        assert candidate_decode(stream) == value, label
        assert z_decompress(z_compress(value)) == value
        assert gzip.decompress(gzip.compress(value, compresslevel=6, mtime=0)) == value
    for corrupt in [b"", b"invalid", MAGIC + b"\xff" + struct.pack("<Q", 0) + b"xxx"]:
        try:
            candidate_decode(corrupt)
        except (ValueError, RuntimeError):
            pass
        else:
            raise AssertionError("Malformed header accepted")
    print("SELF-TEST: PASS (7 lossless vectors, 4 reversible modes, malformed headers rejected)")


def collect_archived(root: Path) -> list[tuple[str, Path, str]]:
    locations = [
        root / "results" / "lrsc_operator_output_v3" / "p2f_real_data",
        root / "future_work" / "lrsc_operator_output_v3" / "real_data_p2f",
    ]
    files = []
    for name, expected in P2F_SOURCES.items():
        discovered = []
        for directory in locations:
            if directory.is_dir():
                discovered.extend(p for p in directory.rglob(name) if p.is_file() and not p.is_symlink())
        seen = set()
        for file in discovered:
            resolved = str(file.resolve())
            if resolved in seen:
                continue
            seen.add(resolved)
            if file.stat().st_size > MAX_INPUT:
                raise ValueError(f"Source exceeds {MAX_INPUT} byte cap: {file}")
            if digest(file.read_bytes()) != expected:
                raise ValueError(f"ARCHIVED SOURCE HASH MISMATCH: {file}. Stop; do not benchmark altered source.")
            files.append((name, file, expected))
            break
    return files


def benchmark(name: str, file: Path, expected: str | None, destination: Path) -> dict:
    blob = file.read_bytes()
    if len(blob) > MAX_INPUT:
        raise ValueError(f"File too large for quick test: {file}")
    original_sha = digest(blob)
    if expected and original_sha != expected:
        raise ValueError(f"Expected archived source SHA256 mismatch: {file}")
    gz = gzip.compress(blob, compresslevel=6, mtime=0)
    zst = z_compress(blob)
    start = time.perf_counter()
    candidate, mode = candidate_encode(blob)
    candidate_ms = round(1000*(time.perf_counter()-start), 3)

    # Assert SHA-256 exactness for every reversible encoding, not just tolerance.
    outputs = {"gzip": gzip.decompress(gz), "zstd": z_decompress(zst),
               "candidate": candidate_decode(candidate)}
    for kind, decompressed in outputs.items():
        if decompressed != blob or digest(decompressed) != original_sha:
            raise AssertionError(f"LOSSLESS CHECK FAILED for {name}, codec {kind}")
    output_names = {"gzip": f"{name}.gzip", "zstd": f"{name}.zst", "candidate": f"{name}.lrsc_l0"}
    for kind, payload in (("gzip", gz), ("zstd", zst), ("candidate", candidate)):
        target = destination / output_names[kind]
        if target.exists():
            raise FileExistsError(f"Refusing overwrite: {target}")
        target.write_bytes(payload)
    n = len(blob)
    baseline = len(zst)
    result = {
        "file": name, "input_path": str(file), "input_bytes": n, "input_sha256": original_sha,
        "known_p2f_source_sha256_matched": (True if expected else None),
        "gzip_bytes": len(gz), "zstd_bytes": baseline,
        "candidate_bytes": len(candidate), "candidate_mode": mode,
        "candidate_gain_vs_zstd_bytes": baseline - len(candidate),
        "candidate_gain_vs_zstd_percent": round(100*(baseline-len(candidate))/baseline, 3) if baseline else 0,
        "candidate_reduction_from_original_percent": round(100*(n-len(candidate))/n, 3) if n else 0,
        "candidate_encoding_ms_single_run": candidate_ms,
        "bytes_preserved_exactly": True,
        "compressed_files": {kind: str(destination / fn) for kind,fn in output_names.items()},
        "compressed_sha256": {"gzip": digest(gz), "zstd": digest(zst), "candidate": digest(candidate)},
    }
    print(f"{name}: original={n} | gzip={len(gz)} | zstd={baseline} | "
          f"reversible_candidate={len(candidate)} ({mode}) | vs_zstd={baseline-len(candidate):+d} bytes | SHA256=EXACT")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Offline quick LOSSLESS test; leaves protected studies untouched")
    parser.add_argument("--root", type=Path, help="D:\\2111 or /mnt/d/2111; checks only archived P2F sources")
    parser.add_argument("--input", type=Path, help="Optional explicitly selected existing file (not holdouts)")
    parser.add_argument("--out", type=Path, help="New results directory; must not exist")
    parser.add_argument("--self-test", action="store_true", help="Run deterministic codec tests")
    args = parser.parse_args()
    self_test()
    if args.self_test:
        return 0
    if args.input is None and args.root is None:
        parser.error("Provide --root for archived real P2F sources, or --input for an explicitly chosen file")
    if args.input is not None:
        if not args.input.is_file() or args.input.is_symlink():
            raise ValueError("Input must be an existing regular file, not a symlink")
        expected = P2F_SOURCES.get(args.input.name)
        inputs = [(args.input.name, args.input, expected)]
    else:
        inputs = collect_archived(args.root)
        if not inputs:
            print("NO ORIGINAL P2F CSV SOURCE SNAPSHOTS FOUND in the two restricted archived P2F paths.")
            print("No results were generated. Supply --input with an existing non-holdout CSV path.")
            return 2
    destination = args.out or (args.root / "results" / "lrsc_operator_output_v3" / "lossless_quick_20261123" if args.root else Path.cwd() / "lossless_quick_20261123")
    if destination.exists():
        raise FileExistsError(f"Output already exists; refusing overwrite: {destination}")
    destination.mkdir(parents=True, exist_ok=False)
    rows = [benchmark(n, path, exp, destination) for n,path,exp in inputs]
    totals = {key: sum(row[key] for row in rows) for key in ("input_bytes", "gzip_bytes", "zstd_bytes", "candidate_bytes")}
    totals["candidate_gain_vs_zstd_bytes"] = totals["zstd_bytes"] - totals["candidate_bytes"]
    totals["candidate_reduction_from_original_percent"] = round(100 * (totals["input_bytes"]-totals["candidate_bytes"])/totals["input_bytes"],3) if totals["input_bytes"] else 0
    summary = {"status": "EXPLORATORY_LOSSLESS_NOT_LRSC_SPECIFIC", "algorithm": "raw/delta/xor/shuffle8 + zstd 6 with full header counted",
               "zstd_backend": _ZSTD_BACKEND, "no_new_network_requests": True,
               "not_p2m": True, "not_prospective": True, "not_a_holdout_test": True,
               "claim": "Byte-exact SHA-256 reconstruction; no guarantee of improvement over reference zstd",
               "rows": rows, "totals": totals}
    summary_file = destination / "LOSSLESS_QUICK_SUMMARY.json"
    summary_file.write_text(json.dumps(summary, indent=2, sort_keys=True)+"\n",encoding="utf8")
    manifest = destination / "LOSSLESS_EVIDENCE_SHA256.csv"
    with manifest.open("w",encoding="utf-8",newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("File", "SHA256", "Bytes"))
        for target in sorted(destination.iterdir()):
            if target == manifest or not target.is_file():
                continue
            writer.writerow((target.name, digest(target.read_bytes()), target.stat().st_size))
    for filename in sorted(destination.iterdir()):
        if filename == manifest or not filename.is_file():
            continue
        assert any(row[0] == filename.name and row[1] == digest(filename.read_bytes())
                   for row in list(csv.reader(manifest.open(encoding="utf8")))[1:])
    print("TOTALS:", totals)
    print("RESULT: PASS LOSSLESS ROUNDTRIP; original input SHA256 preserved for all tested methods")
    print("Evidence:", destination)
    print("NOTE: This reversible candidate is exploratory and not the existing lossy P2M codec.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"FAILED: {type(exc).__name__}: {exc}",file=sys.stderr)
        sys.exit(1)
