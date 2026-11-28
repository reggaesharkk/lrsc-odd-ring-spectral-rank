"""P2AC I3-P1 loopback-only TLS gate. No public acquisition entrypoint."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import ssl
import subprocess
import sys

P0_PIN='92d2539f820645c6ff6a1218c5ec6159b601d6d3cc3cadff350c6fb4c916157c'
P0_CODE_PIN='b223b87fd2ab6f356c58bcb37b958457c6d5d3b3f2f668c0b2c31e677007279c'

class GateFailure(Exception):pass

def digest(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for block in iter(lambda:f.read(65536),b''):h.update(block)
    return h.hexdigest()

def check_manifest(root,expected_digest=None,expected_count=None):
    root=Path(root)
    if not root.is_dir() or root.is_symlink():raise GateFailure(f'Invalid package root: {root}')
    manifest=root/'SHA256SUMS.txt'
    if not manifest.is_file() or manifest.is_symlink():raise GateFailure('Missing manifest')
    if expected_digest and digest(manifest)!=expected_digest:raise GateFailure('Original P0 manifest checksum changed')
    records={}
    for line in manifest.read_text(encoding='utf-8').splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9_./-]+)',line)
        if not m:raise GateFailure('Malformed manifest line')
        expected,rel=m.groups()
        parts=Path(rel).parts
        if rel in records or rel.startswith('/') or '..' in parts or rel=='SHA256SUMS.txt':
            raise GateFailure('Duplicate or unsafe source path')
        records[rel]=expected
    if expected_count is not None and len(records)!=expected_count:
        raise GateFailure(f'Wrong manifest entry count {len(records)}')
    resolved=root.resolve(strict=True)
    for name,expected in records.items():
        file=root/name
        if file.is_symlink() or any(p.is_symlink() for p in file.parents if p!=resolved and p.is_relative_to(resolved)):
            raise GateFailure('Symlink in source entry')
        if not file.is_file() or not file.resolve().is_relative_to(resolved) or digest(file)!=expected:
            raise GateFailure(f'Missing/tampered source: {name}')
    return len(records)

def run(root,package,out):
    root=Path(root);package=Path(package);out=Path(out)
    if out.exists() or out.is_symlink():raise GateFailure('Result directory exists, no overwrite')
    p0=root/'future_work'/'lrsc_operator_output_v3'/'p2ac_i3_p0'
    checked_p0=check_manifest(p0,P0_PIN,9)
    if digest(p0/'p2ac_i3_transport_candidate.py')!=P0_CODE_PIN:
        raise GateFailure('Pinned original P0 transport source mismatch')
    checked_p1=check_manifest(package,expected_count=14)
    env=os.environ.copy()
    env['LRSC_I3_P0_VERIFIED_DIR']=str(p0)
    env['PYTHONDONTWRITEBYTECODE']='1'
    cp=subprocess.run([sys.executable,'-B','-m','unittest','discover','-s',str(package/'tests'),
                       '-p','test_i3_p1*.py','-v'],cwd=str(package),env=env,
                       capture_output=True,text=True,timeout=90)
    full=cp.stdout+cp.stderr
    m=re.search(r'^Ran (\d+) tests',full,re.M)
    if cp.returncode or not m or int(m.group(1))!=22 or not re.search(r'^OK\s*$',full,re.M) or 'skipped=' in full:
        raise GateFailure('Local TLS fault suite FAILED:\n'+full[-10000:])
    report={
      'identifier':'LRSC_V3_P2AC_I3_P1_LOOPBACK_NATIVE_TLS_2026_11_23',
      'scope':'ONLY_127.0.0.1_EGRESS_INTERCEPTED_P0_CLASS_WITH_TEST_CA',
      'status':'LOCAL_ONLY_TLS_FAULT_SUITE_PASSED_NOT_PRODUCTION',
      'local_tls_tests_run':22,'local_tls_tests_passed':22,'local_tls_tests_skipped':0,
      'p0_pinned_source_files_verified':checked_p0,
      'p1_source_fixture_files_verified':checked_p1,
      'original_p0_transport_sha256':P0_CODE_PIN,
      'python':sys.version.split()[0],
      'openssl':ssl.OPENSSL_VERSION,
      'platform':platform.platform(),
      'external_network_calls_intended':0,
      'loopback_tls_server_used':True,
      'certificate_private_keys':'INSECURE_PUBLIC_TEST_KEYS_ONLY',
      'trusted_ca_injection':'TEST_PROCESS_ONLY_NO_SYSTEM_CA_INSTALL',
      'original_acquire_live_remains_disabled':True,
      'production_https_certified':False,
      'durable_failed_attempt_journal_certified':False,
      'scientific_preregistration_frozen':False,
      'historical_holdouts_accessed':False,
      'prospective_data_accessed':False,
      'release_decision':'NO_GO_FOR_PROSPECTIVE_GET',
      'next_gates':['I3-01 numerical source-domain approval','I3-03 complete failed-attempt journal and crash recovery',
                    'I3-04 decoder/native closure','I3-05 LRSC-off matched ablation',
                    'I3-06 scientific inference','I3-07 freeze + explicit authorization'],
      'note':'22 tests exercise original P0 TLS class via loopback socket interception; public DNS/TLS and custody integration are not certified.'
    }
    out.mkdir(parents=True,exist_ok=False)
    report_file=out/'I3_P1_TLS_REPORT.json'
    log_file=out/'I3_P1_TLS_TESTS_CONSOLE.txt'
    hashes_file=out/'I3_P1_EVIDENCE_SHA256.txt'
    report_file.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    log_file.write_text(full,encoding='utf-8')
    hashes_file.write_text(''.join(f'{digest(f)}  {f.name}\n' for f in (report_file,log_file)),encoding='ascii')
    print(json.dumps(report,indent=2,sort_keys=True))
    print('PASS: I3-P1 LOCAL TLS FAULT TESTS 22/22; P0 LIVE ACQUISITION STILL DISABLED')
    print('Evidence: '+str(out))
    return report

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--root',required=True,type=Path)
    ap.add_argument('--package',default=Path(__file__).resolve().parent,type=Path)
    ap.add_argument('--out',required=True,type=Path)
    args=ap.parse_args()
    run(args.root,args.package,args.out)
