"""
Общие настройки тестов.

Важно: переменные окружения выставляются ДО импорта app.* — настройки приложения
(pydantic-settings) читаются один раз при импорте app.config, поэтому тесты
работают с отдельной БД и без сети.
"""
import os

os.environ["DATABASE_URL"] = "sqlite:////tmp/future_oracle_test.db"
os.environ["GDELT_SLEEP_SECONDS"] = "0"

import pytest  # noqa: E402

from app.database import engine, init_db, SessionLocal  # noqa: E402
from app.models.tables import Base  # noqa: E402


@pytest.fixture()
def db():
    """Чистая схема БД на каждый тест."""
    Base.metadata.drop_all(engine)
    init_db()
    session = SessionLocal()
    yield session
    session.close()
