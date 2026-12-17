import pandas as pd

from app.agent import run_agent

df = pd.read_csv("tests/sales.csv")
result = run_agent("Which product earned the most total revenue (units x price)?", df)

for step in result["steps"]:
    print("TOOL:", step["tool"])
    if step["code"]:
        print("CODE:", step["code"])
    print("OUTPUT:", step["output"])
    print("-" * 40)

print("ANSWER:", result["answer"])