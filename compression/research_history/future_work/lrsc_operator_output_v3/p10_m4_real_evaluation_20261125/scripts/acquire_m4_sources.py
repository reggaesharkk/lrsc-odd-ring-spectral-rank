"""Acquire only the two user-authorized UCI ZIPs, recording bounded redirects."""
from __future__ import annotations

import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_MANIFEST = "c70476a7549b49215eaf3799ba25cbcae49cb366b716398807c82acd0166643d"
MAX_ARCHIVE_BYTES = 2 * 1024**3
MAX_REDIRECTS = 3
APPROVED = {
    "uci_791": {
        "url": "https://archive.ics.uci.edu/static/public/791/metropt+3+dataset.zip",
        "filename": "UCI_791_MetroPT3.zip",
        "license": "CC BY 4.0",
        "citation": "Davari, N., Veloso, B., Ribeiro, R., & Gama, J. (2021). MetroPT-3 Dataset [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5VW3R.",
    },
    "uci_447": {
        "url": "https://archive.ics.uci.edu/static/public/447/condition+monitoring+of+hydraulic+systems.zip",
        "filename": "UCI_447_Hydraulic_Condition_Monitoring.zip",
        "license": "CC BY 4.0",
        "citation": "Helwig, N., Pignanelli, E., & Schtze, A. (2015). Condition monitoring of hydraulic systems [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CW21.",
    },
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256_path(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class SameHostRedirectHandler(urllib.request.HTTPRedirectHandler):
    def __init__(self, approved_host: str):
        super().__init__()
        self.approved_host = approved_host.lower()
        self.chain: list[dict[str, object]] = []

    def redirect_request(self, request, fp, code, message, headers, newurl):
        target = urljoin(request.full_url, newurl)
        old_parts = urlsplit(request.full_url)
        new_parts = urlsplit(target)
        safe_target = (
            old_parts.scheme.lower() == "https"
            and new_parts.scheme.lower() == "https"
            and (new_parts.hostname or "").lower() == self.approved_host
            and new_parts.username is None and new_parts.password is None
            and new_parts.port in (None, 443)
        )
        if not safe_target:
            raise RuntimeError(f"redirect target violates exact same-host HTTPS policy: {target}")
        if len(self.chain) >= MAX_REDIRECTS:
            raise RuntimeError("redirect chain exceeded the approved maximum of three")
        self.chain.append({"from_url": request.full_url, "status": int(code), "to_url": target})
        return super().redirect_request(request, fp, code, message, headers, target)


def acquire(source_id: str, spec: dict[str, str]) -> dict[str, object]:
    url = spec["url"]
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname != "archive.ics.uci.edu":
        raise RuntimeError(f"initial URL is not the exact authorized HTTPS host: {source_id}")
    target = ROOT / "downloads" / spec["filename"]
    partial = target.with_suffix(target.suffix + ".part")
    if target.exists() or partial.exists():
        raise FileExistsError(f"refusing to overwrite an existing acquisition file: {target}")
    handler = SameHostRedirectHandler(parts.hostname)
    opener = urllib.request.build_opener(handler)
    started = utc_now()
    request = urllib.request.Request(url, headers={"User-Agent": "P10-M4-controlled-acquisition/1.0"})
    record: dict[str, object] = {
        "source_id": source_id,
        "identity": "MetroPT-3, UCI dataset 791" if source_id == "uci_791" else "Condition monitoring of hydraulic systems, UCI dataset 447",
        "initial_url": url,
        "approved_url_exact_match": True,
        "request_started_utc": started,
        "archive_path": target.relative_to(ROOT).as_posix(),
        "license": spec["license"],
        "citation": spec["citation"],
        "redirect_chain": handler.chain,
    }
    try:
        with opener.open(request, timeout=300) as response:
            status = int(response.status)
            final_url = response.geturl()
            final_parts = urlsplit(final_url)
            if status != 200:
                raise RuntimeError(f"HTTP status {status} for {source_id}")
            if final_parts.scheme != "https" or (final_parts.hostname or "").lower() != handler.approved_host:
                raise RuntimeError(f"final URL violates same-host HTTPS policy: {final_url}")
            raw_length = response.headers.get("Content-Length")
            expected_length = int(raw_length) if raw_length is not None else None
            if expected_length is not None and not 0 < expected_length <= MAX_ARCHIVE_BYTES:
                raise RuntimeError(f"Content-Length outside approved archive cap: {expected_length}")
            digest = hashlib.sha256()
            received = 0
            with partial.open("xb") as output:
                while True:
                    block = response.read(1024 * 1024)
                    if not block:
                        break
                    received += len(block)
                    if received > MAX_ARCHIVE_BYTES:
                        raise RuntimeError(f"download exceeded 2 GiB archive cap for {source_id}")
                    output.write(block)
                    digest.update(block)
                output.flush()
                os.fsync(output.fileno())
            if expected_length is not None and received != expected_length:
                raise RuntimeError(f"download length differs from Content-Length for {source_id}: {received} != {expected_length}")
            if received == 0:
                raise RuntimeError(f"empty archive download for {source_id}")
        os.replace(partial, target)
        record.update({
            "http_status": status,
            "final_url": final_url,
            "redirect_count": len(handler.chain),
            "content_type": response.headers.get("Content-Type"),
            "content_length_header": expected_length,
            "archive_bytes": received,
            "archive_sha256": digest.hexdigest(),
            "download_finished_utc": utc_now(),
            "status": "DOWNLOADED",
        })
        return record
    except Exception as exc:
        record.update({"redirect_chain": handler.chain, "download_failed_utc": utc_now(),
                       "status": "FAILED", "error_type": type(exc).__name__, "error": str(exc),
                       "partial_file_exists": partial.exists(),
                       "partial_file_bytes": partial.stat().st_size if partial.exists() else 0})
        raise RuntimeError(json.dumps(record, sort_keys=True)) from exc


def main() -> int:
    if ROOT.drive.upper() != "D:" or not (ROOT / "downloads").is_dir():
        raise RuntimeError("acquisition root must be a new D: workspace with downloads/ already created")
    auth_path = ROOT / "P10_M4_USER_AUTHORIZATION_RECORD.md"
    if not auth_path.is_file() or EXPECTED_MANIFEST not in auth_path.read_text(encoding="utf-8"):
        raise RuntimeError("user authorization record does not bind the approved candidate manifest")
    result: dict[str, object] = {
        "schema": "lrsc.p10-m4.acquisition-receipt.v1",
        "authorization_manifest_sha256": EXPECTED_MANIFEST,
        "acquisition_started_utc": utc_now(),
        "redirect_policy": {"https_only": True, "same_host": "archive.ics.uci.edu", "maximum_redirects": MAX_REDIRECTS},
        "archive_size_cap_bytes": MAX_ARCHIVE_BYTES,
        "datasets": {},
    }
    (ROOT / "P10_M4_ACQUISITION_IN_PROGRESS.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    try:
        datasets = {}
        for source_id, spec in APPROVED.items():
            datasets[source_id] = acquire(source_id, spec)
            result["datasets"] = datasets
            result["last_download_completed_utc"] = utc_now()
            result["status"] = "PARTIAL_ACQUISITION" if len(datasets) < len(APPROVED) else "ACQUIRED_PENDING_STRUCTURAL_VERIFICATION"
            (ROOT / "P10_M4_ACQUISITION_IN_PROGRESS.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        result["status"] = "ACQUIRED_PENDING_STRUCTURAL_VERIFICATION"
        result["acquisition_finished_utc"] = utc_now()
        (ROOT / "P10_M4_ACQUISITION_RECEIPT.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps({"status": result["status"], "datasets": {
            key: {"bytes": val["archive_bytes"], "sha256": val["archive_sha256"],
                  "redirects": val["redirect_count"], "final_url": val["final_url"]}
            for key, val in datasets.items()}}, indent=2))
        return 0
    except Exception as exc:
        result.update({"status": "ACQUISITION_FAILED", "failure_utc": utc_now(),
                       "error_type": type(exc).__name__, "error": str(exc)})
        (ROOT / "P10_M4_ACQUISITION_FAILURE.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        raise


if __name__ == "__main__":
    raise SystemExit(main())
