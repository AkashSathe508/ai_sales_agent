from app.config.settings import DatabaseSettings


def test_sqlite_is_the_default_persistence_url():
    settings = DatabaseSettings(DATABASE_URL="", SQLITE_DATABASE_PATH="data/test.db")
    url = settings.sqlalchemy_url
    assert url.drivername == "sqlite"
    assert url.database == "data/test.db"


def test_database_url_override_is_normalized_to_psycopg():
    settings = DatabaseSettings(DATABASE_URL="postgresql+asyncpg://user:secret@localhost/sales")
    assert settings.sqlalchemy_url.drivername == "postgresql+psycopg"
    assert settings.sqlalchemy_url.password == "secret"
