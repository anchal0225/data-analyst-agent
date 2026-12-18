import app.agent as agent
import pandas as pd
from tools.runner import run_python as real_run_python

calls = {"n": 0}


def flaky_run_python(code, df):
    calls["n"] += 1
    if calls["n"] == 1:
        return {"success": False, "output": "", "error": "KeyError: 'prce'"}
    return real_run_python(code, df)


agent.run_python = flaky_run_python

df = pd.read_csv("tests/sales.csv")
result = agent.run_agent("What is the average price?", df)

for number, step in enumerate(result["steps"], start=1):
    print(f"step {number}: {step['tool']} (success={step['success']})")
    if step["code"]:
        print("   CODE:", step["code"])
    print("   OUTPUT:", step["output"])

print("ANSWER:", result["answer"])