"""Run the compiled decision paths and verify the protected reference rows."""
import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE_ROWS = "1f33065ec2f70447f61d59a8063177bbea2253250684a0fdaeab6a092edf8a18"


def check_rows(data):
    lines = data.splitlines(keepends=True)
    retained = b"".join(row for row in lines if not row.startswith((b"7,", b"8,")))
    if hashlib.sha256(retained).hexdigest() != BASE_ROWS:
        raise ValueError("Apple9+ golden rows changed from 4250b866")
    for key in (b"7,24", b"7,32", b"8,10", b"8,19", b"8,38"):
        cases = {r.split()[1] for r in lines if r.startswith(key + b" ")
                 and b" Qwen4-35B-A3B " in r}
        if not {b"attention-prefill", b"attention-verify"} <= cases:
            raise ValueError(f"Qwen4 reference rows missing for {key!r}")
    print("PASS protected Apple9+ reference rows and Qwen4 Apple7/8 coverage", flush=True)


def main():
    check_rows((ROOT / "dev/tests/engine/kernel_selection_golden.txt").read_bytes())
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp) / "device-bdd"
        link = "-Wl,-dead_strip" if sys.platform == "darwin" else "-Wl,--gc-sections"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-O2",
                        "-ffunction-sections", "-fdata-sections", link, "-Iruntime",
                        "qualification/apple78/device_bdd.cpp",
                        "runtime/metal/DeviceCapabilities.cpp", "runtime/ops/KernelSelection.cpp",
                        "-o", binary], cwd=ROOT, check=True)
        subprocess.run([binary], check=True)


if __name__ == "__main__":
    main()
