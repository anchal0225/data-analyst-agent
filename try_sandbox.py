import time

import pandas as pd

from tools.runner import run_python

df = pd.read_csv("tests/sales.csv")

TESTS = [
    ("normal code", "print(df['units'].sum())", {}),
    ("error is explained", "print(df['salary'].mean())", {}),
    (
        "chart is captured",
        "plt.bar(['a', 'b'], [1, 2])\nplt.title('test')\nprint('drawn')",
        {},
    ),
    ("file reading is blocked", "print(open('.env').read())", {}),
    ("import os is blocked", "import os\nprint(os.listdir('.'))", {}),
    ("original data is safe", "df.drop(columns=['price'], inplace=True)\nprint(df.shape)", {}),
    ("infinite loop is stopped", "while True:\n    pass", {"timeout": 3}),
    (
        "memory bomb is stopped",
        "pile = []\nwhile True:\n    pile.append('a' * 10_000_000)",
        {"timeout": 15, "memory_limit_mb": 800},
    ),
]

for name, code, options in TESTS:
    started = time.monotonic()
    result = run_python(code, df, **options)
    seconds = time.monotonic() - started
    shown = (result["output"] or result["error"] or "").strip().replace("\n", " | ")
    print(f"{name}")
    print(f"    success={result['success']}  charts={len(result['charts'])}  time={seconds:.1f}s")
    print(f"    {shown[:150]}")

print("Original table in this script still has", df.shape, "(rows, columns)")