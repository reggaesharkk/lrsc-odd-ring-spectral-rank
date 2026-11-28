# LRSC-S2 independent audit and full-cardinality exclusion

Date: 2026-11-25. Read-only audit of supplied S2 package, plus newly written lexicographic exclusion code and a rational-input exporter. No repository changes.

## Results
- Original ZIP SHA-256: 68a64a699fc9d29f86b630c9fa0da539f84c32cc9ff8750da2bf1b15e938629b. Original internal manifest SHA-256: f74335f34a8bbbc2d8cf30b6202d603107a71c3985f6bd1534c2acd723847b4a. All 18 listed files matched; standalone report matched the archived report.
- Original primary and secondary witness JSON files, 4,950-row interval input and complete exclusion transcript reproduced byte-for-byte. Seven unit tests passed. Original q=26..39 search covers K=11..24 and visited 4,458,484 nodes.
- New rational exporter constructs field, channels and output from the primary rational interval primitives, instead of the original integer-grid exporter. Both exports are byte-identical at scale 10^15 (SHA-256 214d3e3faa83a6b8b6c2aa42f72b9f5d4683247696360f99653e1169f67d8589).
- New C++ traversal checks q=26..50 (K=0..24). It uses direct sorting of each suffix's coordinate endpoint lists and increasing-index tuple traversal, with combinatorial coverage counters. It visited 10,733,652 nodes and excluded exactly 499,744,650,202,436 distinct subsets, with zero survivors. Both coefficient exports yielded identical transcripts. This establishes the joint lower bound without relying on the old K<=10 exclusion. It does not independently reproduce the old output-only result.
- The original 25-channel witness (0..16 and 42..49) passes each 0.001 relative L2 limit. Thus K_joint=25 at the stated M=99 benchmark and throughout the existing inward-rounded same-mask cell for positive A.

## Proof of alternate traversal
For a fixed ordered prefix of omissions and k required omissions in the remaining suffix, the sum of the k smallest lower endpoints bounds any descendant's residual coordinate from below; the sum of the k largest upper endpoints bounds it from above. Prefix interval endpoints are added. The squared distance from zero to each coordinate interval is a nonnegative lower bound on that coordinate's squared residual. Summation gives a valid lower bound for each norm separately. If it exceeds the outward upper pass threshold, all C(n,k) descendants are infeasible. Otherwise, choosing each possible next omitted index partitions the subtree disjointly; when k=0 there is exactly one possible subset. Coverage counters are checked against C(50,q) independently for each q. All counts fit uint64. Endpoint magnitudes are checked <=2e15; each partial sum uses at most 50 terms and each 99-coordinate square sum <=9.9e35, below 2^127-1. All decisions use integer arithmetic.

## Caveats and minor issues
The two coefficient exporters use separate rational/fixed-point representations but share the same mathematical cosine/Taylor approach. The new traversal shares the mathematical box bound with the original, not its DP implementation or binary branching. This is a computer-assisted proof, not a formally verified program or a general compression result. The original C++ variable `certified_pass_leaves` is misleading: its test against upper threshold bounds cannot itself certify a pass (one needs a lower threshold bound); no leaf was reached, so the exclusion is unaffected. The Python defaults refer to earlier candidate witnesses; use the explicit K25 arguments. The original mask hash label says bits_lsb_first but hashes one byte per Boolean. Neither issue affects the proof. No literature novelty claim is made.

## Reproduction (Linux/WSL with Python 3 and GCC/Clang C++17)
From this directory after extracting the audit ZIP:

```sh
sha256sum -c SHA256SUMS.txt
unzip ORIGINAL_S2.zip
(cd LRSC_S2_Research_Package && sha256sum -c SHA256SUMS.txt)
python3 alternate/export_primary_boxes.py alternate/REBUILT_BOXES.txt
cmp alternate/REBUILT_BOXES.txt LRSC_S2_Research_Package/S2_BB_INTERVALS.txt
g++ -O3 -std=c++17 -Wall -Wextra -Wconversion alternate/s2_lex_audit.cpp -o alternate/s2_lex_audit
alternate/s2_lex_audit alternate/REBUILT_BOXES.txt > alternate/REBUILT_SEARCH.log
cmp alternate/REBUILT_SEARCH.log alternate/S2_LEX_AUDIT.log
```

For original replay commands see original package report and reproduce.sh; use a separate copy if preserving original hashes. Do not claim performance or novelty from this certificate.
