"""Stage P2P research protocol design after verifying P2O; no network or data access."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

EXPECTED = {
    'P2O_CANDIDATE_SOURCE_LOCK.json': '90c1245c9b2f392ecc2a1fc828ec67c08aa55804696af5d67140b4a90e5ee2dd',
    'P2O_PROSPECTIVE_PROTOCOL_DRAFT.md': 'bab8c39ae6251e7b93f1dd2ed4b34c3104da3f0704112bea49dbb0ddbf8d55a6',
    'P2O_SUMMARY.json': 'd56434c8334397a54b3f6c38318547cb337a7e46a3621568380d529025eb4c57',
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_sha_manifest(folder: Path, manifest: Path, expected: int) -> int:
    if not manifest.is_file():
        raise RuntimeError(f'Missing SHA manifest: {manifest}')
    lines = manifest.read_text(encoding='utf-8-sig').splitlines()
    if len(lines) != expected:
        raise RuntimeError(f'Manifest entry count {len(lines)}; expected {expected}')
    seen = set()
    base = folder.resolve()
    for line in lines:
        match = re.fullmatch(r'([a-fA-F0-9]{64})  ([^\r\n]+)', line)
        if not match:
            raise RuntimeError(f'Malformed SHA line: {line!r}')
        digest, relative = match.groups()
        part = Path(relative.replace('\\', '/'))
        if part.is_absolute() or '..' in part.parts or relative in seen:
            raise RuntimeError(f'Unsafe or duplicate manifest path: {relative!r}')
        seen.add(relative)
        target = (folder / part).resolve()
        if not target.is_relative_to(base) or not target.is_file():
            raise RuntimeError(f'Missing/unsafe manifest file: {relative!r}')
        if sha256(target).lower() != digest.lower():
            raise RuntimeError(f'SHA256 mismatch: {relative!r}')
    return len(seen)


def main() -> None:
    cli = argparse.ArgumentParser()
    cli.add_argument('--root', required=True, type=Path)
    args = cli.parse_args()
    here = Path(__file__).resolve().parent
    check_sha_manifest(here, here / 'SHA256SUMS.txt', 4)
    root = args.root.resolve()
    snap = root / 'results' / 'lrsc_operator_output_v3' / 'p2o_candidate_snapshot'
    out = root / 'results' / 'lrsc_operator_output_v3' / 'p2p_protocol_design'
    if out.exists():
        raise RuntimeError(f'P2P output already exists. Refusing overwrite: {out}')
    count = check_sha_manifest(snap, snap / 'P2O_SNAPSHOT_SHA256.txt', 170)
    for name, expected in EXPECTED.items():
        if sha256(snap / name) != expected:
            raise RuntimeError(f'P2O contract mismatch: {name}')
    lock = json.loads((snap / 'P2O_CANDIDATE_SOURCE_LOCK.json').read_text(encoding='utf-8-sig'))
    summary = json.loads((snap / 'P2O_SUMMARY.json').read_text(encoding='utf-8-sig'))
    if (lock.get('status') != 'P2O_CANDIDATE_SOURCE_SNAPSHOT_FROZEN_NOT_PRODUCTION'
        or lock.get('candidate_approved_for_production') is not False
        or lock.get('development_serialized_bytes') != 12251
        or lock.get('development_windows_replayed') != 142
        or lock.get('final_holdouts_accessed_in_this_step') is not False
        or summary.get('status') != 'P2O_SOURCE_SNAPSHOT_CREATED'
        or summary.get('final_holdouts_evaluated_by_p2o') != 0
        or summary.get('prospective_data_sources_frozen') is not False):
        raise RuntimeError('P2O contract/status does not match expected research-only freeze')
    sources = json.loads((here / 'P2P_SOURCE_CANDIDATES.json').read_text(encoding='utf-8'))
    if (len(sources['source_candidates']) != 3 or sources['total_target_slots'] != 96
        or sources['source_data_opened_or_downloaded'] is not False):
        raise RuntimeError('Unexpected source-candidate protocol')
    out.mkdir(parents=True, exist_ok=False)
    for name in ('P2P_SOURCE_CANDIDATES.json', 'P2P_PROTOCOL_DESIGN.md', 'README.md', 'p2p_stage.py'):
        shutil.copy2(here / name, out / name)
    status = {
        'status': 'P2P_DESIGN_STAGED_NOT_FINAL_PREREGISTRATION',
        'p2o_snapshot_entries_reverified': count,
        'p2o_source_lock_sha256': sha256(snap / 'P2O_CANDIDATE_SOURCE_LOCK.json'),
        'candidate_source_metadata_families': 3,
        'target_slots_if_later_approved': 96,
        'candidate_encoder_source_sha256': lock['frozen_source_sha256']['encoder'],
        'prospective_observations_downloaded_or_accessed_by_p2p': False,
        'reserved_final_holdouts_accessed_by_p2p': False,
        'comparator_implementation_complete': False,
        'final_preregistration_frozen': False,
        'production_approved': False,
        'next_gate': 'P2Q: comparator implementation, immutable acquisition and finalized prospective runner lock'
    }
    (out / 'P2P_STAGE_SUMMARY.json').write_text(json.dumps(status, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    names = ('P2P_SOURCE_CANDIDATES.json', 'P2P_PROTOCOL_DESIGN.md', 'README.md', 'p2p_stage.py', 'P2P_STAGE_SUMMARY.json')
    manifest = '\n'.join(f'{sha256(out / name)}  {name}' for name in names) + '\n'
    (out / 'P2P_EVIDENCE_SHA256.txt').write_text(manifest, encoding='utf-8')
    check_sha_manifest(out, out / 'P2P_EVIDENCE_SHA256.txt', len(names))
    print(json.dumps(status, indent=2))
    print('\nP2P PROTOCOL DESIGN STAGED AND VERIFIED')
    print(f'P2O source evidence hashes: {count}/170')
    print(f'New P2P evidence hashes: {len(names)}/{len(names)}')
    print('Prospective datasets: NOT DOWNLOADED')
    print('Final holdouts: NOT ACCESSED')
    print('Prospective protocol: NOT FINALIZED')
    print(f'Results: {out}')


if __name__ == '__main__':
    main()
