#!/usr/bin/env bash
set -euo pipefail

root=/mnt/d/2111/future_work/lrsc_operator_output_v3/p10_m4_final_review_20261125
m2b2=/mnt/d/2111/future_work/lrsc_operator_output_v3/p10_m2b2
export LD_LIBRARY_PATH="${m2b2}/native_build/zfp/lib:${m2b2}/native_build/fpzip/lib:${m2b2}/native_build/sz3/lib:${m2b2}/native_codecs/zfp/lib:${m2b2}/native_codecs/fpzip/lib:${m2b2}/native_codecs/sz3/lib"
unset LD_PRELOAD LD_AUDIT PYTHONPATH PYTHONHOME
export PYTHONNOUSERSITE=1
export PYTHONDONTWRITEBYTECODE=1
/usr/bin/python3 "${root}/scripts/verify_m4_sanitized_loader.py" \
  --output "${root}/P10_M4_SANITIZED_LOADER_VERIFICATION.json"
