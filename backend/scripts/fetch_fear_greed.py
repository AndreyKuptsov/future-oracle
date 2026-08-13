"""
Собирает текущее значение Fear & Greed Index с alternative.me (без ключа).
Запуск: python -m scripts.fetch_fear_greed

API docs: https://alternative.me/crypto/fear-and-greed-index/
"""
import json
from datetime import datetime

import httpx

from app.database import SessionLocal, init_db
from app.models.tables import Source, RawRecord

FNG_URL = "https://api.alternative.me/fng/"


def get_or_create_source(db) -> Source:
    source = db.query(Source).filter_by(name="Fear & Greed Index").first()
    if not source:
        source = Source(name="Fear & Greed Index", type="index", url=FNG_URL)
        db.add(source)
        db.commit()
        db.refresh(source)
    return source


def fetch():
    db = SessionLocal()
    try:
        source = get_or_create_source(db)

        response = httpx.get(FNG_URL, params={"limit": 1}, timeout=15.0)
        response.raise_for_status()
        data = response.json()["data"][0]

        payload = {
            "value": data["value"],
            "value_classification": data["value_classification"],
            "timestamp": data["timestamp"],
        }
        record = RawRecord(
            source_id=source.id,
            fetched_at=datetime.utcnow(),
            payload_json=json.dumps(payload, ensure_ascii=False),
        )
        db.add(record)
        source.last_fetched_at = datetime.utcnow()
        db.commit()
        print(f"[fetch_fear_greed] OK, index={payload['value']} ({payload['value_classification']})")
    finally:
        db.close()


if __name__ == "__main__":
    init_db()
    fetch()
