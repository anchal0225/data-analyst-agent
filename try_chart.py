import base64
import sys
from pathlib import Path

import pandas as pd

from app.agent import run_agent

path = sys.argv[1] if len(sys.argv) > 1 else "tests/sales.csv"
question = sys.argv[2] if len(sys.argv) > 2 else "Draw a bar chart of total units sold per region."

Path("charts").mkdir(exist_ok=True)

df = pd.read_csv(path)
result = run_agent(question, df)

print("ANSWER:", result["answer"])
print("Charts created:", len(result["charts"]))

for number, chart in enumerate(result["charts"], start=1):
    file_path = Path("charts") / f"chart_{number}.png"
    file_path.write_bytes(base64.b64decode(chart))
    print("Saved", file_path)