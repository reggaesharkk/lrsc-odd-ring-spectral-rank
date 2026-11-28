"""Build the separately authorized P10-M4 receipts after schema-only checks."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

WORK = Path(r"D:\2111\future_work\lrsc_operator_output_v3\p10_m4_real_evaluation_20261125")
CANDIDATE = Path(r"D:\2111\future_work\lrsc_operator_output_v3\p10_m4_final_review_corrections_20261125")
EXPECTED_MANIFEST = "c70476a7549b49215eaf3799ba25cbcae49cb366b716398807c82acd0166643d"
EXPECTED_ZIP = "c7fcc72cfa2874a8f29393dcffdefe5a955722d4d209caa115202a23a8859819"
ENDPOINTS = {
    "uci_791": "https://archive.ics.uci.edu/static/public/791/metropt+3+dataset.zip",
    "uci_447": "https://archive.ics.uci.edu/static/public/447/condition+monitoring+of+hydraulic+systems.zip",
}


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def dump(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> None:
    for path in (WORK, CANDIDATE):
        if path.resolve().drive.upper() != "D:":
            raise SystemExit(f"D: only required: {path}")
    manifest = CANDIDATE / "P10_M4_FREEZE_CANDIDATE_SHA256.txt"
    if sha(manifest) != EXPECTED_MANIFEST:
        raise SystemExit("candidate manifest SHA-256 differs from the user's approved identity")
    archive_zip = CANDIDATE.parent / (CANDIDATE.name + ".zip")
    if sha(archive_zip) != EXPECTED_ZIP:
        raise SystemExit("review ZIP SHA-256 differs from the user's approved identity")

    # Load only the frozen harness's receipt digest verifier, which checks each pinned candidate file.
    harness_path = CANDIDATE / "scripts" / "m4_harness.py"
    spec = importlib.util.spec_from_file_location("m4_receipt_harness", harness_path)
    if spec is None or spec.loader is None:
        raise SystemExit("could not load pinned M4 harness")
    harness = importlib.util.module_from_spec(spec)
    import sys
    sys.modules[spec.name] = harness
    spec.loader.exec_module(harness)
    actual_manifest = harness.freeze_manifest_digest()
    if actual_manifest != EXPECTED_MANIFEST:
        raise SystemExit("pinned candidate source inventory failed manifest verification")

    acquisition = json.loads((WORK / "P10_M4_ACQUISITION_RECEIPT.json").read_text(encoding="utf-8"))
    structural_path = WORK / "P10_M4_ARCHIVE_STRUCTURAL_VERIFICATION_COMPLETE_SCHEMA.json"
    structural = json.loads(structural_path.read_text(encoding="utf-8"))
    if acquisition.get("status") != "ACQUIRED_PENDING_STRUCTURAL_VERIFICATION":
        raise SystemExit("unexpected acquisition receipt state")
    if structural.get("status") != "PASS_SOURCE_STRUCTURE_MATCHES_REVIEWED_PARSER_CONTRACT":
        raise SystemExit("source schema verification did not pass; evaluation is forbidden")

    datasets: dict[str, object] = {}
    approved_members: dict[str, dict[str, dict[str, object]]] = {}
    for source_id in ("uci_791", "uci_447"):
        a = acquisition["datasets"][source_id]
        s = structural["datasets"][source_id]
        if a["initial_url"] != ENDPOINTS[source_id] or a["final_url"] != ENDPOINTS[source_id]:
            raise SystemExit(f"{source_id} endpoint mismatch")
        if a["archive_sha256"] != s["archive_sha256"] or a["archive_bytes"] != s["archive_bytes"]:
            raise SystemExit(f"{source_id} archive identity mismatch")
        archive_path = WORK / Path(*a["archive_path"].split("/"))
        if archive_path.stat().st_size != a["archive_bytes"] or sha(archive_path) != a["archive_sha256"]:
            raise SystemExit(f"{source_id} archive hash/size no longer matches acquisition record")
        member_records = s["member_records"]
        approved = {name: {"bytes": rec["bytes"], "sha256": rec["sha256"]}
                    for name, rec in sorted(member_records.items())}
        approved_members[source_id] = approved
        datasets[source_id] = {
            "source_id": source_id,
            "identity": a["identity"],
            "download_url": ENDPOINTS[source_id],
            "final_url": a["final_url"],
            "redirect_chain": a["redirect_chain"],
            "http_status": a["http_status"],
            "request_started_utc": a["request_started_utc"],
            "download_finished_utc": a["download_finished_utc"],
            "archive_path": a["archive_path"],
            "archive_bytes": a["archive_bytes"],
            "archive_sha256": a["archive_sha256"],
            "license": a["license"],
            "citation": a["citation"],
            "member_allowlist": approved,
            "member_records": member_records,
            "member_count": s["file_member_count"],
            "files_by_channel": s["files_by_channel"],
            "verified_archive_schema": s.get("structural_schema"),
        }

    # Keep the source receipt immutable once hashed into the evaluation authorization.
    source_receipt = {
        "schema": "lrsc.p10-m4.source-custody-receipt.v1",
        "status": "PASS_ACQUIRED_ARCHIVES_AND_SCHEMA_VERIFIED",
        "authorization_manifest_sha256": EXPECTED_MANIFEST,
        "authorization_review_zip_sha256": EXPECTED_ZIP,
        "user_authorization_reference": "P10_M4_USER_AUTHORIZATION_RECORD.md",
        "source_independence_attestation_reference": str(CANDIDATE / "P10_M4_SOURCE_INDEPENDENCE_ATTESTATION.md"),
        "acquisition_receipt_sha256": sha(WORK / "P10_M4_ACQUISITION_RECEIPT.json"),
        "structural_verification_sha256": sha(structural_path),
        "structural_scope": structural["scope"],
        "datasets": datasets,
        "measurement_values_used_during_acquisition_or_schema_verification": False,
    }
    source_path = WORK / "P10_M4_SOURCE_RECEIPT.json"
    dump(source_path, source_receipt)

    metro_header = structural["datasets"]["uci_791"]["structural_schema"]["header_exact"]
    freeze_receipt = {
        "schema": "lrsc.p10-m4.separate-user-evaluation-authorization.v1",
        "status": "APPROVED_FOR_ACQUISITION_AND_EVALUATION",
        "reviewed_candidate_manifest_sha256": EXPECTED_MANIFEST,
        "review_zip_sha256": EXPECTED_ZIP,
        "separate_user_authorization": True,
        "user_authorization_reference": "P10_M4_USER_AUTHORIZATION_RECORD.md",
        "independence_attestation_reference": str(CANDIDATE / "P10_M4_SOURCE_INDEPENDENCE_ATTESTATION.md"),
        "approved_source_ids": ["uci_791", "uci_447"],
        "approved_data_endpoints": ENDPOINTS,
        "approved_source_receipt_sha256": sha(source_path),
        "approved_archive_members": approved_members,
        "approved_parser_contract": {
            "uci_791_full_header": metro_header,
            "uci_791_data_rows": structural["datasets"]["uci_791"]["structural_schema"]["data_rows"],
            "uci_791_required_channels": structural["datasets"]["uci_791"]["structural_schema"]["required_channels_present_exactly"],
            "uci_791_no_header_renaming": True,
            "uci_447_channel_files": structural["datasets"]["uci_447"]["files_by_channel"],
            "uci_447_selected_cycle_rows": 2205,
            "uci_447_selected_channel_widths": structural["datasets"]["uci_447"]["structural_schema"]["selected_channel_widths"],
        },
        "authorization_bound_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    eval_path = WORK / "P10_M4_EVALUATION_RECEIPT.json"
    dump(eval_path, freeze_receipt)

    # Verify the same receipt order the execution harness uses. This reads receipt/archive identities,
    # not measurement samples.
    freeze_checked, source_checked = harness.authorize_evaluation(eval_path, WORK)
    print(json.dumps({
        "status": "PASS_RECEIPTS_BOUND_AND_VALIDATED",
        "candidate_manifest_sha256": actual_manifest,
        "review_zip_sha256": sha(archive_zip),
        "source_receipt_sha256": sha(source_path),
        "evaluation_receipt_sha256": sha(eval_path),
        "source_ids": sorted(source_checked["datasets"]),
        "archive_member_counts": {k: len(v) for k, v in approved_members.items()},
        "metropt_exact_header": metro_header,
    }, indent=2))


if __name__ == "__main__":
    main()
