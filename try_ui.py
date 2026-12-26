import httpx
from streamlit.testing.v1 import AppTest

PNG = "iVBORw0KGgo" + "AAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="

SCHEMA = {
    "rows": 8, "columns_count": 6,
    "columns": [{"name": "region", "dtype": "str", "null_count": 0, "unique_count": 4}],
    "sample_rows": [{"region": "North", "units": 2}],
    "numeric_stats": {},
}

state = {"requests": [], "backend_up": True, "ask_status": 200}


class FakeResponse:
    def __init__(self, status_code, body):
        self.status_code = status_code
        self._body = body
        self.text = str(body)

    def json(self):
        return self._body


def fake_request(method, url, **options):
    if not state["backend_up"]:
        raise httpx.ConnectError("backend is down")
    path = url.split("8000", 1)[1]
    state["requests"].append((method, path, options.get("json")))
    if path == "/health":
        return FakeResponse(200, {"status": "ok"})
    if path == "/files":
        return FakeResponse(200, ["sales.csv", "expenses.csv"])
    if path.startswith("/schema/"):
        return FakeResponse(200, SCHEMA)
    if path == "/ask":
        if state["ask_status"] != 200:
            return FakeResponse(state["ask_status"], {"detail": "File not found. Upload it first."})
        return FakeResponse(200, {
            "answer": "Food was $5,870 and travel was $1,530.",
            "steps": [], "charts": [PNG], "request_id": "ab12cd34", "session_id": "sess123456ab",
            "history_turns_used": len([r for r in state["requests"] if r[1] == "/ask"]) - 1,
            "wrapped_up": False, "seconds": 3.2,
        })
    return FakeResponse(404, {"detail": "not found"})


httpx.request = fake_request  # no real backend is needed for this test
results = []


def check(name, condition):
    results.append(condition)
    print(("OK    " if condition else "WRONG ") + name)


def new_app():
    state["requests"].clear()
    return AppTest.from_file("streamlit_app.py", default_timeout=30).run()


app = new_app()
check("the app starts without an error", not app.exception)
check("the sidebar lists the uploaded files", list(app.sidebar.selectbox[0].options) == ["sales.csv", "expenses.csv"])
check("the file's column summary is requested", any(r[1] == "/schema/sales.csv" for r in state["requests"]))

app.chat_input[0].set_value("What did we spend on food and travel?").run()
check("asking a question shows the question and the answer", len(app.chat_message) == 2)
asks = [r for r in state["requests"] if r[1] == "/ask"]
check("the first question is sent without a session id", asks[0][2]["session_id"] is None and asks[0][2]["filename"] == "sales.csv")
answer_text = " ".join(m.value for m in app.chat_message[1].markdown)
check("dollar signs are escaped so they are not shown as maths", "\\$5,870" in answer_text)
check("the chart is shown", len(app.chat_message[1].get("image")) == 1)
check("the request id and memory use are shown", any("ab12cd34" in c.value and "earlier question" in c.value for c in app.chat_message[1].caption))

app.chat_input[0].set_value("And on rent?").run()
asks = [r for r in state["requests"] if r[1] == "/ask"]
check("the follow-up sends the session id from the first answer", asks[1][2]["session_id"] == "sess123456ab")
check("both exchanges stay on the screen", len(app.chat_message) == 4)

new_button = next(b for b in app.sidebar.button if b.label == "New conversation")
new_button.click().run()
check("New conversation clears the chat", len(app.chat_message) == 0)
app.chat_input[0].set_value("Start again").run()
asks = [r for r in state["requests"] if r[1] == "/ask"]
check("after New conversation the session id is empty again", asks[-1][2]["session_id"] is None)

app.sidebar.selectbox[0].select("expenses.csv").run()
check("choosing another file clears the chat", len(app.chat_message) == 0)

state["ask_status"] = 404
app.chat_input[0].set_value("Hello?").run()
check("an API error is shown as an error, not a crash", not app.exception and len(app.error) == 1)
state["ask_status"] = 200

state["backend_up"] = False
down = new_app()
check("a stopped backend shows a clear message", not down.exception and "Cannot reach the backend" in down.sidebar.error[0].value)
state["backend_up"] = True

print("=" * 60)
print(f"{sum(results)} of {len(results)} checks passed")