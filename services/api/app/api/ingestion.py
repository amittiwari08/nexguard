"""CSV validation and preprocessing endpoints."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.core.config import Settings, get_settings
from app.schemas.ingestion import CsvProcessingResponse, CsvValidationResponse
from app.services.csv_loader import load_csv
from app.services.network_processor import process_network_dataframe
from app.services.timestamps import DateOrder

logger = logging.getLogger("nexguard.api.ingestion")
router = APIRouter(prefix="/api/v1", tags=["ingestion"])

SettingsDep = Annotated[Settings, Depends(get_settings)]


@router.post("/ingest/csv")
async def ingest_csv(file: UploadFile, settings: SettingsDep) -> CsvValidationResponse:
    """Check that a CSV is readable and report its shape."""
    filename, df = await load_csv(file, settings.max_upload_bytes)
    logger.info("Validated CSV: rows=%d columns=%d", len(df), len(df.columns))
    return CsvValidationResponse(
        status="validated",
        filename=filename,
        row_count=len(df),
        column_count=len(df.columns),
        columns=[str(column) for column in df.columns],
        storage="not_stored",
        message="CSV validated successfully. AI analysis is pending.",
    )


@router.post("/process/csv")
async def process_csv(
    file: UploadFile,
    settings: SettingsDep,
    date_order: Annotated[
        DateOrder | None,
        Query(description="Day/month order for ambiguous dates such as 03/07/2017."),
    ] = None,
) -> CsvProcessingResponse:
    """Clean network flows, derive features and summarise the traffic."""
    filename, df = await load_csv(file, settings.max_upload_bytes)
    try:
        result = await run_in_threadpool(process_network_dataframe, df, date_order)
    except ValueError as error:
        logger.warning("Rejected CSV: %s", error)
        raise HTTPException(422, str(error)) from error

    logger.info(
        "Processed CSV: valid=%d invalid=%d",
        result["dataset"]["valid_rows"],
        result["dataset"]["invalid_rows"],
    )
    return CsvProcessingResponse(filename=filename, **result)
