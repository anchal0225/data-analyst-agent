import base64
import os

import httpx
import pandas as pd
import streamlit as st

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")
REQUEST_TIMEOUT_SECONDS = 180

st.set_page_config(page_title="Data Analyst Agent", page_icon=":bar_chart:", layout="wide")


def explain(detail):
    """Turn an error detail from the API into one readable sentence."""
    if isinstance(detail, list):
        return "; ".join(str(item.get("msg", item)) for item in detail)
    return str(detail)


def call_api(method, path, **options):
    """Call the backend. Returns (data, error_message); one of them is None."""
    try:
        response = httpx.request(method, API_URL + path, timeout=REQUEST_TIMEOUT_SECONDS, **options)
    except httpx.HTTPError:
        return None, (
            f"Cannot reach the backend at {API_URL}. "
            "Start it in another terminal with: uvicorn app.main:app --reload"
        )
    try:
        body = response.json()
    except ValueError:
        body = None
    if response.status_code != 200:
        detail = body.get("detail") if isinstance(body, dict) else None
        return None, explain(detail or response.text[:300])
    return body, None


def safe_text(text):
    """Streamlit treats $...$ as maths, so escape dollar signs (money amounts)."""
    return text.replace("$", "\\$")


def new_conversation():
    st.session_state.messages = []
    st.session_state.session_id = None


def show_message(message):
    if message.get("error"):
        st.error(message["content"])
        return
    st.markdown(safe_text(message["content"]))
    for chart in message.get("charts", []):
        st.image(base64.b64decode(chart))
    if message.get("note"):
        st.caption(message["note"])


st.session_state.setdefault("messages", [])
st.session_state.setdefault("session_id", None)
st.session_state.setdefault("current_file", None)

with st.sidebar:
    st.header("Your data")

    _, health_error = call_api("GET", "/health")
    if health_error:
        st.error(health_error)
        st.stop()

    uploaded = st.file_uploader("Upload a CSV file", type=["csv"])
    if uploaded is not None and st.button("Upload this file"):
        data, error = call_api(
            "POST", "/upload", files={"file": (uploaded.name, uploaded.getvalue(), "text/csv")}
        )
        if error:
            st.error(error)
        else:
            st.success(f"Uploaded {data['filename']}: {data['rows']} rows, {data['columns']} columns")
            st.session_state["chosen_file"] = data["filename"]

    files, error = call_api("GET", "/files")
    if error:
        st.error(error)
        files = []
    chosen = st.selectbox("Choose a file", files, key="chosen_file") if files else None

    if chosen:
        schema, error = call_api("GET", f"/schema/{chosen}")
        if schema:
            st.caption(f"{schema['rows']} rows, {schema['columns_count']} columns")
            with st.expander("Columns and sample rows"):
                st.dataframe(pd.DataFrame(schema["columns"]), hide_index=True)
                st.dataframe(pd.DataFrame(schema["sample_rows"]), hide_index=True)

    st.button("New conversation", on_click=new_conversation)

if chosen != st.session_state.current_file:
    st.session_state.current_file = chosen
    new_conversation()

st.title("Data Analyst Agent")
st.caption("Ask questions about your CSV in plain English. Follow-ups such as 'now split that by month' work.")

if not chosen:
    st.info("Upload a CSV file in the sidebar to begin.")
    st.stop()

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        show_message(message)

question = st.chat_input("Ask a question about your data")
if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(safe_text(question))

    with st.chat_message("assistant"):
        with st.spinner("Thinking... this can take 10 to 30 seconds"):
            data, error = call_api(
                "POST", "/ask",
                json={"filename": chosen, "question": question, "session_id": st.session_state.session_id},
            )
        if error:
            reply = {"role": "assistant", "content": error, "error": True}
        else:
            st.session_state.session_id = data["session_id"]
            reply = {
                "role": "assistant",
                "content": data["answer"],
                "charts": data["charts"],
                "note": (
                    f"Request {data['request_id']} | {data['seconds']} seconds | "
                    f"used {data['history_turns_used']} earlier question(s)"
                ),
            }
        show_message(reply)
    st.session_state.messages.append(reply)