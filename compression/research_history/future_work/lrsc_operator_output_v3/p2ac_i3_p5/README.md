# LRSC I3-P5 — First genuinely LRSC-mask-dependent codec, development-only

This is a new experimental codec separate from P2C/P2M and all frozen results. Built from the *specific* public v1.2 masked spectral-channel construction, with two controlled dictionaries that share codec mechanics. **Neither a full LRSC-off ablation nor a preregistered validation has yet occurred.** See `P5_SCIENTIFIC_SCOPE.md`.

Dependencies: Python 3.12+ and NumPy. No network, no root installation, no credentials.

1. Verify source package via its `.zip.sha256` before extracting.
2. Run `python -B -m unittest -v test_i3_p5_mechanism` in the extracted folder.
3. Run `python -B i3_p5_development_runner.py --root D:\\2111 --package <package_folder> --out <new_empty_path>` on Windows, or execute `RUN_I3_P5_UBUNTU.sh /mnt/d/2111` under WSL.

The original `D:\2111\results\lrsc_operator_output_v3\p2_development\development_outputs.npy` and its `development_index.json` must exist and match their hash. The runner neither guesses their location nor substitutes generated data. It creates a new evidence directory with all tested encoded blobs, case CSV, summary JSON and SHA-256 manifest. Original research files remain untouched.

If the input development vectors are unavailable, the benchmark must stop. A `PASS` on the 15 unit tests alone is NOT a compression-performance result.
