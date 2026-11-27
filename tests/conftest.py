"""
tests/conftest.py — Shared fixtures for pytest

Uses an in-memory SQLite database so tests run without MySQL.
"""
import os
import pytest

# Set env vars BEFORE importing app modules so pydantic-settings picks them up
os.environ["GEMINI_API_KEY"] = "test_key_placeholder"
os.environ["DATABASE_URL"] = "sqlite:///./test_speech.db"
os.environ["LOG_LEVEL"] = "WARNING"

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db
import app.websocket.speech_handler as speech_handler_module

# ---------------------------------------------------------------------------
# In-memory SQLite engine for tests
# ---------------------------------------------------------------------------
SQLITE_URL = "sqlite:///./test_speech.db"

test_engine = create_engine(
    SQLITE_URL,
    connect_args={"check_same_thread": False},
)
TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    """Create all tables before tests, drop after session."""
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()
    import time
    time.sleep(0.1)  # brief pause before file removal
    try:
        if os.path.exists("test_speech.db"):
            os.remove("test_speech.db")
    except PermissionError:
        pass  # Windows may hold the file briefly; ignore


@pytest.fixture(scope="session")
def client():
    # Override REST API DB dependency
    app.dependency_overrides[get_db] = override_get_db
    # Override WebSocket handler's SessionLocal to use test DB
    speech_handler_module.SessionLocal = TestSessionLocal

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()
    speech_handler_module.SessionLocal = __import__("app.database", fromlist=["SessionLocal"]).SessionLocal


@pytest.fixture(autouse=True)
def clean_db():
    """Clear all rows between tests."""
    from app.models.transcription import Transcription
    db = TestSessionLocal()
    try:
        db.query(Transcription).delete()
        db.commit()
    finally:
        db.close()
    yield
