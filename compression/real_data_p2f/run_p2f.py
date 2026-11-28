"""V3-P2F: source-blind codec pilot on measured-series-derived LRSC outputs.

No network requests here: raw files are separately archived by RUN_P2F.ps1.
Existing P2B/P2C codecs and decoder modules are imported unmodified.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
import sys
import zlib

import numpy as np

N = 99
THETA = 0.08
TOL = 0.001


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def stencil(z):
    return 0.5 * (np.roll(z, 1) + np.roll(z, -1)) - z


def make_target(samples):
    """Transform one measured 99-point window to an LRSC operator output."""
    samples = np.asarray(samples, dtype=np.float64)
    if samples.shape != (N,) or not np.isfinite(samples).all():
        raise ValueError("Input must contain exactly 99 finite readings")
    sd = float(np.std(samples, ddof=0))
    x = np.zeros(N, dtype=np.float64) if sd == 0.0 else (
        0.7 * (samples - float(np.mean(samples))) / sd
    )
    l = np.roll(x, 1)
    r = np.roll(x, -1)
    j = x - np.minimum(np.minimum(l, x), r)
    stress = 0.5 * ((x-l)**2 + (x-r)**2)
    z = np.where(stress > THETA, j, 0.0)
    y = stencil(z)
    if not np.isfinite(y).all():
        raise AssertionError("Non-finite transformed output")
    return y


def load_csv_series(path, columns, min_rows):
    """Retain missing values at their original positions; do not interpolate."""
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or not set(columns).issubset(reader.fieldnames):
            raise ValueError(f"Invalid columns in {path}: {reader.fieldnames!r}")
        result = {c: [] for c in columns}
        count = 0
        for row in reader:
            count += 1
            for col in columns:
                value = (row.get(col) or "").strip()
                if value.lower() in ("", "na", "nan", "null", "none", "-999", "-99.99"):
                    result[col].append(None)
                    continue
                try:
                    number = float(value)
                except ValueError:
                    number = None
                result[col].append(number if number is not None and math.isfinite(number) else None)
    if count < min_rows:
        raise ValueError(f"Too few rows from {path}: {count} < {min_rows}")
    return result, count


def iterate_windows(series, source_id, col):
    count = len(series)
    for start in range(0, count - N + 1, N):
        raw = series[start:start+N]
        invalid_count = sum(v is None for v in raw)
        yield dict(source=source_id, column=col, start=start,
                   invalid_count=invalid_count, readings=raw)


def rel_error(reference, decoded):
    decoded = np.asarray(decoded, dtype=np.float64)
    if decoded.shape != (N,) or not np.isfinite(decoded).all():
        return float("inf")
    n = float(np.linalg.norm(reference))
    d = float(np.linalg.norm(reference - decoded))
    return d/n if n else (0.0 if d == 0 else math.inf)


def load_frozen_code(root):
    """Verify immutable source versions using the prior experiment reports."""
    b = root / "future_work/lrsc_operator_output_v3/prospective_p2/baseline_p2b"
    c = root / "future_work/lrsc_operator_output_v3/prospective_p2/candidate_p2c"
    b_report = json.loads((root/"results/lrsc_operator_output_v3/p2_baselines/p2b_summary.json").read_text(encoding="utf-8-sig"))
    c_report = json.loads((root/"results/lrsc_operator_output_v3/p2_candidate/p2c_summary.json").read_text(encoding="utf-8-sig"))
    refs = [
        (b/"v3p2b_benchmark.py", b_report["source_sha256"]),
        (b/"v3p2b_decoder.py", b_report["decoder_sha256"]),
        (c/"p2c_benchmark.py", c_report["source_sha256"]),
        (c/"p2c_decoder.py", c_report["decoder_sha256"]),
    ]
    for filename, expected in refs:
        if sha(filename).lower() != expected.lower():
            raise RuntimeError(f"Frozen codec source modified: {filename}")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(b))
    sys.path.insert(0, str(c))
    from v3p2b_benchmark import encode_candidates
    from v3p2b_decoder import decode as decode_p2b
    from p2c_benchmark import encode as encode_p2c
    from p2c_decoder import decode as decode_p2c
    return encode_candidates, decode_p2b, encode_p2c, decode_p2c


def evaluate_one(y, modules):
    enc_base, dec_base, enc_p2c, dec_p2c = modules
    choices = []
    for label, mode, blob in enc_base(y):
        reconstructed = dec_base(blob)
        err = rel_error(y, reconstructed)
        if err <= TOL:
            choices.append((len(blob), "P2B:"+label, err, blob, mode != 2, True))
    if not choices:
        raise RuntimeError("No passing P2B baseline for this window")
    for mode, name in ((0, "index"), (1, "runs")):
        blob = enc_p2c(y, mode)
        if blob is None:
            continue
        reconstructed = dec_p2c(blob)
        err = rel_error(y, reconstructed)
        if err <= TOL:
            choices.append((len(blob), "P2C:"+name, err, blob, False, False))
    nocoded = min((x for x in choices if x[4]), key=lambda x: (x[0], x[1]))
    p2bonly = min((x for x in choices if x[5]), key=lambda x: (x[0], x[1]))
    winner = min(choices, key=lambda x: (x[0], x[1]))
    blob = winner[3]
    decoder = dec_base if blob[:4] == b"P2B1" else dec_p2c if blob[:4] == b"L3C1" else None
    if decoder is None or rel_error(y, decoder(blob)) > TOL:
        raise AssertionError("Winner decode mismatch")
    corrupt = bytearray(blob)
    corrupt[-1] ^= 1
    try:
        decoder(corrupt)
    except ValueError:
        pass
    else:
        raise AssertionError("Corrupted stream did not fail CRC")
    return nocoded, p2bonly, winner


def summarize(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["source"]].append(r)
        groups[r["source"]+"/"+r["column"]].append(r)
    data = {}
    for label, group in groups.items():
        valid = [r for r in group if r["status"] == "encoded"]
        invalid = len(group) - len(valid)
        zero = sum(r["zero_output"] for r in valid)
        active = [r for r in valid if not r["zero_output"]]
        def totals(coll):
            base = sum(r["direct_bytes"] for r in coll)
            p2b = sum(r["p2b_best_bytes"] for r in coll)
            best = sum(r["best_bytes"] for r in coll)
            return {"direct_bytes": base, "p2b_best_bytes": p2b, "best_bytes": best,
                    "generic_preimage_saving_vs_direct": base - best,
                    "additional_p2c_saving_vs_p2b": p2b - best,
                    "run_wins_vs_p2b": sum(r["best_mode"] == "P2C:runs" and r["best_bytes"] < r["p2b_best_bytes"] for r in coll),
                    "max_error": max((r["best_rel_l2"] for r in coll), default=None)}
        data[label] = {"window_slots": len(group), "encoded": len(valid),
                       "excluded_missing": invalid, "zero_outputs": zero,
                       "nonzero_outputs": len(active),
                       "all_valid": totals(valid), "nonzero_only": totals(active)}
    return data


def main(root, work, out, source_root):
    if out.exists():
        raise RuntimeError("Output already exists; refusing overwrite")
    specs = json.loads((work/"SOURCE_SPECS.json").read_text(encoding="utf-8"))
    if specs["protocol"] != "LRSC_V3_P2F_REAL_OBSERVATIONS_EXPLORATORY" or specs["n"] != N or specs["relative_l2_tolerance"] != TOL or specs["input_window_stride"] != N or len(specs["sources"]) != 3:
        raise RuntimeError("P2F protocol mismatch")
    modules = load_frozen_code(root)
    series_objects = []
    sources = []
    for source in specs["sources"]:
        p = source_root/source["filename"]
        values, count = load_csv_series(p, source["columns"], source["min_rows"])
        sources.append({"source": source["id"], "url": source["url"],
                        "file": source["filename"], "sha256": sha(p),
                        "row_count": count, "series_count": len(values)})
        for col in source["columns"]:
            series_objects.append((source["id"], col, values[col]))
    # Only create output after all source manifests / CSV parses passed.
    streams = out/"winner_streams"
    streams.mkdir(parents=True, exist_ok=False)
    records = []
    for source_id, col, series in series_objects:
        for rec in iterate_windows(series, source_id, col):
            serial = len(records)
            common = {"index": serial, "source": source_id, "column": col,
                      "start": rec["start"], "missing_samples": rec["invalid_count"]}
            if rec["invalid_count"]:
                records.append({**common, "status": "excluded_missing", "zero_output": "",
                                "direct_bytes": "", "p2b_best_bytes": "", "best_bytes": "",
                                "best_mode": "", "best_rel_l2": "", "winner_sha256": ""})
                continue
            y = make_target(rec["readings"])
            # Avoid using true z, source metadata or signal label to select a codec.
            direct, base, win = evaluate_one(y, modules)
            raw = win[3]
            stream_name = streams / f"{serial:04d}.bin"
            with stream_name.open("xb") as f:
                f.write(raw)
            if len(raw) != win[0] or sha(stream_name) != hashlib.sha256(raw).hexdigest():
                raise AssertionError("Winner stream incomplete")
            zero = float(np.linalg.norm(y)) <= 1e-12
            records.append({**common, "status": "encoded", "zero_output": zero,
                            "direct_bytes": direct[0], "p2b_best_bytes": base[0], "best_bytes": win[0],
                            "best_mode": win[1], "best_rel_l2": win[2],
                            "winner_sha256": hashlib.sha256(raw).hexdigest()})
            if serial % 25 == 0:
                print(f"Processed {serial+1} window slots", flush=True)
    if len(records) < 100:
        raise RuntimeError(f"Unexpectedly few possible source windows: {len(records)}")
    with (out/"p2f_cases.csv").open("x", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(records[0]))
        w.writeheader(); w.writerows(records)
    report = {
        "status": "V3_P2F_EXTERNAL_SOURCES_EXPLORATORY_NOT_FINAL",
        "as_of_utc": datetime.now(timezone.utc).isoformat(),
        "window_slots": len(records), "encoded_windows": sum(r["status"] == "encoded" for r in records),
        "missing_windows": sum(r["status"] == "excluded_missing" for r in records),
        "final_test_windows_evaluated": 0,
        "original_measurements_compressed": False,
        "target_is_derived_operator_output": True,
        "candidate_frozen": False,
        "encoder_receives": "99 samples y only; no seed, family label, source x, true preimage or normalization params",
        "source_files": sources,
        "families_and_series": summarize(records),
        "winner_counts": dict(Counter(r["best_mode"] for r in records if r["status"] == "encoded")),
        "source_script_sha256": sha(Path(__file__)),
        "source_specs_sha256": sha(work/"SOURCE_SPECS.json"),
        "codec_source_reference": "Previously frozen P2B and P2C source; hashed and checked against their original benchmark summaries",
        "limits": [
            "These are synthetic operator transforms of real measurements, not the original measurements or naturally observed operator data",
            "Exploratory external-source reuse; not the reserved final holdout and not a certified independent result",
            "Per-window minimum over multiple codec variants is an optimistic selection process; timing and energy not measured",
            "Series and nearby windows are statistically dependent; no i.i.d. inference",
            "Sparse-preimage and run coding are generic, not uniquely LRSC",
            "Raw source snapshots, full CSV provenance and all encoded winner files are retained",
        ],
    }
    (out/"p2f_summary.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k != "families_and_series"}, indent=2))
    print("\nPASS: V3-P2F external-source exploratory codec comparison")
    print("Final holdout evaluated: 0")
    print("Frozen LRSC-specific candidate: NO")


def self_test():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)/"fixture.csv"
        with p.open("w", encoding="utf-8", newline="") as f:
            f.write("timestamp,a,b\n")
            for k in range(201):
                f.write(f"{k},{k/2 if k != 3 else ''},{2*k}\n")
        d, count = load_csv_series(p, ("a", "b"), 200)
        assert count == 201 and len(d["a"]) == 201 and d["a"][3] is None
        assert len(list(iterate_windows(d["a"], "test", "a"))) == 2
        assert list(iterate_windows(d["a"], "test", "a"))[0]["invalid_count"] == 1
        z = np.zeros(N); z[10:13] = (0.4, 0.5, 0.1)
        assert abs(float(np.mean(stencil(z)))) < 1e-12
        assert np.all(make_target(np.ones(N)) == 0)
        assert np.linalg.norm(make_target(np.arange(N))) > 0
        assert rel_error(np.zeros(N), np.zeros(N)) == 0
        assert math.isinf(rel_error(np.zeros(N), np.ones(N)))
        assert len(list(iterate_windows([1.0]*197, "x", "v"))) == 1
        assert len(list(iterate_windows([1.0]*198, "x", "v"))) == 2
        print("PASS: P2F eight deterministic local tests")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path)
    ap.add_argument("--work", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--raw", type=Path)
    ap.add_argument("--self-test", action="store_true")
    ns = ap.parse_args()
    if ns.self_test:
        self_test()
    else:
        if any(x is None for x in (ns.root, ns.work, ns.out, ns.raw)):
            ap.error("--root, --work, --out, --raw are required")
        main(ns.root, ns.work, ns.out, ns.raw)
