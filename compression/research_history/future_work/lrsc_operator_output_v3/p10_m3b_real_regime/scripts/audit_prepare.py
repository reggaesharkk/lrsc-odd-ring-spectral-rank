#!/usr/bin/env python3
"""Verify pinned historical evidence and extract only the authorized P2F prefixes."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import struct
from collections import defaultdict
from pathlib import Path


WORK = Path(__file__).resolve().parents[1]
PROJECT = Path(r"D:\2111\future_work\lrsc_operator_output_v3")
RESULTS = Path(r"D:\2111\results\lrsc_operator_output_v3")
HISTORICAL = PROJECT / "real_data_p2f"
SNAPSHOTS = HISTORICAL / "source_snapshots"
AUDIT = WORK / "references" / "p2f_audit"
EXPECTED_HANDOFF = "5b333474d658cb379a12eaf562c2e1aa60194d1c9a5547ceb3c0d7261d0cf96b"
EXPECTED_CASES = "1e63b496dcde4fbb34e499e34aae074434f5dae860aeaa62e9903902e595ceca"
EXPECTED_M2A = "10a5042fe07d2e7eec83ac7e7d126257bcb50dd4efd40f28a0de2fcebfe04380"
EXPECTED_M2B1 = "3dd9b3b27c420c4b27d3a20e50cf6c2aa67404695520a5b09b7865b96b31b32b"
EXPECTED_P2F_SOURCES = {
    "EuStockMarkets.csv": "aa5513f3ca55daf51294accae9a3f946e957ba53f405dc4fafb4e125e5c03818",
    "seattle-weather.csv": "0845078a290b48e3149ab8639966824110a251db4e06fc144c06ebb534af23be",
    "co2-concentration.csv": "c1a4a970864145940a28225cae288618b156cb32f9a2a1b6606ba7124134febb",
}
SOURCE_LAYOUT = (
    ("european_stock_indices", "EuStockMarkets.csv", ("DAX", "SMI", "CAC", "FTSE"), 1782),
    ("seattle_weather", "seattle-weather.csv", ("precipitation", "temp_max", "temp_min", "wind"), 1386),
    ("mauna_loa_co2", "co2-concentration.csv", ("CO2", "adjusted CO2"), 693),
)
MISSING_TOKENS = {"", "na", "nan", "null", "none", "-999", "-99.99"}


def sha_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def verify_manifest(base: Path, path: Path) -> int:
    checked = 0
    failures: list[str] = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        fields = line.split(None, 1)
        if len(fields) != 2:
            continue
        expected, relative = fields
        relative = relative.strip().lstrip("*").replace("/", "\\")
        target = base / relative
        checked += 1
        if not target.is_file():
            failures.append(f"missing:{relative}")
        elif sha_file(target).lower() != expected.lower():
            failures.append(f"hash:{relative}")
    if failures:
        raise RuntimeError(f"Manifest failed ({path}): {failures[:8]}")
    return checked


def parse_numeric(value: str | None) -> float | None:
    """Exact numeric token behavior copied from frozen run_p2f.load_csv_series."""
    text = (value or "").strip()
    if text.lower() in MISSING_TOKENS:
        return None
    try:
        number = float(text)
    except ValueError:
        return None
    return number if math.isfinite(number) else None


def main() -> None:
    handoff_zip = WORK / "LRSC_P10_M3A_Selector_And_M3B_Real_Regime_Handoff.zip"
    if sha_file(handoff_zip) != EXPECTED_HANDOFF:
        raise RuntimeError("Handoff package SHA-256 mismatch.")
    allowed_csv = WORK / "P2F_ALLOWED_WINDOWS.csv"
    if sha_file(allowed_csv) != EXPECTED_CASES:
        raise RuntimeError("The included allowed-window CSV does not match the pinned P2F case file.")
    p2f_cases = AUDIT / "p2f_cases.csv"
    if sha_file(p2f_cases) != EXPECTED_CASES:
        raise RuntimeError("Copied P2F result CSV SHA-256 mismatch.")

    specs_path = AUDIT / "SOURCE_SPECS.json"
    parser_path = AUDIT / "run_p2f.py"
    if sha_file(specs_path) != "57bb427feaf2a1d98a2064625809b2875c5108f1e542e4857de9efd6671f0986":
        raise RuntimeError("Frozen P2F source specifications changed.")
    if sha_file(parser_path) != "9858fee4ba6cd778b771036bb9cad1b2b6cf536b8cdf2ca12c04b87456e9d7fa":
        raise RuntimeError("Frozen P2F parser source changed.")

    specs = json.loads(specs_path.read_text(encoding="utf-8"))
    p2f_summary = json.loads((AUDIT / "p2f_summary.json").read_text(encoding="utf-8-sig"))
    p2m_summaries = {
        "windows": json.loads((AUDIT / "p2m_portable_summary.json").read_text(encoding="utf-8-sig")),
        "ubuntu": json.loads((AUDIT / "p2m_portable_ubuntu_summary.json").read_text(encoding="utf-8-sig")),
    }
    if p2f_summary["window_slots"] != 142 or p2f_summary["missing_windows"] != 0:
        raise RuntimeError("P2F summary does not match the authorized 142 complete windows.")
    for summary in p2m_summaries.values():
        if summary["cases"] != 142 or summary["final_holdouts_evaluated"] != 0:
            raise RuntimeError("P2M summary does not match the frozen development scope.")

    manifest_rows = list(csv.DictReader((AUDIT / "P2F_EVIDENCE_SHA256.csv").open(encoding="utf-8-sig", newline="")))
    manifest_hashes: dict[str, str] = {}
    for row in manifest_rows:
        path = row.get("Path", "")
        if path:
            manifest_hashes[Path(path).name] = row.get("SHA256", "").lower()
    for filename, expected in EXPECTED_P2F_SOURCES.items():
        if manifest_hashes.get(filename) != expected:
            raise RuntimeError(f"P2F evidence manifest source hash mismatch: {filename}")
    for source in p2f_summary["source_files"]:
        filename = source["file"]
        expected = EXPECTED_P2F_SOURCES[filename]
        if source["sha256"] != expected:
            raise RuntimeError(f"P2F summary source hash mismatch: {filename}")
        for p2m in p2m_summaries.values():
            p2m_hashes = {item["sha256"] for item in p2m["source_snapshots"]}
            if expected not in p2m_hashes:
                raise RuntimeError(f"P2M summary source hash mismatch: {filename}")

    # Verify only the explicit source snapshots by whole-file hash, then parse only their allowed prefixes.
    snapshot_hashes: dict[str, str] = {}
    for filename, expected in EXPECTED_P2F_SOURCES.items():
        snapshot = SNAPSHOTS / filename
        actual = sha_file(snapshot)
        if actual != expected:
            raise RuntimeError(f"Archived source snapshot hash mismatch: {filename}")
        snapshot_hashes[filename] = actual

    # Reverify copied frozen M2a/M2b1 archives and internal source/evidence manifests.
    package_dir = WORK / "references" / "packages"
    m2a_zip = package_dir / "LRSC_P10_M2A_Raw_Signal_Development.zip"
    m2b1_zip = package_dir / "LRSC_P10_M2B1_Spectral_And_Shuffle_Comparison.zip"
    if sha_file(m2a_zip) != EXPECTED_M2A or sha_file(m2b1_zip) != EXPECTED_M2B1:
        raise RuntimeError("Frozen M2a/M2b1 package hash mismatch.")
    m2a_dir = WORK / "references" / "frozen_m2a"
    m2b1_dir = WORK / "references" / "frozen_m2b1"
    m2a_source_entries = verify_manifest(m2a_dir, m2a_dir / "SHA256SUMS.txt")
    m2a_wire_entries = verify_manifest(m2a_dir, m2a_dir / "FROZEN_WIRE_SHA256.txt")
    m2b1_evidence_entries = verify_manifest(
        m2b1_dir / "local_evidence",
        m2b1_dir / "local_evidence" / "P10_M2B1_SHA256.txt",
    )

    allowed_rows = list(csv.DictReader(allowed_csv.open(encoding="utf-8-sig", newline="")))
    if len(allowed_rows) != 142:
        raise RuntimeError(f"Expected 142 allowed windows, found {len(allowed_rows)}.")
    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in allowed_rows:
        if row.get("missing_samples") != "0" or row.get("status") != "encoded":
            raise RuntimeError(f"Unexpected invalid P2F coordinate row: {row}")
        grouped[(row["source"], row["column"])].append(row)

    sequences = []
    total_samples = 0
    total_bytes = 0
    for source_id, filename, columns, prefix_length in SOURCE_LAYOUT:
        raw_path = SNAPSHOTS / filename
        specs_entry = next(x for x in specs["sources"] if x["filename"] == filename)
        if tuple(specs_entry["columns"]) != columns:
            raise RuntimeError(f"Column specification mismatch for {filename}")
        with raw_path.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if not reader.fieldnames or not set(columns).issubset(reader.fieldnames):
                raise RuntimeError(f"Frozen parser columns do not match {filename}: {reader.fieldnames}")
            prefix_by_column = {column: [] for column in columns}
            for data_row_index, row in enumerate(reader):
                if data_row_index >= prefix_length:
                    break
                for column in columns:
                    prefix_by_column[column].append(parse_numeric(row.get(column)))
        if any(len(values) != prefix_length for values in prefix_by_column.values()):
            raise RuntimeError(f"Allowed prefix ended early: {filename}")

        expected_windows = prefix_length // 99
        expected_starts = list(range(0, prefix_length, 99))
        for column in columns:
            coords = grouped.get((source_id, column), [])
            actual_starts = [int(row["start"]) for row in coords]
            if actual_starts != expected_starts:
                raise RuntimeError(f"Window coordinates mismatch for {source_id}/{column}: {actual_starts}")
            values = prefix_by_column[column]
            invalid = [i for i, value in enumerate(values) if value is None]
            if invalid:
                raise RuntimeError(f"Invalid readings in allowed prefix {source_id}/{column}: {invalid[:12]}")
            numeric = [float(value) for value in values]
            raw_bytes = struct.pack("<" + "d" * len(numeric), *numeric)
            safe_column = re.sub(r"[^A-Za-z0-9]+", "_", column).strip("_")
            relpath = Path("inputs") / "prefixes" / f"{source_id}__{safe_column}.f64"
            destination = WORK / relpath
            if destination.exists():
                raise RuntimeError(f"Refusing to overwrite extracted prefix: {destination}")
            destination.write_bytes(raw_bytes)
            window_records = []
            for start in expected_starts:
                stop = start + 99
                window_bytes = struct.pack("<" + "d" * 99, *numeric[start:stop])
                window_records.append({
                    "data_row_start_0based": start,
                    "data_row_end_exclusive_0based": stop,
                    "csv_line_start_1based": start + 2,
                    "csv_line_end_inclusive_1based": stop + 1,
                    "samples": 99,
                    "binary64_le_sha256": sha_bytes(window_bytes),
                })
            total_samples += len(numeric)
            total_bytes += len(raw_bytes)
            sequences.append({
                "series_id": f"{source_id}__{safe_column}",
                "source_id": source_id,
                "source_file": filename,
                "source_file_sha256": snapshot_hashes[filename],
                "column": column,
                "numeric_parser": "frozen run_p2f.load_csv_series semantics: UTF-8-SIG, csv.DictReader, strip, exact missing tokens, Python float, finite-only",
                "selected_prefix_data_rows_0based": [0, prefix_length],
                "selected_prefix_csv_lines_1based": [2, prefix_length + 1],
                "samples": len(numeric),
                "window_samples": 99,
                "window_count": expected_windows,
                "windows": window_records,
                "minimum": min(numeric),
                "maximum": max(numeric),
                "mean": math.fsum(numeric) / len(numeric),
                "binary64_le_bytes": len(raw_bytes),
                "binary64_le_sha256": sha_bytes(raw_bytes),
                "prefix_path": relpath.as_posix(),
            })

    if len(sequences) != 10 or total_samples != 14058 or total_bytes != 112464:
        raise RuntimeError(f"Unexpected selected input dimensions: series={len(sequences)}, samples={total_samples}, bytes={total_bytes}")
    manifest = {
        "status": "PASS_INPUTS_PINNED_AND_PREFIX_COORDINATES_VERIFIED",
        "scope": "historical P2F development prefixes only; no independent evaluation",
        "handoff_archive": {
            "path": "LRSC_P10_M3A_Selector_And_M3B_Real_Regime_Handoff.zip",
            "sha256": EXPECTED_HANDOFF,
        },
        "p2f_case_csv": {"sha256": EXPECTED_CASES, "rows": len(allowed_rows), "missing_samples": 0},
        "p2f_parser_sha256": sha_file(parser_path),
        "p2f_source_specs_sha256": sha_file(specs_path),
        "p2f_evidence_manifest_hash_matches": True,
        "p2m_windows_and_ubuntu_summary_source_hashes_match": True,
        "m2a_archive_sha256": sha_file(m2a_zip),
        "m2b1_archive_sha256": sha_file(m2b1_zip),
        "m2a_source_manifest_entries_verified": m2a_source_entries,
        "m2a_frozen_wire_entries_verified": m2a_wire_entries,
        "m2b1_evidence_manifest_entries_verified": m2b1_evidence_entries,
        "total_series": len(sequences),
        "total_samples": total_samples,
        "total_raw_binary64_bytes": total_bytes,
        "window_coordinate_semantics": "0-based data rows; disjoint contiguous 99-row windows within a single source column; no cross-column joins",
        "source_snapshots_verified_by_full_file_hash_only": snapshot_hashes,
        "unused_source_tail_parsed_as_benchmark_input": False,
        "series": sequences,
    }
    out_path = WORK / "P10_M3B_INPUT_MANIFEST.json"
    if out_path.exists():
        raise RuntimeError(f"Refusing to overwrite {out_path}")
    out_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in manifest.items() if k != "series"}, indent=2))
    print("PASS: extracted ten allowed native-unit prefixes, 14,058 binary64 values.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.parse_args()
    main()
