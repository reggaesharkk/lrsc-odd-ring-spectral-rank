# LRSC V3-P2U: offline pre-acquisition review only

No dataset downloads, no HTTP HEAD/GET, no reading new observations, no final holdouts. This is a reproducibility and read-once contract rehearsal. It does **not** authorize accessing the proposed new UCI sources.

In Windows PowerShell after verifying the downloaded ZIP SHA256, extract under `D:\2111\future_work\lrsc_operator_output_v3\acquisition_p2u` and run `RUN_P2U.ps1 -Root D:\2111`. Existing P2O-P2T evidence must be present, unchanged, and verifiable. Python/NumPy/zstandard must match the P2T audit.

Expected output folder: `D:\2111\results\lrsc_operator_output_v3\p2u_acquisition_review`. Any existing folder makes the script fail without overwriting it.

A pass means **offline acquisition code and protocol plan staged**, not that the UCI archive URLs or response hashes have been verified. New data and reserved final holdouts must remain untouched.
