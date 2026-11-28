#!/usr/bin/env python3
"""Compute pre-outcome block diagnostics on only the hash-pinned allowed prefixes."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import struct
import sys
import time
from pathlib import Path

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"

import numpy as np

WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / "references" / "frozen_m2a"))
from m2_codec import prepare, select  # frozen M2a source, copied byte-for-byte
from wire_decoder import decode
from wire_encoder import LADDER, header
from wire_decoder import COUNTS


TAU = 0.001
N = 256


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def rms(values: np.ndarray) -> float:
    return math.sqrt(math.fsum(float(v) * float(v) for v in values) / len(values))


def parse_selected_modes(stream: bytes, samples: int) -> list[dict]:
    p = 24
    modes = []
    for start in range(0, samples, N):
        count = min(N, samples - start)
        descriptor = stream[p]
        p += 1
        mode = descriptor & 7
        quantizer = (descriptor >> 3) & 3
        anchor32 = bool(descriptor & 32)
        if mode == 7:
            p += count * 8
            support_count = 0
        else:
            support_count = COUNTS[mode]
            p += 8 if anchor32 else 16
            rank_bytes = ((math.comb(count - 2, support_count) - 1).bit_length() + 7) // 8
            p += rank_bytes
            if quantizer == 1:
                p += 1
            if support_count:
                p += support_count * (4 if quantizer == 2 else 2)
        p += 4
        modes.append({
            "mode_code": mode,
            "mode": "raw64" if mode == 7 else "affine" if mode == 0 else "sparse_curvature",
            "support_count": support_count,
            "anchor_bits": 32 if anchor32 else 64,
            "quantizer_code": quantizer,
        })
    if p != len(stream):
        raise ValueError(f"M2a selected-frame parse mismatch: parsed={p}, bytes={len(stream)}")
    return modes


def scalar_diagnostic(block: np.ndarray, global_norm: float, global_range: float, total: int) -> dict:
    budget = TAU * math.sqrt(len(block) / total) * global_norm
    max_budget = TAU * global_range
    scalar = math.fsum(float(v) for v in block) / len(block)
    options = []
    for width, fmt in ((2, "<e"), (4, "<f"), (8, "<d")):
        try:
            payload = struct.pack(fmt, scalar)
            quantized = float(struct.unpack(fmt, payload)[0])
        except (OverflowError, struct.error):
            continue
        delta = [float(x) - quantized for x in block]
        error_l2 = math.hypot(*delta)
        error_max = max(abs(v) for v in delta)
        if error_l2 <= budget and error_max <= max_budget:
            options.append((10 + width, width * 8, quantized, error_l2, error_max))
    if not options:
        return {
            "scalar_candidate_eligible": False,
            "scalar_precision_bits": "",
            "scalar_candidate": "",
            "scalar_candidate_serialized_block_bytes": "",
            "scalar_candidate_l2_error": "",
            "scalar_candidate_max_abs_error": "",
        }
    size, bits, value, error_l2, error_max = min(options, key=lambda x: (x[0], x[1]))
    return {
        "scalar_candidate_eligible": True,
        "scalar_precision_bits": bits,
        "scalar_candidate": format(value, ".17g"),
        "scalar_candidate_serialized_block_bytes": size,
        "scalar_candidate_l2_error": error_l2,
        "scalar_candidate_max_abs_error": error_max,
    }


def affine_diagnostic(block: np.ndarray, candidates, global_norm: float, global_range: float, total: int) -> dict:
    budget = TAU * math.sqrt(len(block) / total) * global_norm
    max_budget = TAU * global_range
    options = []
    for frame, error_l2, error_max in candidates:
        descriptor = frame[0]
        mode = descriptor & 7
        if mode != 0 or error_l2 > budget or error_max > max_budget:
            continue
        anchor32 = bool(descriptor & 32)
        fmt = "<ff" if anchor32 else "<dd"
        a, b = struct.unpack_from(fmt, frame, 1)
        # The candidate tuple came from the frozen M2a encoder after its frozen
        # wire decoder parsed each actual quantized-endpoint frame.
        options.append((len(frame), 32 if anchor32 else 64, float(a), float(b), error_l2, error_max))
    if not options:
        return {
            "affine_candidate_eligible": False,
            "affine_anchor_bits": "",
            "affine_left_endpoint": "",
            "affine_right_endpoint": "",
            "affine_serialized_block_bytes": "",
            "affine_candidate_l2_error": "",
            "affine_candidate_max_abs_error": "",
        }
    size, bits, a, b, error_l2, error_max = min(options, key=lambda x: (x[0], x[1]))
    return {
        "affine_candidate_eligible": True,
        "affine_anchor_bits": bits,
        "affine_left_endpoint": format(a, ".17g"),
        "affine_right_endpoint": format(b, ".17g"),
        "affine_serialized_block_bytes": size,
        "affine_candidate_l2_error": error_l2,
        "affine_candidate_max_abs_error": error_max,
    }


def main() -> None:
    manifest_path = WORK / "P10_M3B_INPUT_MANIFEST.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest["status"] != "PASS_INPUTS_PINNED_AND_PREFIX_COORDINATES_VERIFIED":
        raise RuntimeError("Input audit is not in PASS state.")
    records = []
    started = time.perf_counter()
    for item in manifest["series"]:
        input_path = WORK / item["prefix_path"]
        payload = input_path.read_bytes()
        if sha(payload) != item["binary64_le_sha256"]:
            raise RuntimeError(f"Input prefix changed: {item['series_id']}")
        x = np.frombuffer(payload, dtype="<f8").astype(np.float64, copy=True)
        global_norm = math.hypot(*(float(v) for v in x))
        global_range = float(np.max(x)) - float(np.min(x))
        t_prepare = time.perf_counter()
        prepared = prepare(x.tolist(), N)
        prepare_seconds = time.perf_counter() - t_prepare
        selected_stream, _ = select(x.tolist(), N, prepared, TAU, joint=True, affine_only=False)
        selected_modes = parse_selected_modes(selected_stream, len(x))
        if len(prepared[2]) != len(selected_modes):
            raise RuntimeError("M2a block preparation/mode count mismatch.")
        for block_index, (block_start, candidates), selected in zip(
            range(len(prepared[2])), prepared[2], selected_modes
        ):
            start = block_index * N
            block = x[start : start + N]
            end = start + len(block)
            block_range = float(np.max(block)) - float(np.min(block))
            block_rms = rms(block)
            second = np.diff(block, n=2) if len(block) >= 3 else np.asarray([], dtype=np.float64)
            second_rms = rms(second) if len(second) else 0.0
            l2_budget = TAU * math.sqrt(len(block) / len(x)) * global_norm
            max_budget = TAU * global_range
            accepted_sparse = []
            for frame, error_l2, error_max in candidates:
                mode = frame[0] & 7
                if mode in (0, 7) or error_l2 > l2_budget or error_max > max_budget:
                    continue
                accepted_sparse.append(LADDER[mode])
            scalar = scalar_diagnostic(block, global_norm, global_range, len(x))
            affine = affine_diagnostic(block, candidates, global_norm, global_range, len(x))
            max_abs = max(abs(float(v)) for v in block)
            near_zero_threshold = 1e-3 * max_abs
            row = {
                "series_id": item["series_id"],
                "source_id": item["source_id"],
                "source_file": item["source_file"],
                "column": item["column"],
                "block_index": block_index,
                "series_sample_start_0based": start,
                "series_sample_end_exclusive_0based": end,
                "source_data_row_start_0based": start,
                "source_data_row_end_exclusive_0based": end,
                "csv_line_start_1based": start + 2,
                "csv_line_end_inclusive_1based": end + 1,
                "block_length": len(block),
                "block_role": "final_partial_block" if len(block) < N else "full_block",
                "primary_block_size": N,
                "series_global_norm": global_norm,
                "series_global_range": global_range,
                "block_minimum": float(np.min(block)),
                "block_maximum": float(np.max(block)),
                "block_range": block_range,
                "block_variance_population": float(np.var(block, ddof=0)),
                "block_rms": block_rms,
                "block_l2_norm": math.hypot(*(float(v) for v in block)),
                "second_difference_rms_diagnostic": second_rms,
                "zero_sample_fraction": sum(float(v) == 0.0 for v in block) / len(block),
                "zero_sample_rule": "exact binary64 equality to 0.0",
                "near_zero_abs_threshold": near_zero_threshold,
                "near_zero_sample_fraction": sum(abs(float(v)) <= near_zero_threshold for v in block) / len(block),
                "near_zero_rule": "abs(value) <= 1e-3 * max(abs(block))",
                "tau": TAU,
                "block_l2_error_budget": l2_budget,
                "joint_max_abs_error_budget": max_budget,
                "accepted_sparse_curvature_candidate_count": len(accepted_sparse),
                "accepted_sparse_curvature_support_counts": ";".join(map(str, sorted(accepted_sparse))),
                "minimum_accepted_curvature_support": min(accepted_sparse) if accepted_sparse else "",
                "selected_m2a_joint_mode": selected["mode"],
                "selected_m2a_curvature_support_count": selected["support_count"],
                "m2a_prepare_search_seconds_shared_per_series": prepare_seconds,
                **scalar,
                **affine,
            }
            records.append(row)
        print(f"DIAGNOSTIC {item['series_id']} blocks={len(selected_modes)}", flush=True)

    output = WORK / "P10_M3B_REGIME_BLOCKS.csv"
    if output.exists():
        raise RuntimeError(f"Refusing to overwrite {output}")
    with output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    receipt = {
        "status": "PASS",
        "blocks": len(records),
        "series": len(manifest["series"]),
        "tau": TAU,
        "criterion_for_scalar_affine_and_selected_curvature_diagnostics": "joint relative-L2 plus range-normalized maximum error",
        "block_size": N,
        "elapsed_seconds": time.perf_counter() - started,
        "pre_outcome": True,
        "diagnostic_only_second_difference": True,
    }
    (WORK / "P10_M3B_REGIME_DIAGNOSTICS.json").write_text(
        json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
