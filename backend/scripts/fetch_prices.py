"""
Собирает данные по ценам с CoinGecko (без API-ключа, бесплатный tier) и пишет в raw_records.
Запуск отдельно от остального пайплайна: python -m scripts.fetch_prices

CoinGecko API docs: https://docs.coingecko.com/reference/coins-markets
"""
import json
from datetime import datetime

import httpx

from app.database import SessionLocal, init_db
from app.models.tables import Source, RawRecord

COINGECKO_URL = "https://api.coingecko.com/api/v3/coins/markets"
ASSET_IDS = {"bitcoin": "BTC", "ethereum": "ETH", "solana": "SOL"}


def get_or_create_source(db) -> Source:
    source = db.query(Source).filter_by(name="CoinGecko").first()
    if not source:
        source = Source(name="CoinGecko", type="price_api", url=COINGECKO_URL)
        db.add(source)
        db.commit()
        db.refresh(source)
    return source


def fetch():
    db = SessionLocal()
    try:
        source = get_or_create_source(db)

        response = httpx.get(
            COINGECKO_URL,
            params={
                "vs_currency": "usd",
                "ids": ",".join(ASSET_IDS.keys()),
                "price_change_percentage": "1h,24h,7d",
            },
            timeout=20.0,
        )
        response.raise_for_status()
        data = response.json()

        # приводим к удобному для normalize.py формату: {"BTC": {...}, "ETH": {...}}
        payload = {}
        for coin in data:
            ticker = ASSET_IDS.get(coin["id"])
            if not ticker:
                continue
            payload[ticker] = {
                "price_usd": coin["current_price"],
                "price_change_percentage_24h": coin.get("price_change_percentage_24h") or 0.0,
                "volume_24h": coin.get("total_volume"),
                "market_cap": coin.get("market_cap"),
                # volume_change_percentage_24h CoinGecko не отдаёт напрямую в этом эндпоинте —
                # TODO: либо считать через сравнение с предыдущим raw_record, либо взять
                # /coins/{id}/market_chart и посчитать самим. Пока ставим 0 как безопасный дефолт.
                "volume_change_percentage_24h": 0.0,
            }

        record = RawRecord(
            source_id=source.id,
            fetched_at=datetime.utcnow(),
            payload_json=json.dumps(payload, ensure_ascii=False),
        )
        db.add(record)
        source.last_fetched_at = datetime.utcnow()
        db.commit()
        print(f"[fetch_prices] OK, saved {len(payload)} assets, raw_record_id={record.id}")
    finally:
        db.close()


if __name__ == "__main__":
    init_db()
    fetch()
