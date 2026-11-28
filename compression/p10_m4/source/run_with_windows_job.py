"""Run a command in a Windows Job Object with a job-wide commit ceiling.

The target starts suspended so Job membership is assigned before user code runs.
Child processes inherit membership. A child process tree is terminated when the
Job handle closes. No persistent policy or registry setting is changed.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import subprocess
import sys
import uuid
from ctypes import wintypes
from datetime import datetime, timezone
from pathlib import Path


JOB_OBJECT_LIMIT_JOB_MEMORY = 0x00000200
JOB_OBJECT_LIMIT_PROCESS_MEMORY = 0x00000100
JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
CREATE_SUSPENDED = 0x00000004
CREATE_UNICODE_ENVIRONMENT = 0x00000400
INFINITE = 0xFFFFFFFF
JOB_OBJECT_QUERY = 0x0004


class BasicLimitInformation(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_longlong),
        ("PerJobUserTimeLimit", ctypes.c_longlong),
        ("LimitFlags", wintypes.DWORD),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", wintypes.DWORD),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", wintypes.DWORD),
        ("SchedulingClass", wintypes.DWORD),
    ]


class IoCounters(ctypes.Structure):
    _fields_ = [(name, ctypes.c_ulonglong) for name in (
        "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
        "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]


class ExtendedLimitInformation(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", BasicLimitInformation),
        ("IoInfo", IoCounters),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


class StartupInfo(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD), ("lpReserved", wintypes.LPWSTR),
        ("lpDesktop", wintypes.LPWSTR), ("lpTitle", wintypes.LPWSTR),
        ("dwX", wintypes.DWORD), ("dwY", wintypes.DWORD),
        ("dwXSize", wintypes.DWORD), ("dwYSize", wintypes.DWORD),
        ("dwXCountChars", wintypes.DWORD), ("dwYCountChars", wintypes.DWORD),
        ("dwFillAttribute", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
        ("wShowWindow", wintypes.WORD), ("cbReserved2", wintypes.WORD),
        ("lpReserved2", ctypes.POINTER(ctypes.c_ubyte)),
        ("hStdInput", wintypes.HANDLE), ("hStdOutput", wintypes.HANDLE),
        ("hStdError", wintypes.HANDLE),
    ]


class ProcessInformation(ctypes.Structure):
    _fields_ = [
        ("hProcess", wintypes.HANDLE), ("hThread", wintypes.HANDLE),
        ("dwProcessId", wintypes.DWORD), ("dwThreadId", wintypes.DWORD),
    ]


def _raise_last_error(action: str) -> None:
    raise OSError(ctypes.get_last_error(), f"{action} failed")


def verify_current_job_limits(memory_bytes: int) -> dict[str, int | bool | str]:
    """Check the current process is assigned to the named capped Job Object."""
    if os.name != "nt":
        raise RuntimeError("Windows Job Object verification requires Windows")
    name = os.environ.get("LRSC_M4_JOB_NAME", "")
    if not name:
        raise RuntimeError("LRSC_M4_JOB_NAME is absent; process is not under the M4 launcher")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenJobObjectW.restype = wintypes.HANDLE
    kernel.OpenJobObjectW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
    kernel.IsProcessInJob.argtypes = [wintypes.HANDLE, wintypes.HANDLE, ctypes.POINTER(wintypes.BOOL)]
    kernel.QueryInformationJobObject.argtypes = [wintypes.HANDLE, wintypes.INT,
                                                 ctypes.c_void_p, wintypes.DWORD,
                                                 ctypes.POINTER(wintypes.DWORD)]
    job = kernel.OpenJobObjectW(JOB_OBJECT_QUERY, False, name)
    if not job:
        _raise_last_error("OpenJobObjectW")
    try:
        current = kernel.GetCurrentProcess()
        in_job = wintypes.BOOL()
        if not kernel.IsProcessInJob(current, job, ctypes.byref(in_job)) or not in_job.value:
            raise RuntimeError("current M4 process is not assigned to its named memory-capped Job Object")
        info = ExtendedLimitInformation()
        returned = wintypes.DWORD()
        if not kernel.QueryInformationJobObject(job, JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
                                                ctypes.byref(info), ctypes.sizeof(info),
                                                ctypes.byref(returned)):
            _raise_last_error("QueryInformationJobObject(current job)")
        required_flags = (JOB_OBJECT_LIMIT_JOB_MEMORY | JOB_OBJECT_LIMIT_PROCESS_MEMORY |
                          JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE)
        evidence = {
            "job_name": name,
            "current_process_in_job": True,
            "job_limit_flags": int(info.BasicLimitInformation.LimitFlags),
            "job_memory_limit_bytes": int(info.JobMemoryLimit),
            "process_memory_limit_bytes": int(info.ProcessMemoryLimit),
            "required_memory_bytes": memory_bytes,
        }
        if (info.BasicLimitInformation.LimitFlags & required_flags) != required_flags:
            raise RuntimeError("M4 Windows Job Object lacks one or more required memory/close flags")
        if info.JobMemoryLimit != memory_bytes or info.ProcessMemoryLimit != memory_bytes:
            raise RuntimeError("M4 Windows Job Object memory limits differ from the reviewed setting")
        return evidence
    finally:
        kernel.CloseHandle(job)


def run_in_job(command: list[str], memory_bytes: int, cwd: Path | None = None,
               evidence_path: Path | None = None) -> int:
    if os.name != "nt":
        raise RuntimeError("Windows Job Object enforcement requires Windows")
    if not command:
        raise ValueError("a command is required")
    if memory_bytes < 64 * 1024 * 1024:
        raise ValueError("memory cap must be at least 64 MiB")
    if cwd is not None and cwd.resolve().drive.upper() != "D:":
        raise ValueError("working directory must be on D:")
    if evidence_path is not None and evidence_path.resolve().drive.upper() != "D:":
        raise ValueError("Job evidence must be written on D:")

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, wintypes.INT,
                                                ctypes.c_void_p, wintypes.DWORD]
    kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    kernel.ResumeThread.argtypes = [wintypes.HANDLE]
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel.QueryInformationJobObject.argtypes = [wintypes.HANDLE, wintypes.INT,
                                                 ctypes.c_void_p, wintypes.DWORD,
                                                 ctypes.POINTER(wintypes.DWORD)]

    job_name = f"Local\\LRSC_M4_{os.getpid()}_{uuid.uuid4().hex}"
    job = kernel.CreateJobObjectW(None, job_name)
    if not job:
        _raise_last_error("CreateJobObjectW")
    process = ProcessInformation()
    try:
        limits = ExtendedLimitInformation()
        limits.BasicLimitInformation.LimitFlags = (
            JOB_OBJECT_LIMIT_JOB_MEMORY | JOB_OBJECT_LIMIT_PROCESS_MEMORY |
            JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        )
        limits.ProcessMemoryLimit = memory_bytes
        limits.JobMemoryLimit = memory_bytes
        if not kernel.SetInformationJobObject(job, JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
                                              ctypes.byref(limits), ctypes.sizeof(limits)):
            _raise_last_error("SetInformationJobObject")

        env = {
            "SystemRoot": os.environ.get("SystemRoot", r"C:\Windows"),
            "WINDIR": os.environ.get("WINDIR", os.environ.get("SystemRoot", r"C:\Windows")),
            "COMSPEC": os.environ.get("COMSPEC", r"C:\Windows\System32\cmd.exe"),
            "PATH": ";".join((str(Path(sys.executable).resolve().parent),
                               str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"),
                               os.environ.get("SystemRoot", r"C:\Windows"))),
            "TEMP": os.environ.get("TEMP", r"D:\2111\temp"),
            "TMP": os.environ.get("TMP", r"D:\2111\temp"),
            "TMPDIR": os.environ.get("TMPDIR", r"D:\2111\temp"),
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONNOUSERSITE": "1",
            "OMP_NUM_THREADS": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "LRSC_M4_JOB_NAME": job_name,
            "LRSC_M4_JOB_MEMORY_BYTES": str(memory_bytes),
        }
        env_block = "\0".join(f"{key}={value}" for key, value in sorted(env.items(), key=lambda pair: pair[0].casefold())) + "\0\0"
        env_buffer = ctypes.create_unicode_buffer(env_block)
        cmdline = ctypes.create_unicode_buffer(subprocess.list2cmdline(command))
        startup = StartupInfo()
        startup.cb = ctypes.sizeof(startup)
        cwd_string = str(cwd.resolve()) if cwd else None
        flags = CREATE_SUSPENDED | CREATE_UNICODE_ENVIRONMENT
        if not kernel.CreateProcessW(command[0], cmdline, None, None, False, flags,
                                     ctypes.cast(env_buffer, ctypes.c_void_p), cwd_string,
                                     ctypes.byref(startup), ctypes.byref(process)):
            _raise_last_error("CreateProcessW")
        if not kernel.AssignProcessToJobObject(job, process.hProcess):
            _raise_last_error("AssignProcessToJobObject")
        if kernel.ResumeThread(process.hThread) == 0xFFFFFFFF:
            _raise_last_error("ResumeThread")
        if kernel.WaitForSingleObject(process.hProcess, INFINITE) != 0:
            _raise_last_error("WaitForSingleObject")
        exit_code = wintypes.DWORD()
        if not kernel.GetExitCodeProcess(process.hProcess, ctypes.byref(exit_code)):
            _raise_last_error("GetExitCodeProcess")

        measured = ExtendedLimitInformation()
        returned = wintypes.DWORD()
        if not kernel.QueryInformationJobObject(job, JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
                                                ctypes.byref(measured), ctypes.sizeof(measured),
                                                ctypes.byref(returned)):
            _raise_last_error("QueryInformationJobObject")
        evidence = {
            "status": "PROCESS_COMPLETED_UNDER_WINDOWS_JOB_OBJECT",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "memory_limit_bytes": memory_bytes,
            "memory_limit_mib": memory_bytes // (1024 * 1024),
            "configured_job_memory_limit_bytes": int(measured.JobMemoryLimit),
            "configured_process_memory_limit_bytes": int(measured.ProcessMemoryLimit),
            "peak_job_memory_bytes": int(measured.PeakJobMemoryUsed),
            "peak_job_memory_within_limit": int(measured.PeakJobMemoryUsed) <= memory_bytes,
            "peak_process_memory_bytes": int(measured.PeakProcessMemoryUsed),
            "peak_process_memory_within_limit": int(measured.PeakProcessMemoryUsed) <= memory_bytes,
            "job_limit_flags": int(measured.BasicLimitInformation.LimitFlags),
            "job_name": job_name,
            "process_id": int(process.dwProcessId),
            "process_exit_code": int(exit_code.value),
            "command": command,
        }
        if evidence_path:
            evidence_path.parent.mkdir(parents=True, exist_ok=True)
            evidence_path.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(evidence, indent=2), flush=True)
        return int(exit_code.value)
    finally:
        if process.hThread:
            kernel.CloseHandle(process.hThread)
        if process.hProcess:
            kernel.CloseHandle(process.hProcess)
        kernel.CloseHandle(job)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--memory-mib", type=int, required=True)
    parser.add_argument("--cwd", type=Path)
    parser.add_argument("--evidence", type=Path)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command
    if command and command[0] == "--":
        command = command[1:]
    if args.self_test:
        if command:
            parser.error("--self-test and command cannot be combined")
        helper_dir = str(Path(__file__).resolve().parent)
        probe = f"""
import sys
sys.path.insert(0, {helper_dir!r})
from run_with_windows_job import verify_current_job_limits
verify_current_job_limits({args.memory_mib * 1024 * 1024})
print('JOB_LIMIT_READBACK=PASS', flush=True)
try:
    x = bytearray(536870912)
except MemoryError:
    print('JOB_ALLOCATION_BLOCKED=PASS', flush=True)
    sys.exit(42)
print('unexpected allocation success', flush=True)
sys.exit(0)
"""
        command = [sys.executable, "-c", probe]
    elif not command:
        parser.error("a command is required")
    code = run_in_job(command, args.memory_mib * 1024 * 1024, args.cwd, args.evidence)
    if args.self_test:
        if code != 42:
            raise RuntimeError(f"Windows Job Object memory self-test expected constrained-allocation exit 42, got {code}")
        result = json.loads(args.evidence.read_text(encoding="utf-8")) if args.evidence else {}
        if result.get("configured_job_memory_limit_bytes") != args.memory_mib * 1024 * 1024:
            raise RuntimeError("Windows Job Object did not retain the configured job memory limit")
        if result.get("configured_process_memory_limit_bytes") != args.memory_mib * 1024 * 1024:
            raise RuntimeError("Windows Job Object did not retain the configured process memory limit")
        if not result.get("peak_process_memory_within_limit"):
            raise RuntimeError("Windows Job Object process commit limit failed the synthetic memory self-test")
        print("WINDOWS_JOB_MEMORY_LIMIT_SELF_TEST=PASS", flush=True)
        return 0
    return code


if __name__ == "__main__":
    raise SystemExit(main())
