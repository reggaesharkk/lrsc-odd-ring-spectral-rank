# M0 cross-platform evidence audit

All six SHA-256 checks on the eight uploaded evidence files passed. Both suites report 8/8 and 45 cases. Summary JSON bytes identical; test logs differ only in elapsed time (0.164 s / 0.231 s). CSV rows agree except sinusoid at n=7,128,256. Output SHA-256 differs for those three rows. Both summaries retain `cross_platform_bitwise_parity_proven: false` and match fixed reference fingerprint `67e91d0e656780c42ea31a6300315aee7967fccf71024c9c1cbdec588a60772c`.

The M0 fixture source uses math.sin for sinusoidal inputs. Different platform libm implementations can produce different binary64 inputs; this is a plausible explanation, not established from reports alone because exact input bytes were not included. No claim of global parity. M1 uses identical shipped byte streams and expected decoded output hashes to isolate decoder arithmetic. No historical outputs altered.
