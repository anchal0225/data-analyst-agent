import base64
import html
import struct
import time
from pathlib import Path

import pandas as pd

from app.agent import run_agent

# (csv file, chart question, words that must appear in the answer; [] = judge the chart by eye)
TESTS = [
    ("tests/sales.csv", "Draw a bar chart of total units sold per region.", ["south", "14"]),
    ("tests/sales.csv", "Show a line chart of units sold over time by order date.", []),
    ("tests/expenses.csv", "Show a pie chart of total spending by category.", ["5870", "1530"]),
    ("tests/students.csv", "Plot Math Score against Science Score as a scatter chart.", []),
    ("tests/students.csv", "Show a bar chart of the average Math Score for each class.", ["82", "79.5", "75.3"]),
    (
        "tests/inventory.csv",
        "Draw a horizontal bar chart of stock value (quantity times unit price) for each item.",
        ["2400", "2000"],
    ),
]

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def normalize(text):
    return text.lower().replace(",", "").replace("$", "")


def png_size(data):
    """Return (width, height) of a PNG, or None if the bytes are not a PNG."""
    if data[:8] != PNG_SIGNATURE:
        return None
    return struct.unpack(">II", data[16:24])


Path("charts").mkdir(exist_ok=True)
counts = {"PASS": 0, "FAIL": 0, "ERROR": 0}
gallery = []

for number, (path, question, expect) in enumerate(TESTS, start=1):
    df = pd.read_csv(path)
    images = []
    try:
        result = run_agent(question, df)
        answer = result["answer"]
        problems = []

        if not result["charts"]:
            problems.append("no chart was returned")
        for index, chart in enumerate(result["charts"], start=1):
            data = base64.b64decode(chart)
            size = png_size(data)
            if size is None or size[0] < 300 or size[1] < 200:
                problems.append("chart image is invalid or too small")
            else:
                file_path = Path("charts") / f"{number:02d}_{Path(path).stem}_{index}.png"
                file_path.write_bytes(data)
                images.append(chart)

        missing = [word for word in expect if word not in normalize(answer)]
        if missing:
            problems.append("answer is missing: " + ", ".join(missing))

        status = "FAIL" if problems else "PASS"
        note = "; ".join(problems) if problems else "chart saved (judge it by eye in the gallery)"
    except Exception as e:
            status, answer, note = "ERROR", str(e)[:300], "agent crashed: " + str(e)[:150]

    counts[status] += 1
    print(f"[{number}] {status} | {path} | {question}\n    {note}\n")
    gallery.append((number, path, question, status, note, answer, images))
    time.sleep(15)

parts = ["<html><head><meta charset='utf-8'><title>Chart gallery</title></head>"]
parts.append("<body style='font-family:Arial;max-width:900px;margin:auto'><h1>Chart gallery</h1>")
for number, path, question, status, note, answer, images in gallery:
    parts.append(f"<hr><h3>[{number}] {status}: {html.escape(question)}</h3>")
    parts.append(f"<p><i>{html.escape(path)}</i> | {html.escape(note)}</p>")
    parts.append(f"<pre style='white-space:pre-wrap'>{html.escape(answer)}</pre>")
    for chart in images:
        parts.append(f"<img style='max-width:100%' src='data:image/png;base64,{chart}'>")
parts.append("</body></html>")
Path("charts/gallery.html").write_text("\n".join(parts), encoding="utf-8")

print("=" * 60)
print(f"PASS {counts['PASS']}  FAIL {counts['FAIL']}  ERROR {counts['ERROR']}  (total {len(TESTS)})")
print("Open the gallery with:  start charts\\gallery.html")