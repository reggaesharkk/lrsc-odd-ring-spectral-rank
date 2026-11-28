# P10-M4 final review candidate addendum

This is a separate, unfrozen review candidate copied from the audited 68-file runtime-revision candidate. That original candidate remains unchanged. This addendum records the remaining pre-freeze work requested on 2026-11-25.

## Changes in this review copy

- Added official UCI metadata review and archive-dependent parser requirements in `UCI_METADATA_AND_PARSER_CONTRACT.md`.
- Added per-run OS memory caps: a 2 GiB Windows Job Object process-tree cap and a 1 GiB WSL cgroup-v2 `MemoryMax` scope with swap disabled and at most 64 tasks. These are transient process limits; the WSL configuration and Windows persistent settings are unchanged.
- Modified the M4 native WSL launcher to retain the verified M2b2 native library precedence, pin the six library directories exactly, remove inherited `LD_LIBRARY_PATH` suffixes, unset loader/Python injection variables, avoid shell profiles, and run under the WSL cgroup cap.
- Changed the M4 Windows subprocess environment to a D:-local temp area, one-thread settings, no Python user site, and a bounded system/Python PATH.
- Made `_compose_selectors` derive required output counts from the input manifest. At the production 176 objects, expected counts remain 7,040 direct method rows, 704 selector rows, and 7,744 total rows. The change also permits the same implementation to execute a smaller synthetic-only harness smoke test.

No codec implementation, candidate method membership, proposed quality threshold (`tau=0.001`), criterion definitions, selector tie-breaking, coordinate, or decision rule was changed.

## Resource cap rationale

At inspection, Windows reported 15.63 GiB physical memory, 3.70 GiB available, and 8 logical processors. WSL reported 7.55 GiB available. The proposed 2 GiB Windows and 1 GiB WSL caps bound the two execution domains separately; this leaves about 12.6 GiB of host physical memory outside the Windows Job ceiling and avoids an unrestricted WSL codec process tree. A dedicated child-process memory-limit probe is included in the evidence set.

## Execution boundary

Only official UCI metadata was reviewed. The synthetic smoke inputs are newly generated fixtures. No source archive, measurement record, prospective dataset, or reserved holdout was acquired or accessed. M3b/M2b2 binaries and frozen historical source files are copied into the new review candidate; the existing historical workspaces are not modified.

The candidate remains development-only and unfrozen. Independent review and separate acquisition authorization remain prerequisites for the future dataset-facing run.
