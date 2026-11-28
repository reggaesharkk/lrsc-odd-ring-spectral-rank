# P10-M4 open items for independent review

**State: NOT APPROVED / NOT FROZEN. No acquisition request is made here.** No prospective dataset was downloaded or inspected.

## Resolved in this review copy

- Reviewed official UCI metadata, licenses, citations, and exact Download-link hrefs for datasets 791 and 447 by reading metadata-page HTML only. Neither ZIP endpoint was requested. The full details and archive-dependent facts are in `UCI_METADATA_AND_PARSER_CONTRACT.md`.
- Implemented OS-enforced per-run memory bounds: 2 GiB Windows Job Object job-wide and per-process commit limits; 1 GiB WSL cgroup-v2 `MemoryMax`, zero swap, 64-task ceiling. Synthetic allocation probes passed. The dataset-facing runner checks that the Windows limits are present before it opens a source custody receipt or stage archive. WSL codec and Blosc2 workers use transient systemd scopes.
- Ran the actual M4 staging engine on generated fixtures only: 20 direct methods × 2 synthetic series × 2 criteria, 8 C*/D* selectors, 88 PASS rows, independent direct native and selector-stream decoding, and candidate/selector corruption rejection.
- Removed inherited WSL loader search suffixes and shell-profile loading while keeping the exact six M2b2 library directories and their verified precedence. One targeted `ldd`/hash comparison passed against the M2b2 environment pins; no codec was run for that diagnostic.
- Preserved the audited 68-file runtime-revision candidate unchanged. All new changes and evidence are isolated in this final-review copy.

## Required before a later freeze/acquisition/evaluation decision

1. **Source-independence attestation:** the user must state whether either UCI source was previously viewed, downloaded, modeled, optimized against, or used to select this protocol. The current supplied record does not resolve this.
2. **Independent review and version binding:** review this exact candidate, including protocol/settings, coordinates, selectors, execution controls, code, and evidence; then independently bind the final SHA-256 of `P10_M4_FREEZE_CANDIDATE_SHA256.txt`. Any change requires a new review binding.
3. **Separate explicit acquisition/evaluation authorization:** no acquisition receipt or data-stage path may be created before authorization of both exact UCI endpoints and the reviewed candidate-manifest hash.
4. **Archive facts after authorization:** verify the redirect chain after requesting each exact official Download-link target, ZIP member names/casing/layout, archive/member sizes and hashes, complete MetroPT CSV header/order/encoding, and exact hydraulic channel-file mappings and matrix properties. The parser currently requires the full MetroPT header in the approved parser contract and exact archive/member pins in the source receipt; it fails closed on drift. It does not infer a sample rate.
5. **MetroPT metadata inconsistency:** UCI's overview says 1 Hz while its additional variable information says 0.1 Hz. The proposed numerical experiment uses the frozen file-order coordinates and makes no time-rate claim. Resolve from primary documentation if a later interpretation depends on sampling time.

These are gates for future source acquisition or interpretation; they do not block delivery of the requested offline pre-freeze review package. No historical holdout access, new dataset download, repository change, cloud operation, or freeze has occurred.
