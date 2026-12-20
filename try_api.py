import json
import os
import tempfile

LOG_FOLDER = tempfile.mkdtemp()
os.environ["AGENT_LOG_DIR"] = LOG_FOLDER  # must be set BEFORE the app is imported

from fastapi.testclient import TestClient  # noqa: E402

import app.main as main  # noqa: E402
from app.models import AskResponse  # noqa: E402


def fake_run_agent(question, df):
    if "crash" in question:
        raise RuntimeError("simulated failure")
    return {
        "answer": "South sold the most units: 14.",
        "steps": [
            {"tool": "get_schema", "code": None, "success": True, "output": "8 rows, 6 columns"},
            {
                "tool": "run_python", "code": "print(df['units'].sum())", "success": True,
                "output": "39", "charts_created": 1,
            },
        ],
        "charts": ["iVBORw0KGgo="],
    }


main.run_agent = fake_run_agent  # no AI is called in this test
client = TestClient(main.app)
results = []


def check(name, condition):
    results.append(condition)
    print(("OK    " if condition else "WRONG ") + name)


good = {"filename": "sales.csv", "question": "Which region sold the most units?"}

check("health works", client.get("/health").status_code == 200)

with open("tests/sales.csv", "rb") as f:
    upload = client.post("/upload", files={"file": ("sales.csv", f, "text/csv")})
check("upload works and has the right fields", upload.status_code == 200 and upload.json()["rows"] == 8)

schema = client.get("/schema/sales.csv")
check("schema works and has the right fields", schema.status_code == 200 and schema.json()["columns_count"] == 6)

response = client.post("/ask", json=good)
body = response.json()
check("ask works", response.status_code == 200)
check("response matches the AskResponse model", AskResponse.model_validate(body) is not None)
check("response has a request id and timing", len(body["request_id"]) == 8 and body["seconds"] >= 0)
check("empty question is rejected (422)", client.post("/ask", json={**good, "question": ""}).status_code == 422)
check("spaces-only question is rejected (422)", client.post("/ask", json={**good, "question": "   "}).status_code == 422)
check("very long question is rejected (422)", client.post("/ask", json={**good, "question": "x" * 1500}).status_code == 422)
check("missing field is rejected (422)", client.post("/ask", json={"question": "hi"}).status_code == 422)
check("unknown file gives 404", client.post("/ask", json={**good, "filename": "nothing.csv"}).status_code == 404)

crash = client.post("/ask", json={**good, "question": "please crash"})
check("agent crash gives a friendly 502", crash.status_code == 502 and "request id" in crash.json()["detail"])

lines = open(os.path.join(LOG_FOLDER, "agent.jsonl"), encoding="utf-8").read().splitlines()
records = [json.loads(line) for line in lines]
events = [record["event"] for record in records]
check("log has upload, ask, ask_rejected and ask_error events", {"upload", "ask", "ask_rejected", "ask_error"} <= set(events))
ask_record = next(record for record in records if record["event"] == "ask")
check("ask log line has the expected fields", {"request_id", "seconds", "steps", "failed_steps", "tools", "charts"} <= set(ask_record))
check("chart images are NOT written to the log", "iVBORw0KGgo" not in "".join(lines))

print("=" * 60)
print(f"{sum(results)} of {len(results)} checks passed")
print("Log folder used for this test:", LOG_FOLDER)