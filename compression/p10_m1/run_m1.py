import argparse,csv,hashlib,io,json,struct,unittest
from pathlib import Path
from wire_decoder import decode
ROOT=Path(__file__).resolve().parent

def digest(b): return hashlib.sha256(b).hexdigest()
def main(out):
    # Verify every shipped source and fixture before replay.
    for line in (ROOT/'SHA256SUMS.txt').read_text().splitlines():
        h,name=line.split('  ',1)
        if digest((ROOT/name).read_bytes())!=h:raise SystemExit('manifest mismatch: '+name)
    out.mkdir(parents=True,exist_ok=False)
    s=unittest.defaultTestLoader.discover(str(ROOT),pattern='test_wire.py',top_level_dir=str(ROOT)); n=s.countTestCases()
    log=io.StringIO();r=unittest.TextTestRunner(stream=log,verbosity=2).run(s)
    (out/'P10_M1_TESTS_CONSOLE.txt').write_bytes(log.getvalue().encode())
    if not r.wasSuccessful():raise SystemExit('M1 tests FAILED')
    rows=[]
    for case in json.loads((ROOT/'fixtures/index.json').read_text()):
        data=(ROOT/'fixtures'/ (case['id']+'.bin')).read_bytes(); x=decode(data)
        h=digest(struct.pack('<'+'d'*len(x),*x))
        if h!=case['expected_output_sha256'] or digest(data)!=case['wire_sha256']:raise SystemExit('fixed input/output mismatch')
        rows.append(dict(case,actual_output_sha256=h))
    b=io.StringIO(newline='');w=csv.DictWriter(b,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
    (out/'P10_M1_CASES.csv').write_bytes(b.getvalue().encode())
    report={'status':'DEVELOPMENT_WIRE_PARSER_PASS_NOT_COMPRESSION_BENCHMARK','unit_tests_passed':n,'fixed_wire_cases':len(rows),'matched_reference_output_hashes':len(rows),'wire_version':2,'valid_descriptor_values_full_block':39,'invalid_descriptor_values_full_block':217,'tail_lengths_tested':256,'corpus':'fixed local synthetic serialized fixtures only','source_manifest_sha256':digest((ROOT/'SHA256SUMS.txt').read_bytes()),'independent_parser':True,'OMP_encoder_implemented':False,'candidate_error_gate_implemented_in_M1':False,'baseline_benchmark_performed':False,'protocol_frozen':False,'prospective_data_access':False,'final_holdouts_accessed':False,'cross_platform_parity_proven_by_this_single_run':False}
    (out/'P10_M1_SUMMARY.json').write_bytes((json.dumps(report,indent=2,sort_keys=True)+'\n').encode())
    files=['P10_M1_CASES.csv','P10_M1_SUMMARY.json','P10_M1_TESTS_CONSOLE.txt'];(out/'P10_M1_EVIDENCE_SHA256.txt').write_bytes(('\n'.join(digest((out/f).read_bytes())+'  '+f for f in files)+'\n').encode())
    print(f'PASS: {n}/{n} tests; {len(rows)}/{len(rows)} fixed serialized inputs reproduce expected binary64 hashes')
    print('M1 WIRE DEVELOPMENT ONLY; NO OMP BENCHMARK OR PROSPECTIVE DATA')
    print(out)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path);main(p.parse_args().output)
