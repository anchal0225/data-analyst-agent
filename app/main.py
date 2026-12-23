import io
import time
import traceback
import uuid
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse

from app.agent import run_agent
from app.logs import log_event, short
from app.memory import ConversationStore, contextual_question, make_turn, worth_remembering
from app.models import AskRequest, AskResponse, SchemaResponse, UploadResponse
from tools.schema import get_schema

app = FastAPI(title="Data Analyst Agent")

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

STORE = ConversationStore()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/upload", response_model=UploadResponse)
async def upload_csv(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are allowed")

    content = await file.read()

    try:
        df = pd.read_csv(io.BytesIO(content))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Could not read CSV: {e}")

    safe_name = Path(file.filename).name
    (UPLOAD_DIR / safe_name).write_bytes(content)
    log_event("upload", filename=safe_name, rows=df.shape[0], columns=df.shape[1])

    return {
        "filename": safe_name,
        "rows": df.shape[0],
        "columns": df.shape[1],
        "column_names": [str(name) for name in df.columns],
    }


@app.get("/schema/{filename}", response_model=SchemaResponse)
def schema(filename: str):
    path = UPLOAD_DIR / Path(filename).name
    if not path.exists():
        raise HTTPException(status_code=404, detail="File not found. Upload it first.")
    df = pd.read_csv(path)
    return get_schema(df)


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest):
    request_id = uuid.uuid4().hex[:8]
    path = UPLOAD_DIR / Path(req.filename).name
    if not path.exists():
        log_event(
            "ask_rejected", level="warning", request_id=request_id,
            filename=short(req.filename), reason="file not found",
        )
        raise HTTPException(status_code=404, detail="File not found. Upload it first.")

    session_id = req.session_id or STORE.new_session_id()
    turns = STORE.history(session_id, path.name)
    df = pd.read_csv(path)
    started = time.monotonic()
    try:
        result = run_agent(contextual_question(turns, req.question), df)
    except Exception as e:
        log_event(
            "ask_error", level="error", request_id=request_id, filename=path.name,
            session_id=session_id, question=short(req.question), seconds=round(time.monotonic() - started, 2),
            error=f"{type(e).__name__}: {short(e)}", traceback=short(traceback.format_exc(), 1500),
        )
        raise HTTPException(
            status_code=502, detail=f"The agent failed. Please try again. (request id: {request_id})"
        )

    seconds = round(time.monotonic() - started, 2)
    steps = result["steps"]
    log_event(
        "ask", request_id=request_id, filename=path.name, session_id=session_id,
        history_turns=len(turns), question=short(req.question), seconds=seconds, steps=len(steps),
        failed_steps=sum(1 for step in steps if not step["success"]),
        tools=[step["tool"] for step in steps], charts=len(result.get("charts", [])),
        wrapped_up=result.get("wrapped_up", False), answer=short(result["answer"]),
        step_details=[
            {
                "tool": step["tool"], "success": step["success"],
                "code": short(step["code"], 500), "output": short(step["output"], 200),
            }
            for step in steps
        ],
    )
    if worth_remembering(result):
        STORE.add(session_id, make_turn(path.name, req.question, result))
    return {
        **result,
        "request_id": request_id,
        "seconds": seconds,
        "session_id": session_id,
        "history_turns_used": len(turns),
    }


@app.get("/files")
def list_files():
    return sorted(path.name for path in UPLOAD_DIR.glob("*.csv"))


@app.get("/demo", response_class=HTMLResponse)
def demo():
    return (Path(__file__).parent / "demo.html").read_text(encoding="utf-8")