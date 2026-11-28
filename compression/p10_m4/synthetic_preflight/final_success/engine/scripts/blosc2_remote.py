"""Transparent Windows-to-WSL RPC adapter for frozen M2b1 Blosc2 calls."""
from __future__ import annotations

import base64
import json
import subprocess
import sys
import types
import json
from pathlib import Path
from types import SimpleNamespace


WORK = Path(__file__).resolve().parents[1]
MOUNT = "/mnt/d/2111/future_work/lrsc_operator_output_v3/p10_m3b_real_regime"
PYTHON = f"{MOUNT}/venv_wsl/bin/python"
WORKER = f"{MOUNT}/scripts/blosc2_worker.py"
M2B2 = Path("/mnt/d/2111/future_work/lrsc_operator_output_v3/p10_m2b2")
LIBRARY_DIRS = (
    "native_build/zfp/lib", "native_build/fpzip/lib", "native_build/sz3/lib",
    "native_codecs/zfp/lib", "native_codecs/fpzip/lib", "native_codecs/sz3/lib",
)


class RemoteBlosc2:
    def __init__(self) -> None:
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        limits = json.loads((WORK / "P10_M4_RESOURCE_LIMITS.json").read_text(encoding="utf-8"))
        library_path = ":".join(str(M2B2 / name) for name in LIBRARY_DIRS)
        wsl_env = [
            "OMP_NUM_THREADS=1", "OPENBLAS_NUM_THREADS=1", "MKL_NUM_THREADS=1",
            "PYTHONNOUSERSITE=1", "PYTHONDONTWRITEBYTECODE=1",
            f"TMPDIR={WORK.as_posix()}/temp", f"LD_LIBRARY_PATH={library_path}",
        ]
        self.process = subprocess.Popen(
            [
                "wsl.exe", "--cd", MOUNT, "/usr/bin/systemd-run", "--user", "--scope", "--quiet",
                "--property=MemoryMax=" + str(int(limits["wsl_cgroup_memory_max_bytes"])),
                "--property=MemorySwapMax=0",
                "--property=TasksMax=" + str(int(limits["wsl_tasks_max"])),
                "--", "/usr/bin/env", "-u", "LD_PRELOAD", "-u", "LD_AUDIT",
                "-u", "LD_LIBRARY_PATH", "-u", "PYTHONPATH", "-u", "PYTHONHOME",
                *wsl_env, PYTHON, WORKER,
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
            creationflags=creationflags,
        )
        self.codec_seconds = {"compress": 0.0, "decompress": 0.0}
        self.codec_calls = {"compress": 0, "decompress": 0}
        greeting = self.request({"op": "hello"})
        self.version = greeting["blosc2"]
        if self.version != "4.3.3":
            self.close()
            raise RuntimeError(f"Blosc2 version drift: expected 4.3.3, got {self.version}")
        self.environment = greeting

    def request(self, request: dict) -> dict:
        if self.process.poll() is not None:
            detail = self.process.stderr.read() if self.process.stderr else ""
            raise RuntimeError(f"Blosc2 WSL worker exited: {detail[-2000:]}")
        if self.process.stdin is None or self.process.stdout is None:
            raise RuntimeError("Blosc2 WSL worker pipes are unavailable")
        self.process.stdin.write(json.dumps(request, separators=(",", ":")) + "\n")
        self.process.stdin.flush()
        line = self.process.stdout.readline()
        if not line:
            detail = self.process.stderr.read() if self.process.stderr else ""
            raise RuntimeError(f"Blosc2 WSL worker returned no response: {detail[-2000:]}")
        response = json.loads(line)
        if not response.get("ok"):
            raise RuntimeError(f"Blosc2 WSL worker error: {response.get('error')}")
        if request.get("op") in self.codec_seconds:
            op = request["op"]
            self.codec_seconds[op] += float(response.get("codec_seconds", 0.0))
            self.codec_calls[op] += 1
        return response

    def snapshot(self) -> dict:
        return {
            "codec_seconds": dict(self.codec_seconds),
            "codec_calls": dict(self.codec_calls),
        }

    def compress(self, data: bytes, typesize: int = 1, clevel: int = 9, filter=None, codec=None) -> bytes:
        filter_name = str(filter or "NOFILTER").split(".")[-1]
        codec_name = str(codec or "ZSTD").split(".")[-1]
        response = self.request({
            "op": "compress",
            "data": base64.b64encode(data).decode("ascii"),
            "typesize": int(typesize),
            "clevel": int(clevel),
            "filter": filter_name,
            "codec": codec_name,
        })
        return base64.b64decode(response["data"], validate=True)

    def decompress(self, data: bytes) -> bytes:
        response = self.request({
            "op": "decompress",
            "data": base64.b64encode(data).decode("ascii"),
        })
        return base64.b64decode(response["data"], validate=True)

    def close(self) -> None:
        if self.process.poll() is not None:
            return
        try:
            if self.process.stdin is not None:
                self.request({"op": "close"})
        except Exception:
            pass
        try:
            self.process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.process.terminate()
            self.process.wait(timeout=10)

    def install_module_proxy(self) -> types.ModuleType:
        proxy = types.ModuleType("blosc2")
        proxy.__version__ = self.version
        proxy.Filter = SimpleNamespace(SHUFFLE="SHUFFLE", NOFILTER="NOFILTER")
        proxy.Codec = SimpleNamespace(ZSTD="ZSTD")
        proxy.compress = self.compress
        proxy.decompress = self.decompress
        proxy.set_nthreads = lambda _count: None
        sys.modules["blosc2"] = proxy
        return proxy

    def __enter__(self) -> "RemoteBlosc2":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()


def main() -> None:
    with RemoteBlosc2() as remote:
        payload = bytes(range(256)) * 8
        for filter_name, typesize in (("NOFILTER", 1), ("SHUFFLE", 8)):
            compressed = remote.compress(payload, typesize=typesize, clevel=9, filter=filter_name, codec="ZSTD")
            if remote.decompress(compressed) != payload:
                raise RuntimeError(f"remote round-trip failed for {filter_name}")
        print(json.dumps({
            "status": "PASS",
            "worker": remote.environment,
            "roundtrips": ["NOFILTER+ZSTD", "SHUFFLE+ZSTD"],
            "payload_bytes": len(payload),
        }, indent=2))


if __name__ == "__main__":
    main()
