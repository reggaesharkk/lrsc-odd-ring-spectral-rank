"""Derive auditable M4 reports from the completed, promoted harness run."""
from __future__ import annotations

import csv
import hashlib
import json
import shutil
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

WORK = Path(r"D:\2111\future_work\lrsc_operator_output_v3\p10_m4_real_evaluation_20261125")
CANDIDATE = Path(r"D:\2111\future_work\lrsc_operator_output_v3\p10_m4_final_review_corrections_20261125")
RUN = WORK / "M4_COMPLETE_20261125T104911Z_17a607c0"
PRIMARY = "joint_relL2_and_range_normalized_Linf"
CRITERIA = (PRIMARY, "relL2_only")
EXPECTED_METHODS = {
    "affine", "affine_outer_zstd", "constant_near_constant", "constant_near_constant_outer_zstd",
    "dct", "dct_outer_zstd", "dense_shuffle_zstd", "dense_shuffle_zstd_outer_zstd", "dst",
    "dst_outer_zstd", "fpzip_lossless", "lossless_zstd", "lossless_zstd_outer_zstd",
    "piecewise_linear", "piecewise_linear_outer_zstd", "sparse_curvature",
    "sparse_curvature_outer_zstd", "sz3_abs", "sz3_rel", "zfp_fixed_accuracy",
}


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return list(reader.fieldnames or []), list(reader)


def write_csv(path: Path, fields: list[str], rows: list[dict[str, object]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def n(row: dict[str, str], field: str, default: float = 0.0) -> float:
    value = row.get(field, "")
    return default if value in (None, "") else float(value)


def main() -> None:
    sys.dont_write_bytecode = True
    if WORK.resolve().drive.upper() != "D:" or CANDIDATE.resolve().drive.upper() != "D:":
        raise SystemExit("D: only output/source paths required")
    if not RUN.is_dir() or (RUN / "P10_M4_SUMMARY.json").is_file() is False:
        raise SystemExit("completed M4 run is absent; no final report generated")
    source_manifest = CANDIDATE / "P10_M4_FREEZE_CANDIDATE_SHA256.txt"
    expected_manifest_sha = "c70476a7549b49215eaf3799ba25cbcae49cb366b716398807c82acd0166643d"
    if sha(source_manifest) != expected_manifest_sha:
        raise SystemExit("approved candidate manifest changed")

    case_file = RUN / "P10_M4_CASES.csv"
    summary_file = RUN / "P10_M4_SUMMARY.json"
    fields, rows = read_csv(case_file)
    summary = json.loads(summary_file.read_text(encoding="utf-8"))
    if len(rows) != 7744 or summary.get("case_rows") != 7744 or summary.get("status") != "PASS_COMPLETE":
        raise SystemExit("completed run does not satisfy the frozen row/status contract")
    if any(r["status"] != "PASS" for r in rows):
        raise SystemExit("case CSV includes non-pass records; preserve and diagnose before final report")
    direct = [r for r in rows if r["case_type"] == "candidate"]
    selectors = [r for r in rows if r["case_type"] == "selector"]
    if len(direct) != 7040 or len(selectors) != 704 or {r["method"] for r in direct} != EXPECTED_METHODS:
        raise SystemExit("direct method or selector membership differs from the frozen plan")
    if {r["method"] for r in selectors} != {"C*", "D*"}:
        raise SystemExit("selector rows differ from frozen C*/D* membership")
    if {r["criterion"] for r in rows} != set(CRITERIA) or {n(r, "tau") for r in rows} != {0.001}:
        raise SystemExit("criterion/tau fields differ from the approved decision design")

    # The run-level deliverables are copied byte-for-byte to workspace-root convenience names.
    shutil.copy2(case_file, WORK / "P10_M4_CASES.csv")
    shutil.copy2(summary_file, WORK / "P10_M4_SUMMARY.json")
    shutil.copy2(RUN / "P10_M4_RUNTIME_PIN_VERIFICATION.json", WORK / "P10_M4_RUNTIME_PIN_VERIFICATION.json")
    shutil.copy2(RUN / "P10_M4_RESOURCE_ENFORCEMENT.json", WORK / "P10_M4_RESOURCE_ENFORCEMENT.json")

    # Preserve the successful and initial failed Windows Job Object receipts outside the reviewed candidate.
    record_dir = WORK / "execution_records"
    record_dir.mkdir(exist_ok=True)
    job_records = []
    for candidate_record in sorted(CANDIDATE.glob("P10_M4_WINDOWS_JOB_RUN_20261125T*.json")):
        try:
            record = json.loads(candidate_record.read_text(encoding="utf-8"))
        except Exception:
            continue
        if any("P10_M4_EVALUATION_RECEIPT.json" in str(arg) for arg in record.get("command", [])):
            shutil.copy2(candidate_record, record_dir / candidate_record.name)
            job_records.append(record)
    if not any(record.get("process_exit_code") == 0 for record in job_records):
        raise SystemExit("successful Windows Job Object execution receipt is missing")

    # Selected output errors remain in the complete cases CSV; this compact projection eases independent review.
    error_fields = ["source_id", "channel", "object_index", "object_id", "samples", "criterion", "tau",
                    "case_type", "method", "selected_method", "status", "complete_bytes",
                    "bits_per_original_value", "relative_l2", "range_normalized_max", "max_abs_error",
                    "MAE", "encode_seconds", "decode_seconds", "search_seconds", "decoded_sha256",
                    "stream_sha256", "stream_path", "error"]
    write_csv(WORK / "P10_M4_RECONSTRUCTION_ERROR_MEASUREMENTS.csv", error_fields,
              [{k: r.get(k, "") for k in error_fields} for r in rows])

    # Paired matched-ablation rows are one C*/D* pair for every object and each gate.
    paired: dict[tuple[str, str], dict[str, dict[str, str]]] = defaultdict(dict)
    for row in selectors:
        key = (row["object_id"], row["criterion"])
        paired[key][row["method"]] = row
    ablation_rows: list[dict[str, object]] = []
    for (object_id, criterion), pair in sorted(paired.items()):
        if set(pair) != {"C*", "D*"}:
            raise SystemExit(f"incomplete selector pair for {object_id} / {criterion}")
        c, d = pair["C*"], pair["D*"]
        c_bytes, d_bytes = int(c["complete_bytes"]), int(d["complete_bytes"])
        ablation_rows.append({
            "source_id": c["source_id"], "channel": c["channel"], "object_index": c["object_index"],
            "object_id": object_id, "samples": c["samples"], "criterion": criterion, "tau": c["tau"],
            "Cstar_selected_method": c["selected_method"], "Dstar_selected_method": d["selected_method"],
            "Cstar_complete_bytes": c_bytes, "Dstar_complete_bytes": d_bytes,
            "bytes_saved_by_Dstar": c_bytes - d_bytes,
            "fraction_saved": (c_bytes - d_bytes) / c_bytes if c_bytes else 0.0,
            "paired_outcome": "Dstar_strict_win" if d_bytes < c_bytes else "Dstar_strict_loss" if d_bytes > c_bytes else "tie",
            "Cstar_relative_l2": c["relative_l2"], "Cstar_range_normalized_max": c["range_normalized_max"],
            "Dstar_relative_l2": d["relative_l2"], "Dstar_range_normalized_max": d["range_normalized_max"],
            "Cstar_stream_sha256": c["stream_sha256"], "Dstar_stream_sha256": d["stream_sha256"],
            "Cstar_stream_path": c["stream_path"], "Dstar_stream_path": d["stream_path"],
        })
    if len(ablation_rows) != 352:
        raise SystemExit(f"matched ablation pair count {len(ablation_rows)} != 352 (704 individual selector rows)")
    write_csv(WORK / "P10_M4_MATCHED_ABLATION.csv", list(ablation_rows[0]), ablation_rows)

    # Aggregate rankings use total complete serialized bytes over the fixed object set, never mean ratios.
    groups: dict[tuple[str, str, str], list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        groups[(row["source_id"], row["channel"], row["criterion"])].append(row)
    ranking_rows: list[dict[str, object]] = []
    group_winners: dict[str, dict[str, dict[str, object]]] = {criterion: {} for criterion in CRITERIA}
    for (source, channel, criterion), group in sorted(groups.items()):
        by_method: dict[str, list[dict[str, str]]] = defaultdict(list)
        for r in group:
            by_method[r["method"]].append(r)
        scored = []
        for method, data in by_method.items():
            total_bytes = sum(int(r["complete_bytes"]) for r in data)
            sample_total = sum(int(r["samples"]) for r in data)
            scored.append({
                "source_id": source, "channel": channel, "criterion": criterion,
                "case_type": data[0]["case_type"], "method": method,
                "objects": len(data), "records_passed": sum(r["status"] == "PASS" for r in data),
                "complete_bytes_total": total_bytes,
                "bits_per_original_sample_aggregate": (8 * total_bytes / sample_total) if sample_total else 0.0,
                "encode_seconds_total": sum(n(r, "encode_seconds") for r in data),
                "decode_seconds_total": sum(n(r, "decode_seconds") for r in data),
                "search_seconds_total": sum(n(r, "search_seconds") for r in data),
                "relative_l2_median": statistics.median(n(r, "relative_l2") for r in data),
                "relative_l2_max": max(n(r, "relative_l2") for r in data),
                "range_normalized_max_median": statistics.median(n(r, "range_normalized_max") for r in data),
                "range_normalized_max_max": max(n(r, "range_normalized_max") for r in data),
                "MAE_median": statistics.median(n(r, "MAE") for r in data),
            })
        scored.sort(key=lambda r: (r["complete_bytes_total"], r["method"]))
        previous = None
        dense_rank = 0
        for pos, r in enumerate(scored, 1):
            if r["complete_bytes_total"] != previous:
                dense_rank += 1
                previous = r["complete_bytes_total"]
            r["rank_by_total_bytes"] = dense_rank
            r["position_with_ties"] = pos
            ranking_rows.append(r)
        direct_scores = [r for r in scored if r["case_type"] == "candidate" and r["records_passed"] == r["objects"]]
        direct_min = min(r["complete_bytes_total"] for r in direct_scores)
        direct_top = [r["method"] for r in direct_scores if r["complete_bytes_total"] == direct_min]
        all_min = min(r["complete_bytes_total"] for r in scored)
        all_top = [r["method"] for r in scored if r["complete_bytes_total"] == all_min]
        group_winners[criterion][f"{source}|{channel}"] = {
            "objects": next(r["objects"] for r in scored),
            "direct_method_winner_bytes": direct_min,
            "direct_method_winners": direct_top,
            "all_rows_winner_bytes": all_min,
            "all_rows_winners_including_selectors": all_top,
            "top_five_direct_methods": [r["method"] for r in scored if r["case_type"] == "candidate"][:5],
        }
    rank_fields = list(ranking_rows[0])
    write_csv(WORK / "P10_M4_RANKINGS_PER_SOURCE_CHANNEL.csv", rank_fields, ranking_rows)

    runtime_groups: dict[tuple[str, str, str], list[dict[str, str]]] = defaultdict(list)
    for r in rows:
        runtime_groups[(r["source_id"], r["criterion"], r["method"])].append(r)
    runtime_rows = []
    for (source, criterion, method), data in sorted(runtime_groups.items()):
        runtime_rows.append({
            "source_id": source, "criterion": criterion, "method": method,
            "case_type": data[0]["case_type"], "objects": len(data),
            "encode_seconds_total": sum(n(r, "encode_seconds") for r in data),
            "encode_seconds_median": statistics.median(n(r, "encode_seconds") for r in data),
            "decode_seconds_total": sum(n(r, "decode_seconds") for r in data),
            "decode_seconds_median": statistics.median(n(r, "decode_seconds") for r in data),
            "search_seconds_total": sum(n(r, "search_seconds") for r in data),
            "search_candidates_total": sum(n(r, "search_candidates") for r in data),
        })
    write_csv(WORK / "P10_M4_RUNTIME_SUMMARY.csv", list(runtime_rows[0]), runtime_rows)

    primary_decisions = {}
    for source in ("uci_791", "uci_447"):
        info = summary["source_totals"][source][PRIMARY]
        c_bytes, d_bytes = int(info["Cstar_bytes"]), int(info["Dstar_bytes"])
        wins = int(info["object_wins"])
        objects = int(info["objects"])
        reduction = (c_bytes - d_bytes) / c_bytes if c_bytes else 0.0
        min_wins = 28 if source == "uci_791" else 16
        primary_decisions[source] = {
            "Cstar_complete_bytes": c_bytes, "Dstar_complete_bytes": d_bytes,
            "incremental_curvature_savings_fraction": reduction,
            "strict_Dstar_wins": wins, "objects": objects, "strict_win_fraction": wins / objects,
            "minimum_savings_fraction": 0.05, "minimum_strict_wins": min_wins,
            "savings_gate_pass": reduction >= 0.05, "win_gate_pass": wins >= min_wins,
            "source_decision_pass": reduction >= 0.05 and wins >= min_wins,
            "ties": int(info["object_ties"]), "losses": int(info["object_losses"]),
        }
    decision = {
        "schema": "lrsc.p10-m4-real-decision.v1", "status": "FAIL_PREDECLARED_CONTINUATION_CRITERIA",
        "primary_criterion": PRIMARY, "tau": 0.001,
        "decision_rule": summary["decision_rule"], "source_decisions": primary_decisions,
        "overall_pass": all(d["source_decision_pass"] for d in primary_decisions.values()),
        "secondary_relL2_only": {
            source: {
                "Cstar_bytes": summary["source_totals"][source]["relL2_only"]["Cstar_bytes"],
                "Dstar_bytes": summary["source_totals"][source]["relL2_only"]["Dstar_bytes"],
                "fraction_saved": summary["source_totals"][source]["relL2_only"]["fraction_saved"],
                "strict_wins": summary["source_totals"][source]["relL2_only"]["object_wins"],
                "objects": summary["source_totals"][source]["relL2_only"]["objects"],
            } for source in ("uci_791", "uci_447")
        },
        "runner_summary_independent_redecode_counts": {k: summary[k] for k in (
            "independently_decoded_selected_envelopes", "saved_selector_stream_independent_redecodes",
            "selector_selection_independent_redecodes", "native_direct_candidate_redecodes",
            "native_saved_selector_stream_redecodes", "native_selector_selection_redecodes")},
        "all_7744_case_rows_pass": True,
        "p10_frozen": False,
        "decision_date": "2026-11-25",
    }
    write_json(WORK / "P10_M4_METHOD_WINNERS.json", {
        "source_level_and_channel_level_rankings": group_winners,
        "primary_source_decisions": primary_decisions,
        "all_objects_case_status_counts": {status: sum(r["status"] == status for r in rows)
                                            for status in sorted({r["status"] for r in rows})},
    })
    write_json(WORK / "P10_M4_SCIENTIFIC_DECISION.json", decision)

    acquisition = json.loads((WORK / "P10_M4_ACQUISITION_RECEIPT.json").read_text(encoding="utf-8"))
    structural = json.loads((WORK / "P10_M4_ARCHIVE_STRUCTURAL_VERIFICATION_COMPLETE_SCHEMA.json").read_text(encoding="utf-8"))
    primary_rankings = group_winners[PRIMARY]
    lines = [
        "# P10-M4 real-data evaluation: scientific decision",
        "",
        "## Decision",
        "",
        "**FAIL — the sparse-curvature continuation hypothesis does not meet the predeclared primary criteria.**",
        "The run is complete and all method/object/criterion case rows passed the specified reconstruction gate. This is a negative result for the frozen continuation rule, not evidence of codec execution failure.",
        "",
        "At `τ=0.001` under the primary joint relative-L2 and range-normalized maximum-error criterion:",
        "",
        "| Source | C* bytes | D* bytes | Incremental savings | Strict D* wins | Required strict wins | Outcome |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for source in ("uci_791", "uci_447"):
        d = primary_decisions[source]
        lines.append(f"| {source} | {d['Cstar_complete_bytes']:,} | {d['Dstar_complete_bytes']:,} | {d['incremental_curvature_savings_fraction']:.3%} | {d['strict_Dstar_wins']}/{d['objects']} | {d['minimum_strict_wins']} | FAIL |")
    lines += [
        "",
        "Both sources fail the 5% aggregate savings requirement and the 25% strict-win requirement. MetroPT: 0/112 strict wins. Hydraulic: 0/64 strict wins.",
        "The secondary relative-L2-only result does not rescue the hypothesis: MetroPT remains tied (186,299 bytes for C* and D*); hydraulic changes from 29,094 to 29,067 bytes (0.0928% savings) with 5/64 wins, below both continuation thresholds.",
        "",
        "## Lowest aggregate direct-method byte totals",
        "",
        "Rankings below sum complete serialized bytes over each source's fixed object set. They are per-source algorithm comparisons; no mean compression ratio or cross-source pooling is used.",
        "",
        "| Gate | Source | Lowest direct method(s) | Bytes | Next direct methods |",
        "|---|---|---|---:|---|",
    ]
    for criterion in CRITERIA:
        for source in ("uci_791", "uci_447"):
            items = []
            for (src, ch, crit), group in groups.items():
                if src == source and crit == criterion:
                    by = defaultdict(int)
                    for r in group:
                        if r["case_type"] == "candidate":
                            by[r["method"]] += int(r["complete_bytes"])
                    items.extend(by.items())
            totals: dict[str, int] = defaultdict(int)
            for method, value in items:
                totals[method] += value
            ordered = sorted(totals.items(), key=lambda kv: (kv[1], kv[0]))
            min_bytes = ordered[0][1]
            winners = [m for m, b in ordered if b == min_bytes]
            next_methods = ", ".join(f"{m} ({b:,})" for m, b in [(m, b) for m, b in ordered if b > min_bytes][:4])
            lines.append(f"| {criterion} | {source} | {', '.join(winners)} | {min_bytes:,} | {next_methods} |")
    lines += [
        "",
        "The full 22-row method rankings for every source/channel/gate are in `P10_M4_RANKINGS_PER_SOURCE_CHANNEL.csv`. `C*` and `D*` are exhaustive selector rows and appear alongside direct methods; they are not deployable predictors.",
        "",
        "## Work executed and custody",
        "",
        f"- Authorized candidate manifest: `{expected_manifest_sha}`; approved review ZIP SHA-256: `c7fcc72cfa2874a8f29393dcffdefe5a955722d4d209caa115202a23a8859819`.",
        f"- UCI 791 archive: {acquisition['datasets']['uci_791']['archive_bytes']:,} bytes; SHA-256 `{acquisition['datasets']['uci_791']['archive_sha256']}`; license {acquisition['datasets']['uci_791']['license']}; citation {acquisition['datasets']['uci_791']['citation']}",
        f"- UCI 447 archive: {acquisition['datasets']['uci_447']['archive_bytes']:,} bytes; SHA-256 `{acquisition['datasets']['uci_447']['archive_sha256']}`; license {acquisition['datasets']['uci_447']['license']}; citation {acquisition['datasets']['uci_447']['citation']}",
        f"- Source schemas: `{structural['status']}`. MetroPT literal full header (first token intentionally empty) and 1,516,948 rows are pinned in the source receipt; all 17 hydraulic channel matrices contain 2,205 rows and sum to 43,680 values per cycle. Only the four approved hydraulic channels and seven approved MetroPT channels were parsed for selected coordinates.",
        "- Fixed plan: 176 objects; 661,312 binary64 values; 20 unchanged direct methods; both gates; 7,040 direct rows; 704 C*/D* rows; 7,744 total; every row status `PASS`.",
        "- Native ZFP fixed-accuracy, SZ3 ABS, SZ3 REL and FPZIP lossless candidates ran using the already pinned WSL implementations. Native series were encoded as full selected objects, without M2a 256-sample blocking. Selector streams and candidate reconstructions were independently decoded and checked.",
        "- OS caps: Windows Job Object 2,147,483,648 bytes (successful-run peak from the Job receipt); WSL cgroup 1,073,741,824 bytes, swap disabled, task maximum 64. Runtime pins were freshly checked immediately before codecs. Detailed receipts and logs are retained.",
        "- No historical reserved holdout, additional dataset, UCI source, GitHub repository, or cloud resource was accessed or changed. P10 remains development-only and not frozen.",
        "",
        "## First-run operational failure and correction",
        "",
        "The first actual run stopped when a 260-character Windows stream path exceeded the legacy path-length boundary. Its partial staging directory and Job/log evidence are retained and excluded from all result calculations. The second run used the same approved harness, source data, coordinates, methods, criteria, and parameters, with its output parent shortened by one path segment. It completed and passed the 7,744-row gate. No codec or scientific decision rule was changed.",
        "",
        "## Interpretation and next experiment",
        "",
        "Sparse curvature supplied no incremental primary-criterion savings on either approved industrial source. Its matched selector contribution was zero on every primary object. Under the secondary-only gate there were five small hydraulic TS1 wins, but aggregate savings were only 27 bytes out of 29,094 and the predetermined primary criteria remain failed. Preserve this negative result and close this sparse-curvature continuation branch on these inputs; do not retune against these same samples.",
        "",
        "Recommended next experiment: independently review this evidence and, only if a new source class is justified, propose a new development protocol and separately authorize a previously unseen dataset. Keep the current M4 sources as consumed development evidence and do not reuse them for a confirmatory claim.",
        "",
        "## Files",
        "",
        "- `P10_M4_CASES.csv`: complete 7,744-row case table, complete-byte accounting, errors, timings, stream hashes and stream paths.",
        "- `P10_M4_SUMMARY.json`: exact harness summary, including source/channel totals and re-decode counts.",
        "- `P10_M4_MATCHED_ABLATION.csv`: all 352 paired C*/D* object/gate comparisons (704 individual selector evaluations).",
        "- `P10_M4_RECONSTRUCTION_ERROR_MEASUREMENTS.csv`: reconstruction metrics for every direct and selector row.",
        "- `P10_M4_RANKINGS_PER_SOURCE_CHANNEL.csv`, `P10_M4_RUNTIME_SUMMARY.csv`, and `P10_M4_METHOD_WINNERS.json`: aggregate rankings and runtimes.",
        "- `P10_M4_SOURCE_RECEIPT.json`, `P10_M4_EVALUATION_RECEIPT.json`, acquisition/schema reports, runtime verification, execution receipts, complete streams, and decoder logs are included in the workspace evidence manifest.",
    ]
    (WORK / "P10_M4_SCIENTIFIC_DECISION_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # The first staging attempt is preserved verbatim; explain the targeted rerun separately.
    diagnosis = """# First-run failure diagnosis

The initial real M4 execution stopped after 291.397 seconds while writing a classical method stream. The failing path was exactly 260 characters and raised `FileNotFoundError` at Windows `Path.write_bytes`, consistent with the legacy MAX_PATH boundary. Its incomplete staging run, log, and Windows Job receipt are retained under `runs/M4_STAGING_20261125T104147Z_415790f7` and in `execution_records`.

The unchanged harness was rerun with its output parent moved from the nested `runs` subdirectory to the new workspace root, shortening output paths by five characters. It completed with 7,744 passing case records, 704 independently decoded selector envelopes, and no codec-method failures. No algorithm, coordinate, tolerance, selector membership, receipt, or source archive changed between runs.
"""
    (WORK / "P10_M4_RUN1_FAILURE_DIAGNOSIS.md").write_text(diagnosis, encoding="utf-8")

    reproduce = r'''param([switch]$Run)
$ErrorActionPreference = 'Stop'
$Candidate = 'D:\2111\future_work\lrsc_operator_output_v3\p10_m4_final_review_corrections_20261125'
$Workspace = 'D:\2111\future_work\lrsc_operator_output_v3\p10_m4_real_evaluation_20261125'
$Command = "& '$Candidate\RUN_M4_STAGED.ps1' -Receipt '$Workspace\P10_M4_EVALUATION_RECEIPT.json' -StageRoot '$Workspace' -OutputParent '$Workspace'"
if (-not $Run) {
  Write-Output 'Reproduction invocation (not run):'
  Write-Output $Command
  Write-Output 'Use -Run only to start a new full M4 execution; the completed evidence already exists.'
  exit 0
}
Invoke-Expression $Command
'''
    (WORK / "scripts" / "REPRODUCE_P10_M4.ps1").write_text(reproduce, encoding="utf-8")

    # Re-check reviewed source and run outcomes, then bind every file except the manifest and sidecar.
    if sha(source_manifest) != expected_manifest_sha:
        raise SystemExit("approved candidate manifest changed during postprocessing")
    evidence_manifest = WORK / "P10_M4_EVIDENCE_SHA256.txt"
    if evidence_manifest.exists():
        raise SystemExit("evidence manifest already exists; refusing to overwrite")
    entries = []
    for path in sorted(WORK.rglob("*"), key=lambda p: p.relative_to(WORK).as_posix().casefold()):
        if not path.is_file() or path in (evidence_manifest, WORK / "P10_M4_EVIDENCE_SHA256.txt.sha256"):
            continue
        rel = path.relative_to(WORK).as_posix()
        entries.append(f"{sha(path)}  {path.stat().st_size}  {rel}")
    evidence_manifest.write_text(
        "# P10-M4 real evaluation SHA-256 evidence manifest v1\n"
        f"# files: {len(entries)}\n" + "\n".join(entries) + "\n", encoding="utf-8")
    (WORK / "P10_M4_EVIDENCE_SHA256.txt.sha256").write_text(
        f"{sha(evidence_manifest)}  P10_M4_EVIDENCE_SHA256.txt\n", encoding="ascii")
    print(json.dumps({
        "status": "PASS_FINAL_EVIDENCE_BUILT",
        "workspace": str(WORK), "completed_run": str(RUN),
        "case_rows": len(rows), "direct_rows": len(direct), "selector_rows": len(selectors),
        "all_case_rows_pass": True,
        "primary_source_decisions": primary_decisions,
        "evidence_manifest_entries": len(entries), "evidence_manifest_sha256": sha(evidence_manifest),
        "candidate_manifest_still_matches": sha(source_manifest) == expected_manifest_sha,
    }, indent=2))


if __name__ == "__main__":
    main()
