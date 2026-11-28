# LRSC P2AC-I3-P3 — buffered local TLS to custody review

**Research-only, no prospective acquisition.** Date 2026-11-23.

This versioned package embeds **unaltered, SHA-256-pinned copies** of the prior P0, P1 and P2 packages, then extracts and checks their member hashes in a throwaway local directory. It exercises the P0 TLS connection via P1's localhost fixture and records P2 create-only custody receipts. This is a *buffered test bridge*, **not** an integrated streaming production acquisition tool.

The loopback certificate private keys are published fixtures and cannot be trusted for any public production request. The fixture bytes beginning with `PK` are deliberately **not** a valid ZIP; neither raw scientific archives nor P2X parser, decoder, or prospective data are tested in P3. The I3-P0 `acquire_live` stub remains disabled. No public network requests are intended.

## Why this is useful

Previous P1 proved real TLS behavior in isolation; P2 proved interruption and receipt behavior in isolation. P3 now tests the chain **loopback TLS -> header and body checks -> P2 start/success or failure record -> read-only independent scan**. It verifies recorded bytes and failed attempt treatment. It does NOT guarantee actual network-attempt journaling, since P1 buffers a response before P2 writes it; nor does it establish complete provenance, power-cut durability, hardening against another local writer, or scientific validity.

## Windows PowerShell

Run `RUN_I3_P3_WINDOWS.ps1` in a fresh terminal, or invoke it with `powershell -NoProfile -ExecutionPolicy Bypass -File ...` after verifying the package ZIP SHA-256. Requires Python 3.12 (no external libraries).

## Ubuntu

Run `bash RUN_I3_P3_UBUNTU.sh` after extracting from a verified ZIP; the script uses the existing `~/lrsc_p2ac_verify/.venv/bin/python` and creates a new separate results folder.

## No-go

Passing 23/23 local tests never authorizes a public GET, never certifies production HTTPS or the scientific preregistration. Remaining priority is science: exact numeric policies, independent decoder, matched LRSC-off ablation and a frozen analysis protocol. A separate production transport/custody review is required before any prospective acquisition.
