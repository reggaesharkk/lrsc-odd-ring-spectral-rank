"""Proposed LRSC P2AA source-value domain filter for synthetic injected archives ONLY.

NO networking, filesystem reads, scientific codec modifications or new source measurements.
The frozen P2Z/P2X ingestion runs first. This versioned adapter adds a domain check
only on otherwise-valid 99-sample tuples and preserves original fixed slot indices.
"""
from __future__ import annotations
import math

SOURCE_IDS = ('appliance_energy_374','bike_hourly_275','metro_traffic_492')
POLICY = 'P2AA_DOMAIN_POLICY_DRAFT_v1'


def ingest_domain(archive: bytes, source_id: str, *, p2x, p2z):
    if source_id not in SOURCE_IDS or tuple(p2z.SOURCE_IDS) != SOURCE_IDS:
        raise ValueError('Invalid source policy mapping')
    audit = p2z.ingest_policy(archive, source_id, p2x=p2x)
    if audit['source'] != source_id or len(audit['slots']) != 32:
        raise RuntimeError('P2Z audit schema drift')
    counts_are_integer = source_id != 'appliance_energy_374'
    slots = []
    excluded_for_domain = 0
    domain_invalid_values = 0
    for index, source_slot in enumerate(audit['slots']):
        slot = dict(source_slot)
        slot['domain_invalid_values'] = 0
        if slot['slot'] != index or slot['start_row'] != index*99:
            raise RuntimeError('Noncanonical fixed slot')
        if slot['status'] == 'VALID':
            vec=slot['values']
            if type(vec) is not tuple or len(vec) != 99:
                raise RuntimeError('Invalid frozen slot vector shape')
            bad = sum((not math.isfinite(v)) or v < 0 or
                      (counts_are_integer and not float(v).is_integer()) for v in vec)
            if bad:
                slot.update(status='EXCLUDED', values=None,
                            invalid_values=slot['invalid_values']+bad,
                            domain_invalid_values=bad)
                excluded_for_domain += 1
                domain_invalid_values += bad
        elif slot['status'] != 'EXCLUDED' or slot['values'] is not None:
            raise RuntimeError('Unexpected prior exclusion state')
        slots.append(slot)
    valid = sum(s['status']=='VALID' for s in slots)
    excluded = len(slots)-valid
    if valid+excluded!=32:
        raise RuntimeError('Fixed-slot count drift')
    return {**audit, 'slots':slots,'valid_slots':valid,'excluded_slots':excluded,
            'domain_policy_version':POLICY,
            'domain_newly_excluded_slots':excluded_for_domain,
            'domain_invalid_values_in_otherwise_valid_slots':domain_invalid_values,
            'domain_integer_count_required':counts_are_integer}
