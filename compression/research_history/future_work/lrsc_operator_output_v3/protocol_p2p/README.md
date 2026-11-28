# V3-P2P preregistration design staging

This package ONLY verifies P2O, copies a new prospective evaluation design and source-candidate list into a new results folder, and writes fresh hashes. **No network activity; no prospective data, no reserved holdouts, no encoding or decoding.**

Run `python -B p2p_stage.py --root D:\\2111` from a Windows terminal (using the existing project virtual environment). The program rejects an existing output folder, verifies package SHA256SUMS, and checks the full 170-entry P2O snapshot manifest before creating output.

`P2P_PROTOCOL_DESIGN.md` remains a **design**, not a finalized preregistration. P2Q must finish the comparator code and data access rules before any new prospective data are examined.
