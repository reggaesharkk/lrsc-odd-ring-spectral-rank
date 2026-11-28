"""P2V explicit opt-in HTTP HEAD only; not run by RUN_P2V.ps1."""
from __future__ import annotations
from pathlib import Path
import argparse,json,sys,hashlib
from p2v_transport import head_metadata_once

PLAN_SHA='86a10465e6c5964faa43053f1395afcd8eaec79e1b0a70fd765b70a2ff767425'

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--root',required=True)
    ap.add_argument('--authorize-metadata-only-head',action='store_true')
    args=ap.parse_args()
    if not args.authorize_metadata_only_head:
        raise RuntimeError('No network operation without explicit --authorize-metadata-only-head')
    plan=Path(args.root)/'results/lrsc_operator_output_v3/p2u_acquisition_review/P2U_SOURCE_PLAN.json'
    if hashlib.sha256(plan.read_bytes()).hexdigest()!=PLAN_SHA:
        raise RuntimeError('P2U source plan hash mismatch, no HTTP request made')
    p=json.loads(plan.read_text(encoding='utf-8'))
    # No reading data bytes. Failure of any source is fail-closed; no fallback URL.
    for src in p['sources']:
        try:
            item=head_metadata_once(src['proposed_archive_url'])
        except Exception as e:
            print('HEAD BLOCKED:',src['id'], type(e).__name__, str(e),file=sys.stderr)
            raise RuntimeError('Metadata check failed; do not run GET or replace URL') from e
        print(json.dumps({'source':src['id'],**item},sort_keys=True))
    print('P2V METADATA-ONLY HEAD CHECK COMPLETED; NOT AN ACQUISITION; GET NOT AUTHORIZED')

if __name__=='__main__':main()
