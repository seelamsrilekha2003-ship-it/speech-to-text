"""
app/crud/transcription.py — Database CRUD operations for Transcription records
"""
import logging
import math
from typing import Optional, List, Tuple

from sqlalchemy.orm import Session
from sqlalchemy import or_, func

from app.models.transcription import Transcription
from app.schemas.transcription import TranscriptionCreate, TranscriptionUpdate

logger = logging.getLogger(__name__)


def create_transcription(db: Session, data: TranscriptionCreate) -> Transcription:
    obj = Transcription(transcript=data.transcript, language=data.language)
    db.add(obj)
    db.commit()
    db.refresh(obj)
    logger.info(f"Created transcription id={obj.id}")
    return obj


def get_transcriptions(
    db: Session,
    page: int = 1,
    limit: int = 10,
    search: Optional[str] = None,
) -> Tuple[List[Transcription], int]:
    """Return (items, total_count) with optional full-text search."""
    query = db.query(Transcription)

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Transcription.transcript.ilike(term),
                Transcription.language.ilike(term),
            )
        )

    total = query.count()
    items = (
        query.order_by(Transcription.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )
    return items, total


def get_transcription(db: Session, transcription_id: int) -> Optional[Transcription]:
    return db.query(Transcription).filter(Transcription.id == transcription_id).first()


def update_transcription(
    db: Session, transcription_id: int, data: TranscriptionUpdate
) -> Optional[Transcription]:
    obj = get_transcription(db, transcription_id)
    if not obj:
        return None

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(obj, field, value)

    db.commit()
    db.refresh(obj)
    logger.info(f"Updated transcription id={obj.id}")
    return obj


def delete_transcription(db: Session, transcription_id: int) -> bool:
    obj = get_transcription(db, transcription_id)
    if not obj:
        return False
    db.delete(obj)
    db.commit()
    logger.info(f"Deleted transcription id={transcription_id}")
    return True
