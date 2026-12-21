import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pandas as pd
import psutil

WORKER = Path("tools/worker.py").resolve()
df = pd.read_csv("tests/sales.csv")
code = "pile = []\nwhile True:\n    pile.append('a' * 10_000_000)"

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
    folder = Path(name)
    df.to_pickle(folder / "df.pkl")
    (folder / "job.json").write_text(json.dumps({"code": code}), encoding="utf-8")
    process = subprocess.Popen(
        [sys.executable, str(WORKER), str(folder)],
        cwd=folder, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    watcher = psutil.Process(process.pid)
    started = time.monotonic()
    while process.poll() is None and time.monotonic() - started < 10:
        info = watcher.memory_info()
        private = getattr(info, "private", None)
        shown = f"{private // 2**20} MB" if private else "n/a"
        print(f"{time.monotonic() - started:4.1f}s  rss={info.rss // 2**20} MB  private={shown}", flush=True)
        time.sleep(1)
    process.kill()
    process.wait()
print("done")