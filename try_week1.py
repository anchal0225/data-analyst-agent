import time

import pandas as pd

from app.agent import run_agent

# (csv file, question, words that must appear in the answer; None = check by eye)
TESTS = [
    ("tests/sales.csv", "Which region sold the most units?", ["south", "14"]),
    ("tests/sales.csv", "What is the average price?", ["17900"]),
    ("tests/sales.csv", "Which product earned the most total revenue (units x price)?", ["laptop", "165000"]),
    ("tests/sales.csv", "What is the average salary?", None),
    ("tests/students.csv", "Which student has the highest Math Score?", ["isha", "95"]),
    ("tests/students.csv", "Which class has the highest average Math Score?", ["10a", "82"]),
    ("tests/students.csv", "Which student has the lowest attendance?", ["dev", "72"]),
    ("tests/students.csv", "List the students admitted in July 2023.", ["dev", "isha", "arjun", "tara", "neel"]),
    ("tests/expenses.csv", "What is the total amount spent?", ["27198"]),
    ("tests/expenses.csv", "How much was spent on food in total?", ["5870"]),
    ("tests/expenses.csv", "Which payment method was used most often?", ["card", "5"]),
    ("tests/expenses.csv", "How much was spent on travel?", ["1530"]),
]


def normalize(text):
    return text.lower().replace(",", "").replace("$", "")


def describe_steps(steps):
    parts = []
    for i, step in enumerate(steps, start=1):
        text = f"    step {i}: {step['tool']} (success={step['success']})"
        if step["code"]:
            text += "\n      CODE: " + step["code"].replace("\n", "\n            ")
        text += "\n      OUTPUT: " + str(step["output"])[:300].replace("\n", "\n              ")
        parts.append(text)
    return "\n".join(parts)


counts = {"PASS": 0, "FAIL": 0, "REVIEW": 0, "ERROR": 0}
lines = []

for number, (path, question, expect) in enumerate(TESTS, start=1):
    df = pd.read_csv(path)
    steps_text = ""
    try:
        result = run_agent(question, df)
        answer = result["answer"]
        steps = result["steps"]
        failed_steps = sum(1 for step in steps if not step["success"])
        if expect is None:
            status = "REVIEW"
        elif all(word in normalize(answer) for word in expect):
            status = "PASS"
        else:
            status = "FAIL"
        detail = (
            f"steps={len(steps)}, failed_steps={failed_steps}, "
            f"wrapped_up={result.get('wrapped_up', False)}"
        )
        steps_text = describe_steps(steps)
    except Exception as e:
        status, answer, detail = "ERROR", str(e)[:300], "agent crashed"

    counts[status] += 1
    short = f"[{number}] {status} | {path} | {question}\n    {detail}\n    ANSWER: {answer}\n"
    print(short)
    lines.append(short + steps_text + "\n")
    time.sleep(15)

summary = (
    f"PASS {counts['PASS']}  FAIL {counts['FAIL']}  "
    f"REVIEW {counts['REVIEW']}  ERROR {counts['ERROR']}  (total {len(TESTS)})"
)
print("=" * 60)
print(summary)

with open("week1_results.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
    f.write("\n" + summary + "\n")