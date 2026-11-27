"""
app/models/transcription.py — SQLAlchemy ORM model for transcriptions
"""
from datetime import datetime
from sqlalchemy import Column, BigInteger, Integer, Text, String, DateTime
from app.database import Base


class Transcription(Base):
    __tablename__ = "transcriptions"

    id = Column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
        index=True,
    )
    transcript = Column(Text, nullable=False)
    language = Column(String(100), nullable=True)
    # Use Python-side defaults so SQLite + MySQL both work
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Transcription id={self.id} lang={self.language}>"
