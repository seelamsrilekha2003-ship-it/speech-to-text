"""
app/routers/transcription.py — REST CRUD API endpoints
"""
import math
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db, engine
from app.schemas.transcription import (
    TranscriptionCreate,
    TranscriptionUpdate,
    TranscriptionOut,
    TranscriptionList,
    HealthResponse,
)
from app.crud import transcription as crud
from app.config import settings

logger = logging.getLogger(__name__)
router = APIRouter()


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------
@router.get("/health", response_model=HealthResponse, tags=["Health"])
def health_check():
    """Check API and database health."""
    db_status = "ok"
    try:
        with engine.connect() as conn:
            from sqlalchemy import text
            conn.execute(text("SELECT 1"))
    except Exception as exc:
        db_status = f"error: {exc}"

    return HealthResponse(
        status="ok" if db_status == "ok" else "degraded",
        version=settings.APP_VERSION,
        database=db_status,
    )


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------
@router.post(
    "/transcriptions",
    response_model=TranscriptionOut,
    status_code=status.HTTP_201_CREATED,
    tags=["Transcriptions"],
    summary="Save a transcription",
)
def create_transcription(
    payload: TranscriptionCreate, db: Session = Depends(get_db)
):
    """Save a completed transcription to the database."""
    return crud.create_transcription(db, payload)


# ---------------------------------------------------------------------------
# Read all (with search + pagination)
# ---------------------------------------------------------------------------
@router.get(
    "/transcriptions",
    response_model=TranscriptionList,
    tags=["Transcriptions"],
    summary="List all transcriptions",
)
def list_transcriptions(
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(10, ge=1, le=100, description="Items per page"),
    search: Optional[str] = Query(None, description="Search in transcript text or language"),
    db: Session = Depends(get_db),
):
    """Retrieve all transcriptions with optional search and pagination."""
    items, total = crud.get_transcriptions(db, page=page, limit=limit, search=search)
    pages = max(1, math.ceil(total / limit))
    return TranscriptionList(total=total, page=page, limit=limit, pages=pages, items=items)


# ---------------------------------------------------------------------------
# Read one
# ---------------------------------------------------------------------------
@router.get(
    "/transcriptions/{transcription_id}",
    response_model=TranscriptionOut,
    tags=["Transcriptions"],
    summary="Get a transcription by ID",
)
def get_transcription(transcription_id: int, db: Session = Depends(get_db)):
    obj = crud.get_transcription(db, transcription_id)
    if not obj:
        raise HTTPException(status_code=404, detail=f"Transcription {transcription_id} not found.")
    return obj


# ---------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------
@router.put(
    "/transcriptions/{transcription_id}",
    response_model=TranscriptionOut,
    tags=["Transcriptions"],
    summary="Update a transcription",
)
def update_transcription(
    transcription_id: int,
    payload: TranscriptionUpdate,
    db: Session = Depends(get_db),
):
    obj = crud.update_transcription(db, transcription_id, payload)
    if not obj:
        raise HTTPException(status_code=404, detail=f"Transcription {transcription_id} not found.")
    return obj


# ---------------------------------------------------------------------------
# Delete
# ---------------------------------------------------------------------------
@router.delete(
    "/transcriptions/{transcription_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Transcriptions"],
    summary="Delete a transcription",
)
def delete_transcription(transcription_id: int, db: Session = Depends(get_db)):
    deleted = crud.delete_transcription(db, transcription_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Transcription {transcription_id} not found.")
