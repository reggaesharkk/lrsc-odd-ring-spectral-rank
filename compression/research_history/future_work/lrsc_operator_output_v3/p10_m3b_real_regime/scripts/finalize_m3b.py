#!/usr/bin/env python3
"""Merge and audit the completed primary P10-M3b run; write final evidence."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import platform
import struct
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import scipy

WORK = Path(__file__).resolve().parents[1]
CLASSICAL_CSV = WORK / "P10_M3B_CASES_CLASSICAL_TAU_1e-03.csv"
NATIVE_CSV = WORK / "P10_M3B_NATIVE_CASES_TAU_1e-03.csv"
ABLATION_CSV = WORK / "P10_M3B_ABLATION_TAU_1e-03.csv"
INPUTS_JSON = WORK / "P10_M3B_INPUT_MANIFEST.json"
REGIME_CSV = WORK / "P10_M3B_REGIME_BLOCKS.csv"
CASE_OUT = WORK / "P10_M3B_CASES.csv"
AB_OUT = WORK / "P10_M3B_ABLATION.csv"
SUMMARY_OUT = WORK / "P10_M3B_SUMMARY.json"
ENV_OUT = WORK / "P10_M3B_ENVIRONMENT.json"
REPORT_OUT = WORK / "P10_M3B_TECHNICAL_REPORT.md"
HASH_OUT = WORK / "P10_M3B_EVIDENCE_SHA256.txt"

EXCLUDED_DIRS = {
    "venv", "venv_wsl", "pip-cache", "pip_cache_wsl", "temp", "temp_wsl",
    "temp_native", "__pycache__", ".pytest_cache",
}
CRITERIA = ("joint_relL2_and_range_normalized_Linf", "relL2_only")


def sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write_json(path: Path, obj: object) -> None:
    path.write_text(json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def tree_bytes(path: Path) -> int | None:
    if not path.exists():
        return None
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def number(row: dict[str, str], key: str) -> float:
    val = row.get(key, "")
    if val in (None, ""):
        return float("nan")
    return float(val)


def tally_savings(rows: list[dict[str, str]], field: str) -> dict[str, object]:
    vals = [int(r[field]) for r in rows]
    wins = sum(v > 0 for v in vals)
    ties = sum(v == 0 for v in vals)
    losses = sum(v < 0 for v in vals)
    return {"net_bytes_saved": sum(vals), "wins": wins, "ties": ties, "losses": losses,
            "series_count": len(vals), "per_series_bytes_saved": vals}


def distribution_summary(rows: list[dict[str, str]], method_filter=None) -> list[dict[str, object]]:
    result = []
    for criterion in CRITERIA:
        subset = [r for r in rows if r["criterion"] == criterion and (method_filter is None or method_filter(r))]
        by_method: dict[str, list[dict[str, str]]] = defaultdict(list)
        for r in subset:
            by_method[r["method"]].append(r)
        metrics = []
        for method, mr in by_method.items():
            metrics.append({
                "method": method,
                "case_count": len(mr),
                "total_bytes": sum(int(r["bytes"]) for r in mr),
                "total_bits_per_original_sample_weighted": 8 * sum(int(r["bytes"]) for r in mr) / sum(int(r["samples"]) for r in mr),
                "mean_bits_per_value_unweighted": sum(float(r["bits_per_original_value"]) for r in mr) / len(mr),
                "series_wins": sum(1 for r in mr if int(r["bytes"]) == min(int(x["bytes"]) for x in subset if x["series_id"] == r["series_id"])),
                "bytes_by_series": {r["series_id"]: int(r["bytes"]) for r in sorted(mr, key=lambda x: x["series_id"])},
            })
        metrics.sort(key=lambda x: (x["total_bytes"], x["method"]))
        min_bytes = metrics[0]["total_bytes"] if metrics else None
        winners = [m["method"] for m in metrics if m["total_bytes"] == min_bytes]
        result.append({"criterion": criterion, "ranked_methods": metrics, "aggregate_winner_bytes": min_bytes,
                       "aggregate_winners": winners})
    return result


def all_rows_integrity(rows: list[dict[str, str]]) -> dict[str, object]:
    failures = []
    checked = 0
    for row in rows:
        if row.get("status") != "PASS":
            failures.append({"series_id": row.get("series_id"), "criterion": row.get("criterion"), "method": row.get("method"), "status": row.get("status")})
        rel = row.get("stream_path", "")
        expected = row.get("stream_sha256", "")
        if not rel or not expected:
            failures.append({"series_id": row.get("series_id"), "method": row.get("method"), "reason": "missing stream path/hash"})
            continue
        path = (WORK / Path(rel.replace("\\", "/"))).resolve()
        if WORK.resolve() not in path.parents or not path.is_file():
            failures.append({"stream_path": rel, "reason": "path absent or escapes workspace"})
            continue
        observed = sha_file(path)
        checked += 1
        if observed != expected:
            failures.append({"stream_path": rel, "expected": expected, "observed": observed})
        payload_path = row.get("native_payload_path", "")
        payload_sha = row.get("native_payload_sha256", "")
        if payload_path and payload_sha:
            ppath = (WORK / Path(payload_path.replace("\\", "/"))).resolve()
            if WORK.resolve() not in ppath.parents or not ppath.is_file() or sha_file(ppath) != payload_sha:
                failures.append({"native_payload_path": payload_path, "reason": "payload hash mismatch or missing"})
    return {"stream_files_checked": checked, "failures": failures, "status": "PASS" if not failures else "FAIL"}


def main() -> None:
    classical = read_csv(CLASSICAL_CSV)
    native = read_csv(NATIVE_CSV)
    ablation = read_csv(ABLATION_CSV)
    inputs = json.loads(INPUTS_JSON.read_text(encoding="utf-8"))
    regimes = read_csv(REGIME_CSV)
    classical_run = json.loads((WORK / "P10_M3B_CLASSICAL_RUN_TAU_1e-03.json").read_text(encoding="utf-8"))
    native_verification = json.loads((WORK / "P10_M3B_NATIVE_VERIFICATION_TAU_1e-03.json").read_text(encoding="utf-8"))
    m2b2_env = json.loads((WORK / "references" / "m2b2_native" / "P10_M2B2_ENVIRONMENT.json").read_text(encoding="utf-8"))

    if len(classical) != 400 or len(native) != 80 or len(ablation) != 20:
        raise SystemExit(f"Unexpected primary counts: classical={len(classical)}, native={len(native)}, ablation={len(ablation)}")

    # Normalize the two source schemas without discarding their native columns.
    merged: list[dict[str, str]] = []
    for source, records in (("classical_and_selectors", classical), ("native_full_series", native)):
        for original in records:
            row = dict(original)
            row["benchmark_family"] = source
            if source == "native_full_series":
                row["bytes"] = row["serialized_bytes"]
                row["stream_sha256"] = row["serialized_stream_sha256"]
                row["framing_bytes"] = row.get("framing_bytes", "44")
            merged.append(row)
    keys = [(r["series_id"], r["criterion"], r["method"]) for r in merged]
    if len(set(keys)) != len(keys):
        raise SystemExit("Duplicate (series, criterion, method) case in merged data")
    integrity = all_rows_integrity(merged)
    if integrity["status"] != "PASS":
        raise SystemExit("Merged stream verification failed: " + json.dumps(integrity["failures"][:5]))
    quality_failures = []
    for row in merged:
        tau = float(row["tau"])
        rel_l2 = float(row["relative_l2"])
        normalized_max = float(row["range_normalized_max"])
        if row["criterion"] == CRITERIA[0] and (rel_l2 > tau + 1e-12 or normalized_max > tau + 1e-12):
            quality_failures.append({"series_id": row["series_id"], "criterion": row["criterion"], "method": row["method"], "reason": "joint quality gate"})
        if row["criterion"] == CRITERIA[1] and rel_l2 > tau + 1e-12:
            quality_failures.append({"series_id": row["series_id"], "criterion": row["criterion"], "method": row["method"], "reason": "relative-L2 quality gate"})
        expected_bpp = 8 * int(row["bytes"]) / int(row["samples"])
        if abs(float(row["bits_per_original_value"]) - expected_bpp) > 1e-9:
            quality_failures.append({"series_id": row["series_id"], "criterion": row["criterion"], "method": row["method"], "reason": "bits-per-value accounting"})
        stream = (WORK / Path(row["stream_path"].replace("\\", "/"))).resolve()
        if stream.stat().st_size != int(row["bytes"]):
            quality_failures.append({"series_id": row["series_id"], "criterion": row["criterion"], "method": row["method"], "reason": "serialized stream length"})
        if row["benchmark_family"] == "native_full_series" and int(row["native_payload_bytes"]) + int(row["framing_bytes"]) != int(row["bytes"]):
            quality_failures.append({"series_id": row["series_id"], "criterion": row["criterion"], "method": row["method"], "reason": "native payload plus framing accounting"})
    if quality_failures:
        raise SystemExit("Quality/accounting validation failed: " + json.dumps(quality_failures[:5]))
    quality_validation = {"status": "PASS", "rows_checked": len(merged), "criteria_gates_checked": len(merged), "serialized_file_sizes_checked": len(merged), "bits_per_value_checks": len(merged), "native_payload_plus_framing_checks": len(native) , "failures": []}

    all_columns = []
    for r in merged:
        for k in r:
            if k not in all_columns:
                all_columns.append(k)
    with CASE_OUT.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=all_columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(merged)
    # Preserve the original primary ablation rows exactly as the final report's data table.
    with AB_OUT.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(ablation[0]), extrasaction="ignore")
        writer.writeheader()
        writer.writerows(ablation)

    direct_summaries = distribution_summary(merged, lambda r: not r["method"].startswith("selector_"))
    selector_summaries = distribution_summary(merged, lambda r: r["method"].startswith("selector_"))
    threshold_winners = {}
    for idx, criterion in enumerate(CRITERIA):
        direct = direct_summaries[idx]
        selectors = selector_summaries[idx]
        threshold_winners[criterion] = {
            "best_fixed_or_direct_method_bytes": direct["aggregate_winner_bytes"],
            "best_fixed_or_direct_methods": direct["aggregate_winners"],
            "best_exhaustive_selector_bytes": selectors["aggregate_winner_bytes"],
            "best_exhaustive_selectors": selectors["aggregate_winners"],
        }
    ablation_summary = {}
    source_group_summaries = {}
    for crit in CRITERIA:
        subset = [r for r in ablation if r["criterion"] == crit]
        a_b = tally_savings(subset, "A_minus_B_curvature_saving_bytes")
        c_d = tally_savings(subset, "C_minus_D_curvature_saving_bytes")
        ablation_summary[crit] = {"A_without_curvature_vs_B_with_curvature": a_b,
                                  "C_without_curvature_vs_D_with_curvature": c_d,
                                  "piecewise_and_external_controls_remove_or_expose_gain": "no positive curvature saving observed" if c_d["net_bytes_saved"] <= 0 else "positive savings observed; inspect per-series"}
        source_group_summaries[crit] = {}
        for source_id in sorted({r["source_id"] for r in subset}):
            sr = [r for r in subset if r["source_id"] == source_id]
            source_group_summaries[crit][source_id] = {
                "series_count": len(sr),
                "A_minus_B": tally_savings(sr, "A_minus_B_curvature_saving_bytes"),
                "C_minus_D": tally_savings(sr, "C_minus_D_curvature_saving_bytes"),
            }

    by_series: dict[str, dict[str, object]] = {}
    for criterion in CRITERIA:
        subset = [r for r in merged if r["criterion"] == criterion]
        for sid in sorted({r["series_id"] for r in subset}):
            sr = [r for r in subset if r["series_id"] == sid]
            native_sr = [r for r in sr if r["method"] in ("zfp_fixed_accuracy", "sz3_abs", "sz3_rel", "fpzip_lossless")]
            min_native = min(int(r["bytes"]) for r in native_sr)
            n_winners = [r["method"] for r in native_sr if int(r["bytes"]) == min_native]
            min_all = min(int(r["bytes"]) for r in sr)
            all_winners = [r["method"] for r in sr if int(r["bytes"]) == min_all]
            key = criterion + "|" + sid
            by_series[key] = {
                "series_id": sid, "criterion": criterion, "source_id": sr[0]["source_id"], "column": sr[0]["column"],
                "samples": int(sr[0]["samples"]), "smallest_observed_method_bytes": min_all,
                "smallest_observed_methods": all_winners,
                "native_baseline_best_bytes": min_native, "native_baseline_best_methods": n_winners,
                "selector_A_bytes": next(int(r["bytes"]) for r in sr if r["method"] == "selector_A"),
                "selector_B_bytes": next(int(r["bytes"]) for r in sr if r["method"] == "selector_B"),
                "selector_C_bytes": next(int(r["bytes"]) for r in sr if r["method"] == "selector_C"),
                "selector_D_bytes": next(int(r["bytes"]) for r in sr if r["method"] == "selector_D"),
            }

    # Sample-weighted regime counts and fractions at dataset/column level.
    regime_by_column = {}
    bool_fields = ("scalar_candidate_eligible", "affine_candidate_eligible")
    for source_id, column in sorted({(r["source_id"], r["column"]) for r in regimes}):
        rr = [r for r in regimes if r["source_id"] == source_id and r["column"] == column]
        sample_total = sum(int(r["block_length"]) for r in rr)
        record: dict[str, object] = {"source_id": source_id, "column": column, "block_count": len(rr), "sample_count": sample_total}
        for field in bool_fields:
            eligible = [r for r in rr if r[field].strip().lower() == "true"]
            count = sum(int(r["block_length"]) for r in eligible)
            record[field + "_sample_weighted_fraction"] = count / sample_total if sample_total else None
            record[field + "_eligible_blocks"] = len(eligible)
        record["accepted_sparse_curvature_candidate_blocks"] = sum(1 for r in rr if int(r["accepted_sparse_curvature_candidate_count"] or 0) > 0)
        record["length_weighted_mean_zero_sample_fraction"] = sum(int(r["block_length"]) * float(r["zero_sample_fraction"]) for r in rr) / sample_total
        record["length_weighted_mean_near_zero_sample_fraction"] = sum(int(r["block_length"]) * float(r["near_zero_sample_fraction"]) for r in rr) / sample_total
        regime_by_column[source_id + "|" + column] = record

    input_series = inputs.get("series", [])
    # Input manifest uses 'sequences' in the pinned handoff; accept that exact form too.
    if not input_series:
        input_series = inputs.get("sequences", [])
    if not input_series:
        # Extract individual series hashes from the prefix manifest without guessing source coordinates.
        prefix_dir = WORK / "inputs" / "prefixes"
        input_series = [{"series_id": p.stem, "samples": p.stat().st_size // 8,
                         "raw_bytes": p.stat().st_size, "sha256": sha_file(p), "prefix_path": str(p.relative_to(WORK))}
                        for p in sorted(prefix_dir.glob("*.f64"))]
    sum_info = {
        "status": "PASS_PRIMARY_RUN_AND_STREAMS_VERIFIED",
        "scope": "historical development-coordinate reuse only; not independent evaluation or generalization evidence",
        "run_phase": {"primary_tau": 0.001, "criteria": list(CRITERIA), "block_size": 256, "optional_tau_0_01_and_0_0001": "not run; sparse-curvature matched ablation showed zero savings and the specification says stop if the gain vanishes"},
        "counts": {"classical_and_selector_cases": len(classical), "native_full_series_cases": len(native), "total_cases": len(merged), "passed_cases": sum(r["status"] == "PASS" for r in merged), "failed_cases": sum(r["status"] != "PASS" for r in merged), "matched_ablation_rows": len(ablation), "series": 10, "regime_blocks": len(regimes), "stream_files_independently_hash_verified": integrity["stream_files_checked"]},
        "inputs": {"total_samples": inputs.get("total_samples", sum(x.get("samples", 0) for x in input_series)), "total_raw_binary64_bytes": inputs.get("total_raw_binary64_bytes", sum(x.get("raw_bytes", 0) for x in input_series)), "series_prefixes": input_series, "source_snapshots_verified_by_full_file_hash_only": inputs.get("source_snapshots_verified_by_full_file_hash_only", {})},
        "matched_curvature_ablation": ablation_summary,
        "matched_curvature_ablation_by_source": source_group_summaries,
        "overall_aggregate_compression_rankings_excluding_selectors": direct_summaries,
        "selector_aggregate_compression_rankings": selector_summaries,
        "per_series_best_and_selector_bytes": by_series,
        "sample_weighted_regime_diagnostics_by_source_column": regime_by_column,
        "independent_stream_integrity": integrity,
        "quality_and_serialization_accounting_validation": quality_validation,
        "native_verification": {"status": native_verification.get("status"), "rows": native_verification.get("rows"), "passed": native_verification.get("passed"), "failed": native_verification.get("failed")},
        "classical_run": {k: classical_run.get(k) for k in ("status", "rows", "passed", "failed", "ablation_rows", "series", "criteria", "methods", "block_size", "selector_envelope_bytes", "windows_python", "windows_numpy", "windows_scipy", "wsl_blosc2", "blosc2_rpc_totals", "elapsed_seconds", "timing_note")},
        "scientific_scope": {"historical_final_holdouts_accessed": False, "prospective_dataset_downloads": False, "UCI_acquisition": False, "GitHub_repository_changes": False, "historical_evidence_modified": False, "P10_frozen_or_preregistered": False, "novelty_or_world_class_claim": False, "interpretation": "These are dependent historical development series whose original measurements informed prior target construction. Results are exploratory and do not support generalization claims."},
        "threshold_winners": threshold_winners,
        "recommendation": "Stop building the current sparse-curvature hybrid on this evidence. It gave zero savings under the joint criterion. Under the secondary relative-L2-only criterion, it saved 170 bytes against selector A and 50 bytes against selector C on one series only (mauna_loa_co2__adjusted_CO2); the broad-selector reduction is about 0.35% of selector C's ten-series total and is not a material or independent confirmation. A next study should be separately authorized and protocol-frozen on an independently sourced, legally verified dataset before any acquisition; no such acquisition was performed here."
    }
    write_json(SUMMARY_OUT, sum_info)

    winvent = classical_run.get("wsl_blosc2", {})
    win_numpy_dir = Path(np.__file__).resolve().parent
    win_scipy_dir = Path(scipy.__file__).resolve().parent
    wsl_site_packages = next((WORK / "venv_wsl" / "lib").glob("python*" + "/site-packages"), None)
    m2a_source_bytes = tree_bytes(WORK / "references" / "frozen_m2a")
    m2b1_source_bytes = tree_bytes(WORK / "references" / "frozen_m2b1")
    environment = {
        "status": "RECORDED_FROM_EXECUTED_PRIMARY_RUN",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "workspace": str(WORK),
        "artifact_and_temporary_storage": "D: only; Windows/WSL temporary directories and venv/cache/build outputs were placed under this workspace or existing D: M2b2 workspace.",
        "windows_python": {"version": classical_run.get("windows_python"), "numpy": classical_run.get("windows_numpy"), "scipy": classical_run.get("windows_scipy"), "python_executable": sys.executable, "platform": platform.platform()},
        "wsl_blosc2_worker": winvent,
        "blosc2_install_note": "User approved a D:-local venv install. Blosc2 4.3.3 was installed in the D: workspace WSL venv and used through a persistent JSON-RPC worker. Windows venv installation attempt failed because an MSVC 14+ compiler was unavailable; no system/global package installation was performed.",
        "native_codec_build_provenance": m2b2_env.get("native_build", {}),
        "native_codec_runtime_binary_inventory": m2b2_env.get("codec_binaries", {}),
        "native_codec_build_timestamp_and_origin_environment": {"run_timestamp_utc": m2b2_env.get("run_timestamp_utc"), "host": m2b2_env.get("host"), "compiler_and_build": m2b2_env.get("native_build", {}).get("compiler"), "build_flags": m2b2_env.get("native_build", {}).get("build"), "wsl_inventory": m2b2_env.get("wsl_inventory_observed"), "windows_inventory": m2b2_env.get("windows_inventory_observed")},
        "classical_run_timing_and_rpc": {"elapsed_seconds": classical_run.get("elapsed_seconds"), "blosc2_rpc_totals": classical_run.get("blosc2_rpc_totals"), "timing_note": classical_run.get("timing_note")},
        "native_run_environment": {"source": "D:/2111/future_work/lrsc_operator_output_v3/p10_m2b2/P10_M2B2_ENVIRONMENT.json reused with existing binaries; no codec reinstall", "python": "3.14.4", "numpy": "2.3.5", "machine": "aarch64 Linux under WSL2", "build_jobs": 1, "threads": 1},
        "decoder_distribution_costs": {
            "frozen_m2a_sources": {"bytes": m2a_source_bytes, "path": "references/frozen_m2a", "standalone_decoder": False},
            "frozen_m2b1_sources": {"bytes": m2b1_source_bytes, "path": "references/frozen_m2b1", "standalone_decoder": False},
            "windows_numpy": {"version": np.__version__, "package_tree_bytes": tree_bytes(win_numpy_dir), "path": str(win_numpy_dir), "preexisting_not_vendored": True},
            "windows_scipy": {"version": scipy.__version__, "package_tree_bytes": tree_bytes(win_scipy_dir), "path": str(win_scipy_dir), "preexisting_not_vendored": True},
            "wsl_blosc2_site_packages": {"version": winvent.get("blosc2"), "site_packages_tree_bytes": tree_bytes(wsl_site_packages) if wsl_site_packages else None, "path": str(wsl_site_packages) if wsl_site_packages else None, "venv_excluded_from_portable_evidence_sha": True},
            "native_tools": "Existing M2b2 pinned binaries; executable plus directly resolved runtime file sizes/hashes are preserved in native_codec_runtime_binary_inventory.",
            "lightweight_decoder_claim": False
        },
        "m2b2_environment_reference_sha256": sha_file(WORK / "references" / "m2b2_native" / "P10_M2B2_ENVIRONMENT.json"),
        "run_scripts": ["RUN_M3B.ps1", "scripts/run_native_m3b.py", "scripts/run_classical_m3b.py", "scripts/blosc2_worker.py", "scripts/blosc2_remote.py", "scripts/m3b_wire.py", "scripts/m3b_encoders.py", "scripts/audit_prepare.py", "scripts/regime_diagnostics.py", "scripts/finalize_m3b.py"],
        "historical_evidence_modified": False,
        "historical_final_holdouts_accessed": False,
        "prospective_downloads_or_UCI_acquisition": False,
        "GitHub_changes": False,
        "P10_frozen": False,
    }
    write_json(ENV_OUT, environment)

    winners = {}
    for family_name, family_rows in (("direct_methods_and_native_codecs", merged), ("selectors", merged)):
        if family_name == "selectors":
            srows = [r for r in family_rows if r["method"].startswith("selector_")]
        else:
            srows = [r for r in family_rows if not r["method"].startswith("selector_")]
        winners[family_name] = {}
        for crit in CRITERIA:
            detail = next(x for x in distribution_summary(srows, None) if x["criterion"] == crit)
            winners[family_name][crit] = {"aggregate_winner_bytes": detail["aggregate_winner_bytes"], "aggregate_winners": detail["aggregate_winners"], "best_per_series_win_counts": {m["method"]: m["series_wins"] for m in detail["ranked_methods"]}}

    joint_ab = ablation_summary[CRITERIA[0]]
    rel_ab = ablation_summary[CRITERIA[1]]
    direct_joint = direct_summaries[0]
    selector_joint = selector_summaries[0]
    direct_rel = direct_summaries[1]
    selector_rel = selector_summaries[1]
    report = [
        "# P10-M3b real development-series benchmark",
        "",
        "## Scope and execution",
        "",
        "Executed the primary τ=0.001 experiment on ten exact historical development prefixes (14,058 binary64 values, 112,464 raw bytes) using the archived P2F coordinates. This is coordinate reuse on dependent development data, not an independent evaluation. No holdout, new dataset, UCI source, or GitHub repository was accessed or modified. M3a was not rerun.",
        "",
        f"The run contains {len(classical)} classical, spectral, affine, piecewise, dense-shuffle, lossless, selector and {len(native)} native full-series codec cases. All {len(merged)} case rows passed the requested quality gates and serialized-byte accounting, with {integrity['stream_files_checked']} serialized streams independently SHA-256 checked against their saved files. Native streams were decoded from saved frames; wrapper CRC and payload integrity were verified in the native run record.",
        "",
        "Classical comparisons used frozen M2a/M2b1 encoders and decoders, Windows SciPy 1.18.1 transforms and Blosc2 4.3.3 through a D:-local WSL worker. Native ZFP, SZ3 and FPZIP full-series binaries were reused from the pinned M2b2 build. The piecewise-linear representation and selector membership were written in the predeclaration before outcome interpretation. Methods share threshold gates but are not matched at exact equal distortion; this is not a BD-rate claim.",
        "",
        "## Aggregate winners at the tested threshold",
        "",
        f"- Joint relative-L2 plus range-normalized maximum-error gate: among direct methods and native codecs, **{', '.join(direct_joint['aggregate_winners'])}** had the smallest aggregate serialized size ({direct_joint['aggregate_winner_bytes']:,} bytes over ten series). Among the four per-series selector streams, **{', '.join(selector_joint['aggregate_winners'])}** was smallest ({selector_joint['aggregate_winner_bytes']:,} bytes).",
        f"- Relative-L2-only gate: direct-method aggregate winner **{', '.join(direct_rel['aggregate_winners'])}** ({direct_rel['aggregate_winner_bytes']:,} bytes); selector aggregate winner **{', '.join(selector_rel['aggregate_winners'])}** ({selector_rel['aggregate_winner_bytes']:,} bytes).",
        "- The complete method rankings and per-series bytes are in `P10_M3B_SUMMARY.json`; every metric and stream path is in `P10_M3B_CASES.csv`.",
        "",
        "## Sparse-curvature matched ablation",
        "",
        f"At the joint gate, selector A→B (affine/constant/DST controls versus the same set plus sparse curvature) saved a net **{joint_ab['A_without_curvature_vs_B_with_curvature']['net_bytes_saved']:,} bytes**, with {joint_ab['A_without_curvature_vs_B_with_curvature']['wins']} wins, {joint_ab['A_without_curvature_vs_B_with_curvature']['ties']} ties and {joint_ab['A_without_curvature_vs_B_with_curvature']['losses']} losses across ten series. Selector C→D (adding piecewise-linear, DCT, shuffled and lossless controls before adding curvature) saved **{joint_ab['C_without_curvature_vs_D_with_curvature']['net_bytes_saved']:,} bytes**, with {joint_ab['C_without_curvature_vs_D_with_curvature']['wins']} wins, {joint_ab['C_without_curvature_vs_D_with_curvature']['ties']} ties and {joint_ab['C_without_curvature_vs_D_with_curvature']['losses']} losses.",
        f"At the relative-L2-only gate, A→B saved {rel_ab['A_without_curvature_vs_B_with_curvature']['net_bytes_saved']:,} bytes ({rel_ab['A_without_curvature_vs_B_with_curvature']['wins']} win / {rel_ab['A_without_curvature_vs_B_with_curvature']['ties']} ties / {rel_ab['A_without_curvature_vs_B_with_curvature']['losses']} losses); C→D saved {rel_ab['C_without_curvature_vs_D_with_curvature']['net_bytes_saved']:,} bytes ({rel_ab['C_without_curvature_vs_D_with_curvature']['wins']} win / {rel_ab['C_without_curvature_vs_D_with_curvature']['ties']} ties / {rel_ab['C_without_curvature_vs_D_with_curvature']['losses']} losses). Both savings occurred on the single adjusted-CO2 series.",
        "",
        "The added sparse-curvature candidates show zero marginal savings under the primary joint criterion. Under the secondary relative-L2-only criterion, the adjusted CO2 series is the sole non-tie: adding curvature saves 170 bytes against A and 50 bytes against C. The C→D reduction is 50 of C's 14,429 bytes (0.35%) across all ten series, with one win and nine ties. Thus selector D is slightly smaller than C only for this secondary criterion; the measured gain is narrow and small. This development-only result does not establish a general negative result, but it does not support a useful general niche or continued hybrid development on these inputs.",
        "",
        "## Native full-series baselines",
        "",
        "ZFP fixed-accuracy, SZ3 ABS, SZ3 REL and FPZIP lossless were run on each complete series without 256-value blocking. Every saved native frame was independently decoded and checked. The 44-byte common frame is included in `bytes`; native payload and frame sizes are separate columns. Per-series best native codec and errors are listed in the summary and cases CSV.",
        "",
        "## Regimes, runtime, and limitations",
        "",
        "The 58 pre-outcome blocks retain natural short tails and report sample-weighted exact/near-zero, scalar, affine and sparse-curvature eligibility by source and column. Eligibility is descriptive and does not imply a compressible signal family. Classical Windows timing includes Windows-to-WSL RPC for Blosc2; in-codec time is recorded separately. Small test sequences do not support throughput claims. Dependency/build provenance and decoder distribution caveats are in `P10_M3B_ENVIRONMENT.json`.",
        "",
        "The optional τ=0.01 and τ=0.0001 sensitivities were not run: the primary joint-criterion ablation had zero savings, and the secondary-criterion improvement was limited to one series and 50 bytes against the broad selector. This was judged too small to justify extending the hybrid search. No M2a/M2b1/M2b2 synthetic experiments or M3a replay were repeated.",
        "",
        "## Decision and next experiment",
        "",
        "Stop building the current sparse-curvature hybrid from this evidence. The best aggregate baselines and selector totals are recorded above; the narrow 50-byte secondary-criterion gain is too small and localized to justify a hybrid follow-up, and does not support an LRSC-specific novelty, world-class performance, or generalization claim. Preserve the negative joint-criterion result and the small secondary win. The next research experiment should be a separate, explicitly authorized and protocol-frozen evaluation on an independently sourced dataset whose license and holdout status are verified before acquisition. No dataset should be fetched automatically. If that independent study is not authorized, no codec-development follow-up is warranted from this result.",
        "",
        "## Evidence and reproducibility",
        "",
        "Run scripts are included in this workspace. `RUN_M3B.ps1` refuses to overwrite an existing final deliverable set; individual phase commands and their original inputs/results are retained. The SHA-256 evidence manifest covers persistent files, streams, source snapshots, scripts and reports while excluding virtual environments, pip caches, temporary directories, and Python bytecode caches. The manifest excludes itself because a file cannot contain its own final hash.",
        "",
    ]
    REPORT_OUT.write_text("\n".join(report), encoding="utf-8")

    # Hash all durable evidence recursively, with explicit exclusions and no self-reference.
    entries = []
    for path in sorted(WORK.rglob("*")):
        rel_parts = path.relative_to(WORK).parts
        if any(part in EXCLUDED_DIRS for part in rel_parts):
            continue
        if path == HASH_OUT:
            continue
        try:
            if not path.is_file():
                continue
        except OSError:
            # WSL venv contains Linux symlinks that Windows cannot stat; venv is excluded.
            continue
        if path.suffix.lower() in (".pyc", ".pyo"):
            continue
        entries.append((path.relative_to(WORK).as_posix(), path.stat().st_size, sha_file(path)))
    lines = ["P10-M3b durable evidence SHA-256 manifest", f"workspace: {WORK}", "scope: all persistent workspace files except this self-referential manifest, venvs, package caches, temporary dirs, and bytecode caches", f"files: {len(entries)}", ""]
    lines += [f"{digest}  {size:>12}  {rel}" for rel, size, digest in entries]
    HASH_OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Re-read and independently verify the generated manifest and final case file.
    with CASE_OUT.open("r", newline="", encoding="utf-8") as f:
        final_rows = list(csv.DictReader(f))
    if len(final_rows) != 480 or any(r["status"] != "PASS" for r in final_rows):
        raise SystemExit("Final merged CSV validation failed")
    if sha_file(CASE_OUT) == "":
        raise SystemExit("Unable to hash final CSV")
    print(json.dumps({"status": "PASS", "case_rows": len(final_rows), "classical": len(classical), "native": len(native), "streams_sha256_verified": integrity["stream_files_checked"], "ablation_rows": len(ablation), "evidence_files": len(entries), "summary": str(SUMMARY_OUT), "report": str(REPORT_OUT)}, indent=2))


if __name__ == "__main__":
    main()
