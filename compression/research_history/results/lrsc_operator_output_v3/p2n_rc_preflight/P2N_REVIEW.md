# P2N: Portable codec release-readiness preflight

**Status: evidence verified; candidate NOT frozen; production NOT approved.**

This checks existing P2M Windows/Ubuntu evidence without encoding new data, changing historical sources or opening holdouts.

## Verified

- Package source/fixture hashes: **160**
- Windows evidence hashes: **153**
- Ubuntu evidence hashes: **146**
- Exact Windows/Ubuntu case CSV match and saved stream hashes: **142/142**
- Complete serialized bytes: **12,251**; 117 index, 25 dense
- Maximum recorded relative L2: **0.0004901638698996472**, below 0.001

## Release-readiness gaps

1. This is a development-data replay, not a new prospective or blind evaluation.
2. The codec targets exactly 99 finite FP64 samples of a derived periodic-Laplacian output, not the source measurements or arbitrary files.
3. L3C1 and P2B1 version 1 are the only supported binary formats; compatibility beyond these versions is not promised.
4. CRC32 detects accidental corruption but does not provide authentication or protect against intentional forgery.
5. The CLI requires NumPy even to read/write .npy for decode, although importing the decoder itself uses only the standard library.
6. The CLI loads the .npy input before validating its shape; a future untrusted-input release should enforce bounded input-file sizes and resource limits.
7. Platform and dependency support ranges, installer/wheel metadata, and independent adversarial/fuzz review are not yet completed.
8. A prospective generic sparsity-matched comparison is still needed; no LRSC-specific superiority is established.
9. Both reserved final holdouts must remain unopened until the candidate and evaluation protocol are frozen.

## Research decision

Preserve P2M and its sources exactly. Proceed with a separately versioned release-candidate package specification and prospective benchmark plan. No independent compression superiority is established and no final holdout may be accessed in this preflight.
