# LRSC V3-P2R — Pre-acquisition source and ingestion validation

This development-only tool checks unchanged P2O, P2P and P2Q evidence and locks the exact P2Q comparator source hashes and a **synthetic-tested** ingestion/transform implementation. It **does not download** or inspect any of the three prospective UCI dataset files; it also does not touch either reserved final holdout.

### Prerequisites

Unmodified D: drive projects:

- `D:\\2111\\results\\lrsc_operator_output_v3\\p2o_candidate_snapshot`
- `D:\\2111\\results\\lrsc_operator_output_v3\\p2p_protocol_design`
- `D:\\2111\\results\\lrsc_operator_output_v3\\p2q_comparator_development`
- `D:\\2111\\future_work\\lrsc_operator_output_v3\\comparator_p2q`

Use existing virtual-environment Python with NumPy; no network or new dependencies. Run from a new folder:

```
& 'D:\2111\project\.venv\Scripts\python.exe' -B 'D:\2111\future_work\lrsc_operator_output_v3\preacquisition_p2r\p2r_stage.py' --root 'D:\2111'
```

P2R refuses to overwrite an existing results folder. If any gate fails, preserve logs and do not edit frozen evidence. Pass status is **P2R_PREACQUISITION_VALIDATED_NOT_FINAL**, *not* prospective-ready authorization. The next stage is to freeze the final acquisition/replay protocol and source artifacts before first test observation.
