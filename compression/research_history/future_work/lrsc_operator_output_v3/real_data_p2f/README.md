# V3-P2F external-source pilot

This is a development stress test on real *measured source series*, transformed into 99-point LRSC operator outputs. The experiment does **not** compress the original source data.

Run the ZIP verification and PowerShell setup command supplied in ChatGPT. The PowerShell runner validates frozen P2B/P2C source hashes and benchmark manifests, downloads only the three declared CSV data files, then calls run_p2f.py. The Python benchmark uses the pre-existing encoder and independent decoder implementations without modifying them.

Results are placed under `D:\2111\results\lrsc_operator_output_v3\p2f_real_data`. The data snapshot and binary winners are archived with hashes. Previous work and holdouts are never modified.

The test deliberately records failures and degenerate outputs instead of dropping them to inflate a win rate. Any success is generic sparse-Laplacian coding unless stronger mechanism-specific matched controls justify more.

Public sources: R `EuStockMarkets` (https://github.com/vincentarelbundock/Rdatasets), Vega Datasets Seattle weather and atmospheric CO2 (https://vega.github.io/vega-datasets/). The retrieved source data are third-party content, retain their attribution and upstream licensing.
