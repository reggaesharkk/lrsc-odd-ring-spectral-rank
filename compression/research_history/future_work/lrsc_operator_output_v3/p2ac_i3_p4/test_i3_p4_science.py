"""Read-only scientific evidence validation and adversarial tests."""
import csv,hashlib,json,shutil,tempfile,unittest
from pathlib import Path
from i3_p4_science import audit,verify_inputs,analyze_history,analyze_synthetic,source_insight

BASE=Path(__file__).resolve().parent
class ResearchEvidenceTests(unittest.TestCase):
    def test_01_baseline_audit(self):
        r=audit(BASE)
        self.assertEqual(r['historical']['two_mode_saved_bytes'],4273)
        self.assertEqual(r['synthetic']['saved_bytes'],569)
        self.assertFalse(r['prospective_get_authorized'])
    def test_02_reconstructed_source_counts(self):
        r=analyze_history(BASE)
        self.assertEqual(r['per_source']['european_stock_indices']['windows'],72)
        self.assertEqual(r['per_source']['seattle_weather']['windows'],56)
        self.assertEqual(r['per_source']['mauna_loa_co2']['windows'],14)
    def test_03_selective_mode_is_not_independent_win(self):
        r=analyze_history(BASE)
        self.assertEqual((r['paired_wins'],r['paired_ties'],r['paired_losses']),(117,25,0))
    def test_04_zero_target_contribution(self):
        r=analyze_synthetic(BASE)
        self.assertEqual(r['savings_from_zero_target_slots'],416)
        self.assertTrue(r['selection_includes_dense_baseline'])
    def test_05_sparse_p2c_source_not_rank_K11(self):
        self.assertFalse(source_insight(BASE)['LRSC_specific_parameter_or_rank_certificate_used_in_P2C_encode'])
    def clone(self):
        td=tempfile.TemporaryDirectory()
        p=Path(td.name)
        for n in json.loads((BASE/'PINNED_INPUT_SHA256.json').read_text()):
            shutil.copy2(BASE/n,p/n)
        shutil.copy2(BASE/'PINNED_INPUT_SHA256.json',p/'PINNED_INPUT_SHA256.json')
        return td,p
    def test_06_hash_tamper_rejected(self):
        td,p=self.clone()
        with td:
            with (p/'p2h_cases.csv').open('ab') as f:f.write(b'BAD')
            with self.assertRaises(ValueError):verify_inputs(p)
    def test_07_manifest_tamper_rejected(self):
        td,p=self.clone()
        with td:
            pins=json.loads((p/'PINNED_INPUT_SHA256.json').read_text())
            pins['p2h_cases.csv']='0'*64
            (p/'PINNED_INPUT_SHA256.json').write_text(json.dumps(pins))
            with self.assertRaises(ValueError):audit(p)
    def test_08_historical_byte_record_drift_rejected(self):
        td,p=self.clone()
        with td:
            t=(p/'p2h_cases.csv').read_text()
            (p/'p2h_cases.csv').write_text(t.replace(',110,P2B:dense_fp16_zlib,',',111,P2B:dense_fp16_zlib,',1))
            with self.assertRaises(ValueError):analyze_history(p)
    def test_09_synthetic_case_drift_rejected(self):
        td,p=self.clone()
        with td:
            t=(p/'p2y_cases.csv').read_text()
            (p/'p2y_cases.csv').write_text(t.replace(',13,0,',',14,0,',1))
            with self.assertRaises(ValueError):analyze_synthetic(p)
    def test_10_not_final_not_real(self):
        r=audit(BASE)
        self.assertTrue(r['historical']['not_blind'])
        self.assertFalse(r['lrsc_off_ablation_implemented'])
        self.assertFalse(r['scientific_preregistration_frozen'])

if __name__=='__main__':unittest.main()
