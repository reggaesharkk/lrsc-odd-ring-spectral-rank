"""Hash archive members and check documented source structure without examining value patterns."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import stat
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 2 * 1024**3
EXPECTED_ROWS = {"uci_791": 1_516_948, "uci_447": 2_205}
CHANNELS_791 = ("TP2", "TP3", "H1", "DV_pressure", "Reservoirs", "Oil_temperature", "Motor_current")
WIDTHS_447 = {"PS1": 6000, "EPS1": 6000, "FS1": 600, "TS1": 60}
SENSOR_NAMES_447 = ("CE", "CP", "EPS1", "FS1", "FS2", "PS1", "PS2", "PS3", "PS4", "PS5", "PS6", "SE", "TS1", "TS2", "TS3", "TS4", "VS1")
TOTAL_SENSOR_WIDTH_447 = 43_680
ARCHIVES = {
    "uci_791": ROOT / "downloads" / "UCI_791_MetroPT3.zip",
    "uci_447": ROOT / "downloads" / "UCI_447_Hydraulic_Condition_Monitoring.zip",
}
OUTPUT = ROOT / "P10_M4_ARCHIVE_STRUCTURAL_VERIFICATION_COMPLETE_SCHEMA.json"


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def hash_member(zf: zipfile.ZipFile, info: zipfile.ZipInfo) -> dict[str, Any]:
    digest = hashlib.sha256()
    total = 0
    with zf.open(info, "r") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
            total += len(block)
    if total != info.file_size:
        raise RuntimeError(f"uncompressed member length mismatch: {info.filename}")
    return {"bytes": total, "compressed_bytes": info.compress_size,
            "crc32_zip": f"{info.CRC:08x}", "sha256": digest.hexdigest()}


def check_archive(source_id: str, path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"authorized archive not found: {path}")
    archive_bytes = path.stat().st_size
    if not 0 < archive_bytes <= MAX_BYTES:
        raise RuntimeError(f"archive compressed bytes exceed cap for {source_id}: {archive_bytes}")
    records: dict[str, dict[str, Any]] = {}
    with zipfile.ZipFile(path, "r") as zf:
        infos = zf.infolist()
        if len(infos) > 32:
            raise RuntimeError(f"archive entry count exceeds 32 for {source_id}: {len(infos)}")
        names = [info.filename for info in infos]
        if len(names) != len(set(names)):
            raise RuntimeError(f"duplicate archive member path in {source_id}")
        files = []
        dirs = []
        total_uncompressed = 0
        for info in infos:
            raw = info.filename
            if "\\" in raw or "\x00" in raw:
                raise RuntimeError(f"unsafe archive path syntax: {raw!r}")
            components = raw.rstrip("/").split("/")
            p = PurePosixPath(raw.rstrip("/"))
            if (not raw or p.is_absolute() or not components[0] or ":" in components[0]
                    or any(part in ("", ".", "..") for part in components)):
                raise RuntimeError(f"unsafe archive path: {raw!r}")
            mode = (info.external_attr >> 16) & 0xFFFF
            if stat.S_ISLNK(mode):
                raise RuntimeError(f"archive symlink is forbidden: {raw}")
            if info.is_dir():
                dirs.append(raw.rstrip("/"))
                continue
            if info.file_size < 0 or info.file_size > MAX_BYTES:
                raise RuntimeError(f"member size outside limit: {raw}")
            total_uncompressed += info.file_size
            if total_uncompressed > MAX_BYTES:
                raise RuntimeError(f"total uncompressed archive size exceeds 2 GiB for {source_id}")
            files.append(info)
        if not files or len(files) > 32:
            raise RuntimeError(f"archive file member count outside 1..32 for {source_id}: {len(files)}")
        file_names = {info.filename for info in files}
        for dirname in dirs:
            if not any(name.startswith(dirname + "/") for name in file_names):
                raise RuntimeError(f"archive contains an unneeded directory entry: {dirname}")
        for info in files:
            records[info.filename] = hash_member(zf, info)

        if source_id == "uci_791":
            csvs = [info for info in files if PurePosixPath(info.filename).name.lower().endswith(".csv")]
            if len(csvs) != 1 or PurePosixPath(csvs[0].filename).name != "MetroPT3(AirCompressor).csv":
                raise RuntimeError(f"UCI 791 archive does not contain the documented single MetroPT CSV: {[x.filename for x in csvs]}")
            csv_info = csvs[0]
            with zf.open(csv_info, "r") as binary:
                first3 = binary.read(3)
            with zf.open(csv_info, "r") as binary:
                text = io.TextIOWrapper(binary, encoding="utf-8-sig", newline="")
                reader = csv.reader(text)
                try:
                    header = next(reader)
                except StopIteration as exc:
                    raise RuntimeError("MetroPT CSV is empty") from exc
                if not header or len(header) != len(set(header)):
                    raise RuntimeError("MetroPT header is empty or contains duplicate column names")
                missing_channels = sorted(set(CHANNELS_791) - set(header))
                if missing_channels:
                    raise RuntimeError(f"MetroPT header is missing exact proposed channels: {missing_channels}")
                if "timestamp" not in header:
                    raise RuntimeError("MetroPT header lacks the documented timestamp column")
                widths: set[int] = set()
                data_rows = 0
                for row_number, row in enumerate(reader, 1):
                    data_rows += 1
                    widths.add(len(row))
                    if len(row) != len(header):
                        raise RuntimeError(f"MetroPT CSV row width differs from header at data row {row_number}")
                if data_rows != EXPECTED_ROWS[source_id]:
                    raise RuntimeError(f"MetroPT data row count {data_rows} != reviewed {EXPECTED_ROWS[source_id]}")
            if len(widths) != 1 or next(iter(widths)) != len(header):
                raise RuntimeError("MetroPT row width is not uniform")
            structural = {
                "csv_member": csv_info.filename,
                "encoding_contract": "UTF-8-SIG decoded; comma CSV parsed with Python csv.reader",
                "utf8_bom_present": first3 == b"\xef\xbb\xbf",
                "header_exact": header,
                "header_field_count": len(header),
                "required_channels_present_exactly": list(CHANNELS_791),
                "metadata_label_difference": (
                    "UCI metadata labels an index variable; the archive's first literal header token is empty. "
                    "The parser contract requires the exact observed header and named channel columns, not an index alias; no renaming or semantic inference is applied."
                    if header[0] == "" else None
                ),
                "data_rows": data_rows,
                "row_width_set": sorted(widths),
                "structural_status": "PASS",
                "measurement_values_converted_or_summarized": False,
            }
            file_map = {"__single_metropt_csv__": csv_info.filename}
        else:
            file_map = {}
            sensor_infos = [info for info in files if PurePosixPath(info.filename).suffix.lower() == ".txt"
                            and PurePosixPath(info.filename).name not in ("profile.txt", "description.txt", "documentation.txt")]
            sensor_names = [PurePosixPath(info.filename).stem for info in sensor_infos]
            if len(sensor_names) != len(set(sensor_names)) or set(sensor_names) != set(SENSOR_NAMES_447):
                raise RuntimeError(f"UCI 447 raw sensor member set differs from documented 17-channel archive schema: {sorted(sensor_names)}")
            by_channel = {PurePosixPath(info.filename).stem: info for info in sensor_infos}
            for channel in WIDTHS_447:
                file_map[channel] = by_channel[channel].filename
            sensor_schema = {}
            width_sum = 0
            for channel in SENSOR_NAMES_447:
                info = by_channel[channel]
                expected_width = WIDTHS_447.get(channel)
                with zf.open(info, "r") as binary:
                    first3 = binary.read(3)
                with zf.open(info, "r") as binary:
                    text = io.TextIOWrapper(binary, encoding="utf-8-sig", newline="")
                    reader = csv.reader(text, delimiter="\t")
                    cycles = 0
                    widths_seen: set[int] = set()
                    for row_number, row in enumerate(reader, 1):
                        cycles += 1
                        widths_seen.add(len(row))
                        if expected_width is not None and len(row) != expected_width:
                            raise RuntimeError(f"{channel} cycle {row_number} has {len(row)} tab cells; expected {expected_width}")
                    if cycles != EXPECTED_ROWS[source_id]:
                        raise RuntimeError(f"{channel} has {cycles} cycles; expected {EXPECTED_ROWS[source_id]}")
                    if len(widths_seen) != 1 or 0 in widths_seen:
                        raise RuntimeError(f"{channel} matrix width is not uniform")
                observed_width = next(iter(widths_seen))
                width_sum += observed_width
                if expected_width is not None and observed_width != expected_width:
                    raise RuntimeError(f"{channel} matrix width {observed_width} differs from reviewed width {expected_width}")
                sensor_schema[channel] = {
                    "member_path": info.filename,
                    "encoding_contract": "UTF-8-SIG decoded; headerless tab-delimited matrix",
                    "utf8_bom_present": first3 == b"\xef\xbb\xbf",
                    "cycles": cycles,
                    "samples_per_cycle": observed_width,
                    "row_width_set": sorted(widths_seen),
                    "structural_status": "PASS",
                    "measurement_values_converted_or_summarized": False,
                }
                records[info.filename]["structural_schema"] = sensor_schema[channel]
            if width_sum != TOTAL_SENSOR_WIDTH_447:
                raise RuntimeError(f"UCI 447 total signal width {width_sum} differs from documented 43,680")
            structural = {
                "cycle_rows_expected": EXPECTED_ROWS[source_id],
                "selected_channel_widths": WIDTHS_447,
                "verified_file_map": file_map,
                "raw_sensor_channel_count": len(sensor_schema),
                "raw_sensor_width_sum_per_cycle": width_sum,
                "documented_total_signal_width_per_cycle": TOTAL_SENSOR_WIDTH_447,
                "complete_raw_sensor_schemas": sensor_schema,
                "all_raw_sensor_matrices_headerless_and_uniform": True,
                "structural_status": "PASS",
                "measurement_values_converted_or_summarized": False,
            }
    return {
        "archive_path": path.relative_to(ROOT).as_posix(),
        "archive_bytes": archive_bytes,
        "archive_sha256": hash_file(path),
        "member_entry_count_including_directories": len(infos),
        "file_member_count": len(files),
        "total_uncompressed_file_bytes": total_uncompressed,
        "directories": dirs,
        "member_records": records,
        "files_by_channel": file_map,
        "structural_schema": structural,
        "status": "PASS",
    }


def main() -> None:
    result: dict[str, Any] = {
        "schema": "lrsc.p10-m4.archive-structural-verification.v1",
        "verified_utc": now(),
        "scope": "archive and source schema only; measurement values were not converted, summarized, plotted, or used for algorithm decisions",
        "archive_limits": {"compressed_bytes_per_archive": MAX_BYTES, "total_uncompressed_bytes_per_archive": MAX_BYTES, "max_archive_entries_including_directories": 32, "max_file_members": 32},
        "datasets": {},
    }
    try:
        for source_id, path in ARCHIVES.items():
            result["datasets"][source_id] = check_archive(source_id, path)
        result["status"] = "PASS_SOURCE_STRUCTURE_MATCHES_REVIEWED_PARSER_CONTRACT"
        OUTPUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps({"status": result["status"], "datasets": {
            key: {"archive_bytes": val["archive_bytes"], "archive_sha256": val["archive_sha256"],
                  "member_count": val["file_member_count"], "member_paths": sorted(val["member_records"]),
                  "structural_schema": val["structural_schema"]}
            for key, val in result["datasets"].items()}}, indent=2))
    except Exception as exc:
        result.update({"status": "FAIL_SOURCE_PROPERTY_CONFLICT_STOP_BEFORE_EVALUATION",
                       "error_type": type(exc).__name__, "error": str(exc), "failed_utc": now()})
        OUTPUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        raise


if __name__ == "__main__":
    main()
