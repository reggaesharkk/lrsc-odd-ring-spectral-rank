# LRSC V3 P2AC-L0 — Linux cross-platform synthetic replay

**Not the complete P2AC acquisition runner.** This is one auditable prerequisite.

- Run on Ubuntu/WSL with the isolated Python 3.12.10, NumPy 2.5.5, python-zstandard 0.25.0 venv already installed at `~/lrsc_p2ac_verify/.venv`.
- Reads only historical P2Y synthetic evidence, P2AB manifest and pinned P2X/P2R/P2T/P2M/P2Q source paths on `/mnt/d/2111`.
- Rebuilds 96 in-memory synthetic slots, produces 665 streams using frozen seven-codec source, decodes/reconstruction-checks each and demands corruption rejection.
- Compares complete SHA-256 and encoded size of **all 665 individual Linux streams** against the existing Windows `p2y_cases.csv`; compares 96 eligibility slots and seven byte totals.
- Writes `P2AC_L0_SUMMARY.json`, `p2ac_linux_cases.csv`, `p2ac_linux_slots.csv`, `p2ac_differences.json` and a four-file SHA-256 manifest into a new directory in Linux HOME. Refuses overwrite.
- A return code of **2** means platform differences were found and preserved to disk for review; do not edit frozen encoders to make the test pass.
- A return code of **1** means missing or changed evidence, software/environment drift, or invalid data. Do not bypass.
- **No network, real prospective measurement acquisition, holdout access, freeze, or production approval.** This uses the same frozen codec algorithms rather than an independently authored decoder.

Run:

```bash
cd ~/Downloads # or any directory where you extracted the ZIP
bash /path/to/extracted/RUN_P2AC_L0_UBUNTU.sh /mnt/d/2111
```

Expected if bitstreams match: `RESULT: CROSS_PLATFORM_665_STREAMS_MATCH EVIDENCE 4/4`.

The later complete P2AC acquisition design and independent security review remain open.
