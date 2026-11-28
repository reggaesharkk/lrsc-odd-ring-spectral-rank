# LRSC-S2 executable research package

This package contains the fixed-benchmark joint field/output result, exact
interval witness certificates, the exact-integer exclusion search for
K=11…24, an independent witness verifier, complete run logs, and a SHA-256
manifest.

## Main result

For M=99, k_idx=49, A=0.5, theta=0.08, the minimum fixed channel-subset size
meeting both relative L2 limits of 0.001 is **K_joint=25**. The selected
channels are 0–16 and 42–49. Exact certified relative errors are enclosed by
the intervals in `S2_WITNESS_K25.json`. The complete reasoning and source audit
are in `LRSC_S2_RESEARCH_REPORT.md`.

The minimum proof combines the repository's existing exact output-only
exclusion for K≤10 with the new exact interval box branch-and-bound excluding
K=11…24. The original analytic theorem result rank(V)=41 is separate from
both finite subset counts.

## Files

| Path | Purpose |
|---|---|
| `s2_certify.py` | Primary rational-interval witness builder and certifier |
| `s2_independent_verify.py` | Separate fixed-point integer interval recomputation; exports exact search input |
| `s2_exact_box_bb.cpp` | Exact-integer coordinate-box branch-and-bound exclusion |
| `s2_search_heuristic.py` | Optional NumPy candidate discovery only; not proof code |
| `test_s2_joint.py` | Seven regression and artifact-coverage checks |
| `S2_WITNESS_K25.json` | Certified K=25 witness and exact squared-ratio interval data |
| `S2_INDEPENDENT_CHECK_K25.json` | Independent verifier output |
| `S2_BB_INTERVALS.txt` | Outward-rounded channel intervals consumed by C++ search |
| `logs/` | Actual primary, independent, branch-bound, heuristic, and test logs |
| `LRSC_S2_RESEARCH_REPORT.md` | Full research report, sources, proof sketch, and limitations |
| `SHA256SUMS.txt` | SHA-256 evidence manifest for the package files |

## Reproduce

Requires Python 3.10+, GCC/Clang C++17, and no paid cloud resources. NumPy is
needed only for the optional heuristic.

```sh
python3 s2_certify.py --omit 17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41 --output S2_WITNESS_K25.json
python3 s2_independent_verify.py --certificate S2_WITNESS_K25.json --export-bb S2_BB_INTERVALS.txt
g++ -O3 -std=c++17 -Wall -Wextra -Wconversion s2_exact_box_bb.cpp -o s2_exact_box_bb
./s2_exact_box_bb S2_BB_INTERVALS.txt 20000000
python3 -m unittest -v test_s2_joint
sha256sum -c SHA256SUMS.txt
```

The exact search processes omitted counts 26–39 (retained cardinalities
24–11). A q run is an exclusion proof only if it completes with zero leaves;
the recorded run completed every q. A reduced node cap may produce
`INCOMPLETE_NODE_LIMIT` and must not be presented as a proof.

The C++ search uses GNU/Clang `__int128`; the supplied file is intended for
Linux, WSL, or GCE. It has not been ported to MSVC. The Python witness
certificates use only the standard library.

The report makes no claim for the other theta mask cells, no claim about
general-purpose compression bit rates, and no claim about unseen or held-out
data.
