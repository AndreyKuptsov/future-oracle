"""
Собирает заголовки новостей из криптовалютных RSS-фидов, пишет каждый заголовок
отдельной строкой в raw_records (один raw_record = один заголовок, так проще
фильтровать по активу в normalize.py).

Запуск: python -m scripts.fetch_news
"""
import json
from datetime import datetime

import feedparser

from app.database import SessionLocal, init_db
from app.models.tables import Source, RawRecord

RSS_FEEDS = {
    "CoinTelegraph": "https://cointelegraph.com/rss",
    "CoinDesk": "https://www.coindesk.com/arc/outboundfeeds/rss/",
    "Decrypt": "https://decrypt.co/feed",
}


def get_or_create_source(db, name: str, url: str) -> Source:
    source = db.query(Source).filter_by(name=name).first()
    if not source:
        source = Source(name=name, type="news_rss", url=url)
        db.add(source)
        db.commit()
        db.refresh(source)
    return source


def fetch():
    db = SessionLocal()
    try:
        total = 0
        for name, url in RSS_FEEDS.items():
            source = get_or_create_source(db, name, url)
            feed = feedparser.parse(url)

            for entry in feed.entries[:20]:  # последние 20 записей на фид достаточно
                payload = {
                    "title": entry.get("title", ""),
                    "summary": entry.get("summary", ""),
                    "link": entry.get("link", ""),
                    "published": entry.get("published", ""),
                }
                record = RawRecord(
                    source_id=source.id,
                    fetched_at=datetime.utcnow(),
                    payload_json=json.dumps(payload, ensure_ascii=False),
                )
                db.add(record)
                total += 1

            source.last_fetched_at = datetime.utcnow()

        db.commit()
        print(f"[fetch_news] OK, saved {total} headlines from {len(RSS_FEEDS)} feeds")
    finally:
        db.close()


if __name__ == "__main__":
    init_db()
    fetch()
