# Native build correction note

The first ZFP CMake configuration used its upstream default ZFP_WITH_OPENMP=ON. The cache showed this, and the first CLI binary linked libgomp; this contradicted the intended single-threaded, no-OpenMP configuration in the initial provenance JSON. That initial record is retained as P10_M2B2_NATIVE_BUILD_INITIAL_OPENMP_ON.json (SHA-256 DB93406F1240964FE1345506C295650FD769A8D3C88487E6C79071F4AECEF6AD).

The final codec build explicitly sets ZFP_WITH_OPENMP=OFF, uses one build job, and sets OMP_NUM_THREADS=1. The current P10_M2B2_NATIVE_BUILD.json, binary SHA-256 hashes, and ldd output describe the corrected binaries. The pinned upstream source checkout remains unchanged.

The initial native decode preflight also identified required CLI header/type flags for ZFP and FPZIP. The benchmark wrapper now supplies those native CLI flags. The final preflight evidence records independent round trips after correction.
