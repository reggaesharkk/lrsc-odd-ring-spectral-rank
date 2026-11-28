"""P10-M4 offline pre-freeze harness.

This module contains no HTTP client, dataset downloader, cloud client, or
dataset discovery code. It parses only explicitly staged local files after an
external freeze receipt has been verified. The preflight tests use invented
fixtures and never inspect telemetry files.
"""
from __future__ import annotations

import csv
import ast
import hashlib
import importlib.util
import json
import math
import os
import re
import shutil
import stat
import struct
import sys
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Callable, Iterable, Mapping, Sequence


ROOT = Path(__file__).resolve().parents[1]
COORDINATES = ROOT / "PROPOSED_TELEMETRY_COORDINATES.csv"
M3B_REFERENCE = ROOT / "references" / "m3b"
M3B_SCRIPTS = M3B_REFERENCE / "scripts"
TAU = 0.001
CRITERIA = ("joint_relL2_and_range_normalized_Linf", "relL2_only")
EXPECTED_RECORDS = {"uci_791": 1_516_948, "uci_447": 2_205}
APPROVED_DATA_ENDPOINTS = {
    "uci_791": "https://archive.ics.uci.edu/static/public/791/metropt+3+dataset.zip",
    "uci_447": "https://archive.ics.uci.edu/static/public/447/condition+monitoring+of+hydraulic+systems.zip",
}
EXPECTED_CHANNELS = {
    "uci_791": ("TP2", "TP3", "H1", "DV_pressure", "Reservoirs", "Oil_temperature", "Motor_current"),
    "uci_447": ("PS1", "EPS1", "FS1", "TS1"),
}
HYDRAULIC_LENGTHS = {"PS1": 6000, "EPS1": 6000, "FS1": 600, "TS1": 60}

# Existing M3b global IDs remain unchanged. IDs 17–20 are reserved by this
# candidate for full-series native frames inside the same 13-byte envelope.
MODE_IDS = {
    "dst": 1,
    "dst_outer_zstd": 2,
    "affine": 3,
    "affine_outer_zstd": 4,
    "constant_near_constant": 5,
    "constant_near_constant_outer_zstd": 6,
    "sparse_curvature": 7,
    "sparse_curvature_outer_zstd": 8,
    "dct": 9,
    "dct_outer_zstd": 10,
    "piecewise_linear": 11,
    "piecewise_linear_outer_zstd": 12,
    "dense_shuffle_zstd": 13,
    "dense_shuffle_zstd_outer_zstd": 14,
    "lossless_zstd": 15,
    "lossless_zstd_outer_zstd": 16,
    "zfp_fixed_accuracy": 17,
    "sz3_abs": 18,
    "sz3_rel": 19,
    "fpzip_lossless": 20,
}
CSTAR_METHODS = (
    "dst", "dst_outer_zstd", "dct", "dct_outer_zstd",
    "affine", "affine_outer_zstd",
    "constant_near_constant", "constant_near_constant_outer_zstd",
    "piecewise_linear", "piecewise_linear_outer_zstd",
    "dense_shuffle_zstd", "dense_shuffle_zstd_outer_zstd",
    "lossless_zstd", "lossless_zstd_outer_zstd",
    "zfp_fixed_accuracy", "sz3_abs", "sz3_rel", "fpzip_lossless",
)
DSTAR_METHODS = CSTAR_METHODS + ("sparse_curvature", "sparse_curvature_outer_zstd")
M3B_WIRE_SHA256 = "6c341eb3f5f0f0bdb40a712b8781ae29b573ec7c0b54897f51c49dce9b2c93ea"
M3B_ENCODERS_SHA256 = "c9d7ba14ac8771707a4565c62427702a959f95aab1ef7da2beb4bb1f9644552c"


class PreflightError(ValueError):
    """A local input, codec record, or proposed-protocol invariant failed."""


class AuthorizationRequired(PermissionError):
    """No dataset-facing operation is permitted without a matching receipt."""


@dataclass(frozen=True)
class ParsedObject:
    source_id: str
    channel: str
    object_index: int
    row_start_0based: int
    row_end_exclusive_0based: int
    samples: int
    values: tuple[float, ...]

    @property
    def object_id(self) -> str:
        return f"{self.source_id}__{self.channel}__{self.object_index:02d}"

    @property
    def binary64_le(self) -> bytes:
        return struct.pack("<" + "d" * len(self.values), *self.values)

    @property
    def sha256(self) -> str:
        return sha256_bytes(self.binary64_le)


@dataclass(frozen=True)
class Candidate:
    method: str
    stream: bytes
    decoded: tuple[float, ...]
    status: str = "PASS"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for part in iter(lambda: f.read(1024 * 1024), b""):
            h.update(part)
    return h.hexdigest()


def safe_child(root: Path, relative: str) -> Path:
    """Resolve a POSIX archive/member path beneath root without traversal."""
    if not relative or "\\" in relative or "\x00" in relative:
        raise PreflightError(f"unsafe relative path: {relative!r}")
    p = PurePosixPath(relative)
    if p.is_absolute() or any(part in ("", ".", "..") for part in p.parts) or ":" in p.parts[0]:
        raise PreflightError(f"unsafe relative path: {relative!r}")
    base = root.resolve()
    candidate = (base / Path(*p.parts)).resolve()
    if base != candidate and base not in candidate.parents:
        raise PreflightError(f"path escapes staging root: {relative!r}")
    return candidate


def load_coordinates(path: Path = COORDINATES) -> list[dict[str, object]]:
    expected_fields = ("source_id", "channel", "object_index", "row_start_0based",
                       "row_end_exclusive_0based", "samples_per_object", "layout")
    records: list[dict[str, object]] = []
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if tuple(reader.fieldnames or ()) != expected_fields:
            raise PreflightError("coordinate CSV header differs from the reviewed schema")
        seen: set[tuple[str, str, int]] = set()
        for raw in reader:
            try:
                rec = {
                    "source_id": raw["source_id"],
                    "channel": raw["channel"],
                    "object_index": int(raw["object_index"]),
                    "row_start_0based": int(raw["row_start_0based"]),
                    "row_end_exclusive_0based": int(raw["row_end_exclusive_0based"]),
                    "samples": int(raw["samples_per_object"]),
                    "layout": raw["layout"],
                }
            except (TypeError, ValueError, KeyError) as exc:
                raise PreflightError(f"invalid coordinate row: {raw}") from exc
            key = (str(rec["source_id"]), str(rec["channel"]), int(rec["object_index"]))
            if key in seen:
                raise PreflightError(f"duplicate coordinate object: {key}")
            seen.add(key)
            if rec["row_start_0based"] < 0 or rec["row_end_exclusive_0based"] <= rec["row_start_0based"]:
                raise PreflightError(f"invalid half-open coordinate: {key}")
            layout = str(rec["layout"])
            if layout == "contiguous_file_order_rows":
                if rec["samples"] != rec["row_end_exclusive_0based"] - rec["row_start_0based"]:
                    raise PreflightError(f"sample count and row interval disagree: {key}")
            elif layout == "one_complete_native_cycle":
                if rec["row_end_exclusive_0based"] != rec["row_start_0based"] + 1:
                    raise PreflightError(f"hydraulic coordinate must select exactly one source cycle: {key}")
                if rec["samples"] != HYDRAULIC_LENGTHS.get(str(rec["channel"])):
                    raise PreflightError(f"hydraulic sample count differs from its native channel cycle: {key}")
            else:
                raise PreflightError(f"unknown coordinate layout: {layout!r}")
            records.append(rec)
    verify_coordinate_plan(records)
    return records


def verify_coordinate_plan(records: Sequence[Mapping[str, object]]) -> dict[str, int]:
    expected: dict[tuple[str, str, int], tuple[int, int, int, str]] = {}
    for j in range(16):
        start = ((2 * j + 1) * 1_516_948) // 32 - 2_048
        for channel in EXPECTED_CHANNELS["uci_791"]:
            expected[("uci_791", channel, j)] = (start, start + 4_096, 4_096, "contiguous_file_order_rows")
    for j in range(16):
        cycle = ((2 * j + 1) * 2_205) // 32
        for channel in EXPECTED_CHANNELS["uci_447"]:
            expected[("uci_447", channel, j)] = (cycle, cycle + 1, HYDRAULIC_LENGTHS[channel], "one_complete_native_cycle")
    observed = {}
    for rec in records:
        key = (str(rec["source_id"]), str(rec["channel"]), int(rec["object_index"]))
        observed[key] = (int(rec["row_start_0based"]), int(rec["row_end_exclusive_0based"]),
                         int(rec["samples"]), str(rec["layout"]))
    if observed != expected:
        missing = sorted(set(expected) - set(observed))[:5]
        extra = sorted(set(observed) - set(expected))[:5]
        wrong = [(k, observed[k], expected[k]) for k in expected.keys() & observed.keys() if observed[k] != expected[k]][:5]
        raise PreflightError(f"coordinate plan mismatch; missing={missing}; extra={extra}; wrong={wrong}")
    counts = {
        "objects": len(records),
        "uci_791_objects": sum(r["source_id"] == "uci_791" for r in records),
        "uci_447_objects": sum(r["source_id"] == "uci_447" for r in records),
        "uci_791_samples": 16 * len(EXPECTED_CHANNELS["uci_791"]) * 4_096,
        "uci_447_samples": 16 * sum(HYDRAULIC_LENGTHS.values()),
    }
    counts["samples"] = counts["uci_791_samples"] + counts["uci_447_samples"]
    counts["binary64_bytes"] = counts["samples"] * 8
    if counts != {"objects": 176, "uci_791_objects": 112, "uci_447_objects": 64,
                  "uci_791_samples": 458_752, "uci_447_samples": 202_560,
                  "samples": 661_312, "binary64_bytes": 5_290_496}:
        raise PreflightError(f"coordinate totals changed: {counts}")
    return counts


def parse_finite_binary64(token: str) -> float:
    text = token.strip()
    if not text:
        raise PreflightError("blank selected numeric token")
    try:
        value = float(text)
    except (ValueError, OverflowError) as exc:
        raise PreflightError(f"invalid selected numeric token: {token!r}") from exc
    if not math.isfinite(value):
        raise PreflightError(f"nonfinite selected numeric token: {token!r}")
    # The later wire representation is explicit little-endian binary64.
    try:
        packed = struct.pack("<d", value)
    except (OverflowError, struct.error) as exc:
        raise PreflightError(f"selected numeric token is outside binary64: {token!r}") from exc
    return struct.unpack("<d", packed)[0]


def _object_key(rec: Mapping[str, object]) -> tuple[str, str, int]:
    return (str(rec["source_id"]), str(rec["channel"]), int(rec["object_index"]))


def parse_metropt_csv(path: Path, coordinates: Sequence[Mapping[str, object]],
                      expected_records: int = EXPECTED_RECORDS["uci_791"],
                      expected_header: Sequence[str] | None = None,
                      allow_fixture_subset: bool = False) -> list[ParsedObject]:
    """Read MetroPT selected channel tokens only; never convert excluded rows."""
    recs = [r for r in coordinates if r["source_id"] == "uci_791"]
    if not recs:
        raise PreflightError("no MetroPT coordinates supplied")
    expected_channels = set(EXPECTED_CHANNELS["uci_791"])
    if {str(r["channel"]) for r in recs} != expected_channels:
        raise PreflightError("MetroPT coordinate channel set is incomplete")
    groups: dict[tuple[int, int], list[Mapping[str, object]]] = {}
    for rec in recs:
        groups.setdefault((int(rec["row_start_0based"]), int(rec["row_end_exclusive_0based"])), []).append(rec)
    ordered_windows = sorted(groups)
    if not allow_fixture_subset and len(groups) != 16:
        raise PreflightError("MetroPT should contain 16 unique row windows")
    if allow_fixture_subset and not groups:
        raise PreflightError("synthetic MetroPT fixture has no selected rows")
    values: dict[tuple[str, str, int], list[float]] = {_object_key(r): [] for r in recs}
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        try:
            header = next(reader)
        except StopIteration as exc:
            raise PreflightError("empty MetroPT CSV") from exc
        if len(header) != len(set(header)):
            raise PreflightError("duplicate CSV headers are forbidden")
        if expected_header is not None and tuple(header) != tuple(expected_header):
            raise PreflightError("MetroPT header differs from the frozen source manifest")
        missing = expected_channels - set(header)
        if missing:
            raise PreflightError(f"MetroPT required channels absent from exact headers: {sorted(missing)}")
        col_idx = {name: header.index(name) for name in expected_channels}
        row_count = 0
        window_index = 0
        for row_index, row in enumerate(reader):
            row_count += 1
            if len(row) != len(header):
                raise PreflightError(f"MetroPT CSV row width mismatch at data row {row_index}")
            while window_index < len(ordered_windows) and row_index >= ordered_windows[window_index][1]:
                window_index += 1
            if window_index >= len(ordered_windows):
                continue
            start, end = ordered_windows[window_index]
            if start <= row_index < end:
                for rec in groups[(start, end)]:
                    key = _object_key(rec)
                    values[key].append(parse_finite_binary64(row[col_idx[str(rec["channel"])] ]))
            if expected_records is not None and row_count > expected_records:
                raise PreflightError("MetroPT contains more rows than the frozen record count")
    if expected_records is not None and row_count != expected_records:
        raise PreflightError(f"MetroPT record count {row_count} != frozen {expected_records}")
    return _parsed_objects(recs, values)


def parse_hydraulic_tsv(path: Path, coordinates: Sequence[Mapping[str, object]], channel: str,
                        expected_cycles: int = EXPECTED_RECORDS["uci_447"],
                        allow_fixture_subset: bool = False) -> list[ParsedObject]:
    """Read only selected cycle rows from a tab-delimited channel matrix."""
    if channel not in HYDRAULIC_LENGTHS:
        raise PreflightError(f"unrecognized hydraulic channel: {channel}")
    recs = [r for r in coordinates if r["source_id"] == "uci_447" and r["channel"] == channel]
    if not allow_fixture_subset and len(recs) != 16:
        raise PreflightError(f"hydraulic {channel} coordinates must contain 16 cycles")
    if allow_fixture_subset and not recs:
        raise PreflightError(f"synthetic hydraulic {channel} fixture has no selected cycle")
    by_row = {int(r["row_start_0based"]): r for r in recs}
    values: dict[tuple[str, str, int], list[float]] = {_object_key(r): [] for r in recs}
    width = HYDRAULIC_LENGTHS[channel]
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f, delimiter="\t")
        cycles = 0
        for cycle_index, row in enumerate(reader):
            cycles += 1
            if len(row) != width:
                raise PreflightError(f"hydraulic {channel} row {cycle_index} has {len(row)} cells; expected {width}")
            rec = by_row.get(cycle_index)
            if rec is not None:
                values[_object_key(rec)] = [parse_finite_binary64(token) for token in row]
            if expected_cycles is not None and cycles > expected_cycles:
                raise PreflightError(f"hydraulic {channel} contains more cycles than the frozen count")
    if expected_cycles is not None and cycles != expected_cycles:
        raise PreflightError(f"hydraulic {channel} cycle count {cycles} != frozen {expected_cycles}")
    return _parsed_objects(recs, values)


def _parsed_objects(records: Sequence[Mapping[str, object]],
                    values: Mapping[tuple[str, str, int], Sequence[float]]) -> list[ParsedObject]:
    result = []
    for rec in records:
        key = _object_key(rec)
        v = tuple(values[key])
        if len(v) != int(rec["samples"]):
            raise PreflightError(f"selected length mismatch for {key}: {len(v)}")
        if not all(math.isfinite(x) for x in v):
            raise PreflightError(f"nonfinite sample in selected object {key}")
        result.append(ParsedObject(str(rec["source_id"]), str(rec["channel"]), int(rec["object_index"]),
                                   int(rec["row_start_0based"]), int(rec["row_end_exclusive_0based"]),
                                   int(rec["samples"]), v))
    return sorted(result, key=lambda x: (x.source_id, x.channel, x.object_index))


def error_metrics(reference: Sequence[float], decoded: Sequence[float]) -> dict[str, float]:
    if len(reference) == 0 or len(reference) != len(decoded):
        raise PreflightError("error metric requires equal nonempty one-dimensional vectors")
    if not all(math.isfinite(v) for v in decoded):
        raise PreflightError("decoded values must all be finite")
    delta = [float(a) - float(b) for a, b in zip(reference, decoded)]
    l2_error = math.hypot(*delta)
    l2_input = math.hypot(*(float(v) for v in reference))
    max_abs = max((abs(v) for v in delta), default=0.0)
    data_range = max(reference) - min(reference)
    rel_l2 = l2_error / l2_input if l2_input else (0.0 if l2_error == 0.0 else math.inf)
    normalized_max = max_abs / data_range if data_range else (0.0 if max_abs == 0.0 else math.inf)
    mae = math.fsum(abs(v) for v in delta) / len(delta)
    return {"relative_l2": rel_l2, "range_normalized_max": normalized_max,
            "max_abs_error": max_abs, "MAE": mae}


def passes_gate(metrics: Mapping[str, float], criterion: str, tau: float = TAU) -> bool:
    if criterion not in CRITERIA or not math.isfinite(tau) or tau < 0:
        raise PreflightError("unsupported criterion or invalid tolerance")
    return (metrics["relative_l2"] <= tau and
            (criterion == "relL2_only" or metrics["range_normalized_max"] <= tau))


def _load_wire_functions():
    # Hash-check then import the exact M3b 13-byte envelope implementation.
    wire_path = M3B_SCRIPTS / "m3b_wire.py"
    enc_path = M3B_SCRIPTS / "m3b_encoders.py"
    if sha256_file(wire_path) != M3B_WIRE_SHA256 or sha256_file(enc_path) != M3B_ENCODERS_SHA256:
        raise PreflightError("copied M3b selector wrapper/decoder source hash changed")
    if str(M3B_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(M3B_SCRIPTS))
    spec = importlib.util.spec_from_file_location("m4_pinned_m3b_wire", wire_path)
    if spec is None or spec.loader is None:
        raise PreflightError("cannot load the pinned M3b wire decoder")
    wire = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wire)
    enc_spec = importlib.util.spec_from_file_location("m4_pinned_m3b_encoders", enc_path)
    if enc_spec is None or enc_spec.loader is None:
        raise PreflightError("cannot load the pinned M3b selector encoder")
    enc = importlib.util.module_from_spec(enc_spec)
    enc_spec.loader.exec_module(enc)
    return enc.wrap_selector, wire.decode_selector


def select_star(selector: str, reference: Sequence[float],
                candidates: Mapping[str, Candidate], criterion: str,
                independent_decoder: Callable[[str, bytes], Sequence[float]],
                tau: float = TAU) -> dict[str, object]:
    """Choose and independently re-decode the exhaustive C* or D* winner.

    `candidates` contains actual already encoded M3b/native streams plus their
    first independent reconstructions. The final selected payload is decoded a
    second time by `independent_decoder` after envelope framing.
    """
    if selector not in ("C*", "D*"):
        raise PreflightError("selector must be C* or D*")
    members = CSTAR_METHODS if selector == "C*" else DSTAR_METHODS
    missing = [name for name in members if name not in candidates]
    if missing:
        raise PreflightError(f"mandatory {selector} candidates absent: {missing}")
    wrap, unwrap = _load_wire_functions()
    framed = []
    per_candidate = {}
    for method in members:
        candidate = candidates[method]
        if candidate.method != method:
            raise PreflightError(f"candidate key/method mismatch: key={method}, candidate={candidate.method}")
        if candidate.status != "PASS":
            raise PreflightError(f"mandatory candidate did not pass independent decode: {method}")
        if not isinstance(candidate.stream, bytes) or not candidate.stream:
            raise PreflightError(f"empty/non-bytes candidate stream: {method}")
        if len(candidate.decoded) != len(reference):
            raise PreflightError(f"candidate decoded length mismatch: {method}")
        m = error_metrics(reference, candidate.decoded)
        if not passes_gate(m, criterion, tau):
            raise PreflightError(f"candidate status says PASS but measured gate fails: {method}")
        mode_id = MODE_IDS[method]
        frame = wrap(candidate.stream, mode_id)
        if len(frame) != len(candidate.stream) + 13:
            raise PreflightError("M3b selector overhead changed from 13 bytes")
        per_candidate[method] = {"mode_id": mode_id, "bytes": len(frame), "payload_sha256": sha256_bytes(candidate.stream),
                                 "decoded_sha256": sha256_bytes(struct.pack("<" + "d" * len(candidate.decoded), *candidate.decoded)),
                                 "metrics": m}
        framed.append((len(frame), mode_id, sha256_bytes(candidate.stream), method, frame, candidate.stream))
    _, mode_id, _, method, selected_frame, selected_payload = min(framed, key=lambda r: (r[0], r[1], r[2]))
    found_id, unwrapped = unwrap(selected_frame)
    if found_id != mode_id or unwrapped != selected_payload:
        raise PreflightError("independent selector envelope verification failed")
    decoded = tuple(float(v) for v in independent_decoder(method, unwrapped))
    measured = error_metrics(reference, decoded)
    if not passes_gate(measured, criterion, tau):
        raise PreflightError("independently re-decoded selected envelope failed requested gate")
    return {
        "selector": selector,
        "selected_method": method,
        "selected_mode_id": mode_id,
        "frame": selected_frame,
        "bytes": len(selected_frame),
        "framing_bytes": 13,
        "payload_sha256": sha256_bytes(unwrapped),
        "stream_sha256": sha256_bytes(selected_frame),
        "decoded_sha256": sha256_bytes(struct.pack("<" + "d" * len(decoded), *decoded)),
        "metrics": measured,
        "candidate_count": len(members),
        "candidate_evidence": per_candidate,
        "status": "PASS",
    }


def select_star_from_evidence(selector: str, reference: Sequence[float],
                              candidates: Mapping[str, Mapping[str, object]], criterion: str,
                              independent_decoder: Callable[[str, bytes], Sequence[float]],
                              tau: float = TAU) -> dict[str, object]:
    """Select from unchanged M3b result rows, then independently decode winner.

    The M3b per-method runner already independently decodes every candidate.
    This adapter validates each saved stream hash and its recorded measured
    gate, creates the M4 envelope, and independently decodes only the selected
    C*/D* stream a second time. It is used by the future post-approval driver.
    """
    if selector not in ("C*", "D*"):
        raise PreflightError("selector must be C* or D*")
    selection_started = time.perf_counter()
    members = CSTAR_METHODS if selector == "C*" else DSTAR_METHODS
    missing = [method for method in members if method not in candidates]
    if missing:
        raise PreflightError(f"mandatory {selector} evidence absent: {missing}")
    wrap, unwrap = _load_wire_functions()
    choices = []
    evidence = {}
    encoding_seconds = 0.0
    for method in members:
        row = candidates[method]
        if row.get("status") != "PASS":
            raise PreflightError(f"mandatory {selector} candidate failed or unavailable: {method}")
        stream = row.get("stream")
        if not isinstance(stream, bytes) or not stream:
            raise PreflightError(f"missing serialized bytes for {method}")
        expected_bytes = int(row["bytes"])
        expected_hash = str(row["stream_sha256"]).lower()
        if len(stream) != expected_bytes or sha256_bytes(stream) != expected_hash:
            raise PreflightError(f"saved stream hash/length mismatch for {method}")
        recorded = {"relative_l2": float(row["relative_l2"]),
                    "range_normalized_max": float(row["range_normalized_max"]),
                    "max_abs_error": float(row.get("max_abs_error", 0.0)),
                    "MAE": float(row.get("MAE", 0.0))}
        if not all(math.isfinite(recorded[k]) for k in ("relative_l2", "range_normalized_max", "max_abs_error", "MAE")):
            raise PreflightError(f"nonfinite recorded candidate metrics for {method}")
        if not passes_gate(recorded, criterion, tau):
            raise PreflightError(f"mandatory candidate has not passed measured {criterion}: {method}")
        mode_id = MODE_IDS[method]
        encode_started = time.perf_counter()
        frame = wrap(stream, mode_id)
        encoding_seconds += time.perf_counter() - encode_started
        if len(frame) != len(stream) + 13:
            raise PreflightError("selector envelope is not exactly 13 bytes")
        evidence[method] = {"mode_id": mode_id, "candidate_bytes": len(stream),
                            "complete_envelope_bytes": len(frame), "stream_sha256": expected_hash,
                            "decoded_sha256": str(row["decoded_sha256"]), "metrics": recorded}
        choices.append((len(frame), mode_id, expected_hash, method, frame, stream, row))
    _, mode_id, _, method, frame, inner, selected_row = min(choices, key=lambda r: (r[0], r[1], r[2]))
    decoded_mode, decoded_inner = unwrap(frame)
    if decoded_mode != mode_id or decoded_inner != inner:
        raise PreflightError("selector envelope failed independent roundtrip")
    search_seconds = time.perf_counter() - selection_started - encoding_seconds
    decode_started = time.perf_counter()
    reconstructed = tuple(float(v) for v in independent_decoder(method, decoded_inner))
    decoding_seconds = time.perf_counter() - decode_started
    measured = error_metrics(reference, reconstructed)
    if not passes_gate(measured, criterion, tau):
        raise PreflightError(f"independent saved-selector decode failed {criterion}")
    decoded_bytes = struct.pack("<" + "d" * len(reconstructed), *reconstructed)
    decoded_sha = sha256_bytes(decoded_bytes)
    if decoded_sha != str(selected_row["decoded_sha256"]).lower():
        raise PreflightError("selected envelope decode differs from pinned M3b/native candidate decode")
    for key in ("relative_l2", "range_normalized_max", "max_abs_error", "MAE"):
        old = float(selected_row.get(key, 0.0))
        if abs(measured[key] - old) > 1e-12 * max(1.0, abs(old)):
            raise PreflightError(f"selected independent metric drift in {key}")
    return {"selector": selector, "selected_method": method, "selected_mode_id": mode_id,
            "frame": frame, "bytes": len(frame), "framing_bytes": 13,
            "stream_sha256": sha256_bytes(frame), "payload_sha256": sha256_bytes(inner),
            "decoded_sha256": decoded_sha, "metrics": measured,
            "encoding_seconds": encoding_seconds, "decoding_seconds": decoding_seconds,
            "search_seconds": max(0.0, search_seconds),
            "candidate_count": len(members), "candidate_evidence": evidence, "status": "PASS"}


def verify_saved_selector_stream(path: Path, expected_stream_sha256: str,
                                 expected_method: str, expected_mode_id: int,
                                 reference: Sequence[float], expected_decoded_sha256: str,
                                 expected_metrics: Mapping[str, float], criterion: str,
                                 independent_decoder: Callable[[str, bytes], Sequence[float]],
                                 tau: float = TAU) -> dict[str, object]:
    """Read, unwrap, and independently decode a selector file after it is saved."""
    started = time.perf_counter()
    frame = path.read_bytes()
    frame_sha = sha256_bytes(frame)
    if frame_sha != expected_stream_sha256.lower():
        raise PreflightError("saved selector stream SHA-256 differs from the candidate envelope")
    _, unwrap = _load_wire_functions()
    found_mode, inner = unwrap(frame)
    if found_mode != expected_mode_id:
        raise PreflightError("saved selector mode ID differs from selected candidate")
    decoded = tuple(float(v) for v in independent_decoder(expected_method, inner))
    metrics = error_metrics(reference, decoded)
    if not passes_gate(metrics, criterion, tau):
        raise PreflightError("saved selector stream decode fails the requested measured gate")
    decoded_sha = sha256_bytes(struct.pack("<" + "d" * len(decoded), *decoded))
    if decoded_sha != expected_decoded_sha256.lower():
        raise PreflightError("saved selector stream decode differs from selected candidate reconstruction")
    for name in ("relative_l2", "range_normalized_max", "max_abs_error", "MAE"):
        prior = float(expected_metrics[name])
        current = float(metrics[name])
        if abs(prior - current) > 1e-12 * max(1.0, abs(prior)):
            raise PreflightError(f"saved selector metric changed after file decode: {name}")
    return {"status": "PASS", "stream_sha256": frame_sha, "decoded_sha256": decoded_sha,
            "selected_mode_id": found_mode, "inner_payload_sha256": sha256_bytes(inner),
            "metrics": metrics, "decoding_seconds": time.perf_counter() - started,
            "decoded_samples": len(decoded)}


def verify_parsed_object_set(objects: Sequence[ParsedObject],
                             coordinates: Sequence[Mapping[str, object]]) -> dict[str, int]:
    expected = {_object_key(r): int(r["samples"]) for r in coordinates}
    observed: dict[tuple[str, str, int], int] = {}
    for obj in objects:
        key = (obj.source_id, obj.channel, obj.object_index)
        if key in observed:
            raise PreflightError(f"duplicate parsed object: {key}")
        observed[key] = len(obj.values)
        if len(obj.values) != obj.samples:
            raise PreflightError(f"parsed object declared length mismatch: {key}")
    if observed != expected:
        raise PreflightError(f"parsed object completeness mismatch; missing={sorted(set(expected)-set(observed))[:5]} extra={sorted(set(observed)-set(expected))[:5]}")
    return verify_coordinate_plan(coordinates)


def safe_extract_members(archive: Path, destination: Path,
                         expected_members: Mapping[str, Mapping[str, object]],
                         max_archive_bytes: int = 2 * 1024**3,
                         max_total_uncompressed_bytes: int = 2 * 1024**3,
                         max_member_count: int = 32) -> list[dict[str, object]]:
    """Extract only reviewed archive paths, rejecting traversal and bombs.

    Expected member names and hashes are supplied from the post-approval
    source receipt. This function is never called by preflight tests.
    """
    if archive.stat().st_size > max_archive_bytes:
        raise PreflightError("source archive exceeds approved compressed-size cap")
    if not expected_members or len(expected_members) > max_member_count:
        raise PreflightError("source receipt member count is empty or exceeds cap")
    destination.mkdir(parents=True, exist_ok=False)
    extracted = []
    total = 0
    try:
        with zipfile.ZipFile(archive) as zf:
            infos = zf.infolist()
            all_names = [i.filename for i in infos]
            if len(all_names) != len(set(all_names)):
                raise PreflightError("duplicate ZIP member paths are forbidden")
            file_infos = [i for i in infos if not i.is_dir()]
            file_names = {i.filename for i in file_infos}
            if file_names != set(expected_members):
                raise PreflightError("archive member list differs from the reviewed exact allowlist")
            allowed_dirs = {str(PurePosixPath(name).parent) for name in expected_members if str(PurePosixPath(name).parent) != "."}
            for info in infos:
                rel = info.filename
                safe_child(destination, rel.rstrip("/"))
                unix_mode = (info.external_attr >> 16) & 0xFFFF
                if stat.S_ISLNK(unix_mode):
                    raise PreflightError(f"symlink archive member not permitted: {rel}")
                if info.is_dir():
                    dir_name = rel.rstrip("/")
                    if dir_name not in allowed_dirs and not any(name.startswith(dir_name + "/") for name in expected_members):
                        raise PreflightError(f"unreviewed directory member: {rel}")
            for info in file_infos:
                rel = info.filename
                target = safe_child(destination, rel)
                if info.file_size > max_total_uncompressed_bytes:
                    raise PreflightError(f"archive member exceeds uncompressed-size cap: {rel}")
                total += info.file_size
                if total > max_total_uncompressed_bytes:
                    raise PreflightError("archive total exceeds uncompressed-size cap")
                target.parent.mkdir(parents=True, exist_ok=True)
                digest = hashlib.sha256()
                written = 0
                with zf.open(info, "r") as src, target.open("xb") as dst:
                    for chunk in iter(lambda: src.read(1024 * 1024), b""):
                        written += len(chunk)
                        if written > info.file_size or written > max_total_uncompressed_bytes:
                            raise PreflightError(f"member expanded beyond declared size: {rel}")
                        digest.update(chunk)
                        dst.write(chunk)
                expect = expected_members[rel]
                if written != int(expect["bytes"]) or digest.hexdigest() != str(expect["sha256"]).lower():
                    raise PreflightError(f"source member size/hash mismatch: {rel}")
                extracted.append({"path": rel, "bytes": written, "sha256": digest.hexdigest()})
    except Exception:
        shutil.rmtree(destination, ignore_errors=True)
        raise
    return extracted


def freeze_manifest_digest(manifest_path: Path | None = None) -> str:
    path = manifest_path or (ROOT / "P10_M4_FREEZE_CANDIDATE_SHA256.txt")
    if not path.is_file():
        raise AuthorizationRequired("candidate freeze manifest checksum file is missing")
    seen: set[str] = set()
    with path.open("r", encoding="utf-8") as f:
        lines = f.read().splitlines()
    for line in lines:
        if not line or line.startswith("#") or line.startswith("P10-M4 candidate") or line.startswith("workspace:") or line.startswith("files:"):
            continue
        try:
            expected_hash, expected_bytes, rel = line.split(maxsplit=2)
            expected_bytes = int(expected_bytes)
        except Exception as exc:
            raise AuthorizationRequired("candidate checksum manifest has a malformed entry") from exc
        if rel in seen:
            raise AuthorizationRequired(f"duplicate candidate checksum entry: {rel}")
        seen.add(rel)
        candidate_file = safe_child(ROOT, rel)
        if not candidate_file.is_file() or candidate_file.stat().st_size != expected_bytes or sha256_file(candidate_file) != expected_hash.lower():
            raise AuthorizationRequired(f"candidate source changed since manifest sealing: {rel}")
    if not seen:
        raise AuthorizationRequired("candidate checksum manifest contains no source entries")
    return sha256_file(path)


def require_approved_freeze_receipt(receipt_path: Path) -> dict[str, object]:
    """Fail closed before any staged source path is opened or parsed."""
    if not receipt_path.is_file():
        raise AuthorizationRequired("separate approved freeze receipt is required; no evaluation started")
    try:
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise AuthorizationRequired("freeze receipt is unreadable or malformed") from exc
    if receipt.get("status") != "APPROVED_FOR_ACQUISITION_AND_EVALUATION":
        raise AuthorizationRequired("freeze receipt status is not separately approved")
    expected_manifest = freeze_manifest_digest()
    if receipt.get("reviewed_candidate_manifest_sha256") != expected_manifest:
        raise AuthorizationRequired("freeze receipt does not match the reviewed candidate manifest SHA-256")
    if receipt.get("separate_user_authorization") is not True or not receipt.get("user_authorization_reference"):
        raise AuthorizationRequired("separate user acquisition authorization is absent")
    if not receipt.get("independence_attestation_reference"):
        raise AuthorizationRequired("independence attestation has not been recorded")
    if set(receipt.get("approved_source_ids", [])) != {"uci_791", "uci_447"}:
        raise AuthorizationRequired("receipt must approve exactly both frozen candidate sources")
    endpoints = receipt.get("approved_data_endpoints", {})
    if endpoints != APPROVED_DATA_ENDPOINTS:
        raise AuthorizationRequired("approved_data_endpoints must exactly equal the two reviewed UCI ZIP endpoints")
    return receipt


def verify_source_receipt(stage_root: Path, freeze_receipt: Mapping[str, object]) -> dict[str, object]:
    """Verify local acquisition custody receipt before reading dataset files."""
    source_receipt_path = safe_child(stage_root, "P10_M4_SOURCE_RECEIPT.json")
    if not source_receipt_path.is_file():
        raise AuthorizationRequired("post-acquisition source custody receipt is missing")
    if not freeze_receipt.get("approved_source_receipt_sha256"):
        raise AuthorizationRequired("freeze receipt lacks the approved source receipt identity")
    if sha256_file(source_receipt_path) != freeze_receipt["approved_source_receipt_sha256"]:
        raise AuthorizationRequired("staged source receipt hash differs from freeze receipt")
    source_receipt = json.loads(source_receipt_path.read_text(encoding="utf-8"))
    if set(source_receipt.get("datasets", {})) != {"uci_791", "uci_447"}:
        raise AuthorizationRequired("source receipt does not contain both approved datasets")
    for source_id in ("uci_791", "uci_447"):
        dataset = source_receipt["datasets"][source_id]
        if dataset.get("download_url") != freeze_receipt["approved_data_endpoints"][source_id]:
            raise AuthorizationRequired(f"{source_id} source URL differs from separately approved endpoint")
        archive_rel = str(dataset.get("archive_path", ""))
        archive = safe_child(stage_root, archive_rel)
        if not archive.is_file() or archive.stat().st_size != int(dataset.get("archive_bytes", -1)):
            raise AuthorizationRequired(f"{source_id} archive absent or size mismatch")
        if sha256_file(archive) != str(dataset.get("archive_sha256", "")).lower():
            raise AuthorizationRequired(f"{source_id} archive hash mismatch")
        approved_members = freeze_receipt.get("approved_archive_members", {}).get(source_id)
        member_records = dataset.get("member_records", {})
        if dataset.get("member_allowlist") != approved_members or set(member_records) != set(approved_members or []):
            raise AuthorizationRequired(f"{source_id} archive member allowlist differs from reviewed freeze")
        file_map = dataset.get("files_by_channel", {})
        expected_channels = EXPECTED_CHANNELS[source_id]
        if source_id == "uci_791":
            if set(file_map) != {"__single_metropt_csv__"}:
                raise AuthorizationRequired("MetroPT source receipt must identify exactly one CSV member")
        elif set(file_map) != set(expected_channels):
            raise AuthorizationRequired("hydraulic source receipt must map every exact channel file")
        if any(path not in member_records for path in file_map.values()):
            raise AuthorizationRequired(f"{source_id} channel file mapping is outside the approved member list")
    return source_receipt


def authorize_evaluation(receipt_path: Path, stage_root: Path) -> tuple[dict[str, object], dict[str, object]]:
    """Authorization order is explicit: receipt first, then local custody data."""
    freeze_receipt = require_approved_freeze_receipt(receipt_path)
    source_receipt = verify_source_receipt(stage_root, freeze_receipt)
    return freeze_receipt, source_receipt


def parse_authorized_stage(stage_root: Path, extraction_root: Path,
                           freeze_receipt: Mapping[str, object],
                           source_receipt: Mapping[str, object]) -> tuple[list[ParsedObject], dict[str, str]]:
    """Safely extract and parse approved selected files; never downloads."""
    if stage_root.resolve().drive.upper() != "D:" or extraction_root.resolve().drive.upper() != "D:":
        raise AuthorizationRequired("all source staging and extraction paths must be on D:")
    extraction_root.mkdir(parents=True, exist_ok=False)
    extracted_dirs: dict[str, Path] = {}
    for source_id in ("uci_791", "uci_447"):
        dataset = source_receipt["datasets"][source_id]
        archive = safe_child(stage_root, str(dataset["archive_path"]))
        destination = extraction_root / source_id
        expected_members = dataset["member_records"]
        safe_extract_members(archive, destination, expected_members)
        extracted_dirs[source_id] = destination
    coordinates = load_coordinates()
    metro_rel = source_receipt["datasets"]["uci_791"]["files_by_channel"]["__single_metropt_csv__"]
    metro_file = safe_child(extracted_dirs["uci_791"], str(metro_rel))
    parser_contract = freeze_receipt.get("approved_parser_contract", {})
    metro_header = parser_contract.get("uci_791_full_header")
    if not isinstance(metro_header, list) or not metro_header:
        raise AuthorizationRequired("exact reviewed MetroPT full header is missing")
    objects = parse_metropt_csv(metro_file, coordinates, expected_header=metro_header)
    hydraulic_map = source_receipt["datasets"]["uci_447"]["files_by_channel"]
    for channel in EXPECTED_CHANNELS["uci_447"]:
        path = safe_child(extracted_dirs["uci_447"], str(hydraulic_map[channel]))
        objects.extend(parse_hydraulic_tsv(path, coordinates, channel))
    verify_parsed_object_set(objects, coordinates)
    # The returned mapping uses exact archive member paths for source attribution.
    source_metadata = {"uci_791|" + channel: str(metro_rel) for channel in EXPECTED_CHANNELS["uci_791"]}
    source_metadata.update({"uci_447|" + channel: str(hydraulic_map[channel]) for channel in EXPECTED_CHANNELS["uci_447"]})
    return objects, source_metadata


def build_future_input_manifest(objects: Sequence[ParsedObject], output_dir: Path,
                                source_metadata: Mapping[str, object]) -> dict[str, object]:
    """Write M3b-compatible binary64 object files after authorization only."""
    output_dir.mkdir(parents=True, exist_ok=False)
    entries = []
    for obj in objects:
        rel = Path("inputs") / (obj.object_id + ".f64")
        target = output_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(obj.binary64_le)
        entries.append({
            "series_id": obj.object_id,
            "source_id": obj.source_id,
            "source_file": source_metadata.get(obj.source_id + "|" + obj.channel, "PENDING_SOURCE_MEMBER"),
            "column": obj.channel,
            "samples": obj.samples,
            "binary64_le_sha256": obj.sha256,
            "binary64_le_bytes": len(obj.binary64_le),
            "prefix_path": rel.as_posix(),
            "row_start_0based": obj.row_start_0based,
            "row_end_exclusive_0based": obj.row_end_exclusive_0based,
        })
    return {
        "status": "AUTHORIZED_STAGED_INPUTS_READY",
        "scope": "exact P10-M4 coordinates only; telemetry values were parsed only after a matching approval and source receipt",
        "series": entries,
        "total_series": len(entries),
        "total_samples": sum(int(e["samples"]) for e in entries),
        "total_raw_binary64_bytes": sum(int(e["binary64_le_bytes"]) for e in entries),
    }


def assert_no_acquisition_code() -> None:
    """Static preflight assertion: the future evaluator has no network entry point."""
    sources = (Path(__file__), ROOT / "scripts" / "run_m4_staged.py",
               ROOT / "scripts" / "m4_native_frame_decode.py")
    network_modules = {"requests", "httpx", "urllib", "urllib3", "aiohttp", "socket", "ftplib"}
    found = []
    for source_path in sources:
        tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=str(source_path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                found.extend(alias.name for alias in node.names if alias.name.split(".")[0] in network_modules)
            elif isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] in network_modules:
                found.append(node.module)
            elif isinstance(node, ast.Call):
                name = node.func.attr if isinstance(node.func, ast.Attribute) else (node.func.id if isinstance(node.func, ast.Name) else "")
                if name in {"urlopen", "urlretrieve", "create_connection", "download"}:
                    found.append(name)
    if found:
        raise PreflightError(f"unexpected acquisition/network code markers: {found}")

