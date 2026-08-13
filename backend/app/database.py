"""
Подключение к БД. Схема применяется из backend/schema.sql при старте приложения
(см. init_db в main.py) — так README может честно сказать "просто запусти приложение,
таблицы создадутся сами".
"""
from pathlib import Path
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.config import settings

engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if "sqlite" in settings.database_url else {},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schema.sql"


def init_db():
    """Применяет schema.sql. Идемпотентно (CREATE TABLE IF NOT EXISTS)."""
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        schema_sql = f.read()
    with engine.begin() as conn:
        for statement in schema_sql.split(";"):
            statement = statement.strip()
            if statement:
                conn.execute(text(statement))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
