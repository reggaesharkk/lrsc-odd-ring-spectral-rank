# Ubuntu WSL P2AC and P0–P8 evidence

This archive adds the unique eligible files from the original Ubuntu workspace at /home/reggaeshark/lrsc_p2ac_verify. The original WSL workspace was read only. Its Python virtual environment, temporary test file, and third-party-derived P8 stream payloads were excluded from publication. The WSL file-by-file inventory and archive-member records are in the local LRSC_MASTER reports.

The P2AC acquisition and ingestion stages used injected synthetic fixture responses. The three archived ZIP fixtures were inspected through their nested CSV members. Each member includes an explicit synthetic_fixture column and mock record marker. No new dataset was downloaded and no source measurement rows are included.

## Archived findings

| Stage | Recorded result |
|---|---|
| P2AC I1-R2 | 96 allocated synthetic slots, 95 eligible, one excluded. The archived metrics report 665 streams and 665 corruption rejections. P2M used 2,893 bytes against 3,462 bytes for dense FP16 plus zlib, a descriptive 569-byte reduction on artificial fixtures. The summary says selection overhead is excluded, the independent decoder is not certified, and the result is not final. |
| P2AC I2-R1 and I3 P0–P4 | Source and content reconciliation, TLS and interruption tests, and scientific attribution review. I3 P2 records 33 passing interruption tests and I3 P3 records 23 passing local TLS integration tests. The reports explicitly mark these as offline or development work, not production approval or a preregistered evaluation. |
| I3 P5 | 96 seeded development vectors. LRSC, orbit-shift and Fourier policies each used 14,033 bytes. No LRSC-specific savings were recorded. |
| P6 | 96 generated vectors. LRSC, orbit-shift and Fourier controls each used 14,417 bytes. The archived diagnostic reports no candidate below the fully framed dense fallback in any family. |
| P7 support predictor | Generic coding used 3,536 bytes. LRSC-mask coding used 3,599 bytes and the rotated-mask control used 3,601 bytes. The LRSC mask lost to generic coding by 63 bytes. |
| P8 archive repacking | 117 sparse streams were repacked and 25 dense streams were unchanged. Total size fell from 12,251 to 11,125 bytes, a 1,126-byte reduction. All 117 repacked outputs decoded to identical binary64 values including signed zero. These streams derive from European stock indices, Mauna Loa CO2, and Seattle weather measurements, so their payloads remain local. |

The P5 development vectors are tied to the seeded generator and hash-pinned index in the local research workspace. Their synthetic result streams are included here. The P8 case table, summary, and stream hash manifest are published. The 142 P8 stream payloads are retained in the D: master and are listed in the local WSL inventory.

The I3 P1 fixture certificates include three private test keys. Those key files remain local. Public test certificates and the remaining source and result files are included.

## Reproduction

The source tree contains the P2AC runner, offline tests, Linux scientific reviews, P5/P6 diagnostic scripts, P7 support-prediction evidence, and the P8 archive-repacking evidence. See the per-stage README and run scripts before reproducing. The archived P2AC cases use synthetic fixtures only. P5 and P6 remain development-only. P8 re-packs existing encoded outputs and does not recompress original measurements.

All files in this public subtree are listed in [SHA256SUMS.txt](SHA256SUMS.txt). The cross-platform publication mapping and full WSL file inventory are maintained in the local master archive.
