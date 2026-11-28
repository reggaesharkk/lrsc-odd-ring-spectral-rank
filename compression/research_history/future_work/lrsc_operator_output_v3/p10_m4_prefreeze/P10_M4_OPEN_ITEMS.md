# P10-M4 open items for independent review

**Current state: NOT APPROVED / NOT FROZEN. This list is not an acquisition request.** No dataset has been downloaded, inspected, or evaluated.

## Required before any freeze decision

1. **Independence attestation.** The user must state whether UCI 791 or UCI 447 was previously viewed, downloaded, modeled, optimized against, or used to choose this protocol. Existing supplied records do not settle this. Review prior-project provenance without opening historical final holdouts.
2. **Official metadata and licensing review.** Verify author/citation, DOI, version, exact CC BY 4.0 terms/attribution, catalog content, archive filename/layout, exact data download URL, and whether the metadata supports the proposed sequence interpretation. Current identity/CC BY statements were copied from the provided draft and were not independently re-checked in this pre-freeze task.
3. **Freeze exact source schema.** For MetroPT, record the full header exactly, delimiter/encoding, selected channel column names, row-count interpretation, and how timestamp columns are handled. For hydraulic, record exact archive members, channel-file mapping, delimiter/encoding, header policy, cycle ordering, and full-row lengths. Resolve the MetroPT rate/preprocessing inconsistency from catalog documentation, or explicitly retain the numerical-only file-order scope without an unsupported timing claim.
4. **Source independence / release validity.** Confirm both sources remain the intended candidates and no source substitutions will occur after outcomes. Do not use UCI IDs 374, 275, or 492. If independence or provenance cannot be established, block the candidate rather than certify it.
5. **Independent technical review.** Review the exact final `P10_M4_FREEZE_CANDIDATE.md`, coordinate CSV, protocol settings, pinned source/runtime manifest, staged evaluator, output contract, failure policy, selector membership/tie behavior, and proposed 5%-saving / 25%-object-win decision thresholds. These thresholds are proposed author choices and are not a preregistered statistical test.
6. **Bind one exact version.** After all review changes, regenerate `P10_M4_FREEZE_CANDIDATE_SHA256.txt`, then independently calculate and approve the exact SHA-256 of that manifest file. Any later change invalidates the review binding and requires a new checksum.
7. **Separate explicit authorization.** Only after review, receive a separate explicit user authorization covering the two exact HTTPS archive endpoints and evaluation. The receipt must match the final candidate-manifest hash, contain an independence-attestation reference, exact approved endpoints, and the reviewed parser/member allowlists. No receipt exists now.

## Required before future acquisition or execution

- Restore or diagnose WSL access. The existing M3b/M2b2 executables and the SZ3 bundled `libzstd.so` were freshly hash-checked from Windows. Windows could not access `libzfp.so.1` or `libfpzip.so.1` (WinError 1920), and WSL system library hashes are inherited from the earlier M2b2 inventory. Revalidate the full native runtime and package versions in the intended WSL environment before the run. No native codec was executed in M4 preflight.
- Confirm that all native binaries and decoder dependencies are executable and resolve from the installed M2b2 workspace without rebuilding or modifying historical files. If the binaries or libraries differ, stop for review; do not silently substitute codecs.
- Establish and verify an OS-enforced memory ceiling (for example, a Windows Job Object) before evaluation. The future runner contains serial/thread, 6,000-sample-plan, 512 MiB persistent-result, and 12-hour deadline checks, but no prospective execution exercised or measured those checks; memory remains unenforced.
- Review the one-line M3b native-runner adapter. It changes only the temporary directory assignment from historical M3b to `LRSC_M4_TMPDIR` on the M4 D: run path; codec/search logic remains unchanged. The original source file is preserved and separately hash-pinned.
- Prepare exact source-custody records only after approved acquisition: original approved URL, redirect chain, time, archive bytes/hash, exact member list and member bytes/hashes, license citation, parser and coordinate hashes. Apply the 2 GiB archive/uncompressed limits, 32-member cap, same-host HTTPS redirect rule, and safe-extraction allowlist.
- Review the candidate’s recovery/checkpoint semantics and verify the staged runner’s output directory is promoted only on complete success. A failure must remain visible as incomplete evidence and must not be repaired by changing methods, thresholds, coordinates, or source inputs.

## Deliberately unfinished

- No source archive URL, filename, SHA-256, member list, exact header, or raw content has been observed.
- No approval receipt, source-custody receipt, staged-data directory, candidate run directory, final case CSV, or result summary has been created.
- No WSL runner, native compressor, classical codec, M3b benchmark, cloud service, or dataset endpoint was invoked in this preflight.
- No result exists for which algorithm wins at any proposed threshold. Those outcomes cannot be inferred from M2a, M2b1, M2b2, M3a, or M3b.
