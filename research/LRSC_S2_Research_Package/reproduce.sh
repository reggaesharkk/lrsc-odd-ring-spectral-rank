#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

python3 s2_certify.py \
  --omit 17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41 \
  --output S2_WITNESS_K25.json > logs/S2_K25_CERTIFY.log 2>&1

python3 s2_independent_verify.py \
  --certificate S2_WITNESS_K25.json \
  --export-bb S2_BB_INTERVALS.txt > logs/S2_K25_INDEPENDENT.log 2>&1

g++ -O3 -std=c++17 -Wall -Wextra -Wconversion \
  s2_exact_box_bb.cpp -o s2_exact_box_bb > logs/S2_BUILD.log 2>&1
printf '%s\n' 'BUILD_PASS: g++ C++17 exact box search' >> logs/S2_BUILD.log

./s2_exact_box_bb S2_BB_INTERVALS.txt 20000000 > logs/S2_BB_SEARCH.log 2>&1

python3 -m unittest -v test_s2_joint > logs/S2_TESTS.log 2>&1

python3 make_manifest.py
sha256sum -c SHA256SUMS.txt
