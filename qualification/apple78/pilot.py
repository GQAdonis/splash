"""One bounded M1 Max pilot. Use a fresh source clone. No install to PATH."""
import hashlib
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
TARGET = "unsloth/Qwen4-35B-A3B-GGUF"
MODEL = TARGET + ":UD-Q4_K_M"
DRAFT = "incoai/Qwen4-35B-A3B-DFlash2"
GIB = 1 << 30


def output(*args):
    return subprocess.check_output(args, cwd=ROOT, text=True, timeout=30).strip()


def check_host(system, arch, chip, memory, version, available):
    if (system, arch, chip, memory) != ("Darwin", "arm64", "Apple M1 Max", 64 * GIB):
        raise RuntimeError("requires native arm64 macOS on the 64 GiB Apple M1 Max")
    if tuple(map(int, version.split(".")[:2])) < (26, 4):
        raise RuntimeError("macOS 26.4 or later required")
    if available < 55 * GIB:
        raise RuntimeError("allow 55 GiB free for the isolated build, GGUF, draft and cache")


def revision(repo):
    with urllib.request.urlopen("https://huggingface.co/api/models/" + repo, timeout=30) as r:
        commit = json.load(r)["sha"]
    if not re.fullmatch("[a-f0-9]{40}", commit):
        raise ValueError("invalid model revision")
    return commit


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def verify_sources(record, rev, draft_rev):
    sources = json.loads(record.read_text())["sources"]
    for role, repo, commit in (("target", TARGET, rev), ("draft", DRAFT, draft_rev)):
        if sources[role] != {"repo": repo, "revision": commit}:
            raise ValueError(f"unexpected {role} source")
    return digest(record)


def run(work, receipt, name, command, limit, marker=None, **extra):
    log = work / (name + ".log")
    stage = {"name": name, "status": "RUNNING", "log": log.name}
    receipt["steps"].append(stage)
    save(work, receipt)
    print(name, log, flush=True)
    start = time.monotonic()
    with log.open("wb") as dest:
        proc = subprocess.Popen(command, cwd=ROOT, env={**os.environ, **extra},
                                stdout=dest, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            stage["exit"] = proc.wait(timeout=limit)
        except BaseException:
            stage["status"] = "INTERRUPTED"
            try:
                os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    pass
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
            raise
        finally:
            stage["seconds"] = round(time.monotonic()-start, 3)
    stage["sha256"] = digest(log)
    if stage["exit"] or marker:
        data = log.read_text(errors="replace")
        if stage["exit"] or (marker and marker not in data) or re.search(r"(?m)^\s*SKIP\b", data):
            stage["status"] = "FAILED"
            raise RuntimeError(f"review {log}")
    stage["status"] = "PASS"
    save(work, receipt)


def save(work, receipt):
    temp = work / "receipt.tmp"
    temp.write_text(json.dumps(receipt, indent=2)+"\n")
    temp.replace(work / "receipt.json")


def pilot(work, receipt):
    if sys.platform != "darwin" or platform.machine() != "arm64":
        raise RuntimeError("requires the physical M1 Max in native arm64 macOS")
    chip = output("sysctl", "-n", "machdep.cpu.brand_string")
    memory = int(output("sysctl", "-n", "hw.memsize"))
    version = output("sw_vers", "-productVersion")
    receipt.update(chip=chip, physical_bytes=memory, macos=version)
    check_host(platform.system(), platform.machine(), chip, memory, version,
               shutil.disk_usage(work).free)
    if not (3, 12) <= sys.version_info[:2] <= (3, 14):
        raise RuntimeError("Python 3.12 through 3.14 required")
    if any((ROOT / p).exists() or (ROOT / p).is_symlink() for p in ("build", ".venv")):
        raise RuntimeError("use a fresh checkout without a build or venv")
    if output("git", "status", "--porcelain", "--untracked-files=all"):
        raise RuntimeError("checkout must match the recorded commit")
    receipt.update(commit=output("git", "rev-parse", "HEAD"), python=sys.version.split()[0],
                   xcode=output("xcodebuild", "-version"), metal=output("xcrun", "-f", "metal"))
    for name in list(os.environ):
        if name.startswith(("SPLASH_", "HF_", "HUGGINGFACE_", "DYLD_", "MTL_")) or name in (
                "PYTHONPATH", "PYTHONHOME", "MAKEFLAGS", "MAKEFILES", "VIRTUAL_ENV", "CXX"):
            del os.environ[name]
    home = work / "home"
    home.mkdir()
    os.environ.update(HOME=str(home), HF_HOME=str(home/"hf"), SPLASH_DATA_DIR=str(home/"data"),
                      PYTHONDONTWRITEBYTECODE="1", HF_HUB_DISABLE_TELEMETRY="1",
                      PATH=str(Path(sys.executable).parent)+os.pathsep+os.environ["PATH"])
    run(work, receipt, "host-policy", [sys.executable, HERE/"policy.py"], 180, "PASS 7 rejection")
    test = "build/engine-tests/"
    lib = "build/splash.metallib"
    oracle, kernels = test+"model-runtime-oracle", test+"qwen4-kernels"
    make = ["make", "-j4", "PYTHON_CANDIDATES="+sys.executable]
    run(work, receipt, "build", make+["all", oracle, kernels, test+"kernel-selection",
                                      test+"host-step.metallib"], 3600)
    run(work, receipt, "admission", ["build/splash", "device-check"], 60)
    receipt["binaries"] = {p: digest(ROOT / p) for p in ("build/splash", lib, oracle, kernels)}
    run(work, receipt, "selection", [test+"kernel-selection", "--library", lib,
        "dev/tests/engine/kernel_selection_golden.txt"], 1200, "PASS kernel selection")
    run(work, receipt, "qwen4-metal", [kernels, lib], 1800, "Qwen4 kernel tests PASS",
        MTL_SHADER_VALIDATION="1")
    run(work, receipt, "qwen4-bitwise", [kernels, lib, "bitwise"], 1200, "Qwen4 kernel tests PASS")
    rev, draft_rev = revision(TARGET), revision(DRAFT)
    receipt.update(target_revision=rev, draft_revision=draft_rev)
    run(work, receipt, "prepare", make+["install", "MODEL="+MODEL, "REVISION="+rev,
        "DRAFT_MODEL="+DRAFT, "DRAFT_REVISION="+draft_rev, "LANGUAGE_ONLY=1"], 7200)
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    python = str(ROOT/".venv/bin/python")
    model_root = Path(output(python, "install/models.py", "--model", MODEL, "--revision", rev,
        "--draft-model", DRAFT, "--draft-revision", draft_rev, "--language-only", "link")).resolve(strict=True)
    if not model_root.is_relative_to(home):
        raise RuntimeError("model selection escaped the isolated data directory")
    receipt["model_record_sha256"] = verify_sources(model_root / "model.json", rev, draft_rev)
    run(work, receipt, "oracle", [oracle, lib, model_root, "--ane-ffn-share", "0",
        "--kv-format", "int8", "--state-format", "fp32"], 3600, "model_runtime_oracle_test: PASS")
    result = work / "probe.json"
    run(work, receipt, "http", [python, HERE/"probe.py", result, "--model", MODEL,
        "--model-root", model_root, "--max-context", "32768", "--kv-format", "int8",
        "--max-cache-disk", "0", "--max-concurrent-requests", "1"], 2400)
    receipt["http"] = json.loads(result.read_text())
    if output("git", "diff", "--name-only", "HEAD"):
        raise RuntimeError("tracked files changed during pilot")


def main():
    os.umask(0o077)
    work = Path(tempfile.mkdtemp(prefix="splash-m1-evidence-", dir=ROOT.parent))
    receipt = dict(status="INCOMPLETE", model=MODEL, draft=DRAFT, steps=[],
                   release="UNAPPROVED", started_utc=time.strftime("%FT%TZ", time.gmtime()))
    print("Local evidence", work, flush=True)
    save(work, receipt)
    try:
        pilot(work, receipt)
        receipt["status"] = "PILOT_PASS_PENDING_REVIEW"
    except BaseException as exc:
        receipt["error"] = str(exc) or type(exc).__name__
        raise
    finally:
        receipt["finished_utc"] = time.strftime("%FT%TZ", time.gmtime())
        save(work, receipt)
        print(receipt["status"], work/"receipt.json", flush=True)


if __name__ == "__main__":
    main()
