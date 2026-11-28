# P2AA source-domain metadata review — evidence before acquisition

**No source files accessed.** Documentation only, checked 2026-11-22.

| UCI ID | Column | Domain of recorded target | Proposed read policy |
|---|---|---|---|
| 374 | `Appliances` | Appliance energy use logged at 10-minute intervals | finite, nonnegative real |
| 275 | `cnt` | Total bicycle rental *count* per hour | finite, nonnegative integer |
| 492 | `traffic_volume` | Reported westbound vehicle volume per hour | finite, nonnegative integer |

Official sources:
- UCI 374: https://archive.ics.uci.edu/dataset/374/appliances+energy+prediction
- UCI 275: https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset
- UCI 492: https://archive.ics.uci.edu/dataset/492/metro+interstate+traffic+volume

The above documents define the selected targets and report no missing values in the original datasets. They do **not** establish that P2Z's globally applied values `-999` and `-99.99` were actual missing-value conventions for these datasets. That rule remains provisional and must receive independent approval before any prospective source opening.

Do not infer original archive SHA256, MIME types, Content-Length or availability from landing metadata. None of those have been verified by P2AA.
