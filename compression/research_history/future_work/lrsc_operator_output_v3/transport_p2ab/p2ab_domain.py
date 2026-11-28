"""P2AB versioned synthetic-source domain refinement.

No network, file access, mutation of frozen modules or final preregistration.
P2AA/P2Z/P2X are injected, original source modules.
"""
from __future__ import annotations
import math

POLICY = 'P2AB_DOMAIN_POLICY_DRAFT_v1'
SOURCE_IDS = ('appliance_energy_374', 'bike_hourly_275', 'metro_traffic_492')


def ingest_domain_v2(archive: bytes, source_id: str, *, p2x, p2z, p2aa):
    if source_id not in SOURCE_IDS or tuple(p2aa.SOURCE_IDS) != SOURCE_IDS:
        raise ValueError('P2AB source ID or frozen P2AA mapping mismatch')
    audit = p2aa.ingest_domain(archive, source_id, p2x=p2x, p2z=p2z)
    if audit['source'] != source_id or len(audit['slots']) != 32:
        raise RuntimeError('Frozen P2AA slot schema mismatch')
    changed = 0
    bad_count = 0
    out = []
    for pos, slot_in in enumerate(audit['slots']):
        slot = dict(slot_in)
        slot['p2ab_appliance_fraction_count'] = 0
        if slot['slot'] != pos or slot['start_row'] != pos * 99:
            raise RuntimeError('Fixed-slot indexing drift')
        if slot['status'] == 'VALID':
            vec = slot['values']
            if not isinstance(vec, tuple) or len(vec) != 99:
                raise RuntimeError('P2AA valid-vector shape drift')
            # All three UCI selected columns are INTEGER targets per official metadata.
            # Only P2AA-valid values reach here. Never round / impute / relocate.
            invalid = sum(not math.isfinite(v) or not float(v).is_integer() for v in vec)
            if invalid:
                slot.update(status='EXCLUDED', values=None,
                    invalid_values=slot['invalid_values'] + invalid,
                    p2ab_appliance_fraction_count=invalid if source_id == SOURCE_IDS[0] else 0)
                changed += 1
                bad_count += invalid
        elif slot['status'] != 'EXCLUDED' or slot['values'] is not None:
            raise RuntimeError('P2AA exclusion schema drift')
        out.append(slot)
    valid = sum(s['status'] == 'VALID' for s in out)
    return {**audit, 'slots': out, 'valid_slots': valid, 'excluded_slots': 32-valid,
        'domain_policy_version': POLICY,
        'p2ab_new_excluded_slots': changed,
        'p2ab_new_noninteger_readings': bad_count,
        'target_domains': 'finite nonnegative integer for all three selected UCI columns',
        'sentinel_semantics_approved': False}
