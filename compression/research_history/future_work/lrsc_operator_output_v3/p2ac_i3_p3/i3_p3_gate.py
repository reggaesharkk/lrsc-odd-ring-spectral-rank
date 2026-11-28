"""I3-P3 local-only BUFFERED transport/custody integration gate; NO acquisition CLI."""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import io
import json
from pathlib import Path, PurePosixPath
import stat
import sys
import tempfile
import unittest
import zipfile

UPSTREAM = {
    'P0': 'bdbee14ab79b813613178e632a9a2c6b9755c2c8b98852db0ebd1f6c3ab26a42',
    'P1': '26ed8fe2b55b7b3a236f009d5fd460068444b4574e311765330b2d2ebef7ae79',
    'P2': '1381a7c7f0908d2c74058edf6c77483691529e63af1a57a9d8fe321ecb866ed9',
}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def check_manifest(folder):
    manifest = folder/'SHA256SUMS.txt'
    entries = {}
    for line in manifest.read_text(encoding='ascii').splitlines():
        digest, sep, name = line.partition('  ')
        if not sep or not name or name in entries or len(digest) != 64:
            raise RuntimeError('Invalid P3 manifest entry')
        entries[name] = digest
    for name,digest in entries.items():
        p=PurePosixPath(name)
        if p.is_absolute() or '..' in p.parts or '\\' in name:
            raise RuntimeError('Unsafe manifest path')
        if not (folder/name).is_file() or sha((folder/name).read_bytes()) != digest:
            raise RuntimeError('P3 package source hash mismatch: '+name)
    return len(entries)


def check_and_extract(zip_path, dest, expected):
    if sha(zip_path.read_bytes()) != expected:
        raise RuntimeError('Frozen upstream ZIP digest mismatch: '+zip_path.name)
    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
        if len(names) != len(set(names)) or 'SHA256SUMS.txt' not in names:
            raise RuntimeError('Duplicate/missing ZIP entry')
        if any(PurePosixPath(n).is_absolute() or '..' in PurePosixPath(n).parts
               or '\\' in n or (z.getinfo(n).external_attr >> 16) & stat.S_IFMT(0o170000) == stat.S_IFLNK
               for n in names):
            raise RuntimeError('Unsafe ZIP entry')
        raw = z.read('SHA256SUMS.txt').decode('ascii')
        pins = {}
        for line in raw.splitlines():
            digest, sep, name=line.partition('  ')
            if not sep or name in pins or len(digest) != 64:
                raise RuntimeError('Bad upstream manifest')
            pins[name]=digest
        if set(pins) != set(names)-{'SHA256SUMS.txt'}:
            raise RuntimeError('Frozen upstream ZIP/manifest inventory mismatch')
        for name,digest in pins.items():
            if sha(z.read(name)) != digest:
                raise RuntimeError('Frozen upstream member digest mismatch')
        z.extractall(dest)
    return len(pins)


def load_file(name, path):
    spec=importlib.util.spec_from_file_location(name, path)
    mod=importlib.util.module_from_spec(spec)
    sys.modules[name]=mod
    spec.loader.exec_module(mod)
    return mod


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--package',required=True)
    ap.add_argument('--out',required=True)
    a=ap.parse_args()
    package=Path(a.package).resolve()
    out=Path(a.out).resolve()
    if out.exists():
        raise RuntimeError('Results directory already exists; refusing overwrite')
    n=check_manifest(package)
    if json.loads((package/'UPSTREAM_SOURCE_ZIP_SHA256.json').read_text()) != UPSTREAM:
        raise RuntimeError('Upstream source pin JSON mismatch')
    with tempfile.TemporaryDirectory(prefix='lrsc_i3_p3_') as td:
        root=Path(td)
        pins={}
        for name,digest in UPSTREAM.items():
            target=root/name
            target.mkdir()
            pins[name]=check_and_extract(package/'upstream'/f'{name}.zip',target,digest)
        p0=load_file('p2ac_i3_transport_candidate', root/'P0'/'p2ac_i3_transport_candidate.py')
        # The P1 fixture is a TEST-ONLY instrument, with deliberately published keys.
        p1=load_file('i3_p1_local_tls_fixture',root/'P1'/'i3_p1_local_tls_fixture.py')
        p2=load_file('i3_p2_custody',root/'P2'/'i3_p2_custody.py')
        bridge_mod=load_file('i3_p3_local_bridge',package/'i3_p3_local_bridge.py')
        tests_mod=load_file('i3_p3_tests',package/'i3_p3_tests.py')
        suite=tests_mod.make_suite(p0,p1,p2,bridge_mod.BufferOnlyLoopbackBridge)
        stdout=io.StringIO()
        result=unittest.TextTestRunner(stream=stdout,verbosity=2).run(suite)
        log=stdout.getvalue()
        print(log)
        if not result.wasSuccessful() or result.skipped:
            raise RuntimeError('I3-P3 tests failed or skipped')
        if result.testsRun != 23:
            raise RuntimeError('Unexpected P3 test count')
    # Artifact outputs written only after all evidence and tests pass.
    report={
        'identifier':'LRSC_V3_I3_P3_BUFFERED_LOOPBACK_CUSTODY_REVIEW_2026_11_23',
        'status':'OFFLINE_BUFFERED_LOOPBACK_INTEGRATION_PASSED_NOT_PRODUCTION',
        'scope':'LOCAL_127_0_0_1_TLS_WITH_TEST_CA_ONLY',
        'upstream_package_sha256_verified':UPSTREAM,
        'upstream_member_hashes_verified':pins,
        'p3_source_hashes_verified':n,
        'tests_run':result.testsRun,'tests_passed':result.testsRun,'tests_skipped':0,
        'scientific_archive_validated':False,
        'real_source_data_acquired':False,
        'historical_holdouts_accessed':False,
        'external_network_requests_intended':0,
        'public_acquire_live_enabled':False,
        'stream_to_journal_integrated':False,
        'complete_network_attempt_journal_certified':False,
        'hardware_power_loss_certified':False,
        'malicious_writer_security_certified':False,
        'native_decoder_independent':False,
        'lrsc_off_ablation_implemented':False,
        'preregistration_frozen':False,
        'release_decision':'NO_GO_FOR_PROSPECTIVE_GET',
        'next_priority':'Finalize scientific numeric/source policy and LRSC-off matched ablation before prospective data'
    }
    out.mkdir(parents=True,exist_ok=False)
    artifacts={'I3_P3_TESTS_CONSOLE.txt':log,
               'I3_P3_REVIEW_REPORT.json':json.dumps(report,sort_keys=True,indent=2)+'\n'}
    for fn,content in artifacts.items():
        (out/fn).write_text(content,encoding='utf-8')
    (out/'I3_P3_RESULT_SHA256.txt').write_text(''.join(f'{sha((out/fn).read_bytes())}  {fn}\n' for fn in sorted(artifacts)),encoding='ascii')
    print('PASS: I3-P3 LOCAL TLS -> BUFFERED CUSTODY 23/23; NO PUBLIC ACQUISITION')
    print('EVIDENCE:',out)
    print('NOT PRODUCTION: STREAMED JOURNAL / POWER LOSS / PREREGISTRATION STILL OPEN')

if __name__=='__main__':
    main()
