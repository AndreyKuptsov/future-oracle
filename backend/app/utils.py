"""
Общие утилиты.
"""
from datetime import datetime, timezone


def utcnow() -> datetime:
    """
    Текущее время в UTC.

    Возвращаем naive datetime (без tzinfo), чтобы сохранить совместимость с
    SQLite TIMESTAMP и строковыми сравнениями в SQL. Используется вместо
    deprecated `datetime.utcnow()` (см. deprecation на Python 3.12+).
    """
    return datetime.now(timezone.utc).replace(tzinfo=None)
