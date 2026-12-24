"""Safe reading of uploaded CSV files."""

from io import BytesIO

import pandas as pd
from fastapi import HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool


def _parse_csv(content: bytes) -> pd.DataFrame:
    return pd.read_csv(BytesIO(content), encoding="utf-8-sig", on_bad_lines="error")


async def load_csv(file: UploadFile, max_bytes: int) -> tuple[str, pd.DataFrame]:
    """Return (filename, dataframe), or raise an HTTPException describing why not."""
    filename = file.filename or "uploaded.csv"
    if not filename.lower().endswith(".csv"):
        raise HTTPException(400, "Only CSV files are supported.")

    # Read one byte past the limit: enough to detect an oversized file
    # without loading all of it into memory.
    content = await file.read(max_bytes + 1)
    await file.close()

    if len(content) > max_bytes:
        limit_mb = max_bytes / (1024 * 1024)
        raise HTTPException(413, f"File exceeds the {limit_mb:g} MB upload limit.")
    if not content:
        raise HTTPException(400, "Uploaded file is empty.")

    try:
        # Parsing is CPU-bound; a worker thread keeps the event loop responsive.
        df = await run_in_threadpool(_parse_csv, content)
    except ValueError as error:
        # ParserError, EmptyDataError and UnicodeDecodeError are all ValueErrors.
        raise HTTPException(422, "Invalid CSV format.") from error

    if df.empty:
        raise HTTPException(422, "CSV contains no usable records.")
    return filename, df
