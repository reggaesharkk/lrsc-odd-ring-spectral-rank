#!/usr/bin/env bash
set -euo pipefail

evidence=${1:?D: evidence path required}
case "$evidence" in /mnt/d/*) ;; *) echo "evidence must be on D:" >&2; exit 2 ;; esac
tmp="${evidence}.child-output"
limit=134217728
set +e
/usr/bin/systemd-run --user --scope \
  --property="MemoryMax=${limit}" \
  --property=MemorySwapMax=0 \
  --property=TasksMax=64 \
  -- /usr/bin/python3 -c 'import pathlib; p=pathlib.Path("/proc/self/cgroup").read_text(); cg=[x.split(":",2)[2] for x in p.splitlines() if x.startswith("0::")][0]; print(pathlib.Path("/sys/fs/cgroup"+cg+"/memory.max").read_text().strip(), flush=True); x=bytearray(268435456); print("unexpected allocation success")' \
  >"$tmp" 2>&1
rc=$?
set -e
limit_readback=$(grep -E '^[0-9]+$' "$tmp" | head -n 1 | tr -d '\r')
{
  echo "status=$([ "$rc" -ne 0 ] && echo PASS || echo FAIL)"
  echo "memory_max_bytes=$limit"
  echo "memory_max_readback=$limit_readback"
  echo "child_exit_code=$rc"
  echo "synthetic_allocation_bytes=268435456"
  echo "persistent_policy_changed=false"
  cat "$tmp"
} >"$evidence"
rm -f -- "$tmp"
if [[ "$rc" -eq 0 || "$limit_readback" != "$limit" ]]; then
  echo "WSL cgroup memory limit was not enforced as expected" >&2
  exit 1
fi
echo "WSL_CGROUP_MEMORY_LIMIT_SELF_TEST=PASS"
