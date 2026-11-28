"""P2S: development-only, synthetic 3-source/96-slot evaluator rehearsal.

Deliberately contains no urllib/requests/network/file-open for UCI observations.
Does not read reserved holdouts or change frozen P2M/P2Q/P2R sources.
The authoritative scientific evaluation and source acquisition do not live here.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import math
import struct
import zipfile
from collections import Counter
from dataclasses import dataclass

import numpy as np

METHODS = (
    'p2m_frozen','raw_fp64','raw_fp32','dense_fp16_zlib',
    'dense_fp16_zstd','generic_identity_sparse','generic_support_matched'
)
TOL = .001


@dataclass(frozen=True)
class Fixture:
    source_id: str
    member: str
    column: str
    archive: bytes
    digest: str


def _synthetic_value(source: int, slot: int, j: int) -> float:
    """Fixed synthetic waveform; deterministic, not trained on prospective data."""
    if slot == 0:
        return 14.0  # zero operator target: must remain an eligible slot
    i = slot * 99 + j
    return (17.0 + source * 2.0 + 0.025 * i
            + 2.0 * math.sin(0.19 * j + .37 * slot + source)
            + 6.0 * (j % (11+source) == 0)
            + 1.7 * (j % 7 == 0))


def fixture_archives() -> tuple[Fixture,...]:
    """Create zip-with-CSV or zip-with-gzip-internal for all 3 source shapes."""
    definitions = (
        ('appliance_energy_374','energydata_complete.csv','Appliances'),
        ('bike_hourly_275','hour.csv','cnt'),
        ('metro_traffic_492','Metro_Interstate_Traffic_Volume.csv.gz','traffic_volume'),
    )
    fixtures = []
    for source,(source_id,member,column) in enumerate(definitions):
        sio=io.StringIO(newline='')
        w=csv.writer(sio,lineterminator='\n')
        w.writerow([column,'unselected_column'])
        for i in range(32*99):
            w.writerow([format(_synthetic_value(source,i//99,i%99),'.17g'),i])
        raw=sio.getvalue().encode('utf-8')
        if member.endswith('.gz'):
            raw=gzip.compress(raw,mtime=0)
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_DEFLATED) as z:
            info=zipfile.ZipInfo(member,date_time=(2020,1,1,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,raw)
        encoded=stream.getvalue()
        fixtures.append(Fixture(source_id,member,column,encoded,
                                hashlib.sha256(encoded).hexdigest()))
    return tuple(fixtures)


def run_synthetic(Encoder, p2m_decode, choose, compare_decode, stable_error,
                  extract_csv_bytes, read_column, fixed_slots, make_target):
    """Exercise exact P2Q chooser & frozen P2M with synthetic source containers.

    All 7 paths must produce complete, decodable, <0.001-relative-L2 streams.
    No method dispatch is reoptimized; the P2Q development chooser is reused.
    """
    encoder=Encoder()
    encoder.decoder=p2m_decode
    rows=[]
    streams={}
    by_method=Counter()
    zero_slots=0
    rejection_count=0
    source_hashes={}
    for fx in fixture_archives():
        source_hashes[fx.source_id]=fx.digest
        inner=extract_csv_bytes(fx.archive,'synthetic_fixture.zip',fx.member)
        column=read_column(inner,fx.column)
        slots=fixed_slots(column,32)
        if len(slots)!=32 or any(s.invalid_count for s in slots):
            raise RuntimeError('Synthetic slot count/exclusion mismatch')
        for slot in slots:
            if slot.start_row!=slot.index*99:
                raise RuntimeError('Noncanonical slot indexing')
            y=make_target(slot.readings)
            if y.shape!=(99,) or not np.isfinite(y).all():
                raise RuntimeError('Bad target')
            zero_slots+=int(not np.any(y))
            selected,direct,k=choose(y,encoder)
            if set(selected)!=set(METHODS):
                raise RuntimeError('Method set differs from frozen P2Q chooser')
            for method in METHODS:
                outcome=selected[method]
                blob=outcome.blob
                reconstructed=(p2m_decode(blob) if method=='p2m_frozen'
                               else compare_decode(blob))
                error=stable_error(y,reconstructed)
                if (not math.isfinite(error) or error>TOL
                    or abs(error-outcome.error)>1e-12):
                    raise RuntimeError('Relative L2 or independent decoder mismatch')
                corrupted=bytearray(blob)
                corrupted[-1]^=1
                try:
                    (p2m_decode(corrupted) if method=='p2m_frozen'
                     else compare_decode(corrupted))
                except (ValueError,TypeError,OverflowError):
                    rejection_count+=1
                else:
                    raise RuntimeError('Corrupt stream accepted')
                key=f'{fx.source_id}/{slot.index:03d}/{method}.bin'
                if key in streams:
                    raise RuntimeError('Duplicate synthetic stream key')
                streams[key]=blob
                by_method[method]+=len(blob)
                rows.append({
                    'source':fx.source_id,'index':slot.index,'start_row':slot.start_row,
                    'method':method,'mode':outcome.label,
                    'encoded_bytes':len(blob),
                    'relative_l2':format(error,'.17g'),
                    'used_fallback':bool(outcome.fallback),
                    'direct_candidate_valid':bool(direct[method] and not outcome.fallback),
                    'source_matched_support_K':k if k is not None else '',
                    'sha256':hashlib.sha256(blob).hexdigest(),
                })
    if (len(rows),len(streams),rejection_count)!=(672,672,672):
        raise RuntimeError('Synthetic method coverage incomplete')
    assert len(source_hashes)==3 and zero_slots==3
    summary={
        'status':'P2S_SYNTHETIC_RUNNER_PREFLIGHT_NOT_FINAL_PREREGISTRATION',
        'fixture_sources':3,'fixture_slots':96,'zero_target_slots':zero_slots,
        'methods':list(METHODS),'streams_saved':len(streams),
        'corruption_rejections':rejection_count,
        'method_byte_totals':dict(sorted(by_method.items())),
        'synthetic_archive_sha256':source_hashes,
        'target_relative_l2':TOL,
        'prospective_source_observations_read':False,
        'prospective_data_downloaded':False,
        'reserved_final_holdouts_accessed':False,
        'final_preregistration_frozen':False,
        'candidate_source_modified':False,
        'research_limit':'Synthetic interface test only; not new-data rate-distortion evidence.',
    }
    return summary,rows,streams
