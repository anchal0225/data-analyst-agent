import json
import os
import tempfile

LOG_FOLDER = tempfile.mkdtemp()
os.environ["AGENT_LOG_DIR"] = LOG_FOLDER  # must be set BEFORE the app is imported

from fastapi.testclient import TestClient  # noqa: E402

import app.main as main  # noqa: E402
from app.memory import (  # noqa: E402
    ConversationStore, Turn, contextual_question, format_history, make_turn, worth_remembering,
)

results = []


def check(name, condition):
    results.append(condition)
    print(("OK    " if condition else "WRONG ") + name)


# ---------- Part A: the memory store (no web, no AI) ----------
store = ConversationStore()
check("a new conversation has no history", store.history("s1", "sales.csv") == [])

store.add("s1", Turn("sales.csv", "Q1", "A1", "print(1)"))
store.add("s1", Turn("sales.csv", "Q2", "A2"))
check("turns come back in order", [t.question for t in store.history("s1", "sales.csv")] == ["Q1", "Q2"])

for number in range(3, 9):
    store.add("s1", Turn("sales.csv", f"Q{number}", f"A{number}"))
shown = [t.question for t in store.history("s1", "sales.csv")]
check("only the last 5 turns are shown", shown == ["Q4", "Q5", "Q6", "Q7", "Q8"])

store.add("s1", Turn("other.csv", "Q9", "A9"))
check("history is filtered by file", [t.question for t in store.history("s1", "other.csv")] == ["Q9"])
check("conversations are isolated", store.history("s2", "sales.csv") == [])

small = ConversationStore(max_sessions=2)
for name in ("a", "b", "c"):
    small.add(name, Turn("f.csv", name, name))
check("the oldest conversation is dropped when there are too many",
      small.history("a", "f.csv") == [] and len(small.history("c", "f.csv")) == 1)

now = {"t": 0.0}
timed = ConversationStore(ttl_seconds=100, clock=lambda: now["t"])
timed.add("x", Turn("f.csv", "old", "old"))
now["t"] = 101.0
check("an old conversation expires", timed.history("x", "f.csv") == [])

text = format_history([Turn("sales.csv", "Which region?", "South", "print(df.groupby('region').sum())")])
check("history text has the question, the answer and the code",
      "Which region?" in text and "South" in text and "groupby" in text)
check("no history means the question is sent unchanged", contextual_question([], "hello") == "hello")
check("with history, the new question is clearly marked",
      "New question: hello" in contextual_question([Turn("f.csv", "q", "a")], "hello"))

steps = [
    {"tool": "get_schema", "code": None, "success": True, "output": "x"},
    {"tool": "run_python", "code": "print(1/0)", "success": False, "output": "error"},
    {"tool": "run_python", "code": "print(2)", "success": True, "output": "2"},
]
check("the remembered code is the last one that worked",
      make_turn("f.csv", "q", {"answer": "two", "steps": steps}).code == "print(2)")
check("answers that gave up are not remembered", not worth_remembering({"answer": "I could not finish within 6 steps."}))

# ---------- Part B: through the web API, with a fake agent ----------
seen_by_agent = []


def fake_run_agent(question, df):
    seen_by_agent.append(question)
    return {
        "answer": "South sold the most units: 14.",
        "steps": [{"tool": "run_python", "code": "print(df.groupby('region')['units'].sum())", "success": True, "output": "..."}],
        "charts": [],
    }


main.run_agent = fake_run_agent
client = TestClient(main.app)
for name in ("sales.csv", "expenses.csv"):
    with open(f"tests/{name}", "rb") as f:
        client.post("/upload", files={"file": (name, f, "text/csv")})

first = client.post("/ask", json={"filename": "sales.csv", "question": "Which region sold the most units?"}).json()
check("the first answer includes a session id", len(first["session_id"]) == 12)
check("the first question uses no history", first["history_turns_used"] == 0 and "Earlier in this conversation" not in seen_by_agent[0])

second = client.post("/ask", json={"filename": "sales.csv", "question": "Now split that by month", "session_id": first["session_id"]}).json()
check("the follow-up reuses the same session", second["session_id"] == first["session_id"] and second["history_turns_used"] == 1)
check("the agent was shown the earlier question, answer and code",
      "Which region sold the most units?" in seen_by_agent[1] and "groupby" in seen_by_agent[1]
      and "New question: Now split that by month" in seen_by_agent[1])

other = client.post("/ask", json={"filename": "sales.csv", "question": "Now split that by month", "session_id": "someone-else"}).json()
check("a different session gets no history", other["history_turns_used"] == 0)

changed = client.post("/ask", json={"filename": "expenses.csv", "question": "Total?", "session_id": first["session_id"]}).json()
check("the same session on a different file gets no history", changed["history_turns_used"] == 0)

bad = client.post("/ask", json={"filename": "sales.csv", "question": "hi", "session_id": "bad id; drop table"})
check("an unsafe session id is rejected (422)", bad.status_code == 422)

lines = open(os.path.join(LOG_FOLDER, "agent.jsonl"), encoding="utf-8").read().splitlines()
ask_lines = [json.loads(line) for line in lines if json.loads(line)["event"] == "ask"]
check("the log records the session id and the number of earlier turns used",
      all("session_id" in r and "history_turns" in r for r in ask_lines) and ask_lines[1]["history_turns"] == 1)

print("=" * 60)
print(f"{sum(results)} of {len(results)} checks passed")