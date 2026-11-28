# LRSC V3 P2AC-I1 integrated synthetic engineering gate

1. Verify the downloaded ZIP SHA-256 before expansion.
2. Install the archive into a **new** directory `D:\2111\future_work\lrsc_operator_output_v3\p2ac_i1`. Do not overwrite old data.
3. Run `powershell.exe -NoProfile -ExecutionPolicy Bypass -File D:\2111\future_work\lrsc_operator_output_v3\p2ac_i1\RUN_P2AC.ps1 -Root D:\2111`.
4. After Windows passes, run `bash /mnt/d/2111/future_work/lrsc_operator_output_v3/p2ac_i1/RUN_P2AC_UBUNTU.sh /mnt/d/2111` in Ubuntu.

P2AC-I1 executes 64 local security/unit tests and 665 full synthetic codec stream regressions. It does not download any original measurements; both reserved final holdouts stay untouched. The source-domain policy and final statistical preregistration are still provisional. Live acquisition entrypoint always blocks before network activity.
