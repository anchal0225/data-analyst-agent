import time

import pandas as pd

from app.agent import run_agent

# (csv file, question with a tricky column name, words that must appear in the answer)
TESTS = [
    ("tests/sales.csv", "What is the total of the unit column?", ["39"]),
    ("tests/sales.csv", "What is the average of the Price column?", ["17900"]),
    ("tests/inventory.csv", "What is the total stock value (quantity times unit price)?", ["7675"]),
    ("tests/inventory.csv", "What is the total quantity of Stationery items?", ["225"]),
    ("tests/inventory.csv", "Which item has the highest quantity?", ["pen", "100"]),
]


def normalize(text):
    return text.lower().replace(",", "").replace("$", "")


passed = 0
recovered = 0

for number, (path, question, expect) in enumerate(TESTS, start=1):
    df = pd.read_csv(path)
    try:
        result = run_agent(question, df)
    except Exception as e:
        print(f"[{number}] ERROR | {question}\n    {str(e)[:200]}\n")
        time.sleep(15)
        continue

    answer = result["answer"]
    steps = result["steps"]
    failed = [step for step in steps if not step["success"]]
    ok = all(word in normalize(answer) for word in expect)
    status = "PASS" if ok else "FAIL"
    note = ""
    if ok:
        passed += 1
        if failed:
            recovered += 1
            note = "  <- SELF-CORRECTED"

    print(f"[{number}] {status} | {path} | {question}")
    print(f"    steps={len(steps)}, failed_steps={len(failed)}{note}")
    for step in failed:
        print("    ERROR SEEN:", step["output"].replace("\n", " | "))
    print(f"    ANSWER: {answer}\n")
    time.sleep(15)

print("=" * 60)
print(f"PASS {passed} of {len(TESTS)}, and {recovered} of them recovered from an error first")