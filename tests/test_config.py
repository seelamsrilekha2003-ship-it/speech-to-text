from app.config import Settings


def test_mysql_url_uses_pymysql_driver():
    settings = Settings(
        GEMINI_API_KEY="test-key",
        DATABASE_URL="mysql://user:password@localhost:3306/speech_to_text",
    )

    assert settings.DATABASE_URL == "mysql+pymysql://user:password@localhost:3306/speech_to_text"


def test_sqlite_url_is_unchanged():
    settings = Settings(
        GEMINI_API_KEY="test-key",
        DATABASE_URL="sqlite:///./test.db",
    )

    assert settings.DATABASE_URL == "sqlite:///./test.db"
