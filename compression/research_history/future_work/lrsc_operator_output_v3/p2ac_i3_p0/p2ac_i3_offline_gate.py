"""P2AC-I3 review-only gate. No network, no real data and no holdouts."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

R2_MANIFEST_SHA256 = '554509ff34d76f96fcfab95aed80c9c1d5da867c426b04c500805c04bc9a4e70'
I2_R1_MANIFEST_SHA256 = '2abf0751778ee9e555ec78bd979f7760d1fc3e94f054b6e2fa74c11fd2bbd6d5'
I3_MANIFEST = 'SHA256SUMS.txt'

class GateFailure(RuntimeError): pass

def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for part in iter(lambda:f.read(1<<20), b''):
            h.update(part)
    return h.hexdigest()

def verify_source_manifest(directory, expected_hash=None, expected_n=None):
    directory=Path(directory)
    if not directory.is_dir() or directory.is_symlink():
        raise GateFailure(f'Source workspace missing/unsafe: {directory}')
    manifest=directory/'SHA256SUMS.txt'
    if not manifest.is_file() or manifest.is_symlink():
        raise GateFailure(f'Missing manifest: {manifest}')
    if expected_hash and sha(manifest)!=expected_hash:
        raise GateFailure(f'Pinned manifest changed: {manifest}')
    entries={}
    for line in manifest.read_text(encoding='utf-8').splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9_./-]+)',line)
        if not m:raise GateFailure(f'Malformed manifest line in {manifest}')
        expected, rel=m.groups()
        if rel in entries or rel=='SHA256SUMS.txt' or rel.startswith('/') or '..' in rel.split('/'):
            raise GateFailure('Unsafe or duplicated manifest entry')
        entries[rel]=expected
    if expected_n is not None and len(entries)!=expected_n:
        raise GateFailure(f'Manifest entry count changed: {len(entries)} != {expected_n}')
    root_real=directory.resolve(strict=True)
    for name,expected in entries.items():
        file=directory/name
        if any(p.is_symlink() for p in (file,*list(file.parents)[:len(Path(name).parts)])) or not file.is_file() or not file.resolve().is_relative_to(root_real):
            raise GateFailure(f'Missing/symlink/path escape in source manifest: {name}')
        actual=sha(file)
        if actual!=expected:
            raise GateFailure(f'Source file digest mismatch: {name}')
    return len(entries)

def run_gate(package, root, out):
    package=Path(package)
    root=Path(root)
    out=Path(out)
    if out.exists() or out.is_symlink():
        raise GateFailure(f'Output already exists; refusing overwrite: {out}')
    if not (root.is_dir() and package.is_dir()):
        raise GateFailure('Invalid root or package')
    source_base=root/'future_work'/'lrsc_operator_output_v3'
    # Verify old code, never execute or mutate it.
    original={
      'r2':verify_source_manifest(source_base/'p2ac_i1_r2',R2_MANIFEST_SHA256,13),
      'i2_r1':verify_source_manifest(source_base/'p2ac_i2_r1',I2_R1_MANIFEST_SHA256,7),
      'i3':verify_source_manifest(package,None,9),
    }
    contract=json.loads((package/'I3_GATE_CONTRACT_DRAFT.json').read_text(encoding='utf-8'))
    if any(contract[k] for k in ('network_authorized','historical_holdouts_authorized','scientific_preregistration_frozen')) or contract['release_decision']!='NO_GO_FOR_PROSPECTIVE_GET':
        raise GateFailure('Protocol gate is not fail-closed')
    if contract['scheduled_slots_total']!=96 or contract['fixed_slots_per_source']!=32 or contract['fixed_slot_length']!=99:
        raise GateFailure('Protocol fixed population changed')
    import p2ac_i3_transport_candidate as transport
    if set(contract['source_ids'])!=set(transport.SOURCE_URLS):
        raise GateFailure('Source identities diverged')
    # Execute only I3's offline unit tests. No socket connect, DNS lookup or GET.
    cp=subprocess.run([sys.executable,'-B','-m','unittest','discover','-s',str(package/'tests'),'-p','test_*.py','-v'],cwd=str(package),capture_output=True,text=True)
    if cp.returncode!=0 or 'OK' not in cp.stderr:
        raise GateFailure('Offline security tests failed: '+(cp.stdout+cp.stderr)[-6000:])
    m=re.search(r'Ran (\d+) tests',cp.stderr)
    tests=int(m.group(1)) if m else 0
    if tests<33:raise GateFailure('Unexpectedly small regression suite')
    blockers=contract['required_signoffs']
    report={
        'identifier':contract['identifier'],
        'status':'P2AC_I3_P0_OFFLINE_REVIEW_COMPLETE_NOT_PRODUCTION',
        'r2_source_hashes_verified':original['r2'],
        'i2_r1_source_hashes_verified':original['i2_r1'],
        'i3_source_hashes_verified':original['i3'],
        'i3_unit_tests_passed':tests,
        'i3_unit_test_scope':'OFFLINE_HTTP_INJECTION_AND_MOCK_DNS_ONLY',
        'real_network_requests':0,
        'historical_holdouts_accessed':False,
        'prospective_data_accessed':False,
        'scientific_preregistration_frozen':False,
        'production_https_certified':False,
        'crash_safe_custody_certified':False,
        'independent_decoder_certified':False,
        'release_decision':'NO_GO_FOR_PROSPECTIVE_GET',
        'required_signoffs':blockers,
    }
    out.mkdir(parents=True,exist_ok=False)
    result=out/'I3_REVIEW_REPORT.json'
    result.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    log=out/'I3_TESTS_CONSOLE.txt'
    log.write_text(cp.stdout+cp.stderr,encoding='utf-8')
    digest=out/'I3_RESULT_SHA256.txt'
    digest.write_text(''.join(f'{sha(f)}  {f.name}\n' for f in (result,log)),encoding='utf-8')
    print(json.dumps(report,indent=2,sort_keys=True))
    print('PASS: I3 OFFLINE CANDIDATE SECURITY GATE / NOT PRODUCTION')
    print(f'Evidence: {out}')
    print('PROSPECTIVE GET: NOT AUTHORIZED')
    return report

def main():
    ap=argparse.ArgumentParser(description='P2AC-I3-P0 read-only source audit and offline regression, no network')
    ap.add_argument('--package',type=Path,default=Path(__file__).resolve().parent)
    ap.add_argument('--root',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    args=ap.parse_args()
    run_gate(args.package,args.root,args.out)
if __name__=='__main__':main()
