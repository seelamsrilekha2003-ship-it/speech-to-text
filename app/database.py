"""
app/database.py — SQLAlchemy engine, session factory, and Base
"""
import logging
from sqlalchemy import create_engine, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

from app.config import settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Engine — PyMySQL driver for MySQL
# ---------------------------------------------------------------------------
engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,          # test connections before use
    pool_size=10,
    max_overflow=20,
    echo=(settings.LOG_LEVEL == "DEBUG"),
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


# ---------------------------------------------------------------------------
# Dependency — yields a DB session per request
# ---------------------------------------------------------------------------
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Startup helper — creates DB + tables if they don't exist
# ---------------------------------------------------------------------------
def init_db() -> None:
    """Create database and all tables defined via SQLAlchemy models."""
    is_sqlite = settings.DATABASE_URL.startswith("sqlite")

    if not is_sqlite:
        # Ensure the MySQL database itself exists before creating tables
        db_name = settings.DATABASE_URL.rsplit("/", 1)[-1].split("?")[0]
        root_url = settings.DATABASE_URL.rsplit("/", 1)[0]
        try:
            root_engine = create_engine(root_url, pool_pre_ping=True)
            with root_engine.connect() as conn:
                conn.execute(text(f"CREATE DATABASE IF NOT EXISTS `{db_name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"))
                conn.commit()
            root_engine.dispose()
            logger.info(f"Database '{db_name}' ensured.")
        except Exception as exc:
            logger.warning(f"Could not auto-create database '{db_name}': {exc}")

    # Create all tables
    from app.models import transcription  # noqa: F401 — register models
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables created/verified.")
