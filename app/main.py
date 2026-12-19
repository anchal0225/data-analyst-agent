import io
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from app.agent import run_agent
from tools.schema import get_schema

app = FastAPI(title="Data Analyst Agent")

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/upload")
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

    return {
        "filename": safe_name,
        "rows": df.shape[0],
        "columns": df.shape[1],
        "column_names": list(df.columns),
    }


@app.get("/schema/{filename}")
def schema(filename: str):
    path = UPLOAD_DIR / Path(filename).name
    if not path.exists():
        raise HTTPException(status_code=404, detail="File not found. Upload it first.")
    df = pd.read_csv(path)
    return get_schema(df)


class AskRequest(BaseModel):
    filename: str
    question: str


@app.post("/ask")
def ask(req: AskRequest):
    path = UPLOAD_DIR / Path(req.filename).name
    if not path.exists():
        raise HTTPException(status_code=404, detail="File not found. Upload it first.")
    df = pd.read_csv(path)
    return run_agent(req.question, df)


@app.get("/files")
def list_files():
    return sorted(path.name for path in UPLOAD_DIR.glob("*.csv"))


@app.get("/demo", response_class=HTMLResponse)
def demo():
    return (Path(__file__).parent / "demo.html").read_text(encoding="utf-8")