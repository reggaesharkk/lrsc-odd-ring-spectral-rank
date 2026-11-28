# Source-independence attestation

**Attestation date:** November 25, 2026  
**Scope:** UCI 791 (MetroPT-3) and UCI 447 (Condition Monitoring of Hydraulic Systems)

The user attests:

> I have never previously downloaded, inspected the numerical measurements from, experimented with, or optimized any algorithm against either of these datasets:
>
> - UCI 791 — MetroPT-3
> - UCI 447 — Condition Monitoring of Hydraulic Systems
>
> My previous LRSC experiments were conducted through the prescribed Windows PowerShell and Ubuntu commands, followed by local automated execution.

This is an attestation supplied by the user on November 25, 2026. It does not authorize either dataset's acquisition or evaluation.

## Historical-provenance consistency check

The available P10-M3b development provenance was inspected without opening raw measurement values or any reserved holdout. Its input manifest records ten development series from `EuStockMarkets.csv`, `seattle-weather.csv`, and `co2-concentration.csv`, with source IDs `european_stock_indices`, `seattle_weather`, and `mauna_loa_co2`. The P10-M3b report explicitly says no UCI source, new dataset, or holdout was accessed. Its environment record has `prospective_downloads_or_UCI_acquisition: false` and `historical_final_holdouts_accessed: false`. The archived M2b2 evidence records the 13 hash-pinned M2a synthetic fixtures, not either attested UCI measurement set.

These historical records are consistent with the user's attestation. They cannot independently establish personal activity outside the preserved research provenance.

**No prospective measurement data were downloaded or inspected for this provenance review. No reserved holdout was accessed.**
