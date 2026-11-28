#!/usr/bin/env python3
"""Run frozen block codecs, explicit scalar/segmentation controls, and selectors."""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import math
import os
import sys
import time
from pathlib import Path

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"

import numpy as np
import scipy
from scipy.fft import dct, dst

from blosc2_remote import RemoteBlosc2
from m3b_encoders import encode_constant, encode_piecewise, wrap_selector
from m3b_wire import decode_constant, decode_piecewise, decode_selector

WORK = Path(__file__).resolve().parents[1]
FROZEN_M2A = WORK / "references" / "frozen_m2a"
FROZEN_M2B1 = WORK / "references" / "frozen_m2b1"
TAU_ALLOWED = (0.001, 0.01, 0.0001)
CRITERIA = ("joint_relL2_and_range_normalized_Linf", "relL2_only")
N = 256
SERIAL_METHODS = (
    "affine",
    "affine_outer_zstd",
    "sparse_curvature",
    "sparse_curvature_outer_zstd",
    "dct",
    "dct_outer_zstd",
    "dst",
    "dst_outer_zstd",
    "constant_near_constant",
    "constant_near_constant_outer_zstd",
    "piecewise_linear",
    "piecewise_linear_outer_zstd",
    "dense_shuffle_zstd",
    "dense_shuffle_zstd_outer_zstd",
    "lossless_zstd",
    "lossless_zstd_outer_zstd",
)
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
}
SELECTOR_SETS = {
    "A": (
        "dst", "dst_outer_zstd", "affine", "affine_outer_zstd",
        "constant_near_constant", "constant_near_constant_outer_zstd",
    ),
    "B": (
        "dst", "dst_outer_zstd", "affine", "affine_outer_zstd",
        "constant_near_constant", "constant_near_constant_outer_zstd",
        "sparse_curvature", "sparse_curvature_outer_zstd",
    ),
    "C": (
        "dst", "dst_outer_zstd", "dct", "dct_outer_zstd",
        "affine", "affine_outer_zstd",
        "constant_near_constant", "constant_near_constant_outer_zstd",
        "piecewise_linear", "piecewise_linear_outer_zstd",
        "dense_shuffle_zstd", "dense_shuffle_zstd_outer_zstd",
        "lossless_zstd", "lossless_zstd_outer_zstd",
    ),
    "D": (
        "dst", "dst_outer_zstd", "dct", "dct_outer_zstd",
        "affine", "affine_outer_zstd",
        "constant_near_constant", "constant_near_constant_outer_zstd",
        "piecewise_linear", "piecewise_linear_outer_zstd",
        "dense_shuffle_zstd", "dense_shuffle_zstd_outer_zstd",
        "lossless_zstd", "lossless_zstd_outer_zstd",
        "sparse_curvature", "sparse_curvature_outer_zstd",
    ),
}


def sha_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def metrics(x: np.ndarray, y: np.ndarray) -> dict[str, float]:
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    if x.shape != y.shape or x.ndim != 1 or not np.isfinite(y).all():
        raise ValueError("invalid decoded series shape or values")
    delta = [float(a) - float(b) for a, b in zip(x, y)]
    error_l2 = math.hypot(*delta)
    norm = math.hypot(*(float(v) for v in x))
    max_abs = max((abs(v) for v in delta), default=0.0)
    value_range = float(np.max(x)) - float(np.min(x))
    return {
        "relative_l2": error_l2 / norm if norm else (0.0 if error_l2 == 0.0 else math.inf),
        "range_normalized_max": max_abs / value_range if value_range else (0.0 if max_abs == 0.0 else math.inf),
        "max_abs_error": max_abs,
        "MAE": math.fsum(abs(v) for v in delta) / len(x),
    }


def passes(m: dict[str, float], tau: float, criterion: str) -> bool:
    return m["relative_l2"] <= tau and (
        criterion == "relL2_only" or m["range_normalized_max"] <= tau
    )


def load_module(module_name: str, path: Path):
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot import frozen source {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def method_decoder(key: str, payload: bytes, m2a_wire, m2b1, blosc_remote) -> np.ndarray:
    if key.endswith("_outer_zstd"):
        payload = blosc_remote.decompress(payload)
        key = key[: -len("_outer_zstd")]
    if key in ("affine", "sparse_curvature"):
        decoded = m2a_wire.decode(payload)
    elif key in ("dct", "dst"):
        decoded = m2b1.decode_spec(payload)
    elif key == "constant_near_constant":
        decoded = decode_constant(payload)
    elif key == "piecewise_linear":
        decoded = decode_piecewise(payload)
    elif key in ("dense_shuffle_zstd", "lossless_zstd"):
        decoded = m2b1.decode_dense(payload)
    else:
        raise ValueError(f"unknown selector mode {key}")
    return np.asarray(decoded, dtype=np.float64)


def dump_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        raise ValueError(f"no rows to write: {path}")
    if path.exists():
        raise RuntimeError(f"Refusing to overwrite {path}")
    fields = sorted({key for row in rows for key in row})
    with path.open("x", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def outer_zstd(data: bytes, m2b1) -> bytes:
    return m2b1.compress(data, w=1, shuffle=False)


def emit_method_case(
    item: dict,
    x: np.ndarray,
    tau: float,
    criterion: str,
    method: str,
    payload: bytes,
    m2a_wire,
    m2b1,
    remote: RemoteBlosc2,
    encoding_seconds: float,
    search_seconds: float,
    search_candidates: int,
    expected_decoded: np.ndarray | None,
    encoding_result_reused: bool,
    shared_candidate_generation_seconds: float,
    shared_worker_codec_seconds: dict,
    extra: dict,
    stream_root: Path,
) -> dict:
    folder = stream_root / item["series_id"]
    folder.mkdir(parents=True, exist_ok=True)
    stream_path = folder / f"{method}__{criterion}__tau_{format(tau, '.0e')}.bin"
    if stream_path.exists():
        raise RuntimeError(f"Refusing to overwrite method stream {stream_path}")
    stream_path.write_bytes(payload)

    before = remote.snapshot()
    t0 = time.perf_counter()
    decoded = method_decoder(method, stream_path.read_bytes(), m2a_wire, m2b1, remote)
    decode_seconds = time.perf_counter() - t0
    after = remote.snapshot()
    measured = metrics(x, decoded)
    decode_worker_delta = {
        op: after["codec_seconds"][op] - before["codec_seconds"][op]
        for op in ("compress", "decompress")
    }
    matches_expected = (
        True if expected_decoded is None else (
            expected_decoded.shape == decoded.shape
            and expected_decoded.astype("<f8", copy=False).tobytes() == decoded.astype("<f8", copy=False).tobytes()
        )
    )
    passed = passes(measured, tau, criterion) and matches_expected
    return {
        "series_id": item["series_id"],
        "source_id": item["source_id"],
        "source_file": item["source_file"],
        "column": item["column"],
        "samples": len(x),
        "criterion": criterion,
        "tau": tau,
        "method": method,
        "status": "PASS" if passed else "FAIL",
        "bytes": len(payload),
        "bits_per_original_value": 8 * len(payload) / len(x),
        "native_payload_bytes": "",
        "framing_bytes": 0,
        "relative_l2": measured["relative_l2"],
        "range_normalized_max": measured["range_normalized_max"],
        "max_abs_error": measured["max_abs_error"],
        "MAE": measured["MAE"],
        "encoding_seconds": encoding_seconds,
        "decoding_seconds": decode_seconds,
        "search_seconds": search_seconds,
        "search_candidates": search_candidates,
        "shared_candidate_generation_seconds": shared_candidate_generation_seconds,
        "shared_worker_codec_seconds": json.dumps(shared_worker_codec_seconds, separators=(",", ":")),
        "case_worker_decode_codec_seconds": json.dumps(decode_worker_delta, separators=(",", ":")),
        "encoding_result_reused": encoding_result_reused,
        "input_sha256": item["binary64_le_sha256"],
        "stream_sha256": sha_bytes(payload),
        "decoded_sha256": sha_bytes(decoded.astype("<f8", copy=False).tobytes()),
        "stream_path": stream_path.relative_to(WORK).as_posix(),
        "error": "" if passed else ("measured gate failed" if not passes(measured, tau, criterion) else "independent decode mismatch"),
        **extra,
    }


def make_selector_case(
    item: dict,
    x: np.ndarray,
    tau: float,
    criterion: str,
    selector_name: str,
    candidate_rows: dict[str, dict],
    m2a_wire,
    m2b1,
    remote: RemoteBlosc2,
    stream_root: Path,
) -> tuple[dict, dict]:
    candidates = []
    for mode in SELECTOR_SETS[selector_name]:
        case = candidate_rows.get(mode)
        if case is None or case["status"] != "PASS":
            continue
        payload_path = WORK / case["stream_path"]
        payload = payload_path.read_bytes()
        mode_id = MODE_IDS[mode]
        selector_stream = wrap_selector(payload, mode_id)
        candidates.append((len(selector_stream), mode_id, sha_bytes(payload), mode, payload, selector_stream))
    if not candidates:
        raise RuntimeError(f"Selector {selector_name} has no passing candidates for {item['series_id']}")
    _, mode_id, _, mode, payload, stream = min(candidates, key=lambda c: (c[0], c[1], c[2]))
    stream_path = stream_root / item["series_id"] / f"selector_{selector_name}__{criterion}__tau_{format(tau, '.0e')}.m3b"
    stream_path.parent.mkdir(parents=True, exist_ok=True)
    if stream_path.exists():
        raise RuntimeError(f"Refusing to overwrite selector stream {stream_path}")
    stream_path.write_bytes(stream)

    framed_mode, restored_payload = decode_selector(stream_path.read_bytes())
    if framed_mode != mode_id or restored_payload != payload:
        raise RuntimeError("Selector framing failed independent envelope verification.")
    before = remote.snapshot()
    t0 = time.perf_counter()
    decoded = method_decoder(mode, restored_payload, m2a_wire, m2b1, remote)
    decode_seconds = time.perf_counter() - t0
    after = remote.snapshot()
    measured = metrics(x, decoded)
    selected_row = candidate_rows[mode]
    if selected_row["decoded_sha256"] != sha_bytes(decoded.astype("<f8", copy=False).tobytes()):
        raise RuntimeError("Selector decoder differs from its independently decoded method candidate.")
    if not passes(measured, tau, criterion):
        raise RuntimeError(f"Selector {selector_name} failed the complete-series error gate.")
    row = {
        "series_id": item["series_id"],
        "source_id": item["source_id"],
        "source_file": item["source_file"],
        "column": item["column"],
        "samples": len(x),
        "criterion": criterion,
        "tau": tau,
        "method": f"selector_{selector_name}",
        "status": "PASS",
        "bytes": len(stream),
        "bits_per_original_value": 8 * len(stream) / len(x),
        "framing_bytes": 13,
        "selected_mode": mode,
        "selected_mode_id": mode_id,
        "relative_l2": measured["relative_l2"],
        "range_normalized_max": measured["range_normalized_max"],
        "max_abs_error": measured["max_abs_error"],
        "MAE": measured["MAE"],
        "encoding_seconds": 0.0,
        "decoding_seconds": decode_seconds,
        "search_seconds": 0.0,
        "search_candidates": len(candidates),
        "input_sha256": item["binary64_le_sha256"],
        "stream_sha256": sha_bytes(stream),
        "payload_sha256": sha_bytes(payload),
        "decoded_sha256": sha_bytes(decoded.astype("<f8", copy=False).tobytes()),
        "stream_path": stream_path.relative_to(WORK).as_posix(),
        "selector_envelope_crc_verified": True,
        "worker_decode_codec_seconds": json.dumps(
            {op: after["codec_seconds"][op] - before["codec_seconds"][op] for op in ("compress", "decompress")},
            separators=(",", ":"),
        ),
    }
    evidence = {
        "bytes": len(stream),
        "mode": mode,
        "mode_id": mode_id,
        "stream_sha256": sha_bytes(stream),
        "payload_sha256": sha_bytes(payload),
        "decoded_sha256": row["decoded_sha256"],
        "relative_l2": measured["relative_l2"],
        "range_normalized_max": measured["range_normalized_max"],
        "stream_path": row["stream_path"],
        "crc_verified": True,
    }
    return row, evidence


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--taus", nargs="+", type=float, required=True)
    args = parser.parse_args()
    taus = tuple(args.taus)
    if not taus or any(tau not in TAU_ALLOWED for tau in taus):
        raise ValueError(f"taus must be selected from {TAU_ALLOWED}")
    manifest = json.loads((WORK / "P10_M3B_INPUT_MANIFEST.json").read_text(encoding="utf-8"))
    if manifest["status"] != "PASS_INPUTS_PINNED_AND_PREFIX_COORDINATES_VERIFIED":
        raise RuntimeError("Input audit has not passed.")

    sys.dont_write_bytecode = True
    sys.path.insert(0, str(FROZEN_M2A))
    import m2_codec
    import wire_decoder as m2a_wire

    with RemoteBlosc2() as remote:
        remote_proxy = remote.install_module_proxy()
        m2b1 = load_module("frozen_m2b1", FROZEN_M2B1 / "run_m2b1.py")
        if m2b1.blosc2.__version__ != "4.3.3":
            raise RuntimeError("Frozen M2b1 calls do not use the pinned remote Blosc2 version.")
        if np.__version__ != "2.5.3" or scipy.__version__ != "1.18.1":
            raise RuntimeError(f"Unexpected Windows numeric environment: NumPy {np.__version__}, SciPy {scipy.__version__}")

        (WORK / "streams" / "per_method").mkdir(exist_ok=True)
        (WORK / "streams" / "selectors").mkdir(exist_ok=True)
        cases: list[dict] = []
        ablations: list[dict] = []
        precompute_records = []
        started_all = time.perf_counter()

        for item in manifest["series"]:
            x_bytes = (WORK / item["prefix_path"]).read_bytes()
            if sha_bytes(x_bytes) != item["binary64_le_sha256"]:
                raise RuntimeError(f"Input prefix changed: {item['series_id']}")
            x = np.frombuffer(x_bytes, dtype="<f8").astype(np.float64, copy=True)
            if not np.isfinite(x).all():
                raise RuntimeError(f"Invalid numeric values in allowed input: {item['series_id']}")
            M = len(x)
            S = math.hypot(*(float(v) for v in x))
            R = float(np.max(x)) - float(np.min(x))

            t0 = time.perf_counter()
            prepared_m2a = m2_codec.prepare(x.tolist(), N)
            m2a_prepare_seconds = time.perf_counter() - t0
            m2a_candidate_count = sum(len(candidates) for _, candidates in prepared_m2a[2])

            spec_pre: dict[int, list] = {}
            spec_pre_seconds: dict[int, float] = {}
            spec_candidate_count: dict[int, int] = {}
            for kind in (1, 2):
                t0 = time.perf_counter()
                spec_pre[kind] = [
                    (off, m2b1.spec_candidates(x[off : off + N], kind, S, R, M))
                    for off in range(0, M, N)
                ]
                spec_pre_seconds[kind] = time.perf_counter() - t0
                spec_candidate_count[kind] = sum(len(candidates) for _, candidates in spec_pre[kind])

            dense_candidates = []
            dense_failures = []
            dense_encode_seconds = {}
            dense_search_started = time.perf_counter()
            for width in (2, 4, 8):
                try:
                    t0 = time.perf_counter()
                    data = m2b1.dense(x, width, True, 3)
                    dense_encode_seconds[width] = time.perf_counter() - t0
                    t0 = time.perf_counter()
                    decoded = np.asarray(m2b1.decode_dense(data), dtype=np.float64)
                    dense_decode_s = time.perf_counter() - t0
                    dense_candidates.append({
                        "width": width,
                        "stream": data,
                        "decoded": decoded,
                        "encode_seconds": dense_encode_seconds[width],
                        "preflight_decode_seconds": dense_decode_s,
                    })
                except Exception as exc:
                    dense_failures.append({"width": width, "error": f"{type(exc).__name__}: {exc}"})
            dense_search_seconds = time.perf_counter() - dense_search_started
            if not dense_candidates:
                raise RuntimeError(f"No finite dense shuffled candidate for {item['series_id']}: {dense_failures}")

            t0 = time.perf_counter()
            lossless_stream = m2b1.dense(x, 8, False, 4)
            lossless_encode_seconds = time.perf_counter() - t0
            t0 = time.perf_counter()
            lossless_preflight_decoded = np.asarray(m2b1.decode_dense(lossless_stream), dtype=np.float64)
            lossless_preflight_decode_seconds = time.perf_counter() - t0
            if lossless_preflight_decoded.astype("<f8", copy=False).tobytes() != x.astype("<f8", copy=False).tobytes():
                raise RuntimeError(f"Frozen lossless Zstandard did not preserve input: {item['series_id']}")

            precompute_records.append({
                "series_id": item["series_id"],
                "m2a_candidate_generation_seconds": m2a_prepare_seconds,
                "m2a_candidate_count": m2a_candidate_count,
                "dct_candidate_generation_seconds": spec_pre_seconds[1],
                "dct_candidate_count": spec_candidate_count[1],
                "dst_candidate_generation_seconds": spec_pre_seconds[2],
                "dst_candidate_count": spec_candidate_count[2],
                "dense_candidate_generation_seconds": dense_search_seconds,
                "dense_candidate_failures": dense_failures,
                "lossless_zstd_encoding_seconds": lossless_encode_seconds,
                "lossless_zstd_preflight_decode_seconds": lossless_preflight_decode_seconds,
            })
            print(f"PREPARED {item['series_id']} M={M}", flush=True)

            for tau in taus:
                for criterion in CRITERIA:
                    joint = criterion != "relL2_only"
                    before_select = remote.snapshot()
                    t0 = time.perf_counter()
                    affine_stream, affine_info = m2_codec.select(x.tolist(), N, prepared_m2a, tau, joint, True)
                    affine_select_seconds = time.perf_counter() - t0
                    after_affine = remote.snapshot()
                    t0 = time.perf_counter()
                    curvature_stream, curvature_info = m2_codec.select(x.tolist(), N, prepared_m2a, tau, joint, False)
                    curvature_select_seconds = time.perf_counter() - t0

                    candidates: dict[str, dict] = {}
                    candidates["affine"] = {
                        "stream": affine_stream,
                        "canonical_decoded": np.asarray(m2a_wire.decode(affine_stream), dtype=np.float64),
                        "encoding_seconds": affine_select_seconds,
                        "search_seconds": m2a_prepare_seconds,
                        "search_candidates": m2a_candidate_count,
                        "shared_seconds": m2a_prepare_seconds,
                        "shared_worker_codec_seconds": {"compress": 0.0, "decompress": 0.0},
                        "info": affine_info,
                    }
                    candidates["sparse_curvature"] = {
                        "stream": curvature_stream,
                        "canonical_decoded": np.asarray(m2a_wire.decode(curvature_stream), dtype=np.float64),
                        "encoding_seconds": curvature_select_seconds,
                        "search_seconds": m2a_prepare_seconds,
                        "search_candidates": m2a_candidate_count,
                        "shared_seconds": m2a_prepare_seconds,
                        "shared_worker_codec_seconds": {"compress": 0.0, "decompress": 0.0},
                        "info": curvature_info,
                    }

                    for kind, name in ((1, "dct"), (2, "dst")):
                        before = remote.snapshot()
                        t0 = time.perf_counter()
                        stream, _ = m2b1.choose_spec(x, kind, spec_pre[kind], tau, joint)
                        select_s = time.perf_counter() - t0
                        after = remote.snapshot()
                        delta_worker = {
                            op: after["codec_seconds"][op] - before["codec_seconds"][op]
                            for op in ("compress", "decompress")
                        }
                        candidates[name] = {
                            "stream": stream,
                            "canonical_decoded": np.asarray(m2b1.decode_spec(stream), dtype=np.float64),
                            "encoding_seconds": select_s,
                            "search_seconds": spec_pre_seconds[kind],
                            "search_candidates": spec_candidate_count[kind],
                            "shared_seconds": spec_pre_seconds[kind],
                            "shared_worker_codec_seconds": {
                                "compress": after["codec_seconds"]["compress"] - before_select["codec_seconds"]["compress"],
                                "decompress": after["codec_seconds"]["decompress"] - before_select["codec_seconds"]["decompress"],
                            },
                            "case_worker_codec_seconds": delta_worker,
                            "info": {},
                        }

                    constant_stream, constant_info = encode_constant(x, tau, joint, N)
                    candidates["constant_near_constant"] = {
                        "stream": constant_stream,
                        "canonical_decoded": np.asarray(decode_constant(constant_stream), dtype=np.float64),
                        "encoding_seconds": constant_info["encoding_seconds"],
                        "search_seconds": constant_info["search_seconds"],
                        "search_candidates": constant_info["search_candidates"],
                        "shared_seconds": 0.0,
                        "shared_worker_codec_seconds": {"compress": 0.0, "decompress": 0.0},
                        "info": {k: v for k, v in constant_info.items() if k != "decoded"},
                    }

                    piecewise_stream, piecewise_info = encode_piecewise(x, tau, joint, N)
                    candidates["piecewise_linear"] = {
                        "stream": piecewise_stream,
                        "canonical_decoded": np.asarray(decode_piecewise(piecewise_stream), dtype=np.float64),
                        "encoding_seconds": piecewise_info["encoding_seconds"],
                        "search_seconds": piecewise_info["search_seconds"],
                        "search_candidates": piecewise_info["search_candidates"],
                        "shared_seconds": 0.0,
                        "shared_worker_codec_seconds": {"compress": 0.0, "decompress": 0.0},
                        "info": {k: v for k, v in piecewise_info.items() if k != "decoded"},
                    }

                    dense_search_start = time.perf_counter()
                    passing_dense = []
                    for candidate in dense_candidates:
                        candidate_metrics = metrics(x, candidate["decoded"])
                        if passes(candidate_metrics, tau, criterion):
                            passing_dense.append(candidate)
                    dense_case_search = time.perf_counter() - dense_search_start
                    if not passing_dense:
                        raise RuntimeError(f"No measured dense shuffled candidate passed for {item['series_id']}")
                    chosen_dense = min(
                        passing_dense,
                        key=lambda c: (len(c["stream"]), c["width"], sha_bytes(c["stream"])),
                    )
                    candidates["dense_shuffle_zstd"] = {
                        "stream": chosen_dense["stream"],
                        "canonical_decoded": chosen_dense["decoded"],
                        "encoding_seconds": chosen_dense["encode_seconds"],
                        "search_seconds": dense_case_search,
                        "search_candidates": len(dense_candidates),
                        "shared_seconds": dense_search_seconds,
                        "shared_worker_codec_seconds": {"compress": 0.0, "decompress": 0.0},
                        "info": {
                            "selected_cast_width_bits": chosen_dense["width"] * 8,
                            "candidate_widths_tested": [c["width"] * 8 for c in dense_candidates],
                            "candidate_failures": dense_failures,
                            "encoding_result_reused": True,
                        },
                    }
                    candidates["lossless_zstd"] = {
                        "stream": lossless_stream,
                        "canonical_decoded": lossless_preflight_decoded,
                        "encoding_seconds": lossless_encode_seconds,
                        "search_seconds": 0.0,
                        "search_candidates": 1,
                        "shared_seconds": lossless_encode_seconds,
                        "shared_worker_codec_seconds": {"compress": 0.0, "decompress": 0.0},
                        "info": {"encoding_result_reused": True, "lossless": True},
                    }

                    method_rows: dict[str, dict] = {}
                    for base_name, candidate in candidates.items():
                        base_stream = candidate["stream"]
                        base_expected = candidate["canonical_decoded"]
                        common_extra = {
                            "native_mode_parameter": json.dumps(candidate["info"], separators=(",", ":"), default=str),
                            "outer_compressor": "",
                        }
                        base_row = emit_method_case(
                            item, x, tau, criterion, base_name, base_stream, m2a_wire, m2b1, remote,
                            candidate["encoding_seconds"], candidate["search_seconds"],
                            candidate["search_candidates"], base_expected,
                            bool(candidate["info"].get("encoding_result_reused", False)),
                            candidate["shared_seconds"], candidate["shared_worker_codec_seconds"],
                            common_extra, WORK / "streams" / "per_method",
                        )
                        method_rows[base_name] = base_row
                        cases.append(base_row)

                        outer_name = base_name + "_outer_zstd"
                        before_outer = remote.snapshot()
                        t0 = time.perf_counter()
                        outer_stream = outer_zstd(base_stream, m2b1)
                        outer_encode_s = time.perf_counter() - t0
                        after_outer = remote.snapshot()
                        outer_codec_seconds = {
                            op: after_outer["codec_seconds"][op] - before_outer["codec_seconds"][op]
                            for op in ("compress", "decompress")
                        }
                        outer_row = emit_method_case(
                            item, x, tau, criterion, outer_name, outer_stream, m2a_wire, m2b1, remote,
                            candidate["encoding_seconds"] + outer_encode_s,
                            candidate["search_seconds"], candidate["search_candidates"],
                            base_expected, bool(candidate["info"].get("encoding_result_reused", False)),
                            candidate["shared_seconds"], candidate["shared_worker_codec_seconds"],
                            {
                                **common_extra,
                                "outer_compressor": "Blosc2 4.3.3 Zstandard level=9 no-shuffle",
                                "outer_compression_seconds": outer_encode_s,
                                "outer_worker_codec_seconds": json.dumps(outer_codec_seconds, separators=(",", ":")),
                                "inner_stream_bytes": len(base_stream),
                            },
                            WORK / "streams" / "per_method",
                        )
                        method_rows[outer_name] = outer_row
                        cases.append(outer_row)

                    selection_evidence = {}
                    for selector_name in ("A", "B", "C", "D"):
                        selector_row, evidence = make_selector_case(
                            item, x, tau, criterion, selector_name, method_rows,
                            m2a_wire, m2b1, remote, WORK / "streams" / "selectors",
                        )
                        cases.append(selector_row)
                        selection_evidence[selector_name] = evidence
                    if selector_row["status"] != "PASS":
                        raise RuntimeError(f"Selector failure for {item['series_id']}")
                    if selection_evidence["B"]["bytes"] > selection_evidence["A"]["bytes"]:
                        raise RuntimeError("Nested selector B exceeded A despite containing its candidate set.")
                    if selection_evidence["D"]["bytes"] > selection_evidence["C"]["bytes"]:
                        raise RuntimeError("Nested selector D exceeded C despite containing its candidate set.")

                    a, b = selection_evidence["A"], selection_evidence["B"]
                    c, d = selection_evidence["C"], selection_evidence["D"]
                    ablation = {
                        "series_id": item["series_id"],
                        "source_id": item["source_id"],
                        "source_file": item["source_file"],
                        "column": item["column"],
                        "samples": len(x),
                        "criterion": criterion,
                        "tau": tau,
                        "A_without_curvature_bytes": a["bytes"],
                        "A_selected_mode": a["mode"],
                        "A_selected_mode_id": a["mode_id"],
                        "A_stream_sha256": a["stream_sha256"],
                        "A_stream_path": a["stream_path"],
                        "B_with_curvature_bytes": b["bytes"],
                        "B_selected_mode": b["mode"],
                        "B_selected_mode_id": b["mode_id"],
                        "B_stream_sha256": b["stream_sha256"],
                        "B_stream_path": b["stream_path"],
                        "A_minus_B_curvature_saving_bytes": a["bytes"] - b["bytes"],
                        "C_without_curvature_bytes": c["bytes"],
                        "C_selected_mode": c["mode"],
                        "C_selected_mode_id": c["mode_id"],
                        "C_stream_sha256": c["stream_sha256"],
                        "C_stream_path": c["stream_path"],
                        "D_with_curvature_bytes": d["bytes"],
                        "D_selected_mode": d["mode"],
                        "D_selected_mode_id": d["mode_id"],
                        "D_stream_sha256": d["stream_sha256"],
                        "D_stream_path": d["stream_path"],
                        "C_minus_D_curvature_saving_bytes": c["bytes"] - d["bytes"],
                        "A_B_C_D_independently_decoded": True,
                    }
                    ablations.append(ablation)
                print(f"CLASSICAL {item['series_id']} tau={tau:g} criterion={criterion} completed", flush=True)

        phase_name = format(taus[0], ".0e")
        cases_path = WORK / f"P10_M3B_CASES_CLASSICAL_TAU_{phase_name}.csv"
        ablation_path = WORK / f"P10_M3B_ABLATION_TAU_{phase_name}.csv"
        dump_csv(cases_path, cases)
        dump_csv(ablation_path, ablations)
        final_remote = remote.snapshot()
        run_doc = {
            "status": "PASS" if all(row["status"] == "PASS" for row in cases) else "COMPLETED_WITH_ERRORS",
            "phase_taus": list(taus),
            "rows": len(cases),
            "passed": sum(row["status"] == "PASS" for row in cases),
            "failed": sum(row["status"] != "PASS" for row in cases),
            "ablation_rows": len(ablations),
            "series": len(manifest["series"]),
            "criteria": list(CRITERIA),
            "methods": list(SERIAL_METHODS) + ["selector_A", "selector_B", "selector_C", "selector_D"],
            "block_size": N,
            "selector_envelope_bytes": 13,
            "selector_mode_ids": MODE_IDS,
            "selector_candidate_sets": SELECTOR_SETS,
            "windows_python": sys.version.split()[0],
            "windows_numpy": np.__version__,
            "windows_scipy": scipy.__version__,
            "wsl_blosc2": remote.environment,
            "blosc2_rpc_totals": final_remote,
            "m2a_source_sha256": {
                name: hashlib.sha256((FROZEN_M2A / name).read_bytes()).hexdigest()
                for name in ("m2_codec.py", "wire_encoder.py", "wire_decoder.py")
            },
            "m2b1_runner_sha256": hashlib.sha256((FROZEN_M2B1 / "run_m2b1.py").read_bytes()).hexdigest(),
            "m2a_prepare_seconds_and_candidate_counts": precompute_records,
            "elapsed_seconds": time.perf_counter() - started_all,
            "cases_csv": cases_path.name,
            "ablation_csv": ablation_path.name,
            "timing_note": "Windows wall times for M2b1 calls include cross-process Windows-to-WSL RPC; exact Blosc2 worker CPU times are recorded separately.",
        }
        run_path = WORK / f"P10_M3B_CLASSICAL_RUN_TAU_{phase_name}.json"
        if run_path.exists():
            raise RuntimeError(f"Refusing to overwrite {run_path}")
        run_path.write_text(json.dumps(run_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps({key: value for key, value in run_doc.items() if key not in ("m2a_prepare_seconds_and_candidate_counts", "blosc2_rpc_totals")}, indent=2))
        print(f"CASE_CSV={cases_path}")
        print(f"ABLATION_CSV={ablation_path}")
        print(f"RUN_JSON={run_path}")


if __name__ == "__main__":
    main()
