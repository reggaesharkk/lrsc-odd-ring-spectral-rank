# P10-M3a — synthetic serialized selector pilot

Development only. No real/prospective data or holdout access. The selector replays the 13 existing M2b1 primary joint-tau=0.001 candidates and generates an affine-only control (direct and outer-compressed) with the frozen M2a code. All 104 candidates are decoded and gated. 65 selected streams use a common envelope: 8-byte magic/version, 1-byte mode, payload, 4-byte CRC32. One output per entire series, not a block-hybrid. The prototype dispatches to the frozen M1 and M2b1 decoders; the M2b1 module contains both encoding and decoding functions, so this is not a new standalone independent hybrid decoder. Dependency costs excluded. No native ZFP/SZ3 in selector; no DCT in selector. No claim of generalization or LRSC-specific novelty. See evidence summary and case CSV.

Run with Python, NumPy, SciPy, Blosc2 (local versions 2.3.5, 1.17.0, 4.3.3). Supply folder containing both exact pinned source ZIPs, already downloaded previously:

`python run_m3a.py --archives <folder> --output <new-output-folder>`

The real-data task is separate: CODEX_M3B_REAL_DEVELOPMENT_TASK.md specifies precisely which historical coordinates may be used. P2F_ALLOWED_WINDOWS.csv is the exact previously uploaded historical P2F case CSV, not raw data. No new source acquisition is authorized. Raw source CSVs were not available in the current ChatGPT environment, so M3b is not executed here.
