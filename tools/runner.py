import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import psutil

WORKER_PATH = Path(__file__).with_name("worker.py")
TIMEOUT_SECONDS = 20
MEMORY_LIMIT_MB = 1024
SECRET_WORDS = ("KEY", "TOKEN", "SECRET", "PASSWORD")


def _clean_environment():
    """A copy of the environment without anything that looks like a secret."""
    return {
        name: value
        for name, value in os.environ.items()
        if not any(word in name.upper() for word in SECRET_WORDS)
    }


def _failure(message):
    return {"success": False, "output": "", "error": message, "charts": []}


def _wait_for_worker(process, timeout, memory_limit_mb):
    """Return None if the worker finished by itself, or the reason we must stop it."""
    try:
        watcher = psutil.Process(process.pid)
    except psutil.NoSuchProcess:
        return None
    start = time.monotonic()
    while process.poll() is None:
        if time.monotonic() - start > timeout:
            return "timeout"
        try:
            if watcher.memory_info().rss > memory_limit_mb * 1024 * 1024:
                return "memory"
        except psutil.NoSuchProcess:
            break
        time.sleep(0.05)
    return None


def run_python(code, df, timeout=TIMEOUT_SECONDS, memory_limit_mb=MEMORY_LIMIT_MB):
    """Run pandas code in a separate process, with a time limit and a memory limit."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder_name:
        folder = Path(folder_name)
        df.to_pickle(folder / "df.pkl")
        (folder / "job.json").write_text(json.dumps({"code": code}), encoding="utf-8")

        with open(folder / "stderr.txt", "w") as stderr_file:
            process = subprocess.Popen(
                [sys.executable, str(WORKER_PATH), str(folder)],
                cwd=folder,
                env=_clean_environment(),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=stderr_file,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            reason = _wait_for_worker(process, timeout, memory_limit_mb)
            if reason:
                process.kill()
            process.wait()

        if reason == "timeout":
            return _failure(
                f"TimeoutError: the code ran longer than {timeout} seconds and was stopped. "
                "Use a simpler calculation and avoid slow loops."
            )
        if reason == "memory":
            return _failure(
                f"MemoryError: the code used more than {memory_limit_mb} MB of memory and "
                "was stopped. Work on less data at a time."
            )

        result_file = folder / "result.json"
        if not result_file.exists():
            crash = (folder / "stderr.txt").read_text(errors="replace")[-500:]
            return _failure("WorkerError: the code runner stopped unexpectedly. " + crash)
        try:
            return json.loads(result_file.read_text(encoding="utf-8"))
        except ValueError:
            return _failure("WorkerError: the code runner returned unreadable results.")