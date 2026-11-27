"""
app/schemas/transcription.py — Pydantic schemas for request/response validation
"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, field_validator


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------
class TranscriptionCreate(BaseModel):
    transcript: str
    language: Optional[str] = None

    @field_validator("transcript")
    @classmethod
    def transcript_not_empty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Transcript cannot be empty.")
        return v


class TranscriptionUpdate(BaseModel):
    transcript: Optional[str] = None
    language: Optional[str] = None

    @field_validator("transcript", mode="before")
    @classmethod
    def transcript_not_empty(cls, v):
        if v is not None:
            v = str(v).strip()
            if not v:
                raise ValueError("Transcript cannot be empty.")
        return v


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------
class TranscriptionOut(BaseModel):
    id: int
    transcript: str
    language: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TranscriptionList(BaseModel):
    total: int
    page: int
    limit: int
    pages: int
    items: List[TranscriptionOut]


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------
class HealthResponse(BaseModel):
    status: str
    version: str
    database: str
