#!/usr/bin/env python3
"""P2AC-I2 independent offline evidence audit. READ-ONLY on all historical files.

Checks existing Windows and Ubuntu R2 outputs; writes ONLY to a new --output
folder. Makes no HTTP requests, imports no codec implementation, changes no
historical source. This cannot authorize acquisition or certify a live transport.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import shutil

METHODS = (
    'p2m_frozen', 'raw_fp64', 'raw_fp32', 'dense_fp16_zlib',
    'dense_fp16_zstd', 'generic_identity_sparse', 'generic_support_matched',
)
SOURCES = ('appliance_energy_374','bike_hourly_275','metro_traffic_492')
EXPECTED_DECODER_SHA256 = '0fd946ed4ec238de7e76ca110a5b7693b727290f39ebdeaecdb6e54e7fe39616'
EXPECTED_R2_MANIFEST_SHA256 = '554509ff34d76f96fcfab95aed80c9c1d5da867c426b04c500805c04bc9a4e70'
MANIFEST_RX = re.compile(r'([0-9a-fA-F]{64})  ([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*)\Z')
HEX64 = re.compile(r'[0-9a-fA-F]{64}\Z')
TARGET_FILES = ('p2ac_cases.csv','p2ac_slots.csv','p2ac_target_sha256.csv')

class AuditFailure(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise AuditFailure(message)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for buf in iter(lambda: f.read(1024 * 1024), b''):
            h.update(buf)
    return h.hexdigest()


def load_json(path):
    return json.loads(Path(path).read_text('utf-8-sig'))


def load_csv(path):
    with Path(path).open('r',encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def checked_relative(base, relative):
    require(isinstance(relative,str) and MANIFEST_RX.fullmatch('0'*64+'  '+relative) is not None,
            f'Unsafe evidence path: {relative!r}')
    require(all(part not in ('.','..') and not part.startswith('.')
                for part in relative.split('/')),f'Unsafe relative path: {relative}')
    root = Path(base).resolve(strict=True)
    node = root
    for part in relative.split('/'):
        node = node / part
        require(not node.is_symlink(),f'Symlink not permitted in evidence: {relative}')
    dest = node.resolve(strict=True)
    require(dest.is_relative_to(root) and dest.is_file(), f'Outside/missing file: {relative}')
    return dest


def check_manifest(folder, name, expected_count):
    path = Path(folder) / name
    require(path.is_file(),f'Missing manifest: {path}')
    lines = path.read_text('utf-8-sig').splitlines()
    require(len(lines)==expected_count,
            f'Wrong {name} entry count: {len(lines)}, expected {expected_count}')
    entries={}
    for line in lines:
        m=MANIFEST_RX.fullmatch(line)
        require(m is not None,f'Malformed manifest line: {line[:80]}')
        hexd,rel=m.groups()
        require(rel not in entries,f'Duplicate evidence path: {rel}')
        src=checked_relative(folder,rel)
        require(digest(src)==hexd.lower(),f'Evidence hash mismatch: {src}')
        entries[rel]=hexd.lower()
    return entries


def int_field(item, name):
    val = item[name]
    require(isinstance(val,str) and re.fullmatch(r'[0-9]+', val) is not None,
            f'Invalid integer field {name}: {val!r}')
    return int(val)


def compare_json_strict(a,b,where='$'):
    """Type-sensitive comparison, returns the first mismatch path or None."""
    if type(a) is not type(b):
        return where+':type'
    if isinstance(a,dict):
        if a.keys()!=b.keys():
            return where+':keys'
        for key in a:
            mismatch=compare_json_strict(a[key],b[key],where+'.'+str(key))
            if mismatch:return mismatch
        return None
    if isinstance(a,list):
        if len(a)!=len(b):return where+':length'
        for i,(x,y) in enumerate(zip(a,b)):
            mismatch=compare_json_strict(x,y,f'{where}[{i}]')
            if mismatch:return mismatch
        return None
    return None if a==b else where


def inspect_output(folder):
    folder=Path(folder).resolve(strict=True)
    evidence=check_manifest(folder,'P2AC_EVIDENCE_SHA256.txt',26)
    for name in TARGET_FILES + (
        'P2AC_METRICS.json','P2AC_SUMMARY.json','P2AC_CAPTURE_LEDGER.json','P2AC_TESTS_CONSOLE.txt'):
        require(name in evidence,f'File absent from evidence manifest: {name}')
    summary=load_json(folder/'P2AC_SUMMARY.json')
    expected={
        'tests':'71/71','codec_streams':'665/665','p2y_sha256_replayed':'665/665',
        'corruption_rejections':'665/665','synthetic_captures':'3/3',
        'fixed_slots':'96/96','valid_slots':95,'excluded_slots':1,
        'GET_requests':0,'HEAD_requests':0,
        'historical_holdouts_accessed':False,'preregistration_frozen':False,
        'production_approved':False,
    }
    for k,v in expected.items():
        require(k in summary and type(summary[k]) is type(v) and summary[k]==v,
                f'Invalid summary acceptance field {k}: {summary.get(k)!r}')
    require(summary.get('status')=='P2AC_I1_R2_COMPLETE_SYNTHETIC_INTEGRATION_NOT_FINAL',
            'Unknown/unauthorized run status')
    log=(folder/'P2AC_TESTS_CONSOLE.txt').read_text('utf-8-sig')
    require('Ran 71 tests' in log and re.search(r'(?m)^OK\s*$',log) is not None and 'FAILED' not in log,
            '71-test transcript not successful')
    slots=load_csv(folder/'p2ac_slots.csv')
    cases=load_csv(folder/'p2ac_cases.csv')
    targets=load_csv(folder/'p2ac_target_sha256.csv')
    require(len(slots)==96 and len(cases)==665 and len(targets)==96,
            'Slot/case/target counts inconsistent')
    keyed={}
    for r in slots:
        source=r['source'];i=int_field(r,'slot')
        require(source in SOURCES and 0<=i<32 and (source,i) not in keyed,
                'Unknown or duplicated slot')
        require(int_field(r,'start_row')==99*i, 'Fixed slot offset changed')
        require(r['status'] in ('VALID','EXCLUDED'), 'Invalid status')
        require(int_field(r,'invalid_values')>=0 and int_field(r,'missing_rows')>=0,
                'Invalid exclusion accounting')
        keyed[(source,i)]=r
    require(set(keyed)=={(s,i) for s in SOURCES for i in range(32)},
            'Fixed population incomplete')
    valid={k for k,r in keyed.items() if r['status']=='VALID'}
    require(len(valid)==95 and (SOURCES[1],1) not in valid,
            'Historical synthetic eligibility changed')
    for r in slots:
        key=(r['source'],int(r['slot']))
        zero_flag=r['zero_target'].lower()
        if key in valid:
            require(zero_flag in ('true','false'),'Invalid valid-slot zero-target flag')
        else:
            require(zero_flag=='','Excluded slot must not assert a zero target')
    target_keys=set()
    for r in targets:
        key=r['source'],int_field(r,'slot')
        require(key in keyed and key not in target_keys,'Target key missing/duplicated')
        require(int_field(r,'start_row')==99*key[1],'Target offset changed')
        require(r['status']==keyed[key]['status'],'Target status disagreement')
        sha=r['target_sha256']
        require((HEX64.fullmatch(sha) is not None) if key in valid else sha=='',
                'Invalid target SHA for eligibility')
        target_keys.add(key)
    require(target_keys==set(keyed), 'Incomplete target population')
    records=set();totals={m:0 for m in METHODS};by_slot={}
    for r in cases:
        key=(r['source'],int_field(r,'slot'),r['method'])
        require(key[:2] in valid and key[2] in METHODS and key not in records,
                'Missing/duplicate/mismatched codec record')
        require(int_field(r,'start_row')==99*key[1], 'Codec offset changed')
        n=int_field(r,'encoded_bytes')
        require(n>0 and HEX64.fullmatch(r['stream_sha256']) is not None,
                'Invalid encoded bytes or stream digest')
        error=float(r['relative_l2'])
        require(math.isfinite(error) and 0<=error<=0.001,
                'Reconstruction tolerance exceeded')
        records.add(key);totals[key[2]]+=n
        by_slot[(key[0],key[1],key[2])]=n
    require(records=={(s,i,m) for s,i in valid for m in METHODS},
            'Seven-method population incomplete')
    metrics=load_json(folder/'P2AC_METRICS.json')
    require(metrics['allocated_slots']==96 and metrics['eligible_slots']==95
            and metrics['excluded_slots']==1 and metrics['streams']==665,
            'Metric population mismatch')
    require(metrics['serialized_bytes_by_method']==totals,'Method totals drift')
    saving=totals['dense_fp16_zlib']-totals['p2m_frozen']
    require(metrics['primary_saved_bytes']==saving,'Primary byte contrast drift')
    # Independently recompute per-source paired totals and win/tie/loss counts.
    for source in SOURCES:
        diffs=[by_slot[(source,i,'dense_fp16_zlib')]-by_slot[(source,i,'p2m_frozen')]
               for s,i in valid if s==source]
        m=metrics['per_source'][source]
        require(m['eligible_slots']==len(diffs) and
                m['excluded_slots']==32-len(diffs) and
                m['paired_saved_bytes']==sum(diffs) and
                m['wins']==sum(d>0 for d in diffs) and
                m['ties']==sum(d==0 for d in diffs) and
                m['losses']==sum(d<0 for d in diffs),
                'Per-source paired metrics mismatch: '+source)
    ledger=load_json(folder/'P2AC_CAPTURE_LEDGER.json')
    require(isinstance(ledger,list) and len(ledger)==3,'Three synthetic receipts required')
    receipts={}
    for rec in ledger:
        source=rec['source_id']
        require(source in SOURCES and source not in receipts,'Invalid ledger source')
        require(rec['origin']=='INJECTED_TEST_RESPONSE_ONLY' and
                rec['live_network_used'] is False and
                rec['preregistration_frozen'] is False,
                'Claimed prospective acquisition in mock ledger')
        archive=checked_relative(folder,f'synthetic_captures/{source}/archive.zip')
        md=checked_relative(folder,f'synthetic_captures/{source}/metadata.json')
        require(digest(archive)==rec['sha256'] and
                archive.stat().st_size==rec['body_length'],
                'Capture byte hash/length inconsistent')
        require(compare_json_strict(load_json(md),rec) is None,
                'Capture metadata differs from ledger')
        receipts[source]=rec
    require(set(receipts)==set(SOURCES),'Capture source population incomplete')
    return {'manifest_files':len(evidence),'cases':len(cases),'slots':len(slots),
            'valid':len(valid),'excluded':len(keyed)-len(valid),
            'method_totals':totals,'primary_saved_bytes':saving,
            'metrics':metrics,'capture_ledger':ledger,'summary':summary}


def audit(root,workspace,windows_result,linux_result):
    root=Path(root).resolve(strict=True)
    workspace=Path(workspace).resolve(strict=True)
    require(digest(workspace/'SHA256SUMS.txt')==EXPECTED_R2_MANIFEST_SHA256,
            'R2 package source manifest changed; different version requires a new audit')
    r2=check_manifest(workspace,'SHA256SUMS.txt',13)
    base=root/'results/lrsc_operator_output_v3'
    future=root/'future_work/lrsc_operator_output_v3'
    historical={
        'P2X':(base/'p2x_ingestion_preflight','P2X_EVIDENCE_SHA256.txt',9),
        'P2R':(base/'p2r_preacquisition','P2R_EVIDENCE_SHA256.txt',8),
        'P2T':(base/'p2t_evaluator_dryrun','P2T_EVIDENCE_SHA256.txt',9),
        'P2Y':(base/'p2y_integrated_mock','P2Y_EVIDENCE_SHA256.txt',12),
        'P2AB':(base/'p2ab_transport_dryrun','P2AB_EVIDENCE_SHA256.txt',20),
    }
    historical_counts={name:len(check_manifest(*args)) for name,args in historical.items()}
    p2o=base/'p2o_candidate_snapshot'
    qsrc=future/'comparator_p2q'
    qlock=load_json(historical['P2R'][0]/'P2R_STAGE_SUMMARY.json')['p2q_source_lock']
    require(isinstance(qlock,dict) and len(qlock)==10,'P2Q source lock shape invalid')
    for rel,sha in qlock.items():
        require(isinstance(sha,str) and HEX64.fullmatch(sha) is not None,
                f'P2Q source hash malformed: {rel}')
        require(digest(checked_relative(qsrc,rel))==sha.lower(),
                f'P2Q source drift: {rel}')
    refs={
        'p2x_ingest.py':historical['P2X'][0]/'p2x_ingest.py',
        'p2r_ingest_transform.py':historical['P2R'][0]/'p2r_ingest_transform.py',
        'p2t_eval_core.py':historical['P2T'][0]/'p2t_eval_core.py',
        'p2y_core.py':historical['P2Y'][0]/'p2y_core.py',
        'p2y_fixtures.py':historical['P2Y'][0]/'p2y_fixtures.py',
        'p2m_encoder.py':p2o/'frozen_p2m_package/lrsc_p2m/encoder.py',
        'p2y_cases.csv':historical['P2Y'][0]/'p2y_cases.csv',
        'p2y_slots.csv':historical['P2Y'][0]/'p2y_slots.csv',
        'P2Y_REPORT.json':historical['P2Y'][0]/'P2Y_REPORT.json',
    }
    pins=load_json(workspace/'PINNED_COMPONENT_SHA256.json')
    require(set(pins)==set(refs),'P2AC R2 source pin identities changed')
    for name,path in refs.items():
        require(isinstance(pins[name],str) and HEX64.fullmatch(pins[name]) is not None
                and digest(path)==pins[name].lower(), f'Pinned source drift: {name}')
    require(digest(workspace/'p2ac_transport.py')==
            '867cd24cd21239a25c7ce0f338ac14cd782da11bb5b3f208790f5a8d2354f84d',
            'Audited transport version changed; new audit required')
    require(digest(workspace/'p2ac_stage.py')==
            'd14dbe763f0e5614de9a2a09409da6579b9b5f13b04506687ddf363f668216e8',
            'Audited runner version changed; new audit required')
    # Independent P2M decoder pin; R2's nine-asset lock did not directly pin it.
    decoder=p2o/'frozen_p2m_package/lrsc_p2m/decoder.py'
    require(decoder.is_file() and digest(decoder)==EXPECTED_DECODER_SHA256,
            'P2M decoder missing or changed; P2O lock not satisfied')
    win=inspect_output(windows_result)
    lin=inspect_output(linux_result)
    for rel in TARGET_FILES:
        require((Path(windows_result)/rel).read_bytes()==(Path(linux_result)/rel).read_bytes(),
                'Cross-platform byte difference: '+rel)
    require(compare_json_strict(win['metrics'],lin['metrics']) is None,
            'Cross-platform semantic metric difference')
    require(compare_json_strict(win['capture_ledger'],lin['capture_ledger']) is None,
            'Cross-platform custody metadata difference')
    require(win['method_totals']==lin['method_totals'], 'Encoded byte totals differ')
    return {
        'status':'P2AC_I2_OFFLINE_EVIDENCE_AND_SOURCE_REVIEW_PASSED_NOT_PRODUCTION',
        'audit_scope':'Two existing R2 results; no rerun, no network, no holdouts',
        'r2_source_hashes_verified':len(r2),
        'original_prior_manifest_hashes_verified':historical_counts,
        'p2q_source_hashes_verified':len(qlock),
        'nine_r2_component_pins_verified':len(pins),
        'p2m_decoder_sha256_verified':EXPECTED_DECODER_SHA256,
        'windows_evidence_hashes_verified':win['manifest_files'],
        'ubuntu_evidence_hashes_verified':lin['manifest_files'],
        'cases_per_platform':win['cases'],'slots':win['slots'],
        'eligible_slots':win['valid'],'excluded_slots':win['excluded'],
        'byte_identical_csvs':list(TARGET_FILES),
        'metrics_json_semantically_identical':True,
        'synthetic_capture_ledgers_semantically_identical':True,
        'primary_synthetic_saved_bytes':win['primary_saved_bytes'],
        'codec_total_bytes':win['method_totals'],
        'real_network_requests_reported':0,
        'independent_native_decoder_certified':False,
        'production_https_transport_implemented':False,
        'archive_crash_safe_immutability_certified':False,
        'scientific_preregistration_frozen':False,
        'prospective_acquisition_authorized':False,
        'release_decision':'NO_GO_FOR_PROSPECTIVE_GET',
        'required_open_gates':[
            'Independently review approved URLs, TLS/proxy/DNS behavior, timeouts, redirect and retry rules, complete failed-attempt custody and crash recovery in an actual live transport implementation',
            'Independently approve exact-decimal source-domain and sentinel policies',
            'Review P2M/P2Q decoder independence and native dependency fingerprints',
            'Prespecify slot exclusion/missingness, group dependence, zero-target strata, inference and cross-codec selection overhead',
            'Freeze signed protocol and obtain explicit first-acquisition authorization',
        ],
    }


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',required=True)
    ap.add_argument('--r2-work',required=True)
    ap.add_argument('--windows-result',required=True)
    ap.add_argument('--ubuntu-result',required=True)
    ap.add_argument('--output',required=True)
    ap.add_argument('--test-log',required=False,help='Fresh I2 unit-test output from the same run')
    a=ap.parse_args()
    output=Path(a.output).expanduser()
    require(not output.exists() and not output.is_symlink(),'Audit output exists; refusing overwrite')
    result=audit(a.root,a.r2_work,a.windows_result,a.ubuntu_result)
    output.mkdir(parents=True,exist_ok=False)
    report=output/'P2AC_I2_AUDIT_RESULT.json'
    report.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    logs=[report]
    if a.test_log:
        log_path=Path(a.test_log)
        log_text=log_path.read_text('utf-8-sig')
        require('Ran 13 tests' in log_text and re.search(r'(?m)^OK\s*$',log_text) is not None and 'FAILED' not in log_text,
                'I2 auditor test log did not pass')
        dest_log=output/'P2AC_I2_TESTS_CONSOLE.txt'
        shutil.copyfile(log_path,dest_log)
        logs.append(dest_log)
    manifest=output/'P2AC_I2_RESULT_SHA256.txt'
    manifest.write_text(''.join(f'{digest(p)}  {p.name}\n' for p in logs),encoding='utf-8')
    print(json.dumps(result,indent=2,sort_keys=True))
    print('PASS: I2 OFFLINE SOURCE + EVIDENCE REVIEW; NO PROSPECTIVE ACQUISITION AUTHORIZED')
    print('Evidence written:',output)

if __name__=='__main__':main()
