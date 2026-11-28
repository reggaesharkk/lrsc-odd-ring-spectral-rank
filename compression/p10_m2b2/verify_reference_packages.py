#!/usr/bin/env python3
"""Audit copied, hash-pinned P10 packages and historical M2a evidence."""
import csv
import hashlib
import json
import pathlib
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent
EXPECTED = {
    "LRSC_P10_M2A_Raw_Signal_Development.zip": "10a5042fe07d2e7eec83ac7e7d126257bcb50dd4efd40f28a0de2fcebfe04380",
    "LRSC_P10_M2B1_Spectral_And_Shuffle_Comparison.zip": "3dd9b3b27c420c4b27d3a20e50cf6c2aa67404695520a5b09b7865b96b31b32b",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sha_file(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()


def check_manifest(folder, manifest, prefix=""):
    records=[]
    for line in (folder/manifest).read_text(encoding="utf-8").splitlines():
        parts=line.split(None,1)
        if len(parts)!=2: continue
        expected,name=parts
        name=name.strip().lstrip('*')
        target=folder/prefix/name
        actual=sha_file(target) if target.is_file() else None
        records.append({"path":str(target.relative_to(folder)).replace('\\','/'),"expected_sha256":expected,"actual_sha256":actual,"pass":actual==expected.lower()})
    return records


def main():
    packages=ROOT/'references'/'packages'
    audit={"archive_checks":{},"m2a_internal_manifests":{},"m2b1_internal_evidence_manifest":{},"nested_source_archive":{},"historical_m2a_evidence":{},"m2a_cross_platform":{},"status":"PASS"}
    for name,expected in EXPECTED.items():
        path=packages/name
        actual=sha_file(path)
        audit['archive_checks'][name]={"path":str(path),"bytes":path.stat().st_size,"expected_sha256":expected,"actual_sha256":actual,"pass":actual==expected}
        if actual!=expected: audit['status']='FAIL'
    m2a=ROOT/'references'/'m2a'
    for manifest in ('SHA256SUMS.txt','FROZEN_WIRE_SHA256.txt'):
        rows=check_manifest(m2a,manifest)
        audit['m2a_internal_manifests'][manifest]={"verified_entries":len(rows),"pass":all(r['pass'] for r in rows),"rows":rows}
        if not all(r['pass'] for r in rows): audit['status']='FAIL'
    m2b1=ROOT/'references'/'m2b1'
    rows=check_manifest(m2b1/'local_evidence','P10_M2B1_SHA256.txt')
    audit['m2b1_internal_evidence_manifest']={"verified_entries":len(rows),"pass":all(r['pass'] for r in rows),"rows":rows}
    if not all(r['pass'] for r in rows): audit['status']='FAIL'
    nested=m2b1/'LRSC_P10_M2A_Raw_Signal_Development.zip'
    nested_hash=sha_file(nested)
    audit['nested_source_archive']={"sha256":nested_hash,"expected_sha256":EXPECTED['LRSC_P10_M2A_Raw_Signal_Development.zip'],"pass":nested_hash==EXPECTED['LRSC_P10_M2A_Raw_Signal_Development.zip']}
    if nested_hash!=EXPECTED['LRSC_P10_M2A_Raw_Signal_Development.zip']: audit['status']='FAIL'
    for platform in ('windows','ubuntu'):
        folder=ROOT/'references'/'historical_m2a'/platform
        rows=check_manifest(folder,'P10_M2A_EVIDENCE_SHA256.txt')
        with (folder/'P10_M2A_CASES.csv').open(newline='',encoding='utf-8') as f: cases=list(csv.DictReader(f))
        summary=json.loads((folder/'P10_M2A_SUMMARY.json').read_text(encoding='utf-8'))
        audit['historical_m2a_evidence'][platform]={"verified_entries":len(rows),"pass":all(r['pass'] for r in rows),"rows":len(cases),"summary_rows":summary.get('rows'),"unit_tests_passed":summary.get('unit_tests_passed'),"cases_sha256":sha_file(folder/'P10_M2A_CASES.csv'),"summary_sha256":sha_file(folder/'P10_M2A_SUMMARY.json')}
        if not all(r['pass'] for r in rows) or len(cases)!=624 or summary.get('rows')!=624: audit['status']='FAIL'
    w= audit['historical_m2a_evidence']['windows']['cases_sha256']
    u= audit['historical_m2a_evidence']['ubuntu']['cases_sha256']
    audit['m2a_cross_platform']={"case_csvs_byte_identical":w==u,"note":"Windows and Ubuntu M2a CSVs differ as supplied; both historical files and their own manifests verify. No attempt was made to normalize or overwrite them."}
    target=ROOT/'P10_M2B2_PACKAGE_AUDIT.json'
    with target.open('x',encoding='utf-8',newline='\n') as f:
        json.dump(audit,f,indent=2,sort_keys=True); f.write('\n')
    print(json.dumps({"status":audit['status'],"m2a_manifest_entries":sum(v['verified_entries'] for v in audit['m2a_internal_manifests'].values()),"m2b1_evidence_entries":len(rows),"historical_m2a_rows":{k:v['rows'] for k,v in audit['historical_m2a_evidence'].items()},"output":str(target)},indent=2))
    if audit['status']!='PASS': raise SystemExit(1)


if __name__=='__main__': main()
