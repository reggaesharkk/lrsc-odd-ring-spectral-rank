# LRSC V3 P2AC-I1-R2 corrected integrated synthetic engineering gate

1. Verify the downloaded ZIP SHA-256 before expansion.
2. Install the archive into a **new** directory `D:\2111\future_work\lrsc_operator_output_v3\p2ac_i1_r2`. Do not overwrite old data.
3. Run `powershell.exe -NoProfile -ExecutionPolicy Bypass -File D:\2111\future_work\lrsc_operator_output_v3\p2ac_i1_r2\RUN_P2AC.ps1 -Root D:\2111`.
4. After Windows passes, run `bash /mnt/d/2111/future_work/lrsc_operator_output_v3/p2ac_i1_r2/RUN_P2AC_UBUNTU.sh /mnt/d/2111` in Ubuntu.

P2AC-I1 executes 71 local security/unit tests and 665 full synthetic codec stream regressions. It does not download any original measurements; both reserved final holdouts stay untouched. The source-domain policy and final statistical preregistration are still provisional. Live acquisition entrypoint always blocks before network activity.

I1-R1 strictly fixes the authentic 10-entry P2R P2Q source-lock schema, which has nested p2q/ and tests/ paths. Original I1 sources and archives must not be edited. I1-R1 does not approve data acquisition.

## R2 narrow correction (Windows WinError 1314)
R1 is preserved unchanged. The only modified executable test is `test_47_symlink_root`.
When native symbolic-link creation is permitted, it exercises a real filesystem symlink.
When Windows reports `WinError 1314`, it patches only `Path.is_symlink` within the test,
asserts that `capture_injected` raises `ValueError("Symlink root")` and publishes nothing.
This fallback does NOT certify native Windows link detection. The P2AC transport,
parser, source-lock validator and frozen codec code have not been modified.
The R2 runner has its own new output directory and correct success banner (71/71).
