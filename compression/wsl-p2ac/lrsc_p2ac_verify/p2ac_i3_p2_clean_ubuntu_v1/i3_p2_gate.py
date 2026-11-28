"""Offline P2AC-I3-P2 verification gate. No networking, no R2 mutation."""
from __future__ import annotations
import argparse
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
import i3_p2_custody as custody


def hash_file(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def verify_manifest(pkg):
    manifest=pkg/'SHA256SUMS.txt'
    expected={}
    for line in manifest.read_text(encoding='ascii').splitlines():
        digest, sep, rel = line.partition('  ')
        if (not sep or len(digest)!=64 or any(c not in '0123456789abcdef' for c in digest)
            or not rel or rel in expected or Path(rel).is_absolute() or '..' in Path(rel).parts):
            raise RuntimeError('invalid P2 source manifest')
        expected[rel]=digest
    actual={p.relative_to(pkg).as_posix() for p in pkg.rglob('*') if p.is_file()}
    if actual-{'SHA256SUMS.txt'} != set(expected):
        raise RuntimeError('P2 package file set differs from manifest')
    for rel,digest in expected.items():
        p=pkg/rel
        if p.is_symlink() or hash_file(p)!=digest:
            raise RuntimeError('P2 package content mismatch: '+rel)
    return len(expected)


def verify_upstream(root, pkg):
    pins=json.loads((pkg/'SOURCE_PINS.json').read_text(encoding='utf-8'))
    counts={}
    base=root/'future_work'/'lrsc_operator_output_v3'
    for key in ('p0','p1'):
        obj=pins[key]
        folder=base/obj['relative_package']
        for rel,expect in obj['files'].items():
            path=folder/rel
            if not path.is_file() or path.is_symlink() or hash_file(path)!=expect:
                raise RuntimeError('Upstream source identity mismatch: '+str(path))
        counts[key]=len(obj['files'])
    return counts


def test_suite(pkg):
    # Avoid subprocess Python compiling source files into the immutable package.
    loader=unittest.TestLoader()
    suite=loader.discover(str(pkg/'tests'), pattern='test_*.py', top_level_dir=str(pkg))
    capture=io.StringIO()
    runner=unittest.TextTestRunner(stream=capture, verbosity=2)
    result=runner.run(suite)
    return result, capture.getvalue()


def run_demo(out):
    demo=out/'I3_P2_OFFLINE_DEMO'
    demo.mkdir(mode=0o700)
    result_ok=custody.attempt_injected(demo, 'appliance_energy_374', [b'ARTIFICIAL,NOT_REAL_DATA\n', b'0,1,2\n'])
    result_bad=custody.attempt_injected(demo, 'metro_traffic_492', [], simulate_header_failure=True)
    orphan=custody.begin(demo, 'bike_hourly_275')
    try:
        custody.write_offline_body(orphan, [b'EXPERIMENTAL'], interrupt_at='after_body_fsync')
    except custody.SimulatedInterruption:
        pass
    scan=custody.scan(demo)
    if (result_ok['status']!='COMPLETE' or result_bad['status']!='FAILED'
        or scan['counts'] != {'COMPLETE':1,'FAILED':1,'ORPHAN':1,'INVALID':0}):
        raise RuntimeError('offline custody demo failed to classify terminal/orphan attempts')
    return scan


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',required=True, type=Path)
    parser.add_argument('--package',required=True, type=Path)
    parser.add_argument('--out',required=True,type=Path)
    args=parser.parse_args()
    pkg=args.package.resolve(strict=True)
    root=args.root.resolve(strict=True)
    manifest_count=verify_manifest(pkg)
    upstream=verify_upstream(root,pkg)
    result,console=test_suite(pkg)
    if not result.wasSuccessful():
        print(console)
        raise RuntimeError('P2 custody tests failed')
    if result.testsRun != 33:
        raise RuntimeError('P2 custody test count mismatch')
    out=args.out
    if out.exists():
        raise RuntimeError('Refusing overwrite of existing P2 output')
    out.mkdir(parents=True)
    (out/'I3_P2_TESTS_CONSOLE.txt').write_text(console,encoding='utf-8')
    try:
        demo=run_demo(out)
        report={
            'identifier':'LRSC_V3_P2AC_I3_P2_OFFLINE_CUSTODY_REVIEW_2026_11_23',
            'status':'I3_P2_PROCESS_INTERRUPTION_TESTS_PASSED_NOT_PRODUCTION',
            'scope':'OFFLINE_INJECTED_BYTES_ONLY_NO_NETWORK',
            'p2_source_files_verified':manifest_count,
            'upstream_source_pins_verified':upstream,
            'tests_run':result.testsRun,
            'tests_passed':result.testsRun - len(result.skipped),
            'tests_skipped':len(result.skipped),
            'skipped_test_details':[[str(test),str(reason)] for test,reason in result.skipped],
            'demo_counts':demo['counts'],
            'demo_is_synthetic':True,
            'public_network_requests':0,
            'live_transport_integrated':False,
            'durable_power_loss_certified':False,
            'malicious_writer_protection_certified':False,
            'complete_failed_attempt_journal_certified':False,
            'historical_holdouts_accessed':False,
            'preregistration_frozen':False,
            'prospective_acquisition_authorized':False,
            'release_decision':'NO_GO_FOR_PROSPECTIVE_GET',
            'next_gates':[
                'Independent review of root ownership, TOCTOU, ACL/reparse and trusted write-once storage',
                'Independent power-loss and network-event integration review with durable attempt journal',
                'Numeric/source-domain policy, native decoder closure and matched LRSC-off ablation',
                'Scientific preregistration, signed source URLs and explicit acquisition authorization'
            ],
        }
        (out/'I3_P2_REVIEW_REPORT.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n',encoding='utf-8')
        lines=[]
        for fname in ('I3_P2_REVIEW_REPORT.json','I3_P2_TESTS_CONSOLE.txt'):
            lines.append(hash_file(out/fname)+'  '+fname)
        (out/'I3_P2_RESULT_SHA256.txt').write_text('\n'.join(lines)+'\n', encoding='ascii')
    except BaseException:
        print('I3-P2 output incomplete; preserve the directory for investigation.')
        raise
    print(json.dumps(report,indent=2,sort_keys=True))
    print('PASS: I3-P2 OFFLINE CUSTODY + PROCESS INTERRUPTION REVIEW')
    print('EVIDENCE:',out)
    print('NO LIVE ACQUISITION AUTHORIZED')

if __name__=='__main__':
    main()
