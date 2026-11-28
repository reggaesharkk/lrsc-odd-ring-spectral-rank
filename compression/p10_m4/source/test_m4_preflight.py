"""Synthetic-only, offline P10-M4 preflight tests."""
from __future__ import annotations

import csv
import ast
import hashlib
import json
import math
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import m4_harness as m4
import run_m4_staged as staged


def rec(source, channel, index, start, end, samples, layout):
    return {"source_id": source, "channel": channel, "object_index": index,
            "row_start_0based": start, "row_end_exclusive_0based": end,
            "samples": samples, "layout": layout}


class M4PreflightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (ROOT / "temp").mkdir(exist_ok=True)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m4_fixture_", dir=ROOT / "temp")
        self.dir = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_coordinate_plan_is_exact(self):
        records = m4.load_coordinates()
        counts = m4.verify_coordinate_plan(records)
        self.assertEqual(counts["objects"], 176)
        self.assertEqual(counts["samples"], 661_312)
        metro = [r for r in records if r["source_id"] == "uci_791" and r["channel"] == "TP2"]
        self.assertEqual([r["row_start_0based"] for r in metro], [((2*j+1)*1_516_948)//32-2_048 for j in range(16)])
        with self.assertRaises(m4.PreflightError):
            m4.verify_coordinate_plan(records[:-1])

    def test_metro_parser_selects_rows_and_does_not_convert_excluded_tokens(self):
        channels = m4.EXPECTED_CHANNELS["uci_791"]
        coords = [rec("uci_791", c, 0, 1, 3, 2, "contiguous_file_order_rows") for c in channels]
        path = self.dir / "synthetic_metro.csv"
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", *channels])
            writer.writerow(["not parsed", *(["NOT_A_NUMBER"] * len(channels))])
            writer.writerow(["synthetic-t1", "-0.0", "1", "2", "3", "4", "5", "6"])
            writer.writerow(["synthetic-t2", "7", "8", "9", "10", "11", "12", "13"])
            writer.writerow(["not parsed", *(["ALSO_BAD"] * len(channels))])
        parsed = m4.parse_metropt_csv(path, coords, expected_records=4, allow_fixture_subset=True)
        self.assertEqual(len(parsed), 7)
        tp2 = next(obj for obj in parsed if obj.channel == "TP2")
        self.assertEqual(tp2.values, (-0.0, 7.0))
        self.assertTrue(tp2.binary64_le.startswith(bytes.fromhex("0000000000000080")))

    def test_hydraulic_parser_selects_one_native_cycle_only(self):
        values = ["BAD_UNSELECTED"] * 60
        selected = [str(i) for i in range(60)]
        coords = [rec("uci_447", "TS1", 0, 1, 2, 60, "one_complete_native_cycle")]
        path = self.dir / "synthetic_hydraulic.tsv"
        path.write_text("\t".join(values) + "\n" + "\t".join(selected) + "\n" + "\t".join(values) + "\n", encoding="utf-8")
        parsed = m4.parse_hydraulic_tsv(path, coords, "TS1", expected_cycles=3, allow_fixture_subset=True)
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0].values, tuple(float(i) for i in range(60)))

    def test_selected_malformed_tokens_fail_closed(self):
        channels = m4.EXPECTED_CHANNELS["uci_791"]
        coords = [rec("uci_791", c, 0, 0, 1, 1, "contiguous_file_order_rows") for c in channels]
        path = self.dir / "synthetic_malformed.csv"
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", *channels])
            writer.writerow(["synthetic", "1", "2", "3", "4", "NaN", "6", "7"])
        with self.assertRaises(m4.PreflightError):
            m4.parse_metropt_csv(path, coords, expected_records=1, allow_fixture_subset=True)
        with self.assertRaises(m4.PreflightError):
            m4.parse_finite_binary64("Infinity")

    def test_zero_denominator_and_joint_quality_gates(self):
        exact_zero = m4.error_metrics([0.0, 0.0], [-0.0, 0.0])
        self.assertEqual(exact_zero["relative_l2"], 0.0)
        self.assertEqual(exact_zero["range_normalized_max"], 0.0)
        self.assertTrue(m4.passes_gate(exact_zero, "joint_relL2_and_range_normalized_Linf"))
        bad_zero = m4.error_metrics([0.0, 0.0], [0.0, 0.1])
        self.assertTrue(math.isinf(bad_zero["relative_l2"]))
        self.assertFalse(m4.passes_gate(bad_zero, "relL2_only"))
        x = [100.0, 100.01, 100.02]
        y = [100.0, 100.01, 100.021]
        metrics = m4.error_metrics(x, y)
        self.assertTrue(m4.passes_gate(metrics, "relL2_only"))
        self.assertFalse(m4.passes_gate(metrics, "joint_relL2_and_range_normalized_Linf"))

    def test_cstar_dstar_envelope_membership_ties_and_decode(self):
        x = (1.0, 2.0, 3.0)
        candidates = {}
        for method in m4.DSTAR_METHODS:
            if method == "zfp_fixed_accuracy":
                payload = b"z"
            elif method == "sparse_curvature":
                payload = b"c"
            else:
                payload = (method.encode("ascii") + b"!" * 32)
            candidates[method] = m4.Candidate(method, payload, x)
        cstar = m4.select_star("C*", x, candidates, "joint_relL2_and_range_normalized_Linf",
                              lambda method, payload: x)
        dstar = m4.select_star("D*", x, candidates, "joint_relL2_and_range_normalized_Linf",
                              lambda method, payload: x)
        self.assertEqual(cstar["selected_method"], "zfp_fixed_accuracy")
        self.assertEqual(dstar["selected_method"], "sparse_curvature")
        self.assertEqual(cstar["candidate_count"], 18)
        self.assertEqual(dstar["candidate_count"], 20)
        self.assertEqual(len(cstar["frame"]), len(candidates["zfp_fixed_accuracy"].stream) + 13)
        bad = bytearray(cstar["frame"])
        bad[-1] ^= 1
        _, unwrap = m4._load_wire_functions()
        with self.assertRaises(ValueError):
            unwrap(bytes(bad))

    def test_saved_evidence_selector_rechecks_metrics_hashes_and_timing(self):
        x = (1.0, 2.0, 3.0)
        decoded_hash = hashlib.sha256(m4.struct.pack("<3d", *x)).hexdigest()
        candidates = {}
        for method in m4.DSTAR_METHODS:
            if method == "zfp_fixed_accuracy":
                payload = b"z"
            elif method == "sparse_curvature":
                payload = b"c"
            else:
                payload = method.encode("ascii") + b"!" * 32
            candidates[method] = {"status": "PASS", "stream": payload, "bytes": len(payload),
                                  "stream_sha256": hashlib.sha256(payload).hexdigest(),
                                  "decoded_sha256": decoded_hash, "relative_l2": 0.0,
                                  "range_normalized_max": 0.0, "max_abs_error": 0.0, "MAE": 0.0}
        result = m4.select_star_from_evidence("D*", x, candidates,
            "joint_relL2_and_range_normalized_Linf", lambda method, payload: x)
        self.assertEqual(result["selected_method"], "sparse_curvature")
        self.assertEqual(result["candidate_count"], 20)
        self.assertEqual(len(result["frame"]), len(candidates["sparse_curvature"]["stream"]) + 13)
        self.assertGreaterEqual(result["encoding_seconds"], 0.0)
        self.assertGreaterEqual(result["decoding_seconds"], 0.0)
        self.assertGreaterEqual(result["search_seconds"], 0.0)
        saved = self.dir / "selector.frame"
        saved.write_bytes(result["frame"])
        replay = m4.verify_saved_selector_stream(saved, result["stream_sha256"], result["selected_method"],
            result["selected_mode_id"], x, result["decoded_sha256"], result["metrics"],
            "joint_relL2_and_range_normalized_Linf", lambda method, payload: x)
        self.assertEqual(replay["status"], "PASS")
        self.assertEqual(replay["stream_sha256"], result["stream_sha256"])
        self.assertGreaterEqual(replay["decoding_seconds"], 0.0)
        saved.write_bytes(result["frame"][:-1] + bytes([result["frame"][-1] ^ 1]))
        with self.assertRaises(m4.PreflightError):
            m4.verify_saved_selector_stream(saved, result["stream_sha256"], result["selected_method"],
                result["selected_mode_id"], x, result["decoded_sha256"], result["metrics"],
                "joint_relL2_and_range_normalized_Linf", lambda method, payload: x)

    def test_native_runner_adapter_and_m2b2_wsl_library_precedence(self):
        original = (ROOT / "references" / "m3b" / "scripts" / "run_native_m3b.py").read_text(encoding="utf-8")
        adapter = (ROOT / "scripts" / "run_native_m3b_m4.py").read_text(encoding="utf-8")
        old = 'os.environ["TMPDIR"] = "/mnt/d/2111/future_work/lrsc_operator_output_v3/p10_m3b_real_regime/temp"'
        new = 'os.environ["TMPDIR"] = os.environ["LRSC_M4_TMPDIR"]'
        self.assertEqual(original.count(old), 1)
        self.assertEqual(adapter, original.replace(old, new))
        self.assertIn("LRSC_M4_TMPDIR", adapter)
        command = staged._native_wsl_command(
            "/mnt/d/engine", "/mnt/d/python", "/mnt/d/runner.py", ["--taus", "0.001"],
            tmpdir="/mnt/d/engine/temp")
        self.assertEqual(command[:4], ["wsl.exe", "--cd", "/mnt/d/engine", "/usr/bin/systemd-run"])
        shell = command[-1]
        ordered = [
            "native_build/zfp/lib", "native_build/fpzip/lib", "native_build/sz3/lib",
            "native_codecs/zfp/lib", "native_codecs/fpzip/lib", "native_codecs/sz3/lib",
        ]
        positions = [shell.index(part) for part in ordered]
        self.assertEqual(positions, sorted(positions))
        self.assertNotIn("${LD_LIBRARY_PATH:-}", shell)
        self.assertIn("--scope", command)
        self.assertTrue(any(arg == "--property=MemoryMax=1073741824" for arg in command))
        self.assertTrue(any(arg == "--property=MemorySwapMax=0" for arg in command))
        self.assertIn("--noprofile", command)
        self.assertIn("/usr/bin/env", command)
        self.assertIn("LD_PRELOAD", command)
        self.assertIn("LD_AUDIT", command)
        self.assertIn("unset LD_PRELOAD LD_AUDIT PYTHONPATH PYTHONHOME", shell)
        self.assertIn("export OMP_NUM_THREADS=1", shell)
        self.assertIn("export OPENBLAS_NUM_THREADS=1", shell)
        self.assertIn("export MKL_NUM_THREADS=1", shell)
        self.assertIn("export LRSC_M4_TMPDIR=/mnt/d/engine/temp", shell)

    def test_blosc2_worker_is_bounded_and_frozen_adapter_copy_is_preserved(self):
        frozen = ROOT / "references" / "m3b" / "scripts" / "blosc2_remote.py"
        m4_adapter = ROOT / "scripts" / "m4_blosc2_remote.py"
        frozen_text = frozen.read_text(encoding="utf-8")
        adapter_text = m4_adapter.read_text(encoding="utf-8")
        self.assertNotEqual(adapter_text, frozen_text)
        self.assertIn('"/usr/bin/systemd-run", "--user", "--scope", "--quiet"', adapter_text)
        self.assertIn('"--property=MemorySwapMax=0"', adapter_text)
        self.assertIn('"-u", "LD_LIBRARY_PATH"', adapter_text)
        self.assertIn('"-u", "PYTHONPATH"', adapter_text)
        self.assertIn('f"TMPDIR={WORK.as_posix()}/temp"', adapter_text)
        self.assertNotIn('f"TMPDIR={MOUNT}/temp"', adapter_text)
        self.assertIn('"LD_LIBRARY_PATH={library_path}"', adapter_text)
        self.assertNotIn('"${LD_LIBRARY_PATH:-}"', adapter_text)
        self.assertIn('ROOT / "scripts" / "m4_blosc2_remote.py"',
                      (ROOT / "scripts" / "run_m4_staged.py").read_text(encoding="utf-8"))

    def test_safe_archive_extraction_is_allowlisted_and_hash_checked(self):
        payload = b"synthetic fixture only\n"
        archive = self.dir / "synthetic.zip"
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr("fixture.csv", payload)
        expected = {"fixture.csv": {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}}
        target = self.dir / "unpacked"
        extracted = m4.safe_extract_members(archive, target, expected)
        self.assertEqual(extracted[0]["sha256"], expected["fixture.csv"]["sha256"])
        self.assertEqual((target / "fixture.csv").read_bytes(), payload)
        malicious = self.dir / "malicious.zip"
        with zipfile.ZipFile(malicious, "w") as z:
            z.writestr("../escape.txt", b"synthetic")
        with self.assertRaises(m4.PreflightError):
            m4.safe_extract_members(malicious, self.dir / "blocked", {"../escape.txt": {"bytes": 9, "sha256": hashlib.sha256(b"synthetic").hexdigest()}})

    def test_fail_closed_without_freeze_receipt_and_no_acquisition_code(self):
        m4.assert_no_acquisition_code()
        receipt = self.dir / "NO_RECEIPT_CREATED.json"
        stage = self.dir / "stage_does_not_exist"
        with self.assertRaises(m4.AuthorizationRequired):
            m4.authorize_evaluation(receipt, stage)
        output = self.dir / "output_must_not_be_created"
        with self.assertRaises(m4.AuthorizationRequired):
            staged.run(__import__("argparse").Namespace(receipt=receipt, stage_root=stage, output_parent=output))
        self.assertFalse(receipt.exists())
        self.assertFalse(stage.exists())
        self.assertFalse(output.exists())

    def test_freeze_receipt_requires_exact_approved_archive_endpoints(self):
        candidate_hash = "a" * 64
        receipt = {
            "status": "APPROVED_FOR_ACQUISITION_AND_EVALUATION",
            "reviewed_candidate_manifest_sha256": candidate_hash,
            "separate_user_authorization": True,
            "user_authorization_reference": "synthetic authorization fixture",
            "independence_attestation_reference": "synthetic attestation fixture",
            "approved_source_ids": ["uci_791", "uci_447"],
            "approved_data_endpoints": dict(m4.APPROVED_DATA_ENDPOINTS),
        }
        receipt_path = self.dir / "freeze_receipt.json"
        with patch.object(m4, "freeze_manifest_digest", return_value=candidate_hash):
            receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
            self.assertEqual(m4.require_approved_freeze_receipt(receipt_path)["approved_data_endpoints"],
                             m4.APPROVED_DATA_ENDPOINTS)
            invalid_endpoint_sets = [
                {**m4.APPROVED_DATA_ENDPOINTS, "uci_791": "https://example.com/metropt.zip"},
                {**m4.APPROVED_DATA_ENDPOINTS, "uci_447": "http://archive.ics.uci.edu/static/public/447/condition+monitoring+of+hydraulic+systems.zip"},
                {"uci_791": m4.APPROVED_DATA_ENDPOINTS["uci_447"],
                 "uci_447": m4.APPROVED_DATA_ENDPOINTS["uci_791"]},
            ]
            for endpoints in invalid_endpoint_sets:
                receipt["approved_data_endpoints"] = endpoints
                receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
                with self.assertRaisesRegex(m4.AuthorizationRequired, "exactly equal the two reviewed UCI ZIP endpoints"):
                    m4.require_approved_freeze_receipt(receipt_path)

    def test_fresh_runtime_pin_check_precedes_first_codec_runner(self):
        source_path = ROOT / "scripts" / "run_m4_staged.py"
        tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=str(source_path))
        run_function = next(node for node in tree.body
                            if isinstance(node, ast.FunctionDef) and node.name == "run")
        calls = [node for node in ast.walk(run_function) if isinstance(node, ast.Call)]
        runtime_lines = [node.lineno for node in calls
                         if isinstance(node.func, ast.Name) and node.func.id == "verify_fresh_runtime"]
        first_classical_lines = [node.lineno for node in calls
                                 if isinstance(node.func, ast.Name) and node.func.id == "_run_and_log"
                                 and node.args and isinstance(node.args[0], ast.Name)
                                 and node.args[0].id == "classical_cmd"]
        self.assertEqual(len(runtime_lines), 1)
        self.assertEqual(len(first_classical_lines), 1)
        self.assertLess(runtime_lines[0], first_classical_lines[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
