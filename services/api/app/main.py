
from io import BytesIO

import pandas as pd

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware


# Initialize NexGuard API
app = FastAPI(
    title="NexGuard API",
    description="AI-powered Network Security and Attack Forecasting Platform",
    version="0.1.0",
)


# Frontend connection
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


MAX_UPLOAD_BYTES = 25 * 1024 * 1024


@app.get("/")
async def root():
    return {
        "name": "NexGuard API",
        "status": "running",
        "version": "0.1.0",
    }


@app.get("/api/v1/health")
async def health_check():
    return {
        "status": "ok",
        "service": "nexguard-api",
        "version": "0.1.0",
        "message": "NexGuard backend is running.",
    }


@app.post("/api/v1/ingest/csv")
async def ingest_csv(file: UploadFile = File(...)):

    filename = file.filename or "uploaded.csv"

    if not filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=400,
            detail="Only CSV files are supported.",
        )

    content = await file.read(MAX_UPLOAD_BYTES + 1)

    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="File exceeds the 25 MB upload limit.",
        )

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty.",
        )

    try:
        df = pd.read_csv(
            BytesIO(content),
            encoding="utf-8-sig",
        )

    except (
        pd.errors.ParserError,
        pd.errors.EmptyDataError,
        UnicodeDecodeError,
        ValueError,
    ):
        raise HTTPException(
            status_code=422,
            detail="Invalid CSV format.",
        )

    if df.empty or len(df.columns) == 0:
        raise HTTPException(
            status_code=422,
            detail="CSV contains no usable records.",
        )

    return {
        "status": "validated",
        "filename": filename,
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "columns": [str(column) for column in df.columns],
        "storage": "not_stored",
        "message": "CSV validated successfully. AI analysis is pending.",
    }
