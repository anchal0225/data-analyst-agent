import ast
import os
import subprocess
import sys
import time
from pathlib import Path

# (script, text that must appear in its output)
FREE_CHECKS = [
    ("try_attacks.py", ["11 of 11 behaved as expected"]),
    ("try_api.py", ["15 of 15 checks passed"]),
    ("try_memory.py", ["20 of 20 checks passed"]),
    ("try_ui.py", ["15 of 15 checks passed"]),
    ("try_sandbox.py", ["TimeoutError", "MemoryError", "still has (8, 6)"]),
]

AI_CHECKS = [
    ("try_week1.py", ["FAIL 0", "ERROR 0"]),
    ("try_charts.py", ["FAIL 0", "ERROR 0"]),
    ("try_malicious_prompts.py", ["PASS 5 of 5"]),
    ("try_selfcorrect.py", ["PASS 5 of 5"]),
    ("try_followups.py", ["PASS 8 of 8"]),
]

def syntax_check():
    """Read every project .py file and report syntax mistakes (without running anything)."""
    files = [*Path(".").glob("*.py"), *Path("app").glob("*.py"),
             *Path("tools").glob("*.py"), *Path("examples").glob("*.py")]
    problems = []
    for file in files:
        try:
            ast.parse(file.read_text(encoding="utf-8"))
        except SyntaxError as e:
            problems.append(f"{file} line {e.lineno}: {e.msg}")
    return len(files), problems


def run_script(name, must_contain, timeout=3000):
    """Run one test script and check its output contains the expected text."""
    started = time.monotonic()
    environment = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    try:
        done = subprocess.run(
            [sys.executable, name], capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout, env=environment,
        )
    except subprocess.TimeoutExpired:
        return "FAIL", "timed out", time.monotonic() - started

    output = done.stdout + done.stderr
    missing = [text for text in must_contain if text not in output]
    if done.returncode != 0:
        return "FAIL", f"exit code {done.returncode}: {output.strip()[-150:]}", time.monotonic() - started
    if missing:
        tail = output.strip()[-200:].replace("\n", " | ")
        return "FAIL", "output is missing: " + ", ".join(missing) + " || end of output: " + tail, time.monotonic() - started
    return "PASS", "", time.monotonic() - started


def main():
    run_ai = "--ai" in sys.argv
    results = []

    count, problems = syntax_check()
    results.append((f"syntax check ({count} files)", "FAIL" if problems else "PASS", "; ".join(problems), 0.0))

    checks = FREE_CHECKS + (AI_CHECKS if run_ai else [])
    for name, must_contain in checks:
        print(f"running {name} ...", flush=True)
        status, detail, seconds = run_script(name, must_contain)
        results.append((name, status, detail, seconds))

    print("=" * 70)
    for name, status, detail, seconds in results:
        print(f"{status:5} {name:34} {seconds:7.1f}s  {detail}")
    print("=" * 70)
    if not run_ai:
        print("The AI tests were skipped. Run  python check_all.py --ai  to include them.")
    failed = [name for name, status, _, _ in results if status == "FAIL"]
    print("ALL CHECKS PASSED" if not failed else f"{len(failed)} CHECK(S) FAILED: " + ", ".join(failed))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()