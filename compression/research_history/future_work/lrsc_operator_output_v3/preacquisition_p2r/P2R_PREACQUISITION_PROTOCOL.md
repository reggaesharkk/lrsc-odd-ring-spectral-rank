# LRSC Operator Output V3 — P2R source-and-ingestion preflight

**STATUS: DEVELOPMENT HARNESS / NOT FINAL PREREGISTRATION. NO PROSPECTIVE DATA ACCESSED.**

## Boundary and candidate

- The research candidate is the **unchanged frozen P2M** encoder/decoder source in the 170-entry P2O snapshot. P2R must not create a new candidate or modify P2M.
- Comparators are the **unchanged 10 files** in the P2Q development source manifest. They include independently decodable `C2Q1` and `G2S1` bitstreams and the existing P2M method. Comparator source hashes must be preserved.
- A P2R pass requires rechecking 170/170 P2O, 5/5 P2P and 675/675 P2Q evidence hashes. The 675-entry P2Q results contain 672 development streams; this phase **does not** recompress them.

## Prospective source candidates (still subject to final lock)

The three UCI dataset metadata families and variable names are fixed in `P2R_ACQUISITION_SPEC.json`. Archive URLs are **proposed and have NOT been fetched or SHA-pinned**. They must be validated as exact official artifacts and locked in the final, signed version of the protocol *before* processing test observations. On first authorized acquisition, write once the HTTP response URL, time, raw archive bytes SHA-256, content length, and specific member name, and **do not replace snapshots based on their contents or codec performance**. Source links are not content-addressed and can change; no fabricated expected digest.

Exactly **32 disjoint 99-row slots per family**, with offsets 0,99,...,3069, original CSV order; all 96 slots are preassigned. Invalid, missing, nonfinite or malformed selected values invalidate the entire window and are reported, never silently excluded/replaced/slid. No preprocessing based on results. P2R staging uses **synthetic CSVs only**; it never obtains prospective bytes.

## Deterministic signal target

Population standard deviation (`ddof=0`) and mean per source slot, scale by 0.7; constant windows map to 99 zeros. Ring operations are periodic:

- `j[i] = x[i] - min(x[i-1],x[i],x[i+1])`
- `stress[i] = ((x[i]-x[i-1])**2 + (x[i]-x[i+1])**2)/2`
- `z[i] = j[i] if stress[i] > 0.08 else 0`
- `y[i] = (z[i-1]+z[i+1])/2-z[i]`

Fixed float64 NumPy operations; input to every encoder is **only y**, not x/source/family. Fidelity target is fail-closed relative L2 ≤0.001 measured against y. It is **not** compression of original measured series x.

## Fair accounting and limits

The seven P2Q methods compare serialized complete streams against identical y vectors and count fallbacks: frozen P2M, FP64 raw, FP32 raw, FP16+zlib, FP16+zstd, generic identity sparse, and conditional generic support-matched. Report both primary aggregate bytes and all per-source/per-window paired values, invalid slots, zero outputs, timing and implementation versions. Method-specific default fallback: fully counted valid FP64 stream. Never choose baseline variants post hoc or make a unique LRSC claim from unequal reconstruction dictionaries; the support-matched generic control uses **identity basis** and is not a matched operator-dictionary ablation. The P2M per-window choice is its frozen policy, not prospective oracle selection among all 7 methods.

**Prerequisite for actually opening new UCI observations:** a separately signed/final P2S protocol with pinned exact archive paths and filenames, reviewed decompression/parsing limits, verified comparator source and dependency versions, complete independent decoder, fixed test runner, and explicit missing-data/exclusion denominators. For source bytes initially not hash-pinned, require an immutable read-once acquisition log before evaluation. Preserve both reserved historical final holdouts. No candidate tuning on the 96 planned slots.

## What this package does *not* do

- No network requests, no data download, no new-source encoding/decoding, no blind study.
- No access to either reserved final holdout.
- No claim of production approval, new scientific superiority, or fully finalized preregistration.
