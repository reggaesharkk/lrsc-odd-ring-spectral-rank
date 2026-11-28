# P2AB metadata-only science correction (2026-11-22)

**No prospective dataset content or reserved holdouts inspected.** Official UCI landing-page *metadata only* were reviewed before building this synthetic-only correction.

| UCI ID | Selected column | UCI information | P2AB domain rule |
|---|---|---|---|
| 374 | `Appliances` | **Target: Integer**, units **Wh**, no missing values recorded | Finite, nonnegative, integer-valued |
| 275 | `cnt` | Total count of hourly bike rentals, no missing values recorded | Finite, nonnegative, integer-valued |
| 492 | `traffic_volume` | **Target: Integer** hourly westbound vehicle volume, no missing values recorded | Finite, nonnegative, integer-valued |

Primary documentation:
- https://archive.ics.uci.edu/dataset/374/appliances+energy+prediction
- https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset
- https://archive.ics.uci.edu/dataset/492/metro+interstate+traffic+volume

**Correction:** P2AA treated `Appliances` as a finite nonnegative *real* and allowed `2.5` Wh. P2AB rejects such an otherwise P2AA-valid reading, marking its unchanged 99-row slot excluded. P2AA and all other historical source/hashes are retained unchanged.

**Unresolved conventions:** The official UCI dataset metadata report no missing values for the original datasets. They do not document `-999` and `-99.99` as missing markers for these three selected columns. P2AB preserves P2Z's historical exclusions but explicitly refuses to certify their semantic interpretation. The numeric-domain rule also rejects these values; source-specific sentinel attribution must not appear as a validated scientific fact.

**Statistics and evidence:** 96 fixed development/mock windows across only 3 dependent time series do not justify treating windows as independent units. Earlier P2Y/P2AA synthetic savings (569 bytes) are a regression fixture outcome, not prospective superiority. The primary metric, source-level aggregation, nuisance overhead, timing/energy scope, failure/exclusion denominator, possible multiplicity and full source version list must be fixed before the first real-data GET.
