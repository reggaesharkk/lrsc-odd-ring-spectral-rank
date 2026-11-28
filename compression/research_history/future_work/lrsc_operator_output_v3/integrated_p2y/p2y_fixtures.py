"""Deterministic, synthetic, non-representative mock UCI-layout ZIP fixtures only.

No HTTP client, filesystem source archive access, or real measured values.
"""
from __future__ import annotations
import csv
import gzip
import io
import zipfile
from p2y_core import Archive, SOURCE_IDS

SPECS = {
 'appliance_energy_374': ('energydata_complete.csv','Appliances'),
 'bike_hourly_275': ('hour.csv','cnt'),
 'metro_traffic_492': ('Metro_Interstate_Traffic_Volume.csv.gz','traffic_volume'),
}

def make_mock_archive(source, *, invalid=False, all_zero=False):
    if source not in SPECS: raise ValueError('Unknown mock source')
    member, column=SPECS[source]
    stream=io.StringIO(newline=''); writer=csv.writer(stream)
    writer.writerow(['index',column,'synthetic_fixture'])
    for i in range(32*99):
        value='' if invalid and i==140 else 0 if all_zero else float(i%13)
        writer.writerow((i,value,'mock'))
    raw=stream.getvalue().encode('utf-8')
    if member.endswith('.gz'):raw=gzip.compress(raw,mtime=0)
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr(member,raw)
    return out.getvalue()

def fixture_archives():
    return tuple(Archive(s,make_mock_archive(s,
            invalid=(s=='bike_hourly_275'),
            all_zero=(s=='appliance_energy_374'))) for s in SOURCE_IDS)
