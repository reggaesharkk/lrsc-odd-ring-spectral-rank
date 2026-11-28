# LRSC historical research archive

This directory preserves the author-owned research files that were reviewed for the LRSC consolidation. Files are grouped by the source collection and source-relative path so that code, derivations, protocols, result tables, execution records and reproducibility material keep their provenance. Exact duplicates are represented once in Git; the local mapping records every original path and its Git destination or duplicate target.

The archive is a reviewed selection, not a mirror of every local directory or ZIP. ZIP members were screened recursively and individually. Original archives are not copied wholesale. The synchronization audit records each inventory path and archive member, its digest where read, publication disposition, rationale and mapped repository path in the local master workspace.

## Data and rights boundary

Original UCI measurement archives, extracted measurements, per-object measurement-derived reconstructions and compressed real-series payloads remain on the local research drives. Historical final holdouts, private keys, credentials, dependency caches, compiled native binaries and uncleared third-party material were excluded. Seven large UCI member files were identified by their source archive, member name and size but were not opened for content review; their containing archive digests remain recorded locally. One temporary WSL scratch item was not read.

Binary fixtures were included only where their path or content identifies synthetic or mock data. They support development and verification and do not establish performance on unseen or prospective data. Aggregate tables and reports preserve both positive and negative outcomes, including the unsuccessful real-series sparse-curvature comparisons.

## Directory map

| Path | Preserved material |
| --- | --- |
| `future_work/` | Experiment source trees, protocols, selected synthetic inputs/streams, result tables and execution evidence. |
| `results/` | Historical case tables, summaries, checksums, synthetic fixture streams and comparison evidence. |
| `project/` | Earlier implementation and test snapshots. |
| `long_paths/` | Nine path-collision-safe synthetic preflight streams and decoder logs; the master mapping retains each original source path. |
| `local_master/`, `long_paths/` | Individually cleared author-owned documents, manifests and result records; not source-data archives. |
| `archive_members/` | 77 unique eligible LRSC members found inside reviewed ZIPs; nested containers are represented in the local member audit. |

The Windows and Downloads inventory, Ubuntu WSL inventory and recursively inspected ZIP members are reconciled in the D: master synchronization audit. The WSL subtree is linked through [`../wsl-p2ac/README.md`](../wsl-p2ac/README.md). The complete historical experiment directory map is in [`../README.md`](../README.md), and the out-of-grid development results are described in [`../HISTORICAL_DEVELOPMENT_WINS.md`](../HISTORICAL_DEVELOPMENT_WINS.md).

## Reproduction and interpretation

Use the experiment-specific README, protocol, environment record, checksum file and run script together. Historical paths, dependencies and platform details are intentionally preserved in the copied artifacts. Results are development-only unless an experiment report explicitly establishes another status. No new data were acquired for this consolidation; no holdouts were accessed; no algorithms were tuned during synchronization.
