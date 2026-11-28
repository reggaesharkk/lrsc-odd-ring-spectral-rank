import unittest
from p2ac_scoring import summarize, METHODS, SOURCE_IDS


def records():
    slots=[];rows=[]
    for s in SOURCE_IDS:
        for i in range(32):
            valid=not (s==SOURCE_IDS[1] and i==1)
            slots.append({'source':s,'slot':i,'start_row':99*i,'status':'VALID' if valid else 'EXCLUDED','zero_target':bool(i==0) if valid else ''})
            if valid:
                for method in METHODS:
                    rows.append({'source':s,'slot':i,'method':method,'encoded_bytes':10 if method=='p2m_frozen' else 13,
                        'relative_l2':0})
    return rows,slots


class ScoringTests(unittest.TestCase):
    def test_01_full_population(self):
        r,s=records();self.assertEqual(summarize(r,s)['streams'],665)
    def test_02_primary_bytes(self):
        r,s=records();self.assertEqual(summarize(r,s)['primary_saved_bytes'],285)
    def test_03_exclusions(self):
        r,s=records();self.assertEqual(summarize(r,s)['per_source'][SOURCE_IDS[1]]['excluded_slots'],1)
    def test_04_missing_method(self):
        r,s=records()
        with self.assertRaises(ValueError):summarize(r[:-1],s)
    def test_05_duplicate_record(self):
        r,s=records()
        with self.assertRaises(ValueError):summarize(r+[r[0]],s)
    def test_06_invalid_error(self):
        r,s=records();r[0]['relative_l2']=float('nan')
        with self.assertRaises(ValueError):summarize(r,s)
    def test_07_invalid_size(self):
        r,s=records();r[0]['encoded_bytes']=0
        with self.assertRaises(ValueError):summarize(r,s)
    def test_08_slot_offset(self):
        r,s=records();s[0]['start_row']=100
        with self.assertRaises(ValueError):summarize(r,s)
    def test_09_unknown_slot(self):
        r,s=records();s[0]['source']='unknown'
        with self.assertRaises(ValueError):summarize(r,s)
    def test_10_nonempty_zero_counts(self):
        r,s=records();result=summarize(r,s)
        self.assertEqual(result['zero_target_strata']['true']['slots'],3)

if __name__=='__main__':unittest.main()
