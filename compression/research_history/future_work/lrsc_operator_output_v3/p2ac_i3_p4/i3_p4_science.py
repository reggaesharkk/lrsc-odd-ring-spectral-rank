"""I3-P4 historical scientific attribution audit; no codec runtime and no network.
Re-analyzes previously explored 142 P2H/P2J operator outputs and synthetic P2Y fixtures.
Not an LRSC-off ablation. Not a preregistered prospective result.
"""
from __future__ import annotations
import argparse,csv,hashlib,json,math,os,re,sys,unittest
from pathlib import Path
from collections import Counter,defaultdict

SOURCES_HIST={'european_stock_indices':72,'seattle_weather':56,'mauna_loa_co2':14}
SOURCES_SYN={'appliance_energy_374','bike_hourly_275','metro_traffic_492'}
METHODS={'p2m_frozen','raw_fp64','raw_fp32','dense_fp16_zlib','dense_fp16_zstd','generic_identity_sparse','generic_support_matched'}

def require(ok,msg):
    if not ok:raise ValueError(msg)

def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def verify_inputs(root):
    pins=json.loads((root/'PINNED_INPUT_SHA256.json').read_text(encoding='utf-8-sig'))
    require(len(pins)==8,'Exactly eight scientific source files are required')
    for name,hexvalue in pins.items():
        require(re.fullmatch(r'[\w.-]+',name) is not None and name not in ('.','..'),'Invalid source name')
        path=root/name
        require(path.is_file() and not path.is_symlink() and digest(path)==hexvalue,'Source file checksum mismatch: '+name)
    return len(pins)

def load_rows(p):
    with p.open(newline='',encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))

def analyze_history(root):
    rows=load_rows(root/'p2h_cases.csv');jrows=load_rows(root/'p2j_cases.csv')
    report=json.loads((root/'p2h_summary.json').read_text('utf-8-sig'))
    jreport=json.loads((root/'p2j_summary.json').read_text('utf-8-sig'))
    require(len(rows)==len(jrows)==142,'Historical population not exactly 142')
    counts=Counter(r['source'] for r in rows)
    require(dict(counts)==SOURCES_HIST,'Historical source/window counts differ')
    require([int(r['index']) for r in rows]==list(range(142)),'Historical index order differs')
    require([int(r['index']) for r in jrows]==list(range(142)),'P2J index order differs')
    require(report['final_windows_evaluated']==0 and jreport['final_holdout_cases_evaluated']==0,'Historical final holdouts must be untouched')
    totals={k:sum(int(r[k]) for r in rows) for k in ['conventional_bytes','two_mode_bytes','exhaustive_bytes']}
    require(totals=={'conventional_bytes':16524,'two_mode_bytes':12251,'exhaustive_bytes':12169},'Historical byte totals unexpectedly changed')
    require(totals['two_mode_bytes']==jreport['replayed_bytes'],'P2J replay differs')
    modecount=Counter(r['two_mode_mode'] for r in rows)
    require(modecount=={'P2C:index':117,'P2B:dense_fp16_zlib':25},'Historical modes differ')
    winners=0;ties=0;losses=0
    per_source={}
    for r,j in zip(rows,jrows):
        require((r['source'],r['column'],r['start'])==(j['source'],j['column'],j['start']),'P2J row key mismatch')
        require((r['two_mode_mode'],int(r['two_mode_bytes']))==(j['mode'],int(j['encoded_bytes'])),'P2J mode or size mismatch')
        err=float(r['two_mode_relative_l2']);require(math.isfinite(err) and 0<=err<=0.001,'Invalid historical reconstruction error')
        d=int(r['conventional_bytes'])-int(r['two_mode_bytes'])
        winners+=int(d>0);ties+=int(d==0);losses+=int(d<0)
    for s in SOURCES_HIST:
        group=[r for r in rows if r['source']==s]
        conventional=sum(int(r['conventional_bytes']) for r in group)
        two=sum(int(r['two_mode_bytes']) for r in group)
        per_source[s]={'windows':len(group),'conventional_bytes':conventional,'two_mode_bytes':two,
            'saved_bytes':conventional-two,'saved_pct_of_baseline':round(100*(conventional-two)/conventional,4),
            'p2c_index_selected':sum(r['two_mode_mode']=='P2C:index' for r in group)}
    require(losses==0,'Two-mode selector had an unexpected baseline loss')
    return {'scope':'142 prior-explored real-derived operator outputs (NOT raw measurements)',
        'cases':142,'conventional_total_bytes':totals['conventional_bytes'],
        'two_mode_total_bytes':totals['two_mode_bytes'],
        'exhaustive_total_bytes':totals['exhaustive_bytes'],
        'two_mode_saved_bytes':totals['conventional_bytes']-totals['two_mode_bytes'],
        'two_mode_saved_pct_of_baseline':round(100*(totals['conventional_bytes']-totals['two_mode_bytes'])/totals['conventional_bytes'],4),
        'paired_wins':winners,'paired_ties':ties,'paired_losses':losses,
        'two_mode_selected':dict(sorted(modecount.items())),
        'per_source':dict(sorted(per_source.items())),
        'max_relative_l2_reported':report['totals']['two_mode']['max_relative_l2'],
        'median_encode_ms_recorded_conventional':report['totals']['conventional']['median_case_encoding_ms'],
        'median_encode_ms_recorded_two_mode':report['totals']['two_mode']['median_case_encoding_ms'],
        'new_final_holdouts_evaluated':0,'not_blind':True}

def analyze_synthetic(root):
    cases=load_rows(root/'p2y_cases.csv');slots=load_rows(root/'p2y_slots.csv')
    original=json.loads((root/'P2Y_REPORT.json').read_text('utf-8-sig'))
    require(len(cases)==665 and len(slots)==96,'Synthetic population/count drift')
    byslot={};seen=set();totals=Counter()
    for r in slots:
        key=(r['source'],int(r['slot']))
        require(key not in byslot and key[0] in SOURCES_SYN and 0<=key[1]<32,'Invalid or duplicated slot')
        require(int(r['start_row'])==99*key[1],'Non-frozen window position')
        require(r['status'] in ('VALID','EXCLUDED'),'Unknown slot status')
        byslot[key]=r
    require(set(byslot)=={(s,i) for s in SOURCES_SYN for i in range(32)},'Synthetic slot coverage incomplete')
    valid={k for k,r in byslot.items() if r['status']=='VALID'}
    require(len(valid)==95,'Expected 95 valid synthetic slots')
    for r in cases:
        key=(r['source'],int(r['slot']),r['method'])
        require(key not in seen and key[:2] in valid and key[2] in METHODS,'Invalid/duplicate case')
        require(int(r['encoded_bytes'])>0 and math.isfinite(float(r['relative_l2'])) and 0<=float(r['relative_l2'])<=0.001,'Invalid synthetic stream')
        require(int(r['start_row'])==99*int(r['slot']),'Case slot position inconsistent')
        seen.add(key);totals[key[2]]+=int(r['encoded_bytes'])
    require(seen=={(s,i,m) for s,i in valid for m in METHODS},'Missing stream')
    require(dict(totals)==original['method_bytes'],'P2Y bytes differ from original report')
    require(original['original_observations_accessed'] is False and original['final_holdouts_evaluated']==0,'Not an offline synthetic source')
    m={(r['source'],int(r['slot']),r['method']):r for r in cases}
    zero=Counter();source_deltas=Counter();wins=ties=losses=0
    for (s,i) in valid:
        slot=byslot[s,i]
        x=int(m[s,i,'dense_fp16_zlib']['encoded_bytes'])-int(m[s,i,'p2m_frozen']['encoded_bytes'])
        require(int(slot['saved_bytes'])==x,'Per-slot saved bytes differs')
        zero[str(slot['zero_target']).lower()]+=x
        source_deltas[s]+=x
        wins+=int(x>0);ties+=int(x==0);losses+=int(x<0)
    require((wins,ties,losses)==(77,18,0),'Synthetic paired results differ')
    require(totals['dense_fp16_zlib']-totals['p2m_frozen']==569,'Primary total differs')
    return {'scope':'95 valid, 1 excluded artificial windows; NOT original measurements',
        'valid_slots':95,'excluded_slots':1,'codec_records':665,
        'p2m_bytes':totals['p2m_frozen'],'dense_fp16_zlib_bytes':totals['dense_fp16_zlib'],
        'saved_bytes':569,'saved_pct_of_baseline':round(100*569/3462,4),
        'paired_wins':wins,'paired_ties':ties,'paired_losses':losses,
        'savings_from_zero_target_slots':zero.get('true',0),
        'share_savings_from_zero_target_pct':round(100*zero.get('true',0)/569,4),
        'savings_by_source':dict(sorted(source_deltas.items())),
        'generic_identity_sparse_bytes':totals['generic_identity_sparse'],
        'generic_support_matched_bytes':totals['generic_support_matched'],
        'no_independent_matched_lrsc_off_ablation':True,
        'selection_includes_dense_baseline':True}

def source_insight(root):
    src=(root/'p2c_benchmark.py').read_text(encoding='utf-8-sig')
    checks=['np.fft.fft(y)','spectrum[1:]/eigen[1:]','np.fft.ifft(coefficients).real','if int(mask.sum()) >= N/2:','N = 99']
    require(all(s in src for s in checks),'Frozen P2C sparse preimage implementation differs')
    return {'P2C_source_characterization':'inverse periodic difference/Laplacian-like operator plus sparse FP16 index encoding',
       'LRSC_specific_parameter_or_rank_certificate_used_in_P2C_encode':False,
       'interpretation':'P2C code does not invoke the original LRSC channel-rank/K11 certificate; gains cannot be attributed to it without a matched LRSC-off comparison',
       'full_encoder_independence_certified':False}

def audit(root):
    root=Path(root).resolve(strict=True)
    n=verify_inputs(root)
    return {'status':'I3_P4_ARCHIVED_SCIENTIFIC_ATTRIBUTION_AUDIT_NOT_PREREGISTERED',
        'source_hashes_verified':n,
        'historical':analyze_history(root),
        'synthetic':analyze_synthetic(root),
        'source_level_finding':source_insight(root),
        'prospective_get_authorized':False,
        'new_network_requests':0,
        'historical_holdouts_touched':False,
        'scientific_preregistration_frozen':False,
        'lrsc_off_ablation_implemented':False,
        'next_action':'Design and implement a matched LRSC-off control on development data; then approve numerical/source policies and prospective inference design before any GET.'}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--package',required=True)
    p.add_argument('--out',required=True)
    args=p.parse_args()
    root=Path(args.package).resolve(strict=True);out=Path(args.out).expanduser().absolute()
    if out.exists() or out.is_symlink():raise FileExistsError('Output already exists; refusing overwrite')
    rep=audit(root)
    out.mkdir(parents=True)
    payload=json.dumps(rep,sort_keys=True,indent=2)+'\n'
    (out/'I3_P4_SCIENTIFIC_SCORECARD.json').write_text(payload,encoding='utf-8')
    (out/'I3_P4_EVIDENCE_SHA256.txt').write_text(f'{digest(out/"I3_P4_SCIENTIFIC_SCORECARD.json")}  I3_P4_SCIENTIFIC_SCORECARD.json\n',encoding='utf-8')
    print(payload)
    print('PASS: I3-P4 HISTORICAL SCIENTIFIC ATTRIBUTION AUDIT; LRSC-SPECIFIC SUPERIORITY NOT ESTABLISHED')
    print('Evidence:',out)
    print('NOT FINAL: NO PROSPECTIVE GET, NO HOLDOUTS, NO FROZEN PREREGISTRATION')
if __name__=='__main__':main()
