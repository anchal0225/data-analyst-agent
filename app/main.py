import io
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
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