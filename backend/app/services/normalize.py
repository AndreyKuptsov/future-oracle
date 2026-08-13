"""
Читает свежие raw_records и считает normalized_metrics.
Это отдельный шаг от fetch (сбор сырых данных) и от predict (расчёт прогноза) —
так каждую стадию можно проверить независимо и увидеть в БД, что именно откуда взялось.

Нормализация (см. docs/TZ.md раздел 3.1):
- price_change_24h: процент изменения цены за 24ч из CoinGecko, делим на 20
  и ограничиваем диапазоном [-1, 1] (эмпирически: движение >20% за сутки — уже экстремум)
- volume_change_24h: изменение объёма торгов. CoinGecko не отдаёт это поле напрямую в
  /coins/markets, поэтому считаем как (текущий объём - объём прошлого raw_record) / прошлый,
  делим на 50 (объём волатильнее цены). Если предыдущей записи нет — берём 0.
- news_sentiment: среднее по всем sentiment.score_headline() за последние 24 часа
  по заголовкам, где упоминается актив (простой фильтр по названию/тикеру в тексте)
- fear_greed_norm: индекс 0-100 переводим в -1..1 по формуле (index - 50) / 50
"""
from datetime import datetime, timedelta
import json
import re

from sqlalchemy.orm import Session

from app.models.tables import RawRecord, Source, NormalizedMetric, NewsAnalysis
from app.services.sentiment import score_headline

# тикер -> список ключевых слов, по которым ищем новость по активу
ASSET_KEYWORDS = {
    "BTC": [r"\bbitcoin\b", r"\bbtc\b"],
    "ETH": [r"\bethereum\b", r"\beth\b", r"\beth2?\b"],
    "SOL": [r"\bsolana\b", r"\bsol\b"],
}


def _clip(value: float, lo: float = -1.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, value))


def _latest_price_payload(db: Session) -> tuple[dict, RawRecord] | None:
    """Берёт самый свежий raw_record типа price_api и возвращает (payload, record)."""
    record = (
        db.query(RawRecord)
        .join(Source)
        .filter(Source.type == "price_api")
        .order_by(RawRecord.fetched_at.desc(), RawRecord.id.desc())
        .first()
    )
    if not record:
        return None
    return json.loads(record.payload_json), record


def normalize_price(db: Session, asset: str) -> NormalizedMetric | None:
    """price_change_24h и volume_change_24h из последних записей CoinGecko."""
    result = _latest_price_payload(db)
    if not result:
        return None
    payload, current_record = result

    ticker_data = payload.get(asset)
    if not ticker_data:
        return None

    price_change_pct = float(ticker_data.get("price_change_percentage_24h") or 0.0)
    volume_now = float(ticker_data.get("volume_24h") or 0.0)

    # изменение объёма: сравниваем с предыдущим raw_record того же типа
    volume_change_pct = 0.0
    previous = (
        db.query(RawRecord)
        .join(Source)
        .filter(
            Source.type == "price_api",
            RawRecord.id < current_record.id,
        )
        .order_by(RawRecord.id.desc())
        .first()
    )
    if previous is not None:
        prev_payload = json.loads(previous.payload_json)
        prev_data = prev_payload.get(asset)
        prev_volume = float((prev_data or {}).get("volume_24h") or 0.0)
        if prev_volume > 0:
            volume_change_pct = (volume_now - prev_volume) / prev_volume * 100.0

    now = datetime.utcnow()
    metrics = [
        NormalizedMetric(
            asset=asset, metric_type="price_change_24h",
            value=_clip(price_change_pct / 20), source_record_id=current_record.id, computed_at=now,
        ),
        NormalizedMetric(
            asset=asset, metric_type="volume_change_24h",
            value=_clip(volume_change_pct / 50), source_record_id=current_record.id, computed_at=now,
        ),
    ]
    db.add_all(metrics)
    db.commit()
    return metrics[0]


def normalize_news_sentiment(db: Session, asset: str) -> NormalizedMetric | None:
    """Средняя тональность заголовков за последние 24ч, упоминающих актив.

    Каждый разбор сохраняется в news_analyses (score + комментарий от LLM),
    чтобы карточка прогноза могла показать, какие новости и как повлияли.
    """
    since = datetime.utcnow() - timedelta(hours=24)
    records = (
        db.query(RawRecord)
        .join(Source)
        .filter(Source.type == "news_rss", RawRecord.fetched_at >= since)
        .all()
    )
    keywords = ASSET_KEYWORDS.get(asset, [asset])
    scores = []
    now = datetime.utcnow()
    for record in records:
        payload = json.loads(record.payload_json)
        headline = payload.get("title", "")
        if not any(re.search(kw, headline, re.IGNORECASE) for kw in keywords):
            continue
        result = score_headline(headline, asset)
        db.add(NewsAnalysis(
            asset=asset,
            source_id=record.source_id,
            article_title=headline,
            article_link=payload.get("link", ""),
            sentiment=result["score"],
            comment=result["comment"],
            used_llm=int(result["used_llm"]),
            computed_at=now,
        ))
        scores.append(result["score"])

    if not scores:
        return None

    avg_score = sum(scores) / len(scores)
    metric = NormalizedMetric(
        asset=asset, metric_type="news_sentiment",
        value=_clip(avg_score), source_record_id=None, computed_at=now,
    )
    db.add(metric)
    db.commit()
    return metric


def normalize_fear_greed(db: Session, asset: str) -> NormalizedMetric | None:
    """Fear & Greed Index не привязан к конкретному активу — применяется ко всем одинаково."""
    record = (
        db.query(RawRecord)
        .join(Source)
        .filter(Source.type == "index")
        .order_by(RawRecord.fetched_at.desc(), RawRecord.id.desc())
        .first()
    )
    if not record:
        return None
    payload = json.loads(record.payload_json)
    index_value = float(payload.get("value", 50))
    metric = NormalizedMetric(
        asset=asset, metric_type="fear_greed_norm",
        value=_clip((index_value - 50) / 50), source_record_id=record.id, computed_at=datetime.utcnow(),
    )
    db.add(metric)
    db.commit()
    return metric


def normalize_all(db: Session, asset: str):
    normalize_price(db, asset)
    normalize_news_sentiment(db, asset)
    normalize_fear_greed(db, asset)
